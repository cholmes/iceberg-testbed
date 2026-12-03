"""Validate every rebuilt Iceberg table against its manifests, metadata.json
and the sorted GeoParquet it was converted from.

Reads NOTHING through iceberg_scan (the tables' internal paths point at an
https root that is not uploaded yet) -- everything here comes from the local
files: metadata.json, the Avro manifest-list/manifests (fastavro), and the
Parquet data-file footers (DuckDB).

    uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/validate_tables.py
"""

from __future__ import annotations

import glob
import json
import os
import struct
import sys
from pathlib import Path
from urllib.parse import urlparse

import duckdb
import fastavro

HERE = Path(__file__).resolve().parent.parent
TABLES = HERE / "build" / "tables"
SORTED = HERE / "build" / "sorted"
SRC = HERE / "build" / "src"

FAILURES: list[str] = []
NOTES: list[str] = []


def fail(name: str, msg: str) -> None:
    FAILURES.append(f"[{name}] {msg}")
    print(f"  FAIL: {msg}")


def note(name: str, msg: str) -> None:
    NOTES.append(f"[{name}] {msg}")
    print(f"  NOTE: {msg}")


def ok(msg: str) -> None:
    print(f"  ok: {msg}")


def read_sources() -> list[tuple[str, str, str]]:
    rows = []
    for line in (HERE / "scripts" / "sources.tsv").read_text().splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        name = parts[0]
        src = parts[1] if len(parts) > 1 else ""
        opts = parts[2] if len(parts) > 2 else ""
        rows.append((name, src, opts))
    return rows


def read_avro(path: Path) -> list[dict]:
    with path.open("rb") as fh:
        return list(fastavro.reader(fh))


def current_metadata(table_dir: Path) -> tuple[Path, dict]:
    hint = table_dir / "metadata" / "version-hint.text"
    meta_dir = table_dir / "metadata"
    candidates = []
    if hint.exists():
        v = hint.read_text().strip()
        candidates = [meta_dir / f"{v}.metadata.json", meta_dir / f"v{v}.metadata.json"]
    for c in candidates:
        if c.exists():
            return c, json.loads(c.read_text())
    files = sorted(meta_dir.glob("*.metadata.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        raise SystemExit(f"{table_dir}: no metadata.json")
    return files[-1], json.loads(files[-1].read_text())


def crs_of(geometry_type: str) -> str:
    if "(" not in geometry_type:
        return "OGC:CRS84"
    return geometry_type[geometry_type.index("(") + 1 : geometry_type.rindex(")")].split(",")[0].strip()


def source_crs(con: duckdb.DuckDBPyConnection, parquet_path: Path) -> str:
    """CRS string from a GeoParquet file's own `geo` key-value metadata."""
    try:
        row = con.execute(
            "select decode(value) from parquet_kv_metadata(?) where decode(key) = 'geo'", [str(parquet_path)]
        ).fetchone()
    except Exception as e:  # noqa: BLE001
        return f"<error reading geo kv: {e}>"
    if not row:
        return "<no geo kv metadata>"
    geo = json.loads(row[0])
    primary = geo.get("primary_column", "geometry")
    col = geo.get("columns", {}).get(primary, {})
    crs = col.get("crs")
    if crs is None:
        return "OGC:CRS84"  # GeoParquet default when crs is absent
    if isinstance(crs, str):
        return crs
    if isinstance(crs, dict):
        ident = crs.get("id")
        if isinstance(ident, dict) and ident.get("authority") and ident.get("code") is not None:
            return f"{ident['authority']}:{ident['code']}"
        name = crs.get("name")
        return f"<projjson{' ' + name if name else ''}>"
    return f"<unrecognized crs value: {crs!r}>"


def local_from_url(location: str, url: str) -> str | None:
    """Map an https URL under `location` back to a path relative to the table dir."""
    prefix = location.rstrip("/") + "/"
    if not url.startswith(prefix):
        return None
    return url[len(prefix) :]


def unpack_bound(buf: bytes) -> tuple[float, float]:
    n = len(buf) // 8
    vals = struct.unpack(f"<{n}d", buf[: n * 8])
    return vals[0], vals[1]


def validate_table(name: str, con: duckdb.DuckDBPyConnection) -> dict:
    print(f"\n=== {name}")
    table_dir = TABLES / name
    if not (table_dir / "metadata").exists():
        fail(name, "not built -- no metadata/ directory")
        return {}

    meta_path, metadata = current_metadata(table_dir)
    location = metadata["location"]
    fmt_version = metadata["format-version"]
    properties = metadata.get("properties", {})
    print(f"  format-version={fmt_version} properties={properties}")

    raw_text = meta_path.read_text()
    if "file://" in raw_text:
        fail(name, f"metadata.json ({meta_path.name}) contains a file:// path")
    if not location.startswith("https://"):
        fail(name, f"location is not https: {location}")

    schema = next(s for s in metadata["schemas"] if s["schema-id"] == metadata["current-schema-id"])
    geoms = [f for f in schema["fields"] if isinstance(f["type"], str) and f["type"].startswith(("geometry", "geography"))]
    if not geoms:
        fail(name, "no geometry column in current schema")
        return {}
    geom = geoms[0]
    gid = geom["id"]
    geom_col = geom["name"]
    iceberg_crs = crs_of(geom["type"])

    src_path = SRC / f"{name}.parquet"
    src_crs = source_crs(con, src_path) if src_path.exists() else "<no build/src file>"
    crs_match = iceberg_crs == src_crs
    print(f"  geometry column '{geom_col}' type={geom['type']!r} -> crs={iceberg_crs}; source geo metadata crs={src_crs}")
    if not crs_match:
        # OGC:CRS84 and EPSG:4326 are the same CRS under different names -- not a mismatch worth failing on.
        if {iceberg_crs, src_crs} != {"OGC:CRS84", "EPSG:4326"}:
            fail(name, f"CRS mismatch: iceberg schema says {iceberg_crs}, source geo metadata says {src_crs}")

    snapshot = next(s for s in metadata["snapshots"] if s["snapshot-id"] == metadata["current-snapshot-id"])
    manifest_list_url = snapshot["manifest-list"]
    if not manifest_list_url.startswith(location):
        fail(name, f"manifest-list URL does not start with location: {manifest_list_url}")
    rel = local_from_url(location, manifest_list_url)
    manifest_list_path = table_dir / rel if rel else None
    if not manifest_list_path or not manifest_list_path.exists():
        fail(name, f"manifest-list does not map to a local file: {manifest_list_url}")
        return {}

    manifest_list_entries = read_avro(manifest_list_path)
    data_files, delete_files = [], []
    orphan_bad_paths = []
    for mentry in manifest_list_entries:
        manifest_path_url = mentry["manifest_path"]
        if "file://" in manifest_path_url:
            orphan_bad_paths.append(manifest_path_url)
        if not manifest_path_url.startswith(location):
            fail(name, f"manifest_path does not start with location: {manifest_path_url}")
            continue
        rel_m = local_from_url(location, manifest_path_url)
        local_manifest = table_dir / rel_m
        if not local_manifest.exists():
            fail(name, f"manifest file missing locally: {manifest_path_url}")
            continue
        actual_len = local_manifest.stat().st_size
        if mentry.get("manifest_length") != actual_len:
            fail(name, f"manifest_length {mentry.get('manifest_length')} != on-disk size {actual_len} for {local_manifest.name}")
        for entry in read_avro(local_manifest):
            if entry["status"] == 2:  # deleted in this snapshot
                continue
            df = entry["data_file"]
            if "file://" in df["file_path"]:
                orphan_bad_paths.append(df["file_path"])
            if df["content"] != 0:
                delete_files.append(df)
                continue
            data_files.append(df)
    if orphan_bad_paths:
        fail(name, f"{len(orphan_bad_paths)} file:// path(s) found in decoded Avro: {orphan_bad_paths[:3]}")

    # --- row counts: manifest == sorted input == parquet footers -------------
    manifest_rows = sum(df["record_count"] for df in data_files)
    sorted_path = SORTED / f"{name}.parquet"
    input_rows = con.execute("select count(*) from read_parquet(?)", [str(sorted_path)]).fetchone()[0]

    local_data_paths = []
    missing_local = []
    size_mismatches = []
    for df in data_files:
        url = df["file_path"]
        if not url.startswith(location):
            fail(name, f"data file_path does not start with location: {url}")
            continue
        rel_d = local_from_url(location, url)
        local_p = table_dir / rel_d
        if not local_p.exists():
            missing_local.append(url)
            continue
        local_data_paths.append(str(local_p))
        actual = local_p.stat().st_size
        if df["file_size_in_bytes"] != actual:
            size_mismatches.append((local_p.name, df["file_size_in_bytes"], actual))
    if missing_local:
        fail(name, f"{len(missing_local)} manifest file_path(s) missing on disk: {missing_local[:3]}")
    if size_mismatches:
        fail(name, f"{len(size_mismatches)} file_size_in_bytes mismatch(es): {size_mismatches[:3]}")

    footer_rows = 0
    if local_data_paths:
        footer_rows = con.execute("select sum(num_rows) from parquet_file_metadata(?)", [local_data_paths]).fetchone()[0]

    if manifest_rows == input_rows == footer_rows:
        ok(f"row count agrees across manifest/input/footers: {manifest_rows:,}")
    else:
        fail(name, f"row count mismatch: manifest={manifest_rows:,} input={input_rows:,} footers={footer_rows:,}")

    # --- orphans: every data/*.parquet referenced -----------------------------
    disk_files = {Path(p).name for p in glob.glob(str(table_dir / "data" / "*.parquet"))}
    referenced = {Path(urlparse(df["file_path"]).path).name for df in data_files}
    orphans = disk_files - referenced
    missing_on_disk_but_referenced = referenced - disk_files
    if orphans:
        fail(name, f"{len(orphans)} orphan file(s) under data/ not referenced by any manifest: {sorted(orphans)[:5]}")
    else:
        ok("no orphan data files")

    # --- codec / row groups per data file -------------------------------------
    per_file = con.execute(
        "select file_name, any_value(compression), count(distinct row_group_id) "
        "from parquet_metadata(?) where path_in_schema = ? group by file_name",
        [local_data_paths, geom_col],
    ).fetchall() if local_data_paths else []
    codecs = sorted({r[1] for r in per_file})
    total_row_groups = sum(r[2] for r in per_file)
    print(f"  data files={len(data_files)} row groups={total_row_groups} codec(s)={codecs}")
    if len(codecs) > 1:
        note(name, f"mixed codecs across data files: {codecs}")

    # --- geo stats present on every row group ---------------------------------
    missing_geo_bbox = 0
    total_chunks = 0
    if local_data_paths:
        rows = con.execute(
            "select geo_bbox from parquet_metadata(?) where path_in_schema = ?",
            [local_data_paths, geom_col],
        ).fetchall()
        total_chunks = len(rows)
        missing_geo_bbox = sum(1 for (b,) in rows if b is None)
    if missing_geo_bbox:
        fail(name, f"{missing_geo_bbox}/{total_chunks} geometry row-group chunks have NO geo_bbox stats")
    else:
        ok(f"geo_bbox stats present on all {total_chunks} geometry row-group chunk(s)")

    # --- total bytes vs sorted input ------------------------------------------
    data_bytes = sum(df["file_size_in_bytes"] for df in data_files)
    input_bytes = sorted_path.stat().st_size if sorted_path.exists() else None
    ratio = (data_bytes / input_bytes) if input_bytes else None
    print(f"  data bytes={data_bytes:,} sorted-input bytes={input_bytes:,} ratio={ratio:.3f}" if input_bytes else f"  data bytes={data_bytes:,}")
    if ratio and ratio > 1.2:
        note(name, f"table data is {ratio:.2f}x the size of its sorted input ({data_bytes:,} vs {input_bytes:,} bytes)")

    # --- per-file manifest geometry bounds: correctness and overlap ----------
    manifest_bounds = []  # (file_path, lo_x, lo_y, hi_x, hi_y)
    for df in data_files:
        lowers = {b["key"]: b["value"] for b in (df.get("lower_bounds") or [])}
        uppers = {b["key"]: b["value"] for b in (df.get("upper_bounds") or [])}
        if gid in lowers and gid in uppers:
            lx, ly = unpack_bound(lowers[gid])
            hx, hy = unpack_bound(uppers[gid])
            manifest_bounds.append((df["file_path"], lx, ly, hx, hy))
    if len(manifest_bounds) != len(data_files):
        fail(name, f"{len(data_files) - len(manifest_bounds)} data file(s) have no geometry bounds in the manifest")

    overlap_ratio = None
    if len(manifest_bounds) >= 1:
        areas = [max(hx - lx, 0) * max(hy - ly, 0) for _, lx, ly, hx, hy in manifest_bounds]
        union_lx = min(b[1] for b in manifest_bounds)
        union_ly = min(b[2] for b in manifest_bounds)
        union_hx = max(b[3] for b in manifest_bounds)
        union_hy = max(b[4] for b in manifest_bounds)
        union_area = (union_hx - union_lx) * (union_hy - union_ly)
        if union_area > 0:
            overlap_ratio = sum(areas) / union_area
            print(f"  bounds-overlap measure (sum(file areas)/union area) = {overlap_ratio:.3f} over {len(manifest_bounds)} file(s)")
        else:
            overlap_ratio = 1.0
            note(name, "union bbox has zero area (degenerate geometry or single point) -- overlap measure not meaningful")

    # Sample up to 3 files (all of them if <=3) and check manifest bounds against
    # the true ST_Extent computed from that file's own geometry.
    sample = manifest_bounds if len(manifest_bounds) <= 3 else manifest_bounds[:1] + manifest_bounds[len(manifest_bounds) // 2 : len(manifest_bounds) // 2 + 1] + manifest_bounds[-1:]
    bound_errors = []
    for url, lx, ly, hx, hy in sample:
        rel_d = local_from_url(location, url)
        local_p = table_dir / rel_d
        if not local_p.exists():
            continue
        true_ext = con.execute(f"select min(ST_XMin({geom_col})), min(ST_YMin({geom_col})), max(ST_XMax({geom_col})), max(ST_YMax({geom_col})) from read_parquet(?)", [str(local_p)]).fetchone()
        txlo, tylo, txhi, tyhi = true_ext
        tol = 1e-6 * max(1.0, abs(txhi) + abs(tyhi))
        if abs(lx - txlo) > tol or abs(ly - tylo) > tol or abs(hx - txhi) > tol or abs(hy - tyhi) > tol:
            bound_errors.append((local_p.name, (lx, ly, hx, hy), (txlo, tylo, txhi, tyhi)))
    if bound_errors:
        fail(name, f"manifest geometry bounds wrong on {len(bound_errors)} sampled file(s): {bound_errors}")
    else:
        ok(f"manifest geometry bounds correct on {len(sample)} sampled file(s)")

    return {
        "name": name,
        "rows": manifest_rows,
        "data_files": len(data_files),
        "row_groups": total_row_groups,
        "codec": ",".join(codecs),
        "data_bytes": data_bytes,
        "input_bytes": input_bytes,
        "overlap_ratio": overlap_ratio,
        "local_data_paths": local_data_paths,
        "geom_col": geom_col,
        "sorted_path": str(sorted_path),
        "crs": iceberg_crs,
        "format_version": fmt_version,
        "properties": properties,
    }


def sql_literal_paths(paths) -> str:
    """A read_parquet(...) argument literal: a quoted string, or a bracketed list of them."""
    if isinstance(paths, str):
        return "'" + paths.replace("'", "''") + "'"
    inner = ", ".join("'" + p.replace("'", "''") + "'" for p in paths)
    return f"[{inner}]"


def compare_full(con: duckdb.DuckDBPyConnection, name: str, sorted_path: str, data_paths: list[str], geom_col: str) -> None:
    """Row-for-row equality on every non-geometry column + ST_AsWKB(geometry)."""
    cols = [r[0] for r in con.execute("describe select * from read_parquet(?)", [sorted_path]).fetchall()]
    other_cols = ", ".join(f'"{c}"' for c in cols if c != geom_col)
    con.execute(
        f"create or replace temp view _a as select row_number() over () as __rn, {other_cols}, "
        f"ST_AsWKB({geom_col}) as __geom_wkb from read_parquet({sql_literal_paths(sorted_path)})"
    )
    con.execute(
        f"create or replace temp view _b as select row_number() over () as __rn, {other_cols}, "
        f"ST_AsWKB({geom_col}) as __geom_wkb from read_parquet({sql_literal_paths(data_paths)})"
    )
    only_a = con.execute("select count(*) from (select * from _a except select * from _b)").fetchone()[0]
    only_b = con.execute("select count(*) from (select * from _b except select * from _a)").fetchone()[0]
    if only_a == 0 and only_b == 0:
        ok(f"row-for-row content equality confirmed ({len(cols)} columns incl. geometry, order preserved)")
    else:
        fail(name, f"row-for-row content mismatch: {only_a} row(s) only in sorted input, {only_b} row(s) only in output data files")


def compare_aggregate(con: duckdb.DuckDBPyConnection, name: str, sorted_path: str, data_paths: list[str], geom_col: str) -> None:
    schema = con.execute("describe select * from read_parquet(?)", [sorted_path]).fetchall()
    orderable = [c for c, t, *_ in schema if c != geom_col and any(k in str(t) for k in ("VARCHAR", "BIGINT", "INTEGER", "DOUBLE", "DATE", "TIMESTAMP", "FLOAT", "SMALLINT", "UTINYINT"))][:2]
    sel_cols = ", ".join(f'min("{c}") as min_{i}, max("{c}") as max_{i}' for i, c in enumerate(orderable)) if orderable else ""
    sel = f"count(*) as n" + (f", {sel_cols}" if sel_cols else "") + f", sum(ST_NPoints({geom_col})) as npoints"
    a = con.execute(f"select {sel} from read_parquet(?)", [sorted_path]).fetchone()
    b = con.execute(f"select {sel} from read_parquet(?)", [data_paths]).fetchone()
    cols_desc = ["count"] + [f"{c} min/max" for c in orderable] + ["sum(ST_NPoints)"]
    print(f"  aggregate check ({', '.join(cols_desc)}):")
    print(f"    sorted input : {a}")
    print(f"    data files   : {b}")
    if a == b:
        ok("aggregate check matches (count, min/max, ST_NPoints sum)")
    else:
        fail(name, f"aggregate mismatch: sorted input {a} != data files {b}")


def main() -> None:
    sources = read_sources()
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")

    results = []
    for name, _src, _opts in sources:
        results.append(validate_table(name, con))

    results = [r for r in results if r]
    by_rows = sorted(results, key=lambda r: r["rows"])
    smallest_names = {r["name"] for r in by_rows[:3]}

    print("\n=== content equality (3 smallest tables: row-for-row; rest: aggregate) ===")
    for r in results:
        print(f"\n--- {r['name']} ({r['rows']:,} rows) ---")
        if not r["local_data_paths"]:
            note(r["name"], "no local data files -- skipping content comparison")
            continue
        if r["name"] in smallest_names:
            compare_full(con, r["name"], r["sorted_path"], r["local_data_paths"], r["geom_col"])
        else:
            compare_aggregate(con, r["name"], r["sorted_path"], r["local_data_paths"], r["geom_col"])

    print("\n\n================ SUMMARY ================")
    print(f"{'name':28} {'rows':>10} {'files':>6} {'rowgrp':>7} {'codec':>8} {'data MB':>9} {'input MB':>9} {'overlap':>8} crs")
    for r in results:
        dmb = r["data_bytes"] / 1e6
        imb = (r["input_bytes"] or 0) / 1e6
        ov = f"{r['overlap_ratio']:.3f}" if r["overlap_ratio"] is not None else "n/a"
        print(f"{r['name']:28} {r['rows']:>10,} {r['data_files']:>6} {r['row_groups']:>7} {r['codec']:>8} {dmb:>9.1f} {imb:>9.1f} {ov:>8} {r['crs']}")

    print(f"\n{len(FAILURES)} failing check(s), {len(NOTES)} note(s)")
    for f_ in FAILURES:
        print(" FAIL:", f_)
    for n_ in NOTES:
        print(" NOTE:", n_)

    if FAILURES:
        sys.exit(1)


if __name__ == "__main__":
    main()
