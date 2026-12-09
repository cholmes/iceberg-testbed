#!/usr/bin/env python3
"""The one module that knows the published path shape.

Every table lives at ``<root>/<group>/<name>/table``, beside the
``collection.json`` that describes it. This module derives every such path
from ``scripts/tables.json`` so no other script composes ``/tables/<name>``
(or any other shape) on its own.

Pure stdlib: no DuckDB, no fastavro. Every other script imports this one, so
it has to stay cheap to import.

    python scripts/layout.py --location ch-aerodromes
    python scripts/layout.py --prefix airports-edits
    python scripts/layout.py --collection airports-edits
    python scripts/layout.py --names
    python scripts/layout.py --versioned-names
"""

from __future__ import annotations

import argparse
import json
from functools import cache
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

_CONFIG_PATH = REPO / "scripts" / "tables.json"


@cache
def _load_config(path: Path) -> dict:
    return json.loads(path.read_text())


def config(path: Path | None = None) -> dict:
    """Parsed ``scripts/tables.json``, cached by path."""
    return _load_config(path or _CONFIG_PATH)


def table_names(cfg: dict | None = None) -> list[str]:
    cfg = cfg or config()
    return [t["name"] for t in cfg["tables"]]


def entry(name: str, cfg: dict | None = None) -> dict:
    """The table's ``tables.json`` entry; exits if the name is unknown."""
    cfg = cfg or config()
    for t in cfg["tables"]:
        if t["name"] == name:
            return t
    raise SystemExit(f"no such table: {name!r}")


def group_of(name: str, cfg: dict | None = None) -> str:
    return entry(name, cfg)["group"]


def published_root(cfg: dict | None = None) -> str:
    cfg = cfg or config()
    return cfg["root"]


def s3_root(cfg: dict | None = None) -> str:
    cfg = cfg or config()
    return cfg["s3_root"]


def table_location(name: str, *, root: str | None = None, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    group = group_of(name, cfg)
    return f"{root or published_root(cfg)}/{group}/{name}/table"


def table_prefix(name: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    group = group_of(name, cfg)
    return f"{s3_root(cfg)}/{group}/{name}/table"


def legacy_table_prefix(name: str, cfg: dict | None = None) -> str:
    """The pre-migration S3 prefix. Only for the migration's compare step; delete after Task 18."""
    cfg = cfg or config()
    return f"{s3_root(cfg)}/tables/{name}"


def collection_path(name: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    group = group_of(name, cfg)
    return f"{group}/{name}/collection.json"


def build_dir(name: str) -> Path:
    return REPO / "build" / "tables" / name


def is_versioned(name: str, cfg: dict | None = None) -> bool:
    """``True`` if flagged in tables.json, else if expected.json records more than one snapshot."""
    cfg = cfg or config()
    e = entry(name, cfg)
    if e.get("versioned"):
        return True
    snapshots = read_expected()["tables"].get(name, {}).get("snapshots", [])
    return len(snapshots) > 1


def history_keyword(name: str, cfg: dict | None = None) -> str:
    return "versioned" if is_versioned(name, cfg) else "single-snapshot"


def expected_path() -> Path:
    return REPO / "scripts" / "expected.json"


def read_expected() -> dict:
    path = expected_path()
    if not path.exists():
        return {"tables": {}}
    return json.loads(path.read_text())


def update_expected(name: str, *, rows: int, snapshots: list[dict]) -> None:
    """Merge one table's entry into expected.json and rewrite it, keys sorted.

    A snapshot entry that carries no ``null_geometries`` keeps whatever
    count is already recorded for that same ``snapshot_id`` on this table,
    rather than erasing it. An entry that does carry ``null_geometries`` is
    written as given, except a value of ``0`` is stored as absent, to keep
    the file minimal.
    """
    data = read_expected()
    previous_nulls = {
        s["snapshot_id"]: s["null_geometries"]
        for s in data["tables"].get(name, {}).get("snapshots", [])
        if "null_geometries" in s
    }

    merged = []
    for s in snapshots:
        entry = {"snapshot_id": s["snapshot_id"], "rows": s["rows"]}
        if "null_geometries" in s:
            null_geometries = s["null_geometries"]
        else:
            null_geometries = previous_nulls.get(s["snapshot_id"], 0)
        if null_geometries:
            entry["null_geometries"] = null_geometries
        merged.append(entry)

    data["tables"][name] = {"rows": rows, "snapshots": merged}
    path = expected_path()
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def _print_each(values):
    for v in values:
        print(v)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--location", metavar="NAME", help="print the table's published location")
    ap.add_argument("--prefix", metavar="NAME", help="print the table's S3 prefix")
    ap.add_argument("--collection", metavar="NAME", help="print the table's collection.json path")
    ap.add_argument("--names", action="store_true", help="print every table name")
    ap.add_argument("--versioned-names", action="store_true", help="print every versioned table's name")
    args = ap.parse_args()

    if args.location:
        _print_each([table_location(args.location)])
    elif args.prefix:
        _print_each([table_prefix(args.prefix)])
    elif args.collection:
        _print_each([collection_path(args.collection)])
    elif args.names:
        _print_each(table_names())
    elif args.versioned_names:
        _print_each(n for n in table_names() if is_versioned(n))
    else:
        ap.error("pass one of --location, --prefix, --collection, --names or --versioned-names")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
