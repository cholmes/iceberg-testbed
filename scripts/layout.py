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


def group_names(cfg: dict | None = None) -> list[str]:
    """The keys of ``config()["groups"]``, in file order."""
    cfg = cfg or config()
    return list(cfg["groups"].keys())


def tables_in_group(group: str, cfg: dict | None = None) -> list[str]:
    cfg = cfg or config()
    return [n for n in table_names(cfg) if group_of(n, cfg) == group]


def namespace_of(name: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    group = group_of(name, cfg)
    namespace = cfg["groups"][group].get("namespace")
    if not namespace:
        raise SystemExit(f"group {group!r} has no namespace")
    return namespace


def table_id(name: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    return f"{namespace_of(name, cfg)}.{name.replace('-', '_')}"


def is_spatial(name: str, cfg: dict | None = None) -> bool:
    cfg = cfg or config()
    return not entry(name, cfg).get("no_geometry", False)


def is_live(name: str, cfg: dict | None = None) -> bool:
    """Whether a scheduled job rewrites this table's collection between builds.

    The `live` block in `scripts/tables.json` is the catalog's one statement
    that `scripts/append_live.py` owns a table: it appends a snapshot, rewrites
    that collection.json and `scripts/expected.json`, uploads the collection,
    and touches nothing else. Everything that must not state a fact only that
    job changes asks this one question rather than keeping its own list:
    `root_description` and the TABLES.md row in `build_catalog.py`, and the
    generated documents in `documents.py`. `newest_updated` reads the same flag
    off the summary it is handed, having no table name to ask about.
    """
    cfg = cfg or config()
    return bool(entry(name, cfg).get("live"))


def geometry_column(name: str, cfg: dict | None = None) -> str | None:
    cfg = cfg or config()
    if not is_spatial(name, cfg):
        return None
    return entry(name, cfg).get("geometry_column", "geometry")


def has_rest_catalog(group: str, cfg: dict | None = None) -> bool:
    cfg = cfg or config()
    return bool(cfg["groups"][group].get("iceberg_rest"))


def published_root(cfg: dict | None = None) -> str:
    cfg = cfg or config()
    return cfg["root"]


def s3_root(cfg: dict | None = None) -> str:
    cfg = cfg or config()
    return cfg["s3_root"]


def repo_url(cfg: dict | None = None) -> str:
    """The repository that builds this catalog: the root's ``vcs`` link."""
    cfg = cfg or config()
    return cfg["repo"]


def issues_url(cfg: dict | None = None) -> str:
    """Where a reader reports a problem: the root's ``issues`` link."""
    return f"{repo_url(cfg)}/issues"


def hosting_page(cfg: dict | None = None) -> str:
    """The page a reader visits for this hosted catalog, on Source Cooperative.

    ``source.coop`` for the page a person reads, ``data.source.coop`` for the
    JSON a client fetches, as the navigation contract has it.
    """
    cfg = cfg or config()
    return cfg["hosting_page"]


def browser_url(json_url: str, cfg: dict | None = None) -> str:
    """The data browser's page for one published JSON document.

    The canonical Portolan browser route is
    ``#/external/<host>/<path-to-json>``: the scheme is removed and the path
    is kept as it is, not encoded as a single segment.
    """
    cfg = cfg or config()
    for scheme in ("https://", "http://"):
        if json_url.startswith(scheme):
            return cfg["browser_prefix"] + json_url[len(scheme):]
    raise SystemExit(f"not an absolute URL: {json_url!r}")


def published_json_url(path: str, cfg: dict | None = None) -> str:
    """The published URL of one document of this catalog, by its path.

    ``""`` for the root ``catalog.json``.
    """
    root = published_root(cfg)
    return f"{root}/{path}" if path else f"{root}/catalog.json"


def table_location(name: str, *, root: str | None = None, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    group = group_of(name, cfg)
    return f"{root or published_root(cfg)}/{group}/{name}/table"


def table_prefix(name: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    group = group_of(name, cfg)
    return f"{s3_root(cfg)}/{group}/{name}/table"


def collection_path(name: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    group = group_of(name, cfg)
    return f"{group}/{name}/collection.json"


def build_dir(name: str) -> Path:
    return REPO / "build" / "tables" / name


def has_own_visuals(name: str, cfg: dict | None = None) -> bool:
    """``True`` if this catalog cuts the table's own tiles, style and thumbnail.

    Set per table with ``own_visuals`` in ``tables.json``, or for a whole
    group with the same key on the group. A table without it borrows the
    visuals of the source collection it was converted from, which is honest
    only while the two hold the same rows: see ``source_visual_assets()`` in
    ``build_catalog.py``.
    """
    cfg = cfg or config()
    if not is_spatial(name, cfg):
        # Nothing to tile, style or draw: an attribute table has no geometry.
        return False
    e = entry(name, cfg)
    if "own_visuals" in e:
        return bool(e["own_visuals"])
    return bool(cfg["groups"][group_of(name, cfg)].get("own_visuals"))


def own_visual_names(group: str | None = None, cfg: dict | None = None) -> list[str]:
    """Every table whose visuals this catalog cuts, in ``tables.json`` order.

    Restricted to one group when ``group`` is given.
    """
    cfg = cfg or config()
    names = table_names(cfg) if group is None else tables_in_group(group, cfg)
    return [n for n in names if has_own_visuals(n, cfg)]


def group_build_dir(group: str, cfg: dict | None = None) -> Path:
    """Where this group's intermediate files live, under the gitignored ``build/``.

    The directory name is the group's own, unless ``tables.json`` gives the
    group a ``build_dir`` -- which ``hydrography`` does, because its tree was
    written as ``build/hydro/`` before there was a second group with tiles of
    its own.
    """
    cfg = cfg or config()
    directory = cfg["groups"][group].get("build_dir", group)
    return REPO / "build" / directory


def tiles_work_dir(group: str, cfg: dict | None = None) -> Path:
    """The scratch directory the group's tiles are cut in."""
    return group_build_dir(group, cfg) / "tiles"


def thumbs_dir(group: str, cfg: dict | None = None) -> Path:
    """Where the group's rendered thumbnails land before they are installed."""
    return group_build_dir(group, cfg) / "thumbs"


def catalog_base(group: str, *, root: str | None = None, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    if not has_rest_catalog(group, cfg):
        raise SystemExit(f"group {group!r} has no REST catalog")
    return f"{root or published_root(cfg)}/{group}/iceberg-rest"


def catalog_config_url(group: str, *, root: str | None = None, cfg: dict | None = None) -> str:
    """The one document of the group's static REST surface a client reads first.

    ``GET /v1/config`` is the Iceberg REST protocol's entry point, and the only
    URL under ``catalog_base()`` that a link can point at: the base itself is a
    key prefix, not an object, so object storage answers 404 for it.
    """
    return f"{catalog_base(group, root=root, cfg=cfg)}/v1/config"


def catalog_prefix(group: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    if not has_rest_catalog(group, cfg):
        raise SystemExit(f"group {group!r} has no REST catalog")
    return f"{s3_root(cfg)}/{group}/iceberg-rest"


def catalog_build_dir(group: str) -> Path:
    return REPO / "build" / "catalog" / group


def semantic_model_path(group: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    semantic_model = cfg["groups"][group].get("semantic_model")
    if not semantic_model:
        raise SystemExit(f"group {group!r} has no semantic model")
    return f"{group}/{semantic_model}"


def semantic_model_url(group: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    return f"{published_root(cfg)}/{semantic_model_path(group, cfg)}"


def collection_dir(name: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    return f"{group_of(name, cfg)}/{name}"


def tiles_path(name: str, kind: str, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    base = collection_dir(name, cfg)
    if kind == "pmtiles":
        return f"{base}/{name}.pmtiles"
    if kind == "style":
        return f"{base}/styles/default.json"
    if kind == "thumbnail":
        return f"{base}/{name}.thumb.jpg"
    raise SystemExit(f"no such tiles kind: {kind!r}")


#: The two Markdown documents every catalog and collection directory carries,
#: linked with ``rel:"describedby"`` and ``rel:"agents"`` respectively.
DOCUMENTS = ("README.md", "AGENTS.md")

#: The catalog's logo, beside the root ``catalog.json`` and linked from it with
#: ``rel:"icon"``. SVG because the rel:'icon' media type must be one a browser
#: renders in an ``<img>`` and because a mark scales.
LOGO = "logo.svg"
LOGO_MEDIA_TYPE = "image/svg+xml"

#: Where the catalog root's own two documents are written in the repository.
#:
#: The published catalog root is the repository root, so a root ``README.md``
#: written in place would overwrite the repository's own, and a root
#: ``AGENTS.md`` there would be read by coding agents as instructions for
#: working on this repository -- which the catalog's agent guide is not. Both
#: are written under this directory instead and published at the bucket root
#: by ``document_uploads()``.
ROOT_DOC_DIR = "catalog-root"


def root_doc_path(doc: str) -> str:
    """Published path of a document beside the root ``catalog.json``."""
    return doc


def root_doc_source(doc: str) -> str:
    """Repo-relative path the root's document is written at.

    Not the same as ``root_doc_path()``: see ``ROOT_DOC_DIR``.
    """
    return f"{ROOT_DOC_DIR}/{doc}"


def group_doc_path(group: str, doc: str) -> str:
    """Repo-relative path of a document beside the group's ``catalog.json``."""
    return f"{group}/{doc}"


def collection_doc_path(name: str, doc: str, cfg: dict | None = None) -> str:
    """Repo-relative path of a document beside the table's ``collection.json``."""
    return f"{collection_dir(name, cfg)}/{doc}"


def doc_href(doc: str) -> str:
    """How a catalog or collection links a document beside it.

    The same relative href at all 31 levels, which is what the Portolan
    profile's ``agents``/``describedby`` links require: a relative path
    resolving to the sibling file.
    """
    return f"./{doc}"


def logo_path() -> str:
    """Repo-relative path of the catalog logo."""
    return LOGO


def logo_href() -> str:
    """How the root catalog links its logo: relative, so the tree stays portable."""
    return f"./{LOGO}"


def document_paths(cfg: dict | None = None) -> list[str]:
    """Every README/AGENTS path the published tree carries, root first.

    The one list `publish.py` uploads and the document-writing wave fills in,
    so neither composes these paths itself.
    """
    cfg = cfg or config()
    paths = [root_doc_path(doc) for doc in DOCUMENTS]
    for group in group_names(cfg):
        paths += [group_doc_path(group, doc) for doc in DOCUMENTS]
    for name in table_names(cfg):
        paths += [collection_doc_path(name, doc, cfg) for doc in DOCUMENTS]
    return paths


def document_source(published: str) -> str:
    """Where in the repository the document published at ``published`` is written.

    The same path for every level but the root, whose pair lives under
    ``ROOT_DOC_DIR``.
    """
    if published in DOCUMENTS:
        return root_doc_source(published)
    return published


def document_uploads(cfg: dict | None = None) -> list[tuple[str, str]]:
    """``(repository path, published path)`` for all 62 documents, root first.

    The one list `publish.py` uploads and `documents.py` writes, so neither
    composes these paths itself and the two cannot disagree about where the
    root's pair lives.
    """
    return [(document_source(p), p) for p in document_paths(cfg)]


def relations_path() -> Path:
    return REPO / "scripts" / "relations.json"


def read_relations() -> dict:
    path = relations_path()
    if not path.exists():
        raise SystemExit(f"missing relations file: {path}")
    return json.loads(path.read_text())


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
    ap.add_argument("--namespace", metavar="NAME", help="print the table's namespace")
    ap.add_argument("--table-id", metavar="NAME", help="print the table's iceberg:table_id")
    ap.add_argument("--catalog-base", metavar="GROUP", help="print the group's REST catalog base URL")
    ap.add_argument("--catalog-prefix", metavar="GROUP", help="print the group's REST catalog S3 prefix")
    ap.add_argument("--semantic-model", metavar="GROUP", help="print the group's semantic model URL")
    ap.add_argument("--group-names", action="store_true", help="print every group name")
    ap.add_argument("--group-tables", metavar="GROUP", help="print every table name in the group")
    ap.add_argument("--spatial-names", action="store_true", help="print every table name that carries geometry")
    ap.add_argument("--tiles", metavar="NAME:KIND", help="print the tiles path for NAME and KIND")
    args = ap.parse_args()

    if args.location:
        _print_each([table_location(args.location)])
    elif args.prefix:
        _print_each([table_prefix(args.prefix)])
    elif args.collection:
        _print_each([collection_path(args.collection)])
    elif args.names:
        _print_each(table_names())
    elif args.namespace:
        _print_each([namespace_of(args.namespace)])
    elif args.table_id:
        _print_each([table_id(args.table_id)])
    elif args.catalog_base:
        _print_each([catalog_base(args.catalog_base)])
    elif args.catalog_prefix:
        _print_each([catalog_prefix(args.catalog_prefix)])
    elif args.semantic_model:
        _print_each([semantic_model_url(args.semantic_model)])
    elif args.group_names:
        _print_each(group_names())
    elif args.group_tables:
        _print_each(tables_in_group(args.group_tables))
    elif args.spatial_names:
        _print_each(n for n in table_names() if is_spatial(n))
    elif args.tiles:
        name, _, kind = args.tiles.partition(":")
        _print_each([tiles_path(name, kind)])
    elif args.versioned_names:
        _print_each(n for n in table_names() if is_versioned(n))
    else:
        ap.error(
            "pass one of --location, --prefix, --collection, --names, --versioned-names, "
            "--namespace, --table-id, --catalog-base, --catalog-prefix, --semantic-model, "
            "--group-names, --group-tables, --spatial-names or --tiles"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
