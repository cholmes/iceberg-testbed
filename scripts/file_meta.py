"""Measuring a file, and stating a time the way STAC wants it.

Shared by `build_catalog.py`, which writes every collection, and by
`append_live.py`, which rewrites one of them in CI. Both must state the same
`file:size`, `file:checksum` and `updated` for the same snapshot, so there is
one implementation rather than two.

Pure stdlib, like `layout.py`: the daily append job runs with DuckDB but
without fastavro, so it cannot import `build_catalog`.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

#: Streaming hash block. The largest file measured here is a 1.24 GB PMTiles.
_BLOCK = 1 << 20


def multihash(digest: bytes) -> str:
    """A sha256 digest as a STAC `file:checksum`: multihash 0x12, length 0x20."""
    return "1220" + digest.hex()


def sha256_of(path: Path) -> bytes:
    """The file's sha256, read in blocks rather than into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(_BLOCK), b""):
            digest.update(chunk)
    return digest.digest()


def local_file_meta(path: Path) -> dict:
    """`file:size` and `file:checksum` of a file on disk, or `{}` if it is absent.

    A file that is not in the working tree (the PMTiles and thumbnails are
    published to the bucket but gitignored) yields nothing rather than a guess.
    """
    if not path.is_file():
        return {}
    return {"file:size": path.stat().st_size, "file:checksum": multihash(sha256_of(path))}


def rfc3339(timestamp_ms: int) -> str:
    """An Iceberg millisecond timestamp as an RFC 3339 instant in UTC."""
    return datetime.fromtimestamp(timestamp_ms / 1000, timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def snapshot_time(metadata: dict) -> str | None:
    """When the table's current snapshot was committed, from its metadata.json.

    This is what a collection's `updated` states: a fact about the data, so
    rebuilding a document that has not changed cannot churn the field. `None`
    when the document names no current snapshot (a table with no data yet).
    """
    current = str(metadata.get("current-snapshot-id"))
    for snapshot in metadata.get("snapshots", []):
        if str(snapshot.get("snapshot-id")) == current:
            return rfc3339(snapshot["timestamp-ms"])
    return None
