#!/usr/bin/env python3
"""Rebuild the hydrography inputs from the USGS NHDPlus HR download URLs.

Consolidates the pilot's ``download.sh``, ``pipeline.py``, ``merge.py`` and
``merge_wbd.py`` into one tested module, so ``build/hydro/{src,parquet,merged}``
are reproducible from nothing but these URLs, rather than from the 11 GB the
pilot already produced by hand.

Source: USGS NHDPlus High Resolution, the ten HU4 file geodatabases
``NHDPLUS_H_18NN_HU4_GDB.zip`` for NN = 01..10, from
``https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHDPlusHR/Beta/GDB/``.
Public domain (USGS). Citation: Moore and others, 2025, USGS Scientific
Investigations Report 2025-5031, https://doi.org/10.3133/sir20255031; data DOI
https://doi.org/10.5066/P9WF0BQI. NHDPlus HR is frozen (no updates since
February 2025); 3DHP supersedes it but its identifiers are documented as not
persistent and its value-added tables are incomplete, which is why this demo
uses NHDPlus HR.

    python scripts/hydro_source.py [--download] [--extract] [--merge] [--all]

Writes into ``build/hydro/src`` (downloaded, extracted geodatabases),
``build/hydro/parquet/<unit>`` (one Parquet file per layer per unit) and
``build/hydro/merged`` (one Parquet file per table, all ten units combined).
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
import zipfile
from collections.abc import Iterable
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402

REPO = Path(__file__).resolve().parent.parent

UNITS: tuple[str, ...] = tuple(f"18{n:02d}" for n in range(1, 11))

ZIP_URL = (
    "https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHDPlusHR/"
    "Beta/GDB/NHDPLUS_H_{unit}_HU4_GDB.zip"
)

# Collection folder name (as in scripts/tables.json) -> geodatabase layer name.
LAYERS: dict[str, str] = {
    "nhd-flowline": "NHDFlowline",
    "nhdplus-catchment": "NHDPlusCatchment",
    "nhd-waterbody": "NHDWaterbody",
    "nhd-area": "NHDArea",
    "nhdplus-sink": "NHDPlusSink",
    "nhdplus-flowline-vaa": "NHDPlusFlowlineVAA",
    "nhdplus-flow": "NHDPlusFlow",
    "nhdplus-eromma": "NHDPlusEROMMA",
    "nhd-fcode": "NHDFCode",
    "wbd-hu2": "WBDHU2",
    "wbd-hu4": "WBDHU4",
    "wbd-hu6": "WBDHU6",
    "wbd-hu8": "WBDHU8",
    "wbd-hu10": "WBDHU10",
    "wbd-hu12": "WBDHU12",
}

# Collection folder name -> columns stored as DOUBLE in the source that are
# cast to BIGINT here, after checking the cast is lossless: NHDPlusID
# everywhere it occurs, FromNHDPID/ToNHDPID on nhdplus-flow (which has no
# NHDPlusID column of its own), and the ten the design names on the VAA table.
BIGINT_CASTS: dict[str, tuple[str, ...]] = {
    "nhd-flowline": ("NHDPlusID",),
    "nhdplus-catchment": ("NHDPlusID",),
    "nhd-waterbody": ("NHDPlusID",),
    "nhd-area": ("NHDPlusID",),
    "nhdplus-sink": ("NHDPlusID",),
    "nhdplus-flowline-vaa": (
        "NHDPlusID", "FromNode", "ToNode", "HydroSeq", "LevelPathI", "TerminalPa",
        "UpLevelPat", "UpHydroSeq", "DnLevelPat", "DnHydroSeq", "DnMinorHyd",
    ),
    "nhdplus-flow": ("FromNHDPID", "ToNHDPID"),
    "nhdplus-eromma": ("NHDPlusID",),
    # WBDHU12 is the only watershed-boundary layer that carries NHDPlusID.
    "wbd-hu12": ("NHDPlusID",),
}


def _layer_to_name(layer: str) -> str:
    for name, candidate in LAYERS.items():
        if candidate == layer:
            return name
    raise SystemExit(f"no collection for layer: {layer!r}")


def _new_con() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    return con


def download(unit: str, *, dest: Path) -> Path:
    """The extracted ``.gdb`` directory for ``unit``; a no-op when it is already there."""
    gdb = dest / f"NHDPLUS_H_{unit}_HU4_GDB.gdb"
    if gdb.exists():
        return gdb

    dest.mkdir(parents=True, exist_ok=True)
    zip_path = dest / f"NHDPLUS_H_{unit}_HU4_GDB.zip"
    url = ZIP_URL.format(unit=unit)
    urllib.request.urlretrieve(url, zip_path)  # noqa: S310
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(dest)
    zip_path.unlink()

    if not gdb.exists():
        raise SystemExit(f"expected {gdb} after extracting {zip_path.name}")
    return gdb


def cast_losslessly(con: duckdb.DuckDBPyConnection, relation: str, columns: Iterable[str]) -> str:
    """The full ``SELECT`` list for ``relation``, casting ``columns`` to BIGINT.

    Every other column of ``relation`` is kept in place and in order. Before
    building the cast, checks on ``con`` that no value in ``columns`` differs
    from its own ``floor``; raises ``SystemExit`` naming the first column
    where that fails.
    """
    columns = list(columns)
    all_columns = [row[0] for row in con.execute(f"DESCRIBE SELECT * FROM {relation}").fetchall()]

    for column in columns:
        lossy = con.execute(
            f'SELECT "{column}" FROM {relation} '
            f'WHERE "{column}" IS NOT NULL AND "{column}" <> floor("{column}") LIMIT 1'
        ).fetchone()
        if lossy is not None:
            raise SystemExit(
                f"{column}: casting to BIGINT would lose a value ({lossy[0]!r}) in {relation}"
            )

    select_parts = []
    for column in all_columns:
        if column in columns:
            select_parts.append(f'CAST("{column}" AS BIGINT) AS "{column}"')
        else:
            select_parts.append(f'"{column}"')
    return ", ".join(select_parts)


def extract(gdb: Path, layer: str, *, dest: Path) -> Path:
    """One layer of one unit's geodatabase to Parquet, written to ``dest/<name>.parquet``.

    ``OBJECTID`` is dropped, the geometry column is forced to 2D, and the
    columns ``BIGINT_CASTS`` names for this layer's collection are cast to
    BIGINT through ``cast_losslessly``.
    """
    name = _layer_to_name(layer)
    con = _new_con()
    relation = f"st_read('{gdb}', layer='{layer}')"

    described = con.execute(f"DESCRIBE SELECT * FROM {relation}").fetchall()
    all_columns = [row[0] for row in described]
    geometry_column = next(
        (row[0] for row in described if row[1].upper().startswith("GEOMETRY")), None
    )
    cast_columns = [c for c in BIGINT_CASTS.get(name, ()) if c in all_columns]

    cast_select = cast_losslessly(con, relation, cast_columns).split(", ")

    select_parts = []
    for column, part in zip(all_columns, cast_select):
        if column == "OBJECTID":
            continue
        if column == geometry_column:
            select_parts.append(f'ST_Force2D("{column}") AS "{column}"')
        else:
            select_parts.append(part)

    dest.mkdir(parents=True, exist_ok=True)
    out_path = dest / f"{name}.parquet"
    con.execute(
        f"COPY (SELECT {', '.join(select_parts)} FROM {relation}) "
        f"TO '{out_path}' (FORMAT PARQUET, COMPRESSION ZSTD)"
    )
    return out_path


def _geometry_column_of(con: duckdb.DuckDBPyConnection, parquet_file: Path) -> str | None:
    described = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{parquet_file}')").fetchall()
    return next((row[0] for row in described if row[1].upper().startswith("GEOMETRY")), None)


def merge(name: str, *, parquet_dir: Path, dest: Path) -> int:
    """The 10 per-unit ``<name>.parquet`` files merged to one under ``dest``; returns row count.

    ``wbd-*`` keeps one row per HUC code: the latest ``LoadDate``, tie-broken
    by vertex count and then by unit number, as the pilot's ``merge_wbd.py``
    does. ``nhd-fcode`` keeps the distinct rows of one unit (it is identical
    in all ten). Everything else concatenates every unit's file.
    """
    files = sorted(parquet_dir.glob(f"*/{name}.parquet"))
    if not files:
        raise SystemExit(f"no per-unit parquet files for {name!r} under {parquet_dir}")

    dest.mkdir(parents=True, exist_ok=True)
    out_path = dest / f"{name}.parquet"
    con = _new_con()

    if name.startswith("wbd-hu"):
        huc_col = f"HUC{name.removeprefix('wbd-hu')}"
        columns = [
            row[0]
            for row in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{files[0]}')").fetchall()
        ]
        geometry_column = _geometry_column_of(con, files[0])
        npts_expr = f'ST_NPoints("{geometry_column}")' if geometry_column else "0"
        select_cols = ", ".join(f'"{c}"' for c in columns)

        per_unit = [
            f"SELECT {select_cols}, {npts_expr} AS _npts, '{f.parent.name}' AS _unit "
            f"FROM read_parquet('{f}')"
            for f in files
        ]
        sql = f"""
            COPY (
              SELECT {select_cols} FROM (
                SELECT *, row_number() OVER (
                  PARTITION BY "{huc_col}"
                  ORDER BY LoadDate DESC, _npts DESC, CAST(_unit AS INTEGER) DESC
                ) AS _rn
                FROM ({' UNION ALL '.join(per_unit)})
              ) WHERE _rn = 1
            ) TO '{out_path}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """
    elif name == "nhd-fcode":
        sql = (
            f"COPY (SELECT DISTINCT * FROM read_parquet('{files[0]}')) "
            f"TO '{out_path}' (FORMAT PARQUET, COMPRESSION ZSTD)"
        )
    else:
        glob_pat = str(parquet_dir / "*" / f"{name}.parquet")
        sql = (
            f"COPY (SELECT * FROM read_parquet('{glob_pat}')) "
            f"TO '{out_path}' (FORMAT PARQUET, COMPRESSION ZSTD)"
        )

    con.execute(sql)
    return con.execute(f"SELECT count(*) FROM read_parquet('{out_path}')").fetchone()[0]


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--download", action="store_true", help="fetch and unzip every unit's geodatabase")
    ap.add_argument("--extract", action="store_true", help="convert every layer of every unit to Parquet")
    ap.add_argument("--merge", action="store_true", help="merge every table's ten units into one Parquet file")
    ap.add_argument("--all", action="store_true", help="download, extract and merge")
    args = ap.parse_args(argv)

    if not (args.download or args.extract or args.merge or args.all):
        ap.error("pass one of --download, --extract, --merge or --all")

    src_dir = REPO / "build" / "hydro" / "src"
    parquet_dir = REPO / "build" / "hydro" / "parquet"
    merged_dir = REPO / "build" / "hydro" / "merged"

    if args.download or args.all:
        for unit in UNITS:
            gdb = download(unit, dest=src_dir)
            print(f"{unit}: {gdb}")

    if args.extract or args.all:
        for unit in UNITS:
            gdb = src_dir / f"NHDPLUS_H_{unit}_HU4_GDB.gdb"
            if not gdb.exists():
                raise SystemExit(f"missing geodatabase for unit {unit}: {gdb}")
            unit_dir = parquet_dir / unit
            for name, layer in LAYERS.items():
                out_path = extract(gdb, layer, dest=unit_dir)
                print(f"{unit} {name}: {out_path}")

    if args.merge or args.all:
        for name in LAYERS:
            rows = merge(name, parquet_dir=parquet_dir, dest=merged_dir)
            print(f"{name}: {rows} rows")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
