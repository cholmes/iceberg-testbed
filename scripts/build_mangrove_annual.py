#!/usr/bin/env python3
"""Build `mangrove-extent-annual`: three annual snapshots, each REPLACING the last.

Global Mangrove Watch annual extent polygons for 2023, 2024 and 2025. The
current snapshot is 2025 alone; time travel shows 2024 or 2023.

The replace is one `MERGE INTO ... ON false` per year, which DuckDB commits as a
single `overwrite` snapshot (a deletion vector retiring every prior row, plus
the new year's data files). A `DELETE` followed by an `INSERT` -- even wrapped in
one explicit transaction -- commits as TWO snapshots instead, which is why MERGE
is used here.

Each year's rows are Hilbert-sorted over the three-year union extent before
writing, and the target file size is small enough to land several data files
with several row groups each, so manifest and row-group bounds are worth
pruning on.

    python scripts/build_mangrove_annual.py

Re-runnable: it deletes and rebuilds build/tables/mangrove-extent-annual.
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_session import catalog_session, snapshot_rows  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
YEARS = (2023, 2024, 2025)
SRC = {y: REPO / "build" / "src" / f"extent-{y}.parquet" for y in YEARS}
OUT = REPO / "build" / "tables" / "mangrove-extent-annual"
WAREHOUSE = REPO / "build" / "warehouse-mangrove"
TABLE = "ice.testbed.mangrove_extent_annual"

# Small enough to produce several data files per year out of ~110 MB of input.
TARGET_FILE_BYTES = 24 * 1024 * 1024
ROW_GROUP_BYTES = 6 * 1024 * 1024


def main() -> int:
    missing = [str(p) for p in SRC.values() if not p.exists()]
    if missing:
        raise SystemExit("missing sources:\n  " + "\n  ".join(missing))
    shutil.rmtree(WAREHOUSE, ignore_errors=True)
    shutil.rmtree(OUT, ignore_errors=True)

    steps: list[tuple[str, str]] = []

    with catalog_session(WAREHOUSE) as (con, warehouse):
        con.execute("CREATE SCHEMA IF NOT EXISTS ice.testbed")
        # Both are required for the Hilbert order to survive into the data
        # files. Measured on 300k rows: a MERGE whose source is Hilbert-sorted
        # writes row groups spanning a median 220 degrees of longitude with
        # default threads -- the ordering is gone -- and a median 10 degrees,
        # matching the ordered CREATE exactly, at threads=1.
        con.execute("SET threads=1")
        con.execute("SET preserve_insertion_order=true")

        # One Hilbert frame for all three years, so the curve is comparable
        # across snapshots rather than re-fitted to each year's own extent.
        union = " UNION ALL ".join(
            f"SELECT ST_Extent_Agg(geom) e FROM read_parquet('{p}')" for p in SRC.values()
        )
        xmin, ymin, xmax, ymax = con.execute(
            f"""SELECT ST_XMin(b), ST_YMin(b), ST_XMax(b), ST_YMax(b)
                FROM (SELECT ST_Extent_Agg(e) b FROM ({union}))"""
        ).fetchone()
        frame = f"ST_Extent(ST_MakeEnvelope({xmin}, {ymin}, {xmax}, {ymax}))"
        print(f"hilbert frame: {xmin:.4f} {ymin:.4f} {xmax:.4f} {ymax:.4f}")

        def year_select(year: int) -> str:
            return f"""
                SELECT cntry_iso3, cntry_name, cntry_id, {year} AS year, geom
                FROM read_parquet('{SRC[year]}')
                ORDER BY ST_Hilbert(geom, {frame})
            """

        # -- 2023: create + load ------------------------------------- append
        t0 = time.time()
        con.execute(
            f"""CREATE TABLE {TABLE}
                WITH ('format-version' = '3',
                      'write.target-file-size-bytes' = '{TARGET_FILE_BYTES}',
                      'write.parquet.row-group-size-bytes' = '{ROW_GROUP_BYTES}')
                AS {year_select(2023)}"""
        )
        steps.append(("append", "Create the table and load the 2023 global mangrove extent."))
        print(f"2023 loaded in {time.time() - t0:.0f}s")

        # -- 2024, 2025: replace wholesale ------------------------ overwrite
        for year in (2024, 2025):
            t0 = time.time()
            # Materialised, already-sorted: an ORDER BY inside the MERGE's own
            # USING subquery is not what the insert side ends up scanning, so
            # the sort has to be physical before the MERGE starts.
            con.execute(f"CREATE OR REPLACE TEMP TABLE src_{year} AS {year_select(year)}")
            con.execute(
                f"""MERGE INTO {TABLE} AS tgt
                    USING (SELECT * FROM src_{year}) AS src
                    ON false
                    WHEN NOT MATCHED THEN
                        INSERT (cntry_iso3, cntry_name, cntry_id, year, geom)
                        VALUES (src.cntry_iso3, src.cntry_name, src.cntry_id, src.year, src.geom)
                    WHEN NOT MATCHED BY SOURCE THEN DELETE"""
            )
            steps.append(
                (
                    "overwrite",
                    f"Replace the whole extent with the {year} release: every prior row "
                    f"retired by a deletion vector, {year} written fresh.",
                )
            )
            print(f"{year} replaced in {time.time() - t0:.0f}s")

        # ------------------------------------------------------- verify in place
        snaps = snapshot_rows(con, TABLE)
        print(f"\n{len(snaps)} snapshots")
        report = []
        for step, snap in zip(steps, snaps):
            sid = snap["snapshot_id"]
            rows, years, bad = con.execute(
                f"""SELECT count(*), list(DISTINCT year), count(*) FILTER (WHERE NOT ST_IsValid(geom))
                    FROM {TABLE} AT (VERSION => {sid})"""
            ).fetchone()
            print(
                f"  seq {snap['sequence_number']} {snap['operation']:<9} rows={rows:<9} "
                f"years={sorted(years)} invalid_geom={bad}  expected_op={step[0]}"
                + ("" if snap["operation"] == step[0] else "   <-- OPERATION MISMATCH")
            )
            report.append(
                {**snap, "description": step[1], "rows": rows,
                 "years": sorted(int(y) for y in years), "invalid_geometries": bad}
            )

        bbox = con.execute(
            f"""SELECT ST_XMin(e), ST_YMin(e), ST_XMax(e), ST_YMax(e)
                FROM (SELECT ST_Extent_Agg(geom) e FROM {TABLE})"""
        ).fetchone()
        current_rows = con.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
        print(f"current: {current_rows} rows, bbox {bbox}")

    src_table = WAREHOUSE / "testbed" / "mangrove_extent_annual"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_table, OUT)
    print(f"\nwrote {OUT}")
    print(f"  metadata versions: {len(list((OUT / 'metadata').glob('v*.metadata.json')))}")
    print(f"  data files: {len(list((OUT / 'data').glob('*.parquet')))} parquet, "
          f"{len(list((OUT / 'data').glob('*.puffin')))} puffin")

    (OUT.parent / "mangrove-extent-annual.build.json").write_text(
        json.dumps({"snapshots": report, "bbox": list(bbox), "current_rows": current_rows,
                    "hilbert_frame": [xmin, ymin, xmax, ymax]}, indent=2, default=str)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
