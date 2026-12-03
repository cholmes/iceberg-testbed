#!/usr/bin/env python3
"""Rewrite every absolute path a DuckDB-written Iceberg table carries, for static hosting.

A superset of geoparquet-io PR #1482's ``relocate_iceberg_table``
(``geoparquet_io/core/iceberg.py``), which was written for single-snapshot
tables and refuses or silently misses several things a multi-snapshot
format-version-3 table has. What this adds, each verified against a real
DuckDB 2.0.1 table (see the report in the repo root):

1. **Every** ``metadata/v*.metadata.json``, not exactly one. A table with N
   commits has N of them, and ``metadata-log`` points at the older ones --
   which DuckDB reads by default (``iceberg_use_metadata_log``).
2. **Puffin deletion-vector files.** DuckDB writes them into ``data/``, not
   ``metadata/``, and their uncompressed JSON footer carries a
   ``referenced-data-file`` property holding an absolute URI. Nothing in
   PR #1482 globs ``data/`` at all.
3. **``file_size_in_bytes`` on a delete-file manifest entry.** Rewriting a
   Puffin's footer changes the file's length, so the manifest entry that
   declares it goes stale. (PR #1482's docstring asserts this field only ever
   describes a Parquet data file. That is true on the single-snapshot,
   delete-free tables it was written for, and false here.)

Everything PR #1482 already does right is done the same way: the old root is
read from the metadata's own ``location`` (never guessed), matching is
exact-prefix and segment-aware, manifests are rewritten before manifest lists
so ``manifest_length`` can be restated from what is actually on disk, and the
Avro writer schema / header metadata / codec are preserved.

Usage::

    python scripts/relocate.py TABLE_DIR NEW_ROOT
    python scripts/relocate.py --verify TABLE_DIR
"""

from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
from pathlib import Path

PUFFIN_MAGIC = b"PFA1"


# --------------------------------------------------------------------- Puffin
def _puffin_parts(raw: bytes) -> tuple[bytes, dict, int]:
    """Split a Puffin file into (blob region, footer JSON, flags).

    Layout, per the Puffin spec: ``Magic | blobs… | Magic | FooterPayload |
    FooterPayloadSize(4, LE) | Flags(4) | Magic``.
    """
    if not raw.startswith(PUFFIN_MAGIC) or not raw.endswith(PUFFIN_MAGIC):
        raise ValueError("not a Puffin file (magic missing)")
    size = struct.unpack("<I", raw[-12:-8])[0]
    flags = struct.unpack("<I", raw[-8:-4])[0]
    if flags & 0x1:
        raise ValueError(
            "Puffin footer payload is compressed; this relocator only handles "
            "the uncompressed footer DuckDB 2.0.1 writes"
        )
    payload_end = len(raw) - 12
    payload_start = payload_end - size
    if raw[payload_start - 4 : payload_start] != PUFFIN_MAGIC:
        raise ValueError("Puffin footer magic missing before payload")
    blobs = raw[4 : payload_start - 4]
    return blobs, json.loads(raw[payload_start:payload_end]), flags


def _puffin_build(blobs: bytes, footer: dict, flags: int) -> bytes:
    payload = json.dumps(footer, separators=(",", ":")).encode("utf-8")
    return (
        PUFFIN_MAGIC
        + blobs
        + PUFFIN_MAGIC
        + payload
        + struct.pack("<I", len(payload))
        + struct.pack("<I", flags)
        + PUFFIN_MAGIC
    )


def puffin_paths(path: Path) -> list[str]:
    """Every absolute-looking string inside a Puffin file's footer."""
    _, footer, _ = _puffin_parts(path.read_bytes())
    found = []
    for blob in footer.get("blobs", []):
        for key, val in (blob.get("properties") or {}).items():
            if isinstance(val, str) and "://" in val:
                found.append(f"{key}={val}")
    return found


# ------------------------------------------------------------------ relocation
def _atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def relocate(table_dir: str | Path, new_root: str, *, verbose: bool = True) -> dict:
    table = Path(table_dir)
    meta_dir = table / "metadata"
    data_dir = table / "data"

    versions = sorted(
        ((int(m.group(1)), p) for p in meta_dir.glob("v*.metadata.json")
         if (m := re.fullmatch(r"v(\d+)\.metadata\.json", p.name))),
    )
    plain = sorted(p for p in meta_dir.glob("*.metadata.json") if p not in {q for _, q in versions})
    if not versions and not plain:
        raise SystemExit(f"no *.metadata.json under {meta_dir}")

    current = versions[-1][1] if versions else plain[-1]
    old_root = str(json.loads(current.read_text())["location"]).rstrip("/")
    new_root = str(new_root).rstrip("/")
    if old_root == new_root:
        if verbose:
            print(f"already at {new_root}: nothing to do")
        return {"old_root": old_root, "new_root": new_root, "changed": 0}

    prefix = old_root + "/"

    def rewrite(value):
        if isinstance(value, str):
            if value == old_root:
                return new_root
            if value.startswith(prefix):
                return new_root + "/" + value[len(prefix):]
            return value
        if isinstance(value, dict):
            return {k: rewrite(v) for k, v in value.items()}
        if isinstance(value, list):
            return [rewrite(v) for v in value]
        return value

    counts = {"metadata_json": 0, "puffin": 0, "manifests": 0, "manifest_lists": 0}

    # 1. Puffin footers FIRST: their new sizes are what the manifests must declare.
    #    DuckDB 2.0.1 writes deletion-vector Puffins into data/; a statistics
    #    Puffin would land in metadata/, so both directories are swept.
    puffin_sizes: dict[str, int] = {}
    puffins = sorted(
        p for d in (data_dir, meta_dir) if d.is_dir() for p in d.glob("*.puffin")
    )
    for path in puffins:
        blobs, footer, flags = _puffin_parts(path.read_bytes())
        _atomic(path, _puffin_build(blobs, rewrite(footer), flags))
        puffin_sizes[path.name] = path.stat().st_size
        counts["puffin"] += 1

    import fastavro

    def is_manifest_list(path: Path) -> bool:
        with path.open("rb") as fh:
            schema = fastavro.reader(fh).writer_schema
        fields = schema.get("fields", []) if isinstance(schema, dict) else []
        return any(f.get("name") == "manifest_path" for f in fields)

    manifests, manifest_lists = [], []
    for path in sorted(meta_dir.glob("*.avro")):
        (manifest_lists if is_manifest_list(path) else manifests).append(path)

    def rewrite_avro(path: Path, patch=None) -> None:
        with path.open("rb") as fh:
            reader = fastavro.reader(fh)
            schema = reader.writer_schema
            header = {
                k: v for k, v in reader.metadata.items() if k not in ("avro.schema", "avro.codec")
            }
            codec = reader.codec
            records = [rewrite(rec) for rec in reader]
        if patch:
            records = [patch(rec) for rec in records]
        import io

        buf = io.BytesIO()
        fastavro.writer(buf, schema, records, codec=codec, metadata=header)
        _atomic(path, buf.getvalue())

    # 2. Manifests, patching the declared size of any Puffin we just resized.
    def patch_entry(rec):
        if not isinstance(rec, dict):
            return rec
        df = rec.get("data_file")
        if not isinstance(df, dict):
            return rec
        path = df.get("file_path")
        if not isinstance(path, str):
            return rec
        size = puffin_sizes.get(path.rsplit("/", 1)[-1])
        if size is None or df.get("file_size_in_bytes") == size:
            return rec
        return {**rec, "data_file": {**df, "file_size_in_bytes": size}}

    manifest_sizes: dict[str, int] = {}
    for path in manifests:
        rewrite_avro(path, patch=patch_entry)
        manifest_sizes[path.name] = path.stat().st_size
        counts["manifests"] += 1

    # 3. Manifest lists, restating manifest_length from what is now on disk.
    def patch_list(rec):
        if not isinstance(rec, dict):
            return rec
        path = rec.get("manifest_path")
        if not isinstance(path, str):
            return rec
        size = manifest_sizes.get(path.rsplit("/", 1)[-1])
        return rec if size is None else {**rec, "manifest_length": size}

    for path in manifest_lists:
        rewrite_avro(path, patch=patch_list)
        counts["manifest_lists"] += 1

    # 4. Every metadata.json LAST (the current one is what old_root was read
    #    from, so touching it earlier would break a retry).
    for _, path in [*versions, *((0, p) for p in plain)]:
        doc = json.loads(path.read_text(encoding="utf-8"))
        _atomic(path, json.dumps(rewrite(doc), indent=2).encode("utf-8"))
        counts["metadata_json"] += 1

    if verbose:
        print(f"relocated {table}\n  {old_root}\n  -> {new_root}\n  {counts}")
    return {"old_root": old_root, "new_root": new_root, **counts}


# ---------------------------------------------------------------- verification
def verify(table_dir: str | Path, *, expect_root: str | None = None) -> int:
    """Report every surviving `file://` (and any path not under expect_root).

    Checks all three carriers: the JSON, the decoded Avro, and the Puffin
    footers. A plain ``grep -r`` is NOT enough -- BSD grep reports nothing at
    all for a binary Puffin unless forced with ``-a``.
    """
    table = Path(table_dir)
    problems: list[str] = []

    def check(where: str, value: object) -> None:
        if isinstance(value, str):
            if value.startswith("file://"):
                problems.append(f"{where}: file:// -> {value}")
            elif expect_root and "://" in value and not value.startswith(expect_root):
                problems.append(f"{where}: outside root -> {value}")
        elif isinstance(value, dict):
            for k, v in value.items():
                check(f"{where}.{k}", v)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                check(f"{where}[{i}]", v)

    for path in sorted((table / "metadata").glob("*.metadata.json")):
        check(path.name, json.loads(path.read_text()))

    import fastavro

    for path in sorted((table / "metadata").glob("*.avro")):
        with path.open("rb") as fh:
            for i, rec in enumerate(fastavro.reader(fh)):
                check(f"{path.name}#{i}", rec)

    for path in sorted(
        p for d in (table / "data", table / "metadata") if d.is_dir() for p in d.glob("*.puffin")
    ):
        _, footer, _ = _puffin_parts(path.read_bytes())
        check(path.name, footer)

    # A raw byte sweep over every file, as a backstop for anything the
    # structured walks above do not know to look at.
    for path in sorted(table.rglob("*")):
        if path.is_file() and b"file://" in path.read_bytes():
            problems.append(f"{path.relative_to(table)}: raw bytes contain file://")

    if problems:
        print(f"FAIL {table}: {len(problems)} problem(s)")
        for p in problems[:40]:
            print("   ", p)
        return 1
    print(f"OK {table}: no file:// in any metadata.json, manifest, manifest list or Puffin footer")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("table_dir")
    ap.add_argument("new_root", nargs="?")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--expect-root")
    args = ap.parse_args()
    if args.verify:
        return verify(args.table_dir, expect_root=args.expect_root)
    if not args.new_root:
        ap.error("NEW_ROOT is required unless --verify")
    relocate(args.table_dir, args.new_root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
