#!/usr/bin/env python3
"""Write the rows one collection's tiles are cut from, as line-delimited GeoJSON.

tippecanoe reads features, not Iceberg tables, so something has to stand
between the two. That something is one DuckDB query per collection, held in
its group's spec module as ``TILING[name]["sql"]`` -- beside the style that
draws the result and the zoom range the archive is cut to, because the three
decisions are one decision:

* **which columns** reach the tiles, which is exactly the fields the style
  reads (an archive carrying a column no style uses is paid for on every
  tile request);
* **which rows**, where a table is too large to tile whole. Thinning is
  stated in SQL rather than left to tippecanoe's dropping, so what the
  archive holds is a sentence the collection can publish rather than a
  side effect of a flag.

The query names the table as ``{table}``, which is substituted with an
``iceberg_scan()`` of the table's own build directory: this module composes no
path of its own, `layout.py` does.

    python scripts/tile_source.py [NAME ...] [--force]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import visuals  # noqa: E402


def source_dir(group: str) -> Path:
    return layout.group_build_dir(group) / "tile-src"


def source_path(name: str) -> Path:
    """Where the features for ``name`` are written."""
    return source_dir(layout.group_of(name)) / f"{name}.geojsonl"


def table_reference(name: str) -> str:
    """How the export query reaches the table: the local build, or the published one.

    The local build by default, which is the table as this working tree holds
    it. ``source: "published"`` in the tiling plan reads the published table
    instead, over HTTPS and anonymously -- which is what a table a scheduled
    job appends to needs, because the local build is whatever was last built
    here while the published table is what the collection describes.
    """
    if visuals.tiling(name).get("source") == "published":
        return f"iceberg_scan('{layout.table_location(name)}')"
    table = layout.build_dir(name)
    if not table.is_dir():
        raise SystemExit(
            f"{name}: no built table at {table}. The tables are gitignored; "
            f"build them (or run this where they are built) before cutting tiles."
        )
    return f"iceberg_scan('{table}')"


def query(name: str) -> str:
    """The export query for ``name``, with the table substituted in."""
    return visuals.tiling(name)["sql"].format(table=table_reference(name))


#: Coordinate precision in the exported features, in degrees. 1e-7 is about a
#: centimetre, which is finer than any tile these archives are cut to can
#: express; DuckDB's own `ST_AsGeoJSON` writes up to seventeen digits, which
#: triples the bytes tippecanoe has to read for nothing.
PRECISION = 1e-7


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("INSTALL spatial")
    con.execute("LOAD spatial")
    # DuckDB 2.0 refuses the spatial functions these plans use -- measuring
    # an area, writing GeoJSON -- unless the axis order is stated. Every
    # geometry here is stored longitude-first, which is what this says and
    # what GeoJSON requires.
    con.execute("SET geometry_always_xy = true")
    return con


def copy_statement(name: str, columns: list[str], destination: Path) -> str:
    """The `COPY` that writes ``name``'s features as line-delimited GeoJSON.

    DuckDB's own JSON writer, not the GDAL one: GDAL's `GeoJSONSeq` driver
    wrote these tables at about 100 kB a second, which is hours for the
    larger ones, and DuckDB writes the same features at tens of megabytes a
    second. The shape is assembled here rather than in each plan's SQL so
    every plan stays a plain `SELECT` of the columns its style reads plus
    ``geom``.
    """
    properties = "{" + ", ".join(f"'{c}': {c}" for c in columns) + "}"
    return (
        f"COPY (SELECT 'Feature' AS type, {properties} AS properties, "
        f"json(ST_AsGeoJSON(ST_ReducePrecision(geom, {PRECISION}))) AS geometry "
        f"FROM ({query(name)})) TO '{destination}' (FORMAT json)"
    )


def export(name: str, *, force: bool = False) -> Path:
    """Write ``name``'s features and return the path; reuse an existing file.

    Unless ``force``, a non-empty export already on disk is returned
    untouched: re-cutting an archive at a different zoom should not re-read
    58 million rows.
    """
    out = source_path(name)
    if not force and out.is_file() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    partial = out.with_suffix(".geojsonl.partial")
    partial.unlink(missing_ok=True)
    con = connect()
    # Every column the plan selects but `geom` becomes a GeoJSON property.
    columns = [
        row[0] for row in con.execute(f"DESCRIBE {query(name)}").fetchall()
        if row[0] != "geom"
    ]
    if not columns:
        raise SystemExit(f"{name}: the export query selects no property columns")
    con.execute(copy_statement(name, columns, partial))
    con.close()
    if not partial.is_file() or partial.stat().st_size == 0:
        partial.unlink(missing_ok=True)
        raise SystemExit(f"{name}: the export query wrote no features")
    partial.replace(out)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("names", nargs="*", metavar="NAME")
    ap.add_argument("--group", help="restrict the default list to one group")
    ap.add_argument("--force", action="store_true", help="re-export even if a file exists")
    args = ap.parse_args(sys.argv[1:] if argv is None else argv)
    for name in args.names or visuals.names(args.group):
        if visuals.tiling(name).get("sql") is None:
            continue
        path = export(name, force=args.force)
        print(f"{name}: {path} ({path.stat().st_size / 1e6:,.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
