#!/usr/bin/env python3
"""Append one snapshot to a PUBLISHED Iceberg table without rewriting any published file.

This is what the daily workflow runs. The published table stays append-only:
a run may add new data files, a new manifest, a new manifest list and a new
metadata.json (and move version-hint.text), but never rewrites a file that is
already public -- clients cache them, and their lengths are recorded in
manifest lists that this run does not touch.

How it works (verified against DuckDB 2.0.1, see `--probe` notes in the repo
report):

1. Fetch only ``metadata/version-hint.text`` and ``metadata/vN.metadata.json``
   from the published root. Nothing else is downloaded.
2. Write that document into a local staging directory with its ``location``
   replaced by the staging path, and nothing else changed. Every existing
   snapshot therefore keeps its ``https://`` manifest-list path, which DuckDB
   reads over httpfs; everything DuckDB *writes* lands in staging.
3. Read the ingest watermark from the current snapshot's manifests --
   the maximum ``upper_bound`` of the time column, which Iceberg records per
   data file. That costs a few kB, not a table scan.
4. Read only source rows strictly newer than the watermark, Hilbert-ordered.
   If there are none, commit nothing and exit 0: a re-run is a no-op.
5. INSERT through the local REST catalog, which writes ``v(N+1).metadata.json``.
6. Rewrite the ``file://`` paths in *only the newly written files* to the
   published root, restating ``manifest_length`` for the new manifest. The
   pre-existing manifest-list entries keep their published paths and lengths.
7. Print the exact list of files to upload, newest metadata.json last. With
   ``--upload`` it runs the ``aws s3 cp`` calls itself.

    python scripts/append_live.py --config firms-active-fire [--dry-run-root URL]
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import publish  # noqa: E402
import file_meta  # noqa: E402
from relocate import relocate, verify  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO / "scripts" / "tables.json"


# --------------------------------------------------------------------- helpers
def fetch(url: str, *, timeout: int = 60) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 - our own config
        return resp.read()


def free_port() -> int:
    with contextlib.closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def read_avro(data: bytes) -> list[dict]:
    import io

    import fastavro

    return list(fastavro.reader(io.BytesIO(data)))


def micros_to_dt(value: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=value)


def watermark_from_manifests(metadata: dict, time_column: str) -> datetime | None:
    """The newest value of `time_column` in the table, from manifest bounds only.

    Iceberg records a per-data-file ``upper_bounds`` map keyed by field id.
    A ``timestamp``/``timestamptz`` bound is 8 bytes, little-endian int64
    microseconds since the epoch. Reading the maximum of those costs the
    manifest list plus the manifests -- a few kB -- instead of scanning the
    table. An empty table (no snapshot) has no watermark.
    """
    snapshot_id = metadata.get("current-snapshot-id", -1)
    if snapshot_id in (-1, None) or not metadata.get("snapshots"):
        return None
    snapshot = next(s for s in metadata["snapshots"] if s["snapshot-id"] == snapshot_id)
    schema = next(
        s for s in metadata["schemas"] if s["schema-id"] == metadata["current-schema-id"]
    )
    field = next((f for f in schema["fields"] if f["name"] == time_column), None)
    if field is None:
        raise SystemExit(f"time column {time_column!r} is not in the current schema")
    field_id = field["id"]

    best: int | None = None
    for entry in read_avro(fetch(snapshot["manifest-list"])):
        if entry.get("content", 0) != 0:  # delete manifest
            continue
        for row in read_avro(fetch(entry["manifest_path"])):
            if row["status"] == 2:  # deleted
                continue
            data_file = row["data_file"]
            if data_file["content"] != 0:
                continue
            for bound in data_file.get("upper_bounds") or []:
                if bound["key"] == field_id and len(bound["value"]) >= 8:
                    value = struct.unpack("<q", bound["value"][:8])[0]
                    best = value if best is None else max(best, value)
    return micros_to_dt(best) if best is not None else None


def source_urls(cfg: dict, *, now: datetime | None = None) -> list[str]:
    """Which rolling-window files to read.

    The FIRMS mirror's window file is year-partitioned (``year=2026/live.parquet``),
    so for the first days of January the previous year's file still holds part
    of the window and both must be read. Each candidate is probed with a HEAD
    first, because a missing year is a 404 that would fail the whole read.
    """
    now = now or datetime.now(timezone.utc)
    years = [now.year]
    if now.month == 1 and now.day <= 10:
        years.append(now.year - 1)
    found = []
    for year in years:
        url = cfg["source_template"].format(year=year)
        if not url.startswith(("http://", "https://")):
            # A local stand-in, used by scripts/dryrun_live.py.
            if Path(url).exists():
                found.append(url)
            continue
        request = urllib.request.Request(url, method="HEAD")  # noqa: S310 - our own config
        try:
            with urllib.request.urlopen(request, timeout=30) as resp:  # noqa: S310
                if resp.status == 200:
                    found.append(url)
        except Exception as exc:
            print(f"  (skipping {url}: {exc})")
    if not found:
        raise SystemExit(f"no rolling-window file found for {years}")
    return sorted(set(found))


def batch_sql(cfg: dict, watermark: datetime | None) -> str:
    """Only rows strictly newer than the watermark, Hilbert-ordered.

    The watermark is what makes this both incremental and idempotent. The
    source is a *rolling* 7-day window that overlaps what the table already
    holds and has no primary key, so a plain append would duplicate. Filtering
    on the table's own newest timestamp needs neither a key nor a MERGE: a
    re-run with no newer rows selects nothing and commits nothing.
    """
    urls = ", ".join(f"'{u}'" for u in source_urls(cfg))
    columns = ", ".join(cfg["columns"])
    since = (watermark or datetime(1970, 1, 1, tzinfo=timezone.utc)).strftime(
        "%Y-%m-%d %H:%M:%S.%f"
    )
    return f"""
        SELECT {columns}
        FROM read_parquet([{urls}], hive_partitioning = false, union_by_name = true)
        WHERE {cfg['time_column']} > TIMESTAMP '{since}'
        ORDER BY ST_Hilbert({cfg['geometry_column']}, {cfg['hilbert_frame']})
    """


def duckdb_connection(catalog_port: int, stage: Path, alias: str = "ice"):
    import duckdb

    con = duckdb.connect()
    for ext in ("iceberg", "spatial", "httpfs"):
        con.execute(f"INSTALL {ext}; LOAD {ext};")
    # Both are required for the Hilbert order of the batch to survive into the
    # data file it is written to; measured, see the mangrove build script.
    con.execute("SET threads=1")
    con.execute("SET preserve_insertion_order=true")
    con.execute(
        f"""ATTACH '{stage}' AS {alias} (
                TYPE iceberg, URI 'http://127.0.0.1:{catalog_port}',
                AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none',
                DISABLE_MULTI_TABLE_COMMIT true)"""
    )
    return con


@contextlib.contextmanager
def rest_catalog(stage: Path):
    port = free_port()
    proc = subprocess.Popen(
        [sys.executable, str(REPO / "scripts" / "rest_catalog.py"),
         "--warehouse", str(stage), "--port", str(port)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(150):
        if proc.poll() is not None:
            raise SystemExit("local REST catalog failed to start")
        try:
            fetch(f"http://127.0.0.1:{port}/v1/config", timeout=1)
            break
        except Exception:
            time.sleep(0.1)
    else:
        raise SystemExit("local REST catalog never answered /v1/config")
    try:
        yield port
    finally:
        proc.terminate()
        with contextlib.suppress(Exception):
            proc.wait(timeout=5)


def files_to_publish(new_files: list[Path], table_dir: Path) -> set[Path]:
    """`new_files` plus ``metadata/version-hint.text``, which the commit
    rewrites in place at the same path it was seeded with (see the seeding
    a few lines above ``pre_existing`` in ``append()``), so it is never
    picked up by the identity scan that builds `new_files` even though its
    contents changed. Omitting it would mean a run reports success while the
    published hint keeps pointing at the previous snapshot.

    ``publish.upload_order`` puts ``metadata.json`` last and
    ``version-hint.text`` after that: a client that reads the hint must
    never be sent to a metadata.json that is not there yet.
    """
    return {*new_files, table_dir / "metadata" / "version-hint.text"}


# ------------------------------------------------------------------- the append
def append(cfg: dict, *, published_root: str, stage: Path, upload: bool) -> int:
    name = cfg["name"]
    table_id = cfg["iceberg_table"]
    namespace = cfg.get("namespace", "testbed")
    time_column = cfg["time_column"]

    report_source_freshness(cfg)

    shutil.rmtree(stage, ignore_errors=True)
    table_dir = stage / namespace / table_id
    (table_dir / "metadata").mkdir(parents=True)
    (table_dir / "data").mkdir(parents=True)

    # -- 1. the published table's current metadata, and nothing else ----------
    hint = fetch(f"{published_root}/metadata/version-hint.text").decode().strip()
    published_meta = json.loads(fetch(f"{published_root}/metadata/v{hint}.metadata.json"))
    print(f"published v{hint}: {len(published_meta['snapshots'])} snapshots, "
          f"location {published_meta['location']}")
    if published_meta["location"].rstrip("/") != published_root.rstrip("/"):
        raise SystemExit(
            f"the published metadata's location ({published_meta['location']}) is not "
            f"{published_root}: refusing, because every path this run leaves alone is "
            "resolved against it"
        )

    # -- 3. watermark, from manifest bounds -----------------------------------
    watermark = watermark_from_manifests(published_meta, time_column)
    print(f"watermark ({time_column}): {watermark.isoformat() if watermark else 'none'}")

    # -- 2. seed staging: same document, local location -----------------------
    seeded = dict(published_meta)
    seeded["location"] = table_dir.as_uri()
    seed_path = table_dir / "metadata" / f"v{hint}.metadata.json"
    seed_path.write_text(json.dumps(seeded, indent=2))
    (table_dir / "metadata" / "version-hint.text").write_text(hint)
    pre_existing = {p.resolve() for p in stage.rglob("*") if p.is_file()}

    # -- 4/5. read only what is new, Hilbert-ordered, and insert --------------
    with rest_catalog(stage) as port:
        con = duckdb_connection(port, stage)
        table = f"ice.{namespace}.{table_id}"
        con.execute(f"CREATE OR REPLACE TEMP TABLE batch AS {batch_sql(cfg, watermark)}")
        rows = con.execute("SELECT count(*) FROM batch").fetchone()[0]
        print(f"new rows available: {rows:,}")
        if rows == 0:
            print("nothing new: committing nothing (a re-run is a no-op)")
            set_output(appended="false", rows=0)
            con.close()
            return 0
        newest = con.execute(f"SELECT max({time_column}) FROM batch").fetchone()[0]
        con.execute(f"INSERT INTO {table} BY NAME SELECT * FROM batch")
        total = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        snaps = con.execute(f"SELECT count(*) FROM iceberg_snapshots('{table}')").fetchone()[0]
        current = con.execute(
            f"SELECT snapshot_id::VARCHAR FROM iceberg_snapshots('{table}') "
            "ORDER BY sequence_number DESC LIMIT 1"
        ).fetchone()[0]
        print(f"appended {rows:,} rows up to {newest}; table now {total:,} rows, "
              f"{snaps} snapshots, current {current}")
        con.close()

    # -- 6. rewrite ONLY the new files to the published root ------------------
    new_files = sorted(
        p for p in stage.rglob("*")
        if p.is_file() and p.resolve() not in pre_existing and p.name != "_requests.log"
    )
    # relocate() reads the old root from the current metadata.json's own
    # `location` (the staging URI) and rewrites exact-prefix matches only, so
    # every pre-existing https manifest-list path and its recorded length are
    # left exactly as published.
    relocate(table_dir, published_root, verbose=False)
    rc = verify(table_dir, expect_root=published_root)
    if rc:
        raise SystemExit("relocation left a file:// path behind; refusing to upload")

    new_hint = (table_dir / "metadata" / "version-hint.text").read_text().strip()
    # The new metadata.json, relocated: the exact bytes this run uploads, and
    # the only place the new snapshot's own commit time is written down. The
    # collection states both, so `updated` and the asset's file:size and
    # file:checksum describe the snapshot the document describes.
    new_metadata_path = table_dir / "metadata" / f"v{new_hint}.metadata.json"
    snapshot_updated = file_meta.snapshot_time(json.loads(new_metadata_path.read_text()))
    metadata_file_meta = file_meta.local_file_meta(new_metadata_path)

    ordered = publish.upload_order(files_to_publish(new_files, table_dir), table_dir)

    print("\nfiles to publish, in order:")
    for p in ordered:
        print(f"  {p.relative_to(table_dir)}  ({p.stat().st_size:,} bytes)")

    manifest = {
        "table": name,
        "published_root": published_root,
        "previous_metadata": f"v{hint}.metadata.json",
        "new_metadata": f"v{new_hint}.metadata.json",
        "current_snapshot_id": current,
        "rows_appended": rows,
        "total_rows": total,
        "snapshots": snaps,
        # RFC 3339, because this lands in the collection's temporal extent.
        # str(datetime) gives "2026-11-26 23:45:00", which is not valid STAC.
        "newest_row_time": newest.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "appended_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        # The snapshot's own commit time and the new metadata.json's own bytes,
        # so the collection's `updated` and its iceberg asset's file metadata
        # describe this snapshot rather than the clock or the last one.
        "snapshot_updated": snapshot_updated,
        "metadata_file_meta": metadata_file_meta,
        "upload_order": [str(p.relative_to(table_dir)) for p in ordered],
    }
    (stage / "upload-manifest.json").write_text(json.dumps(manifest, indent=2))

    if cfg.get("_update_collection", True):
        update_collection(
            name, f"{published_root}/metadata/v{new_hint}.metadata.json", manifest
        )
        record_expected(name, snapshot_id=current, total_rows=total)

    set_output(
        appended="true",
        rows=rows,
        total_rows=total,
        snapshots=snaps,
        new_metadata=f"v{new_hint}.metadata.json",
        snapshot_id=current,
    )

    if upload:
        publish.upload_files(ordered, table_dir=table_dir, prefix=layout.table_prefix(name))

    return 0


def set_output(**values: object) -> None:
    """Hand the workflow the facts it needs to decide whether to upload/commit."""
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as fh:
        for key, value in values.items():
            fh.write(f"{key}={value}\n")


def report_source_freshness(cfg: dict) -> None:
    """Say how stale the upstream mirror is, and never fail the run over it.

    A scheduled job that errors because somebody else's pipeline is behind
    produces a red cron every day and teaches people to ignore it. Staleness
    is reported, loudly, as a GitHub Actions warning; the append itself
    no-ops when there is nothing newer, which is the correct outcome.
    """
    url = cfg.get("source_collection")
    if not url:
        return
    try:
        collection = json.loads(fetch(url, timeout=30))
    except Exception as exc:
        print(f"::warning::could not read the source collection ({exc})")
        return
    end = (collection.get("extent", {}).get("temporal", {}).get("interval") or [[None, None]])[0][1]
    updated = collection.get("updated")
    if not end:
        return
    newest = datetime.fromisoformat(end.replace("Z", "+00:00"))
    hours = (datetime.now(timezone.utc) - newest).total_seconds() / 3600
    limit = cfg.get("staleness_warn_hours", 12)
    line = (
        f"source mirror newest detection {end} ({hours:.1f} h ago), "
        f"collection updated {updated}"
    )
    print(f"::warning::{line}" if hours > limit else line)


def update_collection(name: str, metadata_url: str, facts: dict) -> Path | None:
    """Update the live table's STAC collection in place, for the workflow to commit.

    Only the handful of fields a new snapshot changes are touched; everything
    else (title, description prose, providers, licence, columns) is left as
    `build_catalog.py` wrote it. The live line is replaced wholesale rather
    than regex-edited out of the generated prose, so this stays deterministic.
    """
    path = REPO / layout.collection_path(name)
    if not path.exists():
        print(f"(no collection at {path}; skipping the STAC update)")
        return None
    doc = json.loads(path.read_text())
    doc["iceberg:metadata_location"] = metadata_url
    iceberg = doc.setdefault("assets", {}).setdefault("iceberg", {})
    iceberg["href"] = metadata_url
    # The asset now points at a different file, so its size and checksum are
    # this run's measurement of that file or they are nothing: a size left over
    # from the previous snapshot is a wrong size (PTL-LIV-002).
    for field in ("file:size", "file:checksum"):
        iceberg.pop(field, None)
    iceberg.update(facts.get("metadata_file_meta") or {})
    doc["iceberg:current_snapshot_id"] = facts["current_snapshot_id"]
    doc["table:row_count"] = facts["total_rows"]
    # When this copy of the data is as of: the new snapshot's commit time, the
    # same field and the same derivation `build_catalog.py` uses for the other
    # 27 collections.
    # With no time for the new snapshot, the field goes: the previous
    # snapshot's commit time is the previous snapshot's, exactly as the asset's
    # size above is the previous file's.
    if facts.get("snapshot_updated"):
        doc["updated"] = facts["snapshot_updated"]
    else:
        doc.pop("updated", None)

    interval = doc.setdefault("extent", {}).setdefault("temporal", {}).setdefault(
        "interval", [[None, None]]
    )
    interval[0][1] = facts["newest_row_time"]

    live_line = (
        f"**Live.** {facts['snapshots']} snapshots, {facts['total_rows']:,} rows, "
        f"newest detection {facts['newest_row_time']}, "
        f"last appended {facts['appended_at']} "
        f"(+{facts['rows_appended']:,} rows)."
    )
    parts = [p for p in doc.get("description", "").split("\n\n") if not p.startswith("**Live.**")]
    doc["description"] = "\n\n".join([*parts, live_line])

    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    print(f"updated {path.relative_to(REPO)}")
    return path


def record_expected(name: str, *, snapshot_id: str, total_rows: int) -> None:
    """Record this run's snapshot in the committed `scripts/expected.json`.

    Called beside `update_collection()` so the published collection and the
    tracked expectation change in the same run; without it `readback.py`
    reports an unexpected snapshot after every daily append.

    Safe to call twice for the same snapshot (a re-run after a partial
    failure): if the last recorded snapshot already has this `snapshot_id`,
    that entry is updated in place rather than duplicated.
    """
    snapshot_id = str(snapshot_id)
    existing = layout.read_expected()["tables"].get(name, {}).get("snapshots", [])
    snapshots = [dict(s) for s in existing]
    if snapshots and snapshots[-1]["snapshot_id"] == snapshot_id:
        snapshots[-1]["rows"] = total_rows
    else:
        snapshots.append({"snapshot_id": snapshot_id, "rows": total_rows})
    layout.update_expected(name, rows=total_rows, snapshots=snapshots)


def load_config(name: str) -> dict:
    config = json.loads(CONFIG_PATH.read_text())
    for entry in config["tables"]:
        if entry["name"] == name and entry.get("live"):
            return {**entry["live"], "name": name}
    raise SystemExit(f"no live table named {name!r} in {CONFIG_PATH}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True, help="the live table's name in tables.json")
    ap.add_argument(
        "--published-root",
        help="override the published table root (a local http:// root for a dry run)",
    )
    ap.add_argument(
        "--source-template",
        help="override the rolling-window source (a local path, for scripts/dryrun_live.py)",
    )
    ap.add_argument("--stage", default=str(REPO / "build" / "live-stage"))
    ap.add_argument("--upload", action="store_true")
    ap.add_argument(
        "--no-collection", action="store_true", help="skip the STAC collection update"
    )
    args = ap.parse_args()

    cfg = load_config(args.config)
    if args.source_template:
        cfg = {**cfg, "source_template": args.source_template, "source_collection": None}
    cfg["_update_collection"] = not args.no_collection
    root = args.published_root or layout.table_location(args.config)
    return append(cfg, published_root=root, stage=Path(args.stage), upload=args.upload)


if __name__ == "__main__":
    sys.exit(main())
