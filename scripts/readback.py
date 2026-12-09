#!/usr/bin/env python3
"""Read every snapshot of every published table over HTTPS and check it.

For each table this reads the committed collection's
``iceberg:metadata_location``, lists its snapshots and runs one
``iceberg_scan`` per snapshot, comparing the row count (and null-geometry
count) against ``scripts/expected.json``.

    python scripts/readback.py [NAME ...]

With no names, checks every table in ``scripts/tables.json``. Exits 1 if any
check failed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb

import layout

REPO = Path(__file__).resolve().parent.parent


def expectation(name: str, expected: dict) -> dict:
    """The table's entry in ``expected.json``; exits naming the table if absent."""
    try:
        return expected["tables"][name]
    except KeyError:
        raise SystemExit(f"no expectation for table: {name}")


def geometry_column(collection: dict) -> str:
    """The collection's primary geometry column; exits naming the collection if absent."""
    try:
        return collection["table:primary_geometry"]
    except KeyError:
        raise SystemExit(f"collection has no table:primary_geometry: {collection.get('id')}")


def diff_snapshots(name: str, expected_snapshots: list[dict], observed: list[dict]) -> list[str]:
    """Pure comparison of what the table has against what it should have.

    ``observed`` is one dict per snapshot the table actually has:
    ``{"snapshot_id": str, "rows": int, "null_geometries": int}``. No
    network or DuckDB here, so this is unit-testable with plain dicts.

    A null-geometry count is a fact about a snapshot, like its row count:
    it fails a snapshot when the observed count differs from the expected
    one (absent expectation means 0), not merely because nulls exist.
    """
    expected_rows = {s["snapshot_id"]: s["rows"] for s in expected_snapshots}
    expected_nulls = {s["snapshot_id"]: s.get("null_geometries", 0) for s in expected_snapshots}
    observed_ids = {o["snapshot_id"] for o in observed}
    failures = []

    for o in observed:
        sid = o["snapshot_id"]
        if sid not in expected_rows:
            failures.append(f"{name}: snapshot {sid} has no expectation")
            continue
        if o["rows"] != expected_rows[sid]:
            failures.append(
                f"{name}: snapshot {sid} has {o['rows']} rows, expected {expected_rows[sid]}"
            )
        observed_nulls = o.get("null_geometries", 0)
        expected_null_count = expected_nulls[sid]
        if observed_nulls != expected_null_count:
            failures.append(
                f"{name}: snapshot {sid} has {observed_nulls} null geometries, "
                f"expected {expected_null_count}"
            )

    for sid in expected_rows:
        if sid not in observed_ids:
            failures.append(f"{name}: expected snapshot {sid} is missing")

    return failures


def check_table(con, name: str, *, expected: dict) -> list[str]:
    """Read every snapshot of one table over HTTPS and report failures.

    Reads the committed collection for ``iceberg:metadata_location``, lists
    ``iceberg_snapshots(url)``, and for each snapshot runs one
    ``iceberg_scan`` counting rows and null geometries. Prints one line per
    snapshot as it goes; returns the failure lines (row counts that differ
    from the expectation, snapshots with no expectation, expected snapshots
    the table does not have, and any null geometry).
    """
    collection = json.loads((REPO / layout.collection_path(name)).read_text())
    geometry = geometry_column(collection)
    url = collection["iceberg:metadata_location"]
    expected_prefix = layout.table_location(name) + "/metadata/"
    if not url.startswith(expected_prefix):
        return [f"{name}: collection points at {url}, not under {expected_prefix}"]
    exp = expectation(name, expected)
    expected_rows = {s["snapshot_id"]: s["rows"] for s in exp["snapshots"]}

    observed = []
    snapshots = con.execute(
        f"select sequence_number, snapshot_id from iceberg_snapshots('{url}') order by 1"
    ).fetchall()
    for _, snapshot_id in snapshots:
        sid = str(snapshot_id)
        rows, non_null = con.execute(
            f"select count(*), count(*) filter (where {geometry} is not null) "
            f"from iceberg_scan('{url}', snapshot_from_id={sid})"
        ).fetchone()
        null_geometries = rows - non_null
        observed.append({"snapshot_id": sid, "rows": rows, "null_geometries": null_geometries})

        status = "OK" if expected_rows.get(sid) == rows else "MISMATCH"
        expected_display = f"{expected_rows[sid]:,}" if sid in expected_rows else "?"
        null_display = f" null_geometries={null_geometries}" if null_geometries else ""
        print(
            f"{name:30s} snapshot {sid} rows {rows:>10,} expected {expected_display:>10} "
            f"{status}{null_display}"
        )

    return diff_snapshots(name, exp["snapshots"], observed)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    names = list(argv) if argv else layout.table_names()
    expected = layout.read_expected()

    con = duckdb.connect()
    con.execute("INSTALL iceberg; LOAD iceberg; LOAD spatial; LOAD httpfs;")

    failures = []
    for name in names:
        try:
            failures.extend(check_table(con, name, expected=expected))
        except (Exception, SystemExit) as e:
            failures.append(f"{name}: ERROR {e}")

    print()
    if failures:
        for line in failures:
            print(line)
        print(f"{len(failures)} failure(s) across {len(names)} table(s)")
        return 1

    print(f"OK: {len(names)} table(s), no failures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
