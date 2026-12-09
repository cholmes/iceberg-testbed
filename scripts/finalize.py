#!/usr/bin/env python3
"""Relocate a built table, rehearse it over real HTTP, then stamp the final URL.

Three things, in order, for one table under ``build/tables/<name>``:

1. **Dress rehearsal.** Relocate the table to
   ``http://127.0.0.1:<port>/<group>/<name>/table`` (the colocated shape
   ``scripts/layout.py`` derives for every table from its own group), serve
   ``build/rehearsal`` -- where ``build/rehearsal/<group>/<name>/table`` is a
   symlink back to ``build/tables/<name>`` -- with a Range-capable static
   server, and read it back *over HTTP from its own recorded location* at
   every snapshot -- row counts and geometry validity. This is the step that
   catches a path, a ``manifest_length`` or a Puffin footer that a local
   read would have silently resolved anyway.
2. **Final relocation** to the real https root.
3. **Verification** that no ``file://`` survives in any metadata.json, any
   decoded Avro record, or any Puffin footer -- plus a raw byte sweep.

Then it writes ``build/tables/<name>.snapshots.json`` for STAC generation --
including, per snapshot, the ``invalid_geometries`` and ``null_geometries``
counts the rehearsal measured, which the collection descriptions quote.

    python scripts/finalize.py airports-edits
    python scripts/finalize.py mangrove-extent-annual
    python scripts/finalize.py --all
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
from range_server import free_port, serve  # noqa: E402
from relocate import relocate, verify  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
BUILD = REPO / "build"
TABLES = BUILD / "tables"


def _connect():
    import duckdb

    con = duckdb.connect()
    for ext in ("iceberg", "spatial", "httpfs"):
        con.execute(f"INSTALL {ext}; LOAD {ext};")
    return con


_V_NAME = re.compile(r"v(\d+)\.metadata\.json")


def current_metadata(table_dir: Path) -> tuple[str, dict]:
    """The table's current metadata file name and parsed contents.

    Resolved against ``metadata/version-hint.text`` first, trying both the
    UUID-named shape (``<hint>.metadata.json``) and the numbered shape
    (``v<hint>.metadata.json``) -- the hint holds a bare number either way.
    With no hint (or the hint names nothing on disk), falls back to the
    highest ``v<N>.metadata.json`` by integer N, and failing that to the
    newest ``*.metadata.json`` by mtime.
    """
    meta_dir = table_dir / "metadata"
    hint_path = meta_dir / "version-hint.text"
    if hint_path.exists():
        hint = hint_path.read_text().strip()
        for name in (f"{hint}.metadata.json", f"v{hint}.metadata.json"):
            path = meta_dir / name
            if path.exists():
                return path.name, json.loads(path.read_text())

    versioned = sorted(
        (int(m.group(1)), p)
        for p in meta_dir.glob("v*.metadata.json")
        if (m := _V_NAME.fullmatch(p.name))
    )
    if versioned:
        path = versioned[-1][1]
    else:
        candidates = sorted(meta_dir.glob("*.metadata.json"), key=lambda p: p.stat().st_mtime)
        if not candidates:
            raise SystemExit(f"no *.metadata.json under {meta_dir}")
        path = candidates[-1]
    return path.name, json.loads(path.read_text())


def metadata_versions(table_dir: Path) -> list[str]:
    """Every ``*.metadata.json`` name: ``v<N>`` files sorted numerically first,
    then everything else (the UUID-named shape) sorted alphabetically.
    """
    meta_dir = table_dir / "metadata"
    versioned = sorted(
        (int(m.group(1)), p.name)
        for p in meta_dir.glob("*.metadata.json")
        if (m := _V_NAME.fullmatch(p.name))
    )
    rest = sorted(
        p.name for p in meta_dir.glob("*.metadata.json") if not _V_NAME.fullmatch(p.name)
    )
    return [name for _, name in versioned] + rest


def rehearsal_symlink(name: str, *, base: Path = BUILD) -> Path:
    """Idempotently create ``<base>/rehearsal/<group>/<name>/table``, a
    relative symlink to ``<base>/tables/<name>``, and return its path.

    ``<group>`` comes from ``layout.group_of(name)`` -- the same lookup
    ``layout.table_location`` uses to build the dress rehearsal's URL -- so
    the served tree's shape can never disagree with the URL read from it.
    The target is relative (computed from the link's actual depth with
    ``os.path.relpath``, not a fixed ``../../../``), and resolved against the
    link's own parent directory, so a caller can point ``base`` at a scratch
    directory in a test without the symlink's meaning changing.
    """
    group = layout.group_of(name)
    link = base / "rehearsal" / group / name / "table"
    if link.is_symlink():
        return link
    link.parent.mkdir(parents=True, exist_ok=True)
    target = os.path.relpath(base / "tables" / name, link.parent)
    link.symlink_to(target, target_is_directory=True)
    return link


def geometry_field(schema: dict) -> tuple[str | None, str | None]:
    """(column name, CRS) of the first geometry-typed field in an Iceberg schema."""
    for field in schema.get("fields", []):
        kind = field.get("type")
        if isinstance(kind, str) and kind.startswith("geometry"):
            crs = kind[len("geometry") :].strip("()") or "OGC:CRS84"
            return field.get("name"), crs
    return None, None


def read_every_snapshot(con, url: str, geom: str | None) -> list[dict]:
    """Row count + geometry validity at every snapshot, read from `url`.

    With no geometry column (``geom`` is ``None``) only the row count is
    measured: ``invalid_geometries`` is ``None`` and ``null_geometries`` is
    the count ``0`` (not ``None``), so callers that read it unconditionally
    -- ``finalize()`` and ``_snapshot_expectation_entries`` -- keep working
    without special-casing a geometry-free table.
    """
    snaps = con.execute(
        f"""SELECT sequence_number, snapshot_id::VARCHAR, timestamp_ms, operation, summary
            FROM iceberg_snapshots('{url}') ORDER BY sequence_number"""
    ).fetchall()
    out = []
    for seq, sid, ts, op, summary in snaps:
        if geom:
            rows, invalid, null_geometries = con.execute(
                f"""SELECT count(*), count(*) FILTER (WHERE NOT ST_IsValid({geom})),
                    count(*) FILTER (WHERE {geom} IS NULL)
                    FROM iceberg_scan('{url}', snapshot_from_id => {sid})"""
            ).fetchone()
        else:
            (rows,) = con.execute(
                f"""SELECT count(*) FROM iceberg_scan('{url}', snapshot_from_id => {sid})"""
            ).fetchone()
            invalid, null_geometries = None, 0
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
                "null_geometries": null_geometries,
                "columns": columns,
                "summary": dict(summary or {}),
            }
        )
    return out


def _snapshot_expectation_entries(snapshots: list[dict], null_counts: dict[str, int]) -> list[dict]:
    """Snapshot entries for ``layout.update_expected``: ``snapshot_id`` and
    ``rows`` from ``snapshots``, plus ``null_geometries`` looked up from
    ``null_counts`` -- included only when that count is non-zero, so the
    expectation is measured, not typed.
    """
    entries = []
    for s in snapshots:
        entry = {"snapshot_id": s["snapshot_id"], "rows": s["rows"]}
        count = null_counts.get(s["snapshot_id"], 0)
        if count:
            entry["null_geometries"] = count
        entries.append(entry)
    return entries


def finalize(
    name: str, descriptions: dict[str, str] | None = None, *, base: Path = BUILD
) -> int:
    """``base`` defaults to the real ``build/`` tree; a test can pass a
    ``tmp_path`` instead so every read and write -- the table dir, the
    dress-rehearsal symlink and server, the sidecars -- lands under it.
    """
    tables_dir = base / "tables"
    table_dir = tables_dir / name
    if not table_dir.is_dir():
        raise SystemExit(f"no such table dir: {table_dir}")

    _, meta = current_metadata(table_dir)
    schema = next(s for s in meta["schemas"] if s["schema-id"] == meta["current-schema-id"])
    geom_col, crs = geometry_field(schema)

    # ---------------------------------------------------- 1. dress rehearsal
    port = free_port()
    local_root = layout.table_location(name, root=f"http://127.0.0.1:{port}")
    print(f"\n=== {name}: dress rehearsal at {local_root}")
    relocate(table_dir, local_root)
    rehearsal_symlink(name, base=base)

    with serve(base / "rehearsal", port):
        con = _connect()
        url = local_root  # the dress rehearsal reads from exactly where it was relocated to
        http_snaps = read_every_snapshot(con, url, geom_col)
        for s in http_snaps:
            print(
                f"  seq {s['sequence_number']} {s['operation']:<9} "
                f"rows={s['rows']:<9} invalid_geom={s['invalid_geometries']} "
                f"null_geom={s['null_geometries']} cols={len(s['columns'])}"
            )
        if geom_col:
            bbox = con.execute(
                f"""SELECT ST_XMin(e), ST_YMin(e), ST_XMax(e), ST_YMax(e)
                    FROM (SELECT ST_Extent_Agg({geom_col}) e FROM iceberg_scan('{url}'))"""
            ).fetchone()
            print(f"  over-HTTP bbox: {bbox}")
        else:
            bbox = None
            print("  no geometry column: skipping the over-HTTP bbox")
        con.close()

    # ------------------------------------------------- 2. final relocation
    final = layout.table_location(name)
    print(f"=== {name}: final relocation to {final}")
    relocate(table_dir, final)

    # ------------------------------------------------- 3. verification
    rc = verify(table_dir, expect_root=final)

    # ------------------------------------------------- 4. snapshots.json
    meta_name, meta = current_metadata(table_dir)
    descriptions = descriptions or {}
    build_notes = {}
    build_json = tables_dir / f"{name}.build.json"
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
                # Measured in the dress rehearsal and recorded here because
                # the collections quote it: a table whose source carries
                # geometries `ST_IsValid` rejects says so. `None` for a
                # table with no geometry column at all, as
                # `read_every_snapshot` reports it.
                "invalid_geometries": s["invalid_geometries"],
                "null_geometries": s["null_geometries"],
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
        "bbox": list(bbox) if bbox else None,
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
        "metadata_versions": metadata_versions(table_dir),
        "file_counts": {
            "parquet": len(list((table_dir / "data").glob("*.parquet"))),
            "puffin": len(list((table_dir / "data").glob("*.puffin"))),
            "manifests_and_lists": len(list((table_dir / "metadata").glob("*.avro"))),
        },
    }
    out = tables_dir / f"{name}.snapshots.json"
    out.write_text(json.dumps(doc, indent=2))
    print(f"wrote {out}")

    null_counts = {s["snapshot_id"]: s["null_geometries"] for s in http_snaps}
    layout.update_expected(
        name,
        rows=snapshots[-1]["rows"],
        snapshots=_snapshot_expectation_entries(snapshots, null_counts),
    )

    return rc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--all", action="store_true", help="every table with a local metadata/ directory")
    ap.add_argument("--versioned", action="store_true", help="only layout.is_versioned tables built locally")
    args = ap.parse_args()
    if args.all:
        names = [n for n in layout.table_names() if (TABLES / n / "metadata").is_dir()]
        print(f"tables built locally: {', '.join(names) or '(none)'}")
    elif args.versioned:
        names = [
            n for n in layout.table_names()
            if layout.is_versioned(n) and (TABLES / n / "metadata").is_dir()
        ]
        print(f"versioned tables built locally: {', '.join(names) or '(none)'}")
    else:
        names = args.names
    if not names:
        ap.error("name a table, --all, or --versioned")
    rc = 0
    for name in names:
        rc |= finalize(name)
    return rc


if __name__ == "__main__":
    sys.exit(main())
