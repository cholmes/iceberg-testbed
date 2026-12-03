#!/usr/bin/env python3
"""Start the local REST catalog, hand back a DuckDB connection attached to it.

Shared by the two build scripts so each one is just its table's edit history.
"""

from __future__ import annotations

import atexit
import contextlib
import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CATALOG = REPO / "scripts" / "rest_catalog.py"


def _free_port() -> int:
    with contextlib.closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def catalog_session(warehouse: Path, *, alias: str = "ice", port: int | None = None):
    """Yield (duckdb connection, warehouse path) with ``alias`` attached."""
    import duckdb

    warehouse = Path(warehouse)
    warehouse.mkdir(parents=True, exist_ok=True)
    port = port or _free_port()

    proc = subprocess.Popen(
        [sys.executable, str(CATALOG), "--warehouse", str(warehouse), "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    atexit.register(proc.terminate)

    url = f"http://127.0.0.1:{port}/v1/config"
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError(f"catalog died: {proc.stdout.read() if proc.stdout else ''}")
        try:
            with urllib.request.urlopen(url, timeout=0.5) as resp:
                json.load(resp)
                break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError(f"catalog never answered {url}")

    con = duckdb.connect()
    for ext in ("iceberg", "spatial"):
        con.execute(f"INSTALL {ext}; LOAD {ext};")
    con.execute(
        f"""ATTACH '{warehouse}' AS {alias} (
                TYPE iceberg,
                URI 'http://127.0.0.1:{port}',
                AUTHORIZATION_TYPE 'none',
                ACCESS_DELEGATION_MODE 'none',
                DISABLE_MULTI_TABLE_COMMIT true
            )"""
    )
    try:
        yield con, warehouse
    finally:
        with contextlib.suppress(Exception):
            con.close()
        proc.terminate()
        with contextlib.suppress(Exception):
            proc.wait(timeout=5)


def snapshot_rows(con, table: str) -> list[dict]:
    """``iceberg_snapshots`` as dicts, oldest first, snapshot ids as strings."""
    rows = con.execute(
        f"""SELECT sequence_number, snapshot_id::VARCHAR, parent_id::VARCHAR,
                   timestamp_ms, operation, manifest_list, summary
            FROM iceberg_snapshots('{table}') ORDER BY sequence_number"""
    ).fetchall()
    out = []
    for seq, sid, pid, ts, op, mlist, summary in rows:
        out.append(
            {
                "sequence_number": seq,
                "snapshot_id": sid,
                "parent_snapshot_id": pid,
                "timestamp": ts.isoformat() + "Z" if ts else None,
                "operation": op,
                "manifest_list": mlist,
                "summary": {k: v for k, v in (summary or {}).items()},
            }
        )
    return out
