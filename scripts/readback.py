#!/usr/bin/env python3
"""Read every snapshot of every published table over HTTPS and check it.

For each table this reads the committed collection's
``iceberg:metadata_location``, lists its snapshots and runs one
``iceberg_scan`` per snapshot, comparing the row count (and null-geometry
count) against ``scripts/expected.json``.

    python scripts/readback.py [NAME ...]
    python scripts/readback.py --joins [GROUP]
    python scripts/readback.py [NAME ...] --joins [GROUP] [--local-root URL]

With no names, checks every table in ``scripts/tables.json``. ``--joins``
attaches GROUP's static Iceberg REST catalog anonymously and checks every
declared relation's row count instead (default: every group with a REST
catalog). Given together with table names, both run: the named tables, then
the joins. ``--local-root URL`` substitutes a different published root --
for a local rehearsal server -- and only applies together with ``--joins``.
Exits 1 if any check failed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import duckdb

import layout
import relations

REPO = Path(__file__).resolve().parent.parent


def expectation(name: str, expected: dict) -> dict:
    """The table's entry in ``expected.json``; exits naming the table if absent."""
    try:
        return expected["tables"][name]
    except KeyError:
        raise SystemExit(f"no expectation for table: {name}")


def geometry_column(collection: dict) -> str | None:
    """The collection's primary geometry column.

    ``None`` when the document has no ``table:primary_geometry`` and
    declares no ``proj:code`` -- a table with no geometry at all.
    ``SystemExit`` naming the collection when it has a ``proj:code`` but no
    geometry column: a spatial collection that lost its geometry field.
    """
    try:
        return collection["table:primary_geometry"]
    except KeyError:
        if "proj:code" not in collection:
            return None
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
        if geometry is None:
            (rows,) = con.execute(
                f"select count(*) from iceberg_scan('{url}', snapshot_from_id={sid})"
            ).fetchone()
            null_geometries = 0
        else:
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


def attach(con, group: str, *, alias: str = "hydro", root: str | None = None, uri: str | None = None) -> None:
    """Attach the group's static Iceberg REST catalog anonymously.

    ``uri``, when given, is used verbatim instead of being recomputed from
    ``group``/``root`` -- so a caller that already resolved the URI (to
    report it on failure, say) can hand it in and the statement is
    guaranteed to name exactly that URI, never a second, independently
    recomputed one.

    No credentials, no secret, no ``httpfs`` secret, and never
    ``SUPPORT_NESTED_NAMESPACES`` -- against a static tree that option
    loops forever. Any exception propagates: this never swallows an
    attach failure.
    """
    uri = uri if uri is not None else layout.catalog_base(group, root=root)
    con.execute(
        f"ATTACH '{alias}' AS {alias} (TYPE iceberg, URI '{uri}', "
        f"AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none', "
        f"DISABLE_MULTI_TABLE_COMMIT true)"
    )


def read_joins(expected: dict) -> dict[str, int]:
    """``expected["joins"]``; exits naming the key if absent."""
    try:
        return expected["joins"]
    except KeyError:
        raise SystemExit("no 'joins' key in expected.json")


def diff_joins(expected_joins: dict[str, int], observed: list[tuple[str, int]]) -> list[str]:
    """Pure comparison of observed relation counts against the committed expectation.

    No network or DuckDB here: one line per relation whose observed count
    differs, per observed relation with no expectation, per expected
    relation not observed, and per relation name observed more than once
    (never silently collapsed, as a bare ``dict(observed)`` would).
    """
    failures = []
    seen: list[str] = []

    for rel_name, count in observed:
        if rel_name in seen:
            failures.append(f"{rel_name}: observed more than once")
        seen.append(rel_name)

        if rel_name not in expected_joins:
            failures.append(f"{rel_name}: no expectation, observed {count}")
            continue
        if count != expected_joins[rel_name]:
            failures.append(
                f"{rel_name}: observed {count}, expected {expected_joins[rel_name]}"
            )

    observed_names = set(seen)
    for rel_name in expected_joins:
        if rel_name not in observed_names:
            failures.append(f"{rel_name}: expected relation not observed")

    return failures


def check_joins(
    con, group: str, *, expected: dict, alias: str = "hydro", root: str | None = None
) -> tuple[list[str], int]:
    """Attach the group's catalog and check every declared relation's count.

    Prints one line per relation with the count, the expectation and
    OK/MISMATCH. If the attach itself fails, returns one failure line
    naming the group and the URI, and zero relations checked, rather than
    an empty list -- a failed attach must never read as "no failures".

    Returns ``(failures, checked)``: ``checked`` is how many relations
    were attempted (whether or not each one's own query raised), so a
    caller can report coverage even when every relation was a MISMATCH or
    every attach failed outright.

    One relation's query raising becomes a failure line naming that
    relation and the error; the remaining relations still run -- it is
    counted, never silently skipped.

    Having checked nothing is itself a failure line naming the group: a
    relations block with no ``relations`` key, or an empty one, would
    otherwise attach, check zero relations and report OK.
    """
    uri = layout.catalog_base(group, root=root)
    try:
        attach(con, group, alias=alias, uri=uri)
    except Exception as e:
        return [f"{group}: attach to {uri} failed: {e}"], 0

    expected_joins = read_joins(expected)
    failures = []
    observed = []
    checked = 0
    for rel in relations.group(group).get("relations", []):
        checked += 1
        sql = relations.exists_sql(rel, table_ref=lambda n: f"{alias}.{layout.table_id(n)}")
        try:
            (count,) = con.execute(sql).fetchone()
        except Exception as e:
            failures.append(f"{rel['name']}: query failed: {e}")
            continue

        observed.append((rel["name"], count))
        expected_count = expected_joins.get(rel["name"])
        status = "OK" if expected_count == count else "MISMATCH"
        expected_display = f"{expected_count:,}" if expected_count is not None else "?"
        print(f"{rel['name']:30s} count {count:>10,} expected {expected_display:>10} {status}")

    if checked == 0:
        failures.append(
            f"{group}: no relations were checked; "
            f"scripts/relations.json declares none for this group"
        )

    failures.extend(diff_joins(expected_joins, observed))
    return failures, checked


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("names", nargs="*", help="table names to check")
    ap.add_argument(
        "--joins", nargs="?", const="", metavar="GROUP",
        help="check the declared joins for GROUP (default: every group with a REST catalog); "
             "combined with table names, both the named tables and the joins are checked",
    )
    ap.add_argument(
        "--local-root", metavar="URL",
        help="published root to use instead of the real one; only valid together with --joins",
    )
    args = ap.parse_args(argv)

    if args.local_root is not None and args.joins is None:
        ap.error("--local-root only applies to --joins")

    expected = layout.read_expected()
    con = duckdb.connect()
    con.execute("INSTALL iceberg; LOAD iceberg; LOAD spatial; LOAD httpfs;")

    failures = []
    tables_checked = 0
    groups_checked = 0
    relations_checked = 0

    if args.joins is None or args.names:
        names = args.names if args.joins is not None else (args.names or layout.table_names())
        tables_checked = len(names)
        for name in names:
            try:
                failures.extend(check_table(con, name, expected=expected))
            except (Exception, SystemExit) as e:
                failures.append(f"{name}: ERROR {e}")

    if args.joins is not None:
        groups = [args.joins] if args.joins else [g for g in layout.group_names() if layout.has_rest_catalog(g)]
        if not groups:
            failures.append("no group has a REST catalog; nothing was checked")
        for group in groups:
            group_failures, checked = check_joins(con, group, expected=expected, root=args.local_root)
            failures.extend(group_failures)
            groups_checked += 1
            relations_checked += checked

    print()
    parts = []
    if tables_checked:
        parts.append(f"{tables_checked} table(s)")
    if args.joins is not None:
        parts.append(f"{groups_checked} group(s), {relations_checked} relation(s)")
    summary = ", ".join(parts)

    if failures:
        for line in failures:
            print(line)
        print(f"{len(failures)} failure(s) across {summary}")
        return 1

    print(f"OK: {summary}, no failures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
