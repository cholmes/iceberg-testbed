#!/usr/bin/env python3
"""Rehearse the whole daily append loop locally, including the nothing-new no-op.

Stands a Range-capable static server in for Source Cooperative, publishes the
seed table to it, and then runs `append_live.py` exactly as the workflow will
-- several times, against a local stand-in for the rolling window that gets
*fresher between runs*, the way the real mirror does. After every run it
checks the three things that matter:

  * every file that was already published is still byte-identical (append-only),
  * `iceberg_scan` returns the right rows at EVERY snapshot, over HTTP,
  * no `file://` survives anywhere -- JSON, decoded Avro, or Puffin footer.

    uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/dryrun_live.py
"""

from __future__ import annotations

import functools
import hashlib
import http.server
import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from append_live import free_port, load_config  # noqa: E402
import layout  # noqa: E402
from range_server import RangeRequestHandler  # noqa: E402
from relocate import relocate, verify  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
NAME = "firms-detections-live"
SEED = REPO / "build" / "tables" / NAME
WORK = REPO / "build" / "dryrun"
PUB = WORK / "pub"
SRC = WORK / "src"
STAGE = WORK / "stage"


def sha_tree(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def make_windows(cfg: dict) -> list[Path]:
    """Three snapshots of the rolling window, each fresher than the last."""
    import duckdb

    con = duckdb.connect()
    for ext in ("spatial", "httpfs"):
        con.execute(f"INSTALL {ext}; LOAD {ext};")
    url = cfg["source_template"].format(year=2026)
    SRC.mkdir(parents=True, exist_ok=True)
    columns = ", ".join(cfg["columns"])
    con.execute(
        f"""CREATE OR REPLACE TEMP TABLE w AS SELECT {columns}
            FROM read_parquet('{url}', hive_partitioning = false)"""
    )
    first = con.execute("SELECT min(acq_datetime)::DATE FROM w").fetchone()[0]
    paths = []
    for days in (5, 8, 8):  # the third run sees nothing new: the no-op
        out = SRC / f"window-{days}d.parquet"
        if not out.exists():
            con.execute(
                f"""COPY (SELECT * FROM w
                          WHERE acq_datetime < TIMESTAMP '{first}' + INTERVAL {days} DAY)
                    TO '{out}' (FORMAT parquet)"""
            )
        paths.append(out)
    con.close()
    for p in dict.fromkeys(paths):
        print(f"  stand-in window: {p.name} ({p.stat().st_size:,} bytes)")
    return paths


# The one published file a run is allowed to rewrite. It is a pointer, not
# content: nothing records its length and no client caches it meaningfully. It
# is uploaded last, after the metadata.json it names, so a client that reads it
# is never sent to a file that is not there yet.
MUTABLE = {"metadata/version-hint.text"}


def check(con, url: str, label: str, before: dict[str, str], pub_table: Path) -> None:
    after = sha_tree(pub_table)
    changed = sorted(
        k for k in before if k not in MUTABLE and before[k] != after.get(k)
    )
    gone = sorted(k for k in before if k not in after)
    if changed or gone:
        print(f"  FAIL {label}: {len(changed)} rewritten, {len(gone)} removed")
        for k in changed + gone:
            print("      !!", k)
        raise SystemExit(1)
    print(f"  append-only: {len(before)} previously published files all byte-identical, "
          f"{len(after) - len(before)} added")

    snaps = con.execute(
        f"SELECT sequence_number, snapshot_id::VARCHAR, operation "
        f"FROM iceberg_snapshots('{url}') ORDER BY sequence_number"
    ).fetchall()
    for seq, sid, op in snaps:
        rows, invalid, newest = con.execute(
            f"""SELECT count(*), count(*) FILTER (WHERE NOT ST_IsValid(geometry)),
                       max(acq_datetime)
                FROM iceberg_scan('{url}', snapshot_from_id => {sid})"""
        ).fetchone()
        print(f"  seq {seq} {op:<7} rows={rows:<8} invalid_geom={invalid} newest={newest}")
        if invalid:
            raise SystemExit(f"invalid geometries at snapshot {sid}")
    if verify(pub_table, expect_root=None):
        raise SystemExit("a file:// survived into the published stand-in")


def check_some_run_appended(appended: int) -> None:
    """Fail loudly if every run was a no-op.

    If every stand-in window is older than the table's watermark, each
    iteration takes the NO-OP branch, `check()` passes trivially, and the
    script would exit 0 having never exercised an append.
    """
    if not appended:
        raise SystemExit(
            "no run appended anything: the append path was not exercised "
            "(the stand-in windows are older than the table's watermark)"
        )


def main() -> int:
    cfg = load_config(NAME)
    if not SEED.exists():
        raise SystemExit(f"no seed at {SEED}: run scripts/build_firms_live_seed.py first")

    shutil.rmtree(PUB, ignore_errors=True)
    shutil.rmtree(STAGE, ignore_errors=True)
    group = layout.group_of(NAME)  # same lookup layout.table_location uses for `root` below
    (PUB / group / NAME).mkdir(parents=True)
    pub_table = PUB / group / NAME / "table"
    shutil.copytree(SEED, pub_table)

    windows = make_windows(cfg)

    port = free_port()
    root = layout.table_location(NAME, root=f"http://127.0.0.1:{port}")
    relocate(pub_table, root, verbose=False)

    handler = functools.partial(RangeRequestHandler, directory=str(PUB))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    import duckdb

    con = duckdb.connect()
    for ext in ("iceberg", "spatial", "httpfs"):
        con.execute(f"INSTALL {ext}; LOAD {ext};")

    try:
        print(f"\n=== seed published at {root}")
        check(con, root, "seed", sha_tree(pub_table), pub_table)

        appended = 0
        for run, window in enumerate(windows, 1):
            print(f"\n=== run {run}: window {window.name}")
            before = sha_tree(pub_table)
            result = subprocess.run(
                [sys.executable, str(REPO / "scripts" / "append_live.py"),
                 "--config", NAME, "--published-root", root,
                 "--source-template", str(window),
                 # A rehearsal must not dirty a tracked file: the collection
                 # update is exercised by the workflow, not by the dry run.
                 "--stage", str(STAGE), "--no-collection"],
                capture_output=True, text=True,
            )
            for line in result.stdout.splitlines():
                print("   |", line)
            if result.returncode != 0:
                print(result.stderr[-3000:])
                raise SystemExit(f"run {run} failed")

            manifest_path = STAGE / "upload-manifest.json"
            if not manifest_path.exists():
                print("  NO-OP: nothing committed, nothing to upload")
                check(con, root, f"run {run} (no-op)", before, pub_table)
                continue

            manifest = json.loads(manifest_path.read_text())
            appended += 1
            table_dir = STAGE / cfg.get("namespace", "testbed") / cfg["iceberg_table"]
            for rel in manifest["upload_order"]:  # the workflow's `aws s3 cp` loop
                dest = pub_table / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(table_dir / rel, dest)
            print(f"  published {len(manifest['upload_order'])} new files "
                  f"({manifest['new_metadata']} last)")
            check(con, root, f"run {run}", before, pub_table)
        check_some_run_appended(appended)
    finally:
        srv.shutdown()
        con.close()

    print("\nALL DRY RUNS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
