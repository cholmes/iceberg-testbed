#!/usr/bin/env python3
"""Build `airports-edits`: a small, followable Iceberg v3 edit history.

Six snapshots over OSM aerodromes, each exercising something different:

  1. append     create + the Nordics
  2. append     add Iberia
  3. delete     retire disused/abandoned aerodromes  -> deletion vector (Puffin)
  4. overwrite  normalise the `military` flag        -> UPDATE = DV + new data file
  5. append     add the Alps, under an evolved schema (2 columns added)
  6. overwrite  fill in review notes, after a column rename and a column drop

Every snapshot is kept, so a reader can time-travel to any of them.

    python scripts/build_airports_edits.py

Re-runnable: it deletes and rebuilds build/tables/airports-edits from scratch.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_session import catalog_session, snapshot_rows  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "build" / "src" / "osm-aerodromes.parquet"
OUT = REPO / "build" / "tables" / "airports-edits"
WAREHOUSE = REPO / "build" / "warehouse-airports"
TABLE = "ice.testbed.airports_edits"

# Three regions a person can see move on a map, as plain lon/lat windows.
REGIONS = {
    "nordics": (4.0, 54.0, 32.0, 72.0),
    "iberia": (-10.0, 35.0, 4.0, 44.0),
    "alps": (5.9, 45.7, 17.2, 49.1),
}

COLUMNS = """
    id, osm_id, name, icao, iata, local_ref, class, aeroway, military, surface,
    osm_updated, area_km2, source_tags
"""


def region_select(region: str, columns: str = COLUMNS) -> str:
    west, south, east, north = REGIONS[region]
    return f"""
        SELECT {columns}, '{region}' AS region, geometry
        FROM read_parquet('{SRC}')
        WHERE centroid_lon BETWEEN {west} AND {east}
          AND centroid_lat BETWEEN {south} AND {north}
        ORDER BY ST_Hilbert(geometry, ST_Extent(ST_MakeEnvelope(-180, -90, 180, 90)))
    """


def main() -> int:
    if not SRC.exists():
        raise SystemExit(f"missing source: {SRC}")
    shutil.rmtree(WAREHOUSE, ignore_errors=True)
    shutil.rmtree(OUT, ignore_errors=True)

    steps: list[tuple[str, str]] = []  # (expected operation, description)

    with catalog_session(WAREHOUSE) as (con, warehouse):
        con.execute("CREATE SCHEMA IF NOT EXISTS ice.testbed")

        # -- 1 ------------------------------------------------------- append
        con.execute(
            f"""CREATE TABLE {TABLE}
                WITH ('format-version' = '3',
                      'write.target-file-size-bytes' = '4194304')
                AS {region_select('nordics')}"""
        )
        steps.append(("append", "Create the table and load Nordic aerodromes (Scandinavia, Finland, Iceland)."))

        # -- 2 ------------------------------------------------------- append
        con.execute(f"INSERT INTO {TABLE} BY NAME {region_select('iberia')}")
        steps.append(("append", "Append Iberian aerodromes (Spain, Portugal)."))

        # -- 3 ------------------------------------------------------- delete
        con.execute(
            f"""DELETE FROM {TABLE}
                WHERE class IN ('private_airport', 'seaplane_airport')
                   OR name IS NULL"""
        )
        steps.append(
            ("delete", "Retire private and seaplane strips and unnamed features: a v3 deletion vector.")
        )

        # -- 4 ---------------------------------------------------- overwrite
        con.execute(
            f"""UPDATE {TABLE}
                SET military = 'yes'
                WHERE class = 'military_airport' AND (military IS NULL OR military <> 'yes')"""
        )
        steps.append(
            ("overwrite", "Normalise the military flag on military airports: UPDATE as delete-plus-insert.")
        )

        # -- 5 -------------------------- schema evolution, then append under it
        con.execute(f"ALTER TABLE {TABLE} ADD COLUMN review_note VARCHAR")
        con.execute(f"ALTER TABLE {TABLE} ADD COLUMN reviewed_on DATE")
        con.execute(
            f"""INSERT INTO {TABLE} BY NAME
                SELECT *, NULL::VARCHAR AS review_note, NULL::DATE AS reviewed_on
                FROM ({region_select('alps')})"""
        )
        steps.append(
            ("append", "Add two review columns, then append Alpine aerodromes written under the new schema.")
        )

        # -- 6 ------------------- rename + drop a column, then one more edit
        con.execute(f"ALTER TABLE {TABLE} RENAME COLUMN local_ref TO local_code")
        con.execute(f"ALTER TABLE {TABLE} DROP COLUMN aeroway")
        con.execute(
            f"""UPDATE {TABLE}
                SET review_note = 'checked against ICAO code', reviewed_on = DATE '2026-12-01'
                WHERE icao IS NOT NULL AND region = 'nordics'"""
        )
        steps.append(
            ("overwrite", "Rename local_ref to local_code, drop aeroway, and stamp review notes on ICAO-coded Nordic entries.")
        )

        # ------------------------------------------------------- verify in place
        snaps = snapshot_rows(con, TABLE)
        print(f"{len(snaps)} snapshots")
        report = []
        for step, snap in zip(steps, snaps):
            sid = snap["snapshot_id"]
            rows = con.execute(f"SELECT count(*) FROM {TABLE} AT (VERSION => {sid})").fetchone()[0]
            bad = con.execute(
                f"SELECT count(*) FROM {TABLE} AT (VERSION => {sid}) WHERE NOT ST_IsValid(geometry)"
            ).fetchone()[0]
            kinds = con.execute(
                f"SELECT count(DISTINCT ST_GeometryType(geometry)) FROM {TABLE} AT (VERSION => {sid})"
            ).fetchone()[0]
            print(
                f"  seq {snap['sequence_number']} {snap['operation']:<9} rows={rows:<6} "
                f"invalid_geom={bad} geom_types={kinds}  expected_op={step[0]}"
                + ("" if snap["operation"] == step[0] else "   <-- OPERATION MISMATCH")
            )
            report.append({**snap, "description": step[1], "rows": rows, "invalid_geometries": bad})

        current_rows = con.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
        regions = con.execute(
            f"SELECT region, count(*) FROM {TABLE} GROUP BY 1 ORDER BY 1"
        ).fetchall()
        bbox = con.execute(
            f"""SELECT ST_XMin(e), ST_YMin(e), ST_XMax(e), ST_YMax(e)
                FROM (SELECT ST_Extent_Agg(geometry) e FROM {TABLE})"""
        ).fetchone()
        print(f"current: {current_rows} rows, regions={regions}")
        print(f"bbox: {bbox}")

    # ------------------------------------------- move the table out of the warehouse
    src_table = WAREHOUSE / "testbed" / "airports_edits"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_table, OUT)
    meta = json.loads(sorted((OUT / "metadata").glob("v*.metadata.json"))[-1].read_text())
    print(f"\nwrote {OUT}")
    print(f"  metadata versions: {len(list((OUT / 'metadata').glob('v*.metadata.json')))}")
    print(f"  data files: {len(list((OUT / 'data').glob('*.parquet')))} parquet, "
          f"{len(list((OUT / 'data').glob('*.puffin')))} puffin")
    print(f"  schemas: {len(meta['schemas'])}, format-version {meta['format-version']}")

    (OUT.parent / "airports-edits.build.json").write_text(
        json.dumps({"snapshots": report, "bbox": list(bbox), "regions": regions,
                    "current_rows": current_rows}, indent=2, default=str)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
