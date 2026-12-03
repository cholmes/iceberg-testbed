#!/usr/bin/env python3
"""Relocate a built table, rehearse it over real HTTP, then stamp the final URL.

Three things, in order, for one table under ``build/tables/<name>``:

1. **Dress rehearsal.** Relocate the table to ``http://127.0.0.1:<port>/tables/<name>``,
   serve ``build/`` with a Range-capable static server, and read it back
   *over HTTP from its own recorded location* at every snapshot -- row counts
   and geometry validity. This is the step that catches a path, a
   ``manifest_length`` or a Puffin footer that a local read would have
   silently resolved anyway.
2. **Final relocation** to the real https root.
3. **Verification** that no ``file://`` survives in any metadata.json, any
   decoded Avro record, or any Puffin footer -- plus a raw byte sweep.

Then it writes ``build/tables/<name>.snapshots.json`` for STAC generation.

    python scripts/finalize.py airports-edits
    python scripts/finalize.py mangrove-extent-annual
    python scripts/finalize.py --all
"""

from __future__ import annotations

import argparse
import contextlib
import http.server
import json
import os
import socket
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from relocate import relocate, verify  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
BUILD = REPO / "build"
TABLES = BUILD / "tables"
FINAL_ROOT = "https://data.source.coop/portolan-mirrors/iceberg-testbed/tables"

# The Range-capable handler from cng-map-widgets, imported rather than copied.
# `python3 -m http.server` answers a range request with 200 + the whole file,
# which turns every ranged read into a full download with no error -- useless
# as a rehearsal for object storage.
SERVE_PY_DIR = "/Users/cholmes/repos/cng-map-widgets"


def _handler_class():
    sys.path.insert(0, SERVE_PY_DIR)
    import serve  # noqa: PLC0415

    return serve.RangeRequestHandler


def _free_port() -> int:
    with contextlib.closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def range_server(directory: Path, port: int):
    handler = _handler_class()
    cwd = os.getcwd()
    os.chdir(directory)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        os.chdir(cwd)


def _connect():
    import duckdb

    con = duckdb.connect()
    for ext in ("iceberg", "spatial", "httpfs"):
        con.execute(f"INSTALL {ext}; LOAD {ext};")
    return con


def current_metadata(table_dir: Path) -> tuple[str, dict]:
    versions = sorted(
        (int(p.name[1:-14]), p)
        for p in (table_dir / "metadata").glob("v*.metadata.json")
    )
    path = versions[-1][1]
    return path.name, json.loads(path.read_text())


def geometry_field(schema: dict) -> tuple[str | None, str | None]:
    """(column name, CRS) of the first geometry-typed field in an Iceberg schema."""
    for field in schema.get("fields", []):
        kind = field.get("type")
        if isinstance(kind, str) and kind.startswith("geometry"):
            crs = kind[len("geometry") :].strip("()") or "OGC:CRS84"
            return field.get("name"), crs
    return None, None


def read_every_snapshot(con, url: str, geom: str) -> list[dict]:
    """Row count + geometry validity at every snapshot, read from `url`."""
    snaps = con.execute(
        f"""SELECT sequence_number, snapshot_id::VARCHAR, timestamp_ms, operation, summary
            FROM iceberg_snapshots('{url}') ORDER BY sequence_number"""
    ).fetchall()
    out = []
    for seq, sid, ts, op, summary in snaps:
        rows, invalid = con.execute(
            f"""SELECT count(*), count(*) FILTER (WHERE NOT ST_IsValid({geom}))
                FROM iceberg_scan('{url}', snapshot_from_id => {sid})"""
        ).fetchone()
        # The column list each snapshot resolves to: on a table whose schema
        # evolved, this is what proves an old snapshot still reads under the
        # schema it was written with (renamed and dropped columns included).
        columns = [
            r[0]
            for r in con.execute(
                f"DESCRIBE SELECT * FROM iceberg_scan('{url}', snapshot_from_id => {sid})"
            ).fetchall()
        ]
        out.append(
            {
                "sequence_number": seq,
                "snapshot_id": sid,
                "timestamp": ts.isoformat() + "Z" if ts else None,
                "operation": op,
                "rows": rows,
                "invalid_geometries": invalid,
                "columns": columns,
                "summary": dict(summary or {}),
            }
        )
    return out


def finalize(name: str, descriptions: dict[str, str] | None = None) -> int:
    table_dir = TABLES / name
    if not table_dir.is_dir():
        raise SystemExit(f"no such table dir: {table_dir}")

    _, meta = current_metadata(table_dir)
    schema = next(s for s in meta["schemas"] if s["schema-id"] == meta["current-schema-id"])
    geom_col, crs = geometry_field(schema)
    if not geom_col:
        raise SystemExit(f"{name}: no geometry column in the current schema")

    # ---------------------------------------------------- 1. dress rehearsal
    port = _free_port()
    local_root = f"http://127.0.0.1:{port}/tables/{name}"
    print(f"\n=== {name}: dress rehearsal at {local_root}")
    relocate(table_dir, local_root)

    with range_server(BUILD, port) as base:
        con = _connect()
        url = f"{base}/tables/{name}"
        http_snaps = read_every_snapshot(con, url, geom_col)
        for s in http_snaps:
            print(
                f"  seq {s['sequence_number']} {s['operation']:<9} "
                f"rows={s['rows']:<9} invalid_geom={s['invalid_geometries']} "
                f"cols={len(s['columns'])}"
            )
        bbox = con.execute(
            f"""SELECT ST_XMin(e), ST_YMin(e), ST_XMax(e), ST_YMax(e)
                FROM (SELECT ST_Extent_Agg({geom_col}) e FROM iceberg_scan('{url}'))"""
        ).fetchone()
        print(f"  over-HTTP bbox: {bbox}")
        con.close()

    # ------------------------------------------------- 2. final relocation
    final = f"{FINAL_ROOT}/{name}"
    print(f"=== {name}: final relocation to {final}")
    relocate(table_dir, final)

    # ------------------------------------------------- 3. verification
    rc = verify(table_dir, expect_root=FINAL_ROOT)

    # ------------------------------------------------- 4. snapshots.json
    meta_name, meta = current_metadata(table_dir)
    descriptions = descriptions or {}
    build_notes = {}
    build_json = TABLES / f"{name}.build.json"
    if build_json.exists():
        for snap in json.loads(build_json.read_text()).get("snapshots", []):
            build_notes[str(snap["snapshot_id"])] = snap.get("description")

    snapshots = []
    for s in http_snaps:
        summary = s["summary"]
        snapshots.append(
            {
                "snapshot_id": s["snapshot_id"],
                "sequence_number": s["sequence_number"],
                "timestamp": s["timestamp"],
                "operation": s["operation"],
                "description": descriptions.get(s["snapshot_id"])
                or build_notes.get(s["snapshot_id"])
                or "",
                "rows": s["rows"],
                "columns": s["columns"],
                "data_files": int(summary.get("total-data-files", 0) or 0),
                "delete_files": int(summary.get("total-delete-files", 0) or 0),
                "added_deletion_vectors": int(summary.get("added-dvs", 0) or 0),
                "total_records_before_deletes": int(summary.get("total-records", 0) or 0),
                "summary": summary,
            }
        )

    doc = {
        "name": name,
        "location": final,
        "format_version": meta["format-version"],
        "table_uuid": meta["table-uuid"],
        "current_metadata_file": meta_name,
        "current_snapshot_id": str(meta["current-snapshot-id"]),
        "geometry_column": geom_col,
        "crs": crs,
        "bbox": list(bbox),
        "snapshots": snapshots,
        "schema_history": [
            {
                "schema_id": s["schema-id"],
                "is_current": s["schema-id"] == meta["current-schema-id"],
                "fields": [
                    {"id": f["id"], "name": f["name"], "type": f["type"],
                     "required": f.get("required", False)}
                    for f in s.get("fields", [])
                ],
            }
            for s in sorted(meta["schemas"], key=lambda s: s["schema-id"])
        ],
        "metadata_versions": sorted(
            p.name for p in (table_dir / "metadata").glob("v*.metadata.json")
        ),
        "file_counts": {
            "parquet": len(list((table_dir / "data").glob("*.parquet"))),
            "puffin": len(list((table_dir / "data").glob("*.puffin"))),
            "manifests_and_lists": len(list((table_dir / "metadata").glob("*.avro"))),
        },
    }
    out = TABLES / f"{name}.snapshots.json"
    out.write_text(json.dumps(doc, indent=2))
    print(f"wrote {out}")
    return rc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    if args.all:
        config = json.loads((REPO / "scripts" / "tables.json").read_text())
        names = [
            t["name"]
            for t in config["tables"]
            if t["group"] == "versioned" and (TABLES / t["name"] / "metadata").is_dir()
        ]
        print(f"versioned tables built locally: {', '.join(names) or '(none)'}")
    else:
        names = args.names
    if not names:
        ap.error("name a table, or pass --all")
    rc = 0
    for name in names:
        rc |= finalize(name)
    return rc


if __name__ == "__main__":
    sys.exit(main())
