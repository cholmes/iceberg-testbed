#!/usr/bin/env python3
"""Upload a table or STAC document to Source Cooperative, and compare it.

This is the one module that knows upload order, content types and how to
tell local and published bytes apart. ``append_live.py`` and the one-shot
migration both go through it rather than shelling out to ``aws`` on their
own, so there is exactly one place that decides the order files go up in
(load-bearing: ``version-hint.text`` must never be visible before the
``metadata.json`` it points at) and exactly one place that picks a
``--content-type``.

One ``aws s3 cp`` per file, never ``aws s3 sync``: sync does not promise an
upload order. Nothing here ever deletes a remote object.

The AWS profile is whatever the caller's environment already selects
(``AWS_PROFILE`` locally, role credentials in CI); this module never passes
``--profile`` or ``--endpoint-url`` of its own.

    python scripts/publish.py --table ch-aerodromes
    python scripts/publish.py --all --stac
    python scripts/publish.py --table ch-aerodromes --compare
    python scripts/publish.py --table ch-aerodromes --compare --legacy
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402

CONTENT_TYPES: dict[str, str] = {
    ".json": "application/json",
    ".avro": "application/octet-stream",
    ".parquet": "application/octet-stream",
    ".puffin": "application/octet-stream",
}

# The Source Cooperative S3 proxy refuses a request carrying an unsigned
# content-md5 header ("headers present in the request which were not
# signed"), which newer AWS CLIs add by default.
AWS_ENV: dict[str, str] = {
    "AWS_REQUEST_CHECKSUM_CALCULATION": "when_required",
    "AWS_RESPONSE_CHECKSUM_VALIDATION": "when_required",
}

_CHUNK = 1024 * 1024  # 1 MiB, so a 67 MB Parquet file never loads whole.


def content_type(path: Path | str) -> str:
    path = Path(path)
    if path.name == "version-hint.text":
        return "text/plain"
    return CONTENT_TYPES.get(path.suffix, "application/octet-stream")


def _tier(path: Path, table_dir: Path) -> int:
    """0 data/**, 1 metadata/*.avro, 2 metadata/*.metadata.json, 3 the hint."""
    rel = path.relative_to(table_dir)
    if len(rel.parts) == 2 and rel.parts[0] == "metadata":
        name = rel.parts[1]
        if name == "version-hint.text":
            return 3
        if name.endswith(".metadata.json"):
            return 2
        if name.endswith(".avro"):
            return 1
    return 0


def upload_order(paths: Iterable[Path], table_dir: Path) -> list[Path]:
    return sorted(
        paths,
        key=lambda p: (_tier(p, table_dir), p.relative_to(table_dir).as_posix()),
    )


def _env() -> dict[str, str]:
    return {**os.environ, **AWS_ENV}


def upload_files(
    paths: list[Path], *, table_dir: Path, prefix: str, dry_run: bool = False
) -> list[str]:
    ordered = upload_order(paths, table_dir)
    env = _env()
    keys: list[str] = []
    for path in ordered:
        rel = path.relative_to(table_dir).as_posix()
        dest = f"{prefix}/{rel}"
        keys.append(dest)
        print(f"upload {dest}{' (dry run)' if dry_run else ''}")
        if dry_run:
            continue
        subprocess.run(
            ["aws", "s3", "cp", str(path), dest, "--content-type", content_type(path)],
            check=True,
            env=env,
        )
    return keys


def table_files(table_dir: Path) -> list[Path]:
    """The local files that belong to a table's published `location`.

    Only files under ``data/`` and ``metadata/`` qualify. A file sitting
    directly in the table directory (a stray editor temp file, say) or any
    dotfile anywhere under it (a ``.DS_Store`` inside ``metadata/``, for
    example) is excluded: the design forbids any non-Iceberg file inside a
    table's `location`, so such a file is neither uploaded nor compared.
    """
    files = []
    for p in table_dir.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(table_dir)
        if rel.parts[0] not in ("data", "metadata"):
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        files.append(p)
    return files


def upload_table(name: str, *, dry_run: bool = False) -> list[str]:
    table_dir = layout.build_dir(name)
    paths = table_files(table_dir)
    return upload_files(
        paths, table_dir=table_dir, prefix=layout.table_prefix(name), dry_run=dry_run
    )


def upload_stac(*, dry_run: bool = False) -> list[str]:
    # Collections first, then each group's catalog.json, then the root
    # catalog.json last: for a moment after a group catalog goes up but
    # before the root does, the root must never already be pointing at it.
    rels = [layout.collection_path(name) for name in layout.table_names()]
    rels += [f"{group}/catalog.json" for group in layout.config()["groups"]]
    rels.append("catalog.json")
    env = _env()
    root = layout.s3_root()
    keys: list[str] = []
    for rel in rels:
        local = layout.REPO / rel
        dest = f"{root}/{rel}"
        keys.append(dest)
        print(f"upload {dest}{' (dry run)' if dry_run else ''}")
        if dry_run:
            continue
        subprocess.run(
            ["aws", "s3", "cp", str(local), dest, "--content-type", content_type(local)],
            check=True,
            env=env,
        )
    return keys


def remote_objects(prefix: str) -> dict[str, tuple[int, str | None]]:
    """``{key_relative_to_prefix: (size, md5_or_None)}`` under an ``s3://`` prefix.

    A multipart upload's ETag is not an MD5 of the object; AWS marks it with
    a ``-<part-count>`` suffix, which is the only reliable signal available
    without re-uploading. Such an object compares by size only.
    """
    if not prefix.startswith("s3://"):
        raise ValueError(f"not an s3:// prefix: {prefix!r}")
    bucket, _, key_prefix = prefix[len("s3://"):].partition("/")
    # list-objects-v2's --prefix is a plain string match, not a directory
    # match: "table" also matches a sibling key under "table-old/" or
    # "tableau/". The trailing slash makes the match (and the slice below
    # that turns a key into a path relative to it) a directory boundary.
    list_prefix = key_prefix.rstrip("/") + "/"
    result = subprocess.run(
        ["aws", "s3api", "list-objects-v2", "--bucket", bucket, "--prefix", list_prefix],
        check=True,
        env=_env(),
        capture_output=True,
        text=True,
    )
    data = json.loads(result.stdout or "{}")
    objects: dict[str, tuple[int, str | None]] = {}
    for obj in data.get("Contents", []):
        rel = obj["Key"][len(list_prefix):]
        etag = obj.get("ETag", "").strip('"')
        md5 = None if "-" in etag else etag
        objects[rel] = (obj["Size"], md5)
    return objects


def _md5(path: Path) -> str:
    digest = hashlib.md5()  # noqa: S324 - comparison only, not a security use
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compare_table(name: str, *, legacy: bool = False) -> list[str]:
    """One line per difference between the build and what is published.

    A ``None`` MD5 (a multipart object) compares by size only. Extra remote
    objects are printed but are not differences: they do not belong to this
    build, so they cannot be confirmed missing or wrong, only unexpected.
    """
    table_dir = layout.build_dir(name)
    prefix = layout.legacy_table_prefix(name) if legacy else layout.table_prefix(name)
    remote = remote_objects(prefix)
    local = {p.relative_to(table_dir).as_posix(): p for p in table_files(table_dir)}

    if not local:
        return [f"{name}: no local files under {table_dir}"]

    diffs: list[str] = []
    for rel in sorted(local):
        path = local[rel]
        if rel not in remote:
            diffs.append(f"{rel}: missing remotely")
            continue
        size, md5 = remote[rel]
        local_size = path.stat().st_size
        if local_size != size:
            diffs.append(f"{rel}: size differs (local {local_size}, remote {size})")
            continue
        if md5 is not None and _md5(path) != md5:
            diffs.append(f"{rel}: md5 differs")

    for rel in sorted(set(remote) - set(local)):
        print(f"{name}: extra remote object (not compared): {rel}")

    return diffs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--table", metavar="NAME", help="one table, by name")
    ap.add_argument("--all", action="store_true", help="every table in tables.json")
    ap.add_argument("--stac", action="store_true", help="catalog.json and every collection.json")
    ap.add_argument("--compare", action="store_true", help="compare instead of uploading")
    ap.add_argument(
        "--legacy", action="store_true", help="compare against the pre-migration S3 prefix"
    )
    ap.add_argument("--dry-run", action="store_true", help="print what would upload")
    args = ap.parse_args(argv)

    if not (args.table or args.all or args.stac):
        ap.error("pass one of --table, --all or --stac")
    if args.legacy and not args.compare:
        ap.error("--legacy only makes sense with --compare")

    names = [args.table] if args.table else (layout.table_names() if args.all else [])

    if args.compare:
        if not names:
            ap.error("--compare needs --table or --all")
        failed = False
        total_files = 0
        for name in names:
            diffs = compare_table(name, legacy=args.legacy)
            count = len(table_files(layout.build_dir(name)))
            total_files += count
            if diffs:
                failed = True
                print(f"{name}: {len(diffs)} difference(s)")
                for line in diffs:
                    print(f"  {line}")
            else:
                print(f"{name}: matches ({count} files)")
        print(f"total: {total_files} files compared across {len(names)} table(s)")
        return 1 if failed else 0

    for name in names:
        keys = upload_table(name, dry_run=args.dry_run)
        print(f"{name}: {len(keys)} file(s)")
    if args.stac:
        keys = upload_stac(dry_run=args.dry_run)
        print(f"stac: {len(keys)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
