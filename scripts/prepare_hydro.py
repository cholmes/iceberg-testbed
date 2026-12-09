#!/usr/bin/env python3
"""Prepare the hydrography merged Parquet files for conversion to Iceberg.

Renames each table's geometry column to ``geometry`` and, for every spatial
table, orders the rows by ``ST_Hilbert(geometry, CA_FRAME)`` over one shared
frame -- the union of the eleven tables' bounding boxes, rounded outward --
so the curve is comparable across tables rather than refitted to each one.
A table with no geometry is copied through unchanged, column order and all.

Reads from ``build/hydro/merged`` (never written to); writes to
``build/hydro/prepared``.

    python scripts/prepare_hydro.py [NAME ...]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402

REPO = Path(__file__).resolve().parent.parent

MERGED = REPO / "build" / "hydro" / "merged"
PREPARED = REPO / "build" / "hydro" / "prepared"

# One Hilbert frame for every spatial table, the union of the 11 measured
# bounding boxes rounded outward, so the curve is comparable across tables
# rather than refitted per table. wbd-hu2 is what reaches 52.89: region 18's
# HUC2 polygons include neighbouring regions.
CA_FRAME_BOUNDS: tuple[float, float, float, float] = (-124.91, 32.13, -109.76, 52.89)
CA_FRAME = "ST_Extent(ST_MakeEnvelope(-124.91, 32.13, -109.76, 52.89))"


def _new_con() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    return con


def source_geometry_column(con: duckdb.DuckDBPyConnection, path: Path) -> str | None:
    """The first GEOMETRY-typed column of a merged Parquet, or ``None``."""
    described = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{path}')").fetchall()
    return next((row[0] for row in described if row[1].upper().startswith("GEOMETRY")), None)


def prepare(name: str, *, con: duckdb.DuckDBPyConnection | None = None) -> Path:
    """Write ``PREPARED/<name>.parquet`` from ``MERGED/<name>.parquet``.

    Renames the geometry column to ``geometry``, keeps every other column
    and its order, and for a spatial table orders by
    ``ST_Hilbert(geometry, CA_FRAME)``. Never writes into ``MERGED``.
    """
    con = con or _new_con()
    src = MERGED / f"{name}.parquet"
    geometry_column = source_geometry_column(con, src)

    described = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{src}')").fetchall()
    select_parts = []
    for row in described:
        column = row[0]
        if column == geometry_column:
            select_parts.append(f'"{column}" AS geometry')
        else:
            select_parts.append(f'"{column}"')
    select_sql = ", ".join(select_parts)

    order_by = ""
    if geometry_column is not None:
        # Both are required for the Hilbert order to survive into the row
        # groups, per the measurement recorded in build_mangrove_annual.py:
        # without them, a Hilbert-sorted source still writes row groups
        # spanning most of the frame under default threads.
        con.execute("SET threads=1")
        con.execute("SET preserve_insertion_order=true")
        order_by = f" ORDER BY ST_Hilbert(geometry, {CA_FRAME})"

    PREPARED.mkdir(parents=True, exist_ok=True)
    out = PREPARED / f"{name}.parquet"
    con.execute(
        f"COPY (SELECT {select_sql} FROM read_parquet('{src}'){order_by}) "
        f"TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)"
    )
    return out


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "names", nargs="*", metavar="NAME",
        help="table names to prepare (default: every table in the hydrography group)",
    )
    args = ap.parse_args(argv)
    names = args.names or layout.tables_in_group("hydrography")

    con = _new_con()
    for name in names:
        out = prepare(name, con=con)
        print(f"{name}: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
