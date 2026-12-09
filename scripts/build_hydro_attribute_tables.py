#!/usr/bin/env python3
"""Build the four hydrography tables that carry no geometry.

`nhdplus-flowline-vaa`, `nhdplus-flow`, `nhdplus-eromma` and `nhd-fcode` are
plain attribute tables: a client joins them to the spatial tables (mainly
`nhd-flowline`) to map them. Each is written in one `CREATE TABLE ... AS
SELECT` through the local REST catalog in `build/warehouse-hydro`, ordered
by its declared key -- `(FromNHDPID, ToNHDPID)` for `nhdplus-flow`, which has
none -- then its table directory is copied to `build/tables/<name>` and a
`<name>.build.json` is written beside it, same shape as
`build_mangrove_annual.py` writes.

    python scripts/build_hydro_attribute_tables.py [NAME ...]

Re-runnable: it deletes and rebuilds build/warehouse-hydro and each table's
build/tables/<name> directory from its prepared Parquet file.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import relations  # noqa: E402
import prepare_hydro  # noqa: E402
from catalog_session import catalog_session, snapshot_rows  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
WAREHOUSE = REPO / "build" / "warehouse-hydro"

TABLES: tuple[str, ...] = tuple(
    n for n in layout.tables_in_group("hydrography") if not layout.is_spatial(n)
)

# write.target-file-size-bytes / write.parquet.row-group-size-bytes for the
# three larger attribute tables; nhd-fcode (122 rows) keeps DuckDB's defaults.
TARGET_FILE_BYTES = 64 * 1024 * 1024
ROW_GROUP_BYTES = 8 * 1024 * 1024


def _order_columns(name: str, con: duckdb.DuckDBPyConnection, prepared: Path) -> list[str]:
    """The declared key, else ``(FromNHDPID, ToNHDPID)`` for nhdplus-flow, else the first column."""
    key = relations.primary_key(name)
    if key:
        return key
    if name == "nhdplus-flow":
        return ["FromNHDPID", "ToNHDPID"]
    first = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{prepared}')").fetchone()
    return [first[0]]


def _with_clause(name: str) -> str:
    options = {"format-version": "3"}
    if name != "nhd-fcode":
        options["write.target-file-size-bytes"] = str(TARGET_FILE_BYTES)
        options["write.parquet.row-group-size-bytes"] = str(ROW_GROUP_BYTES)
    return ", ".join(f"'{k}' = '{v}'" for k, v in options.items())


def build(name: str) -> dict:
    """Build one attribute table, copy it to ``layout.build_dir(name)``, write its build.json."""
    prepared = prepare_hydro.PREPARED / f"{name}.parquet"
    if not prepared.exists():
        raise SystemExit(f"missing prepared file: {prepared}")

    namespace, table_name = layout.table_id(name).split(".")
    out = layout.build_dir(name)

    shutil.rmtree(WAREHOUSE, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)

    with catalog_session(WAREHOUSE) as (con, warehouse):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS ice.{namespace}")

        order_columns = _order_columns(name, con, prepared)
        order_sql = ", ".join(f'"{c}"' for c in order_columns)
        full_table = f"ice.{namespace}.{table_name}"

        con.execute(
            f"""CREATE TABLE {full_table}
                WITH ({_with_clause(name)})
                AS SELECT * FROM read_parquet('{prepared}') ORDER BY {order_sql}"""
        )

        snaps = snapshot_rows(con, full_table)
        rows = con.execute(f"SELECT count(*) FROM {full_table}").fetchone()[0]
        report = {
            **snaps[0],
            "description": f"Create the table and load {name} ({rows} rows), "
            f"ordered by {', '.join(order_columns)}.",
            "rows": rows,
        }
        src_table = warehouse / namespace / table_name

    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_table, out)

    doc = {"snapshots": [report], "current_rows": rows}
    (out.parent / f"{name}.build.json").write_text(json.dumps(doc, indent=2, default=str))
    return doc


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "names", nargs="*", metavar="NAME",
        help="attribute tables to build (default: all four)",
    )
    args = ap.parse_args(argv)
    names = args.names or list(TABLES)

    for name in names:
        doc = build(name)
        print(f"{name}: {doc['current_rows']} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
