#!/usr/bin/env python3
"""Build the seed snapshot of `firms-detections-live`, the table CI keeps appending to.

Source: the FIRMS mirror's rolling-window file,
``firms-catalog/detections/year=<YYYY>/live.parquet`` -- 13.8 MB holding the
last 7 days of MODIS + VIIRS active-fire detections. The year archive
(``detections.parquet``, 938 MB) is deliberately NOT used: it is sorted purely
along a Hilbert curve, so a time predicate prunes about 5% of its row groups
and one day of detections costs roughly 500 MB of range reads. The window file
is three orders of magnitude cheaper and is rebuilt several times a day.

The seed takes the OLDEST three days of the window, not the newest, on purpose:
it leaves the rest of the published window still ahead of the table's
watermark, so the first real CI run has genuine rows to append and proves the
whole publish path against the live bucket -- even while the mirror's own
refresh pipeline is stuck (it has been failing since 2026-11-27).

    uv run --no-project --with "duckdb==2.0.1" python scripts/build_firms_live_seed.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from append_live import load_config, source_urls  # noqa: E402
from catalog_session import catalog_session, snapshot_rows  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
NAME = "firms-detections-live"
OUT = REPO / "build" / "tables" / NAME
WAREHOUSE = REPO / "build" / "warehouse-firms-live"

SEED_DAYS = 3
TARGET_FILE_BYTES = 256 * 1024 * 1024  # one data file per snapshot
ROW_GROUP_BYTES = 1024 * 1024  # several row groups inside it


def main() -> int:
    cfg = load_config(NAME)
    table_id = cfg["iceberg_table"]
    namespace = cfg.get("namespace", "testbed")
    table = f"ice.{namespace}.{table_id}"

    shutil.rmtree(WAREHOUSE, ignore_errors=True)
    shutil.rmtree(OUT, ignore_errors=True)

    urls = ", ".join(f"'{u}'" for u in source_urls(cfg))
    columns = ", ".join(cfg["columns"])
    time_column = cfg["time_column"]

    with catalog_session(WAREHOUSE) as (con, _):
        con.execute("INSTALL httpfs; LOAD httpfs;")
        con.execute("SET threads=1")
        con.execute("SET preserve_insertion_order=true")
        con.execute("CREATE SCHEMA IF NOT EXISTS ice.testbed")

        con.execute(
            f"""CREATE OR REPLACE TEMP TABLE window_rows AS
                SELECT {columns}
                FROM read_parquet([{urls}], hive_partitioning = false, union_by_name = true)"""
        )
        lo, hi, total = con.execute(
            f"SELECT min({time_column}), max({time_column}), count(*) FROM window_rows"
        ).fetchone()
        print(f"published window: {total:,} rows, {lo} .. {hi}")

        cutoff = con.execute(
            f"SELECT (min({time_column})::DATE + INTERVAL {SEED_DAYS} DAY)::TIMESTAMP "
            "FROM window_rows"
        ).fetchone()[0]
        print(f"seeding rows before {cutoff} (the oldest {SEED_DAYS} days)")

        con.execute(
            f"""CREATE TABLE {table}
                WITH ('format-version' = '3',
                      'write.target-file-size-bytes' = '{TARGET_FILE_BYTES}',
                      'write.parquet.row-group-size-bytes' = '{ROW_GROUP_BYTES}')
                AS SELECT * FROM window_rows
                   WHERE {time_column} < TIMESTAMP '{cutoff}'
                   ORDER BY ST_Hilbert({cfg['geometry_column']}, {cfg['hilbert_frame']})"""
        )

        rows, newest = con.execute(
            f"SELECT count(*), max({time_column}) FROM {table}"
        ).fetchone()
        ahead = con.execute(
            f"SELECT count(*) FROM window_rows WHERE {time_column} > TIMESTAMP '{newest}'"
        ).fetchone()[0]
        bbox = con.execute(
            f"""SELECT ST_XMin(e), ST_YMin(e), ST_XMax(e), ST_YMax(e)
                FROM (SELECT ST_Extent_Agg({cfg['geometry_column']}) e FROM {table})"""
        ).fetchone()
        snaps = snapshot_rows(con, table)
        print(f"seed: {rows:,} rows up to {newest}; bbox {bbox}")
        print(f"still ahead of the watermark in the published window: {ahead:,} rows")
        print(f"snapshots: {len(snaps)} ({snaps[0]['operation']})")

        report = [
            {
                **snaps[0],
                "description": (
                    f"Seed the table with the oldest {SEED_DAYS} days of the FIRMS "
                    "rolling 7-day window, Hilbert-ordered."
                ),
                "rows": rows,
                "invalid_geometries": con.execute(
                    f"SELECT count(*) FROM {table} "
                    f"WHERE NOT ST_IsValid({cfg['geometry_column']})"
                ).fetchone()[0],
            }
        ]

    src_table = WAREHOUSE / namespace / table_id
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_table, OUT)
    print(f"\nwrote {OUT}")
    print(f"  data files: {len(list((OUT / 'data').glob('*.parquet')))}")
    (OUT.parent / f"{NAME}.build.json").write_text(
        json.dumps(
            {"snapshots": report, "bbox": list(bbox), "current_rows": rows,
             "rows_ahead_of_watermark": ahead},
            indent=2, default=str,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
