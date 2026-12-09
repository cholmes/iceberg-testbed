#!/usr/bin/env python3
"""Render and verify a static Iceberg REST catalog tree for one group.

Answers the four read endpoints the Iceberg REST Catalog protocol needs for
a client to ``ATTACH`` with no credentials and no running service: config,
list namespaces, get namespace, list tables and load table. The whole tree
is a flat set of JSON response bodies, each stored once under
``_responses/`` and registered under its object key in ``keys.json`` --
three of those keys (``v1/namespaces``, ``v1/namespaces/<ns>`` and
``v1/namespaces/<ns>/tables``) are each an object AND a prefix, which object
storage allows and a POSIX filesystem does not.

``render`` writes the tree against a specific base URL. The guard in it
(a table's own ``metadata["location"]`` must equal
``layout.table_location(name, root=root)``) exists so a tree is never
published while one of its tables is sitting somewhere else, such as a
local rehearsal URL.

``build_catalog`` is imported inside ``render``, not at module scope, so
this module -- and ``scripts/publish.py``, which imports it -- stays
importable without ``duckdb`` or ``fastavro``.

    python scripts/static_catalog.py --render hydrography
    python scripts/static_catalog.py --verify hydrography
    python scripts/static_catalog.py --keys hydrography
"""

from __future__ import annotations

import argparse
import contextlib
import functools
import http.server
import json
import re
import shutil
import sys
import threading
from pathlib import Path
from urllib.parse import unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import range_server  # noqa: E402

KEYS_FILE = "keys.json"


def rehearsal_dir(group: str) -> Path:
    """Where a local rehearsal renders: beside the publishable tree, never into it.

    ``serve`` renders against ``http://127.0.0.1:<port>``, so its output
    must not land in the directory ``scripts/publish.py`` uploads from --
    one rehearsal there and the next ``--catalog`` upload would publish a
    tree full of localhost URLs. This is a local build path, composed here
    rather than in ``layout.py``, which only composes published paths.
    """
    build = layout.catalog_build_dir(group)
    return build.with_name(build.name + "-rehearsal")

ENDPOINTS: list[str] = [
    "GET /v1/{prefix}/namespaces",
    "GET /v1/{prefix}/namespaces/{namespace}",
    "GET /v1/{prefix}/namespaces/{namespace}/tables",
    "GET /v1/{prefix}/namespaces/{namespace}/tables/{table}",
]

REQUIRED_METADATA_KEYS: frozenset[str] = frozenset({
    "format-version",
    "table-uuid",
    "location",
    "last-updated-ms",
    "schemas",
    "current-schema-id",
    "partition-specs",
    "default-spec-id",
    "current-snapshot-id",
    "snapshots",
    "sort-orders",
    "default-sort-order-id",
})


# ------------------------------------------------------------------ responses
def config_response() -> dict:
    return {"defaults": {}, "overrides": {}, "endpoints": ENDPOINTS}


def list_namespaces_response(namespace: str) -> dict:
    return {"namespaces": [[namespace]]}


def get_namespace_response(namespace: str) -> dict:
    return {"namespace": [namespace], "properties": {}}


def list_tables_response(namespace: str, tables: list[str]) -> dict:
    return {"identifiers": [{"namespace": [namespace], "name": t} for t in tables]}


def load_table_response(metadata_location: str, metadata: dict) -> dict:
    return {"metadata-location": metadata_location, "metadata": metadata, "config": {}}


# ---------------------------------------------------------------------- keys
def _require_rest_catalog(group: str) -> None:
    """``SystemExit``, naming ``group``, unless it is flagged for a REST catalog."""
    layout.catalog_base(group)  # raises SystemExit(f"group {group!r} has no REST catalog")


def _table_keys(group: str, tables: list[str]) -> tuple[str, list[tuple[str, str, str]]]:
    """``(namespace, [(name, underscored, object key), ...])`` for ``tables``.

    The underscored name and the namespace both come from ``layout.table_id``,
    so this never re-derives the ``-`` -> ``_`` rule on its own. Every table
    in the group is checked against the same namespace -- not just the first
    one -- and a disagreement is a ``SystemExit`` naming the group.
    """
    if not tables:
        raise SystemExit(f"group {group!r} has no tables")
    namespace: str | None = None
    out = []
    for name in tables:
        ns, underscored = layout.table_id(name).split(".", 1)
        if namespace is None:
            namespace = ns
        elif ns != namespace:
            raise SystemExit(
                f"group {group!r} has tables in more than one namespace: "
                f"{namespace!r} and {ns!r} (from {name!r})"
            )
        out.append((name, underscored, f"v1/namespaces/{ns}/tables/{underscored}"))
    return namespace, out


def keys(group: str, tables: list[str] | None = None) -> list[str]:
    _require_rest_catalog(group)
    tables = layout.tables_in_group(group) if tables is None else tables
    if not tables:
        return []
    namespace, table_keys = _table_keys(group, tables)
    out = [
        "v1/config",
        "v1/namespaces",
        f"v1/namespaces/{namespace}",
        f"v1/namespaces/{namespace}/tables",
    ]
    out.extend(key for _, _, key in table_keys)
    return out


# -------------------------------------------------------------------- render
def render(
    group: str,
    *,
    dest: Path | None = None,
    root: str | None = None,
    tables: list[str] | None = None,
    tables_dir: Path | None = None,
) -> dict[str, str]:
    import build_catalog  # local: keeps duckdb/fastavro off this module's import path

    _require_rest_catalog(group)
    tables = layout.tables_in_group(group) if tables is None else tables
    tables_dir = Path(tables_dir) if tables_dir is not None else (layout.REPO / "build" / "tables")
    dest = Path(dest) if dest is not None else layout.catalog_build_dir(group)

    namespace, table_keys = _table_keys(group, tables)

    # Read every table's metadata BEFORE touching dest: a caller's tables_dir
    # may sit under dest (as the test fixtures' does), and dest is about to
    # be removed and recreated.
    table_bodies: list[tuple[str, dict]] = []
    for name, _underscored, key in table_keys:
        metadata_name, metadata = build_catalog.current_metadata(tables_dir / name)
        expected_location = layout.table_location(name, root=root)
        if metadata.get("location") != expected_location:
            raise SystemExit(
                f"{key}: metadata[\"location\"] is {metadata.get('location')!r}, "
                f"not {expected_location!r} -- is {name} relocated somewhere else?"
            )
        metadata_location = f"{expected_location}/metadata/{metadata_name}"
        table_bodies.append((key, load_table_response(metadata_location, metadata)))

    shutil.rmtree(dest, ignore_errors=True)
    (dest / "_responses").mkdir(parents=True)

    key_map: dict[str, str] = {}

    def put(key: str, body: dict) -> None:
        file_name = key.replace("/", "__") + ".json"
        rel = f"_responses/{file_name}"
        (dest / rel).write_text(json.dumps(body, indent=1))
        key_map[key] = rel

    put("v1/config", config_response())
    put("v1/namespaces", list_namespaces_response(namespace))
    put(f"v1/namespaces/{namespace}", get_namespace_response(namespace))
    put(
        f"v1/namespaces/{namespace}/tables",
        list_tables_response(namespace, [underscored for _, underscored, _ in table_keys]),
    )

    for key, body in table_bodies:
        put(key, body)

    (dest / KEYS_FILE).write_text(json.dumps(key_map, indent=1, sort_keys=True))
    return key_map


# -------------------------------------------------------------------- verify
def _under(value: object, prefix: str) -> bool:
    return isinstance(value, str) and (value == prefix or value.startswith(prefix + "/"))


def _check_urls(problems: list[str], where: str, value: object, root: str | None = None) -> None:
    """Flag a localhost or ``file://`` URL anywhere nested in a rendered body.

    With ``root`` ``None`` -- the published tree -- every such URL is a
    problem. With a ``root`` given, the tree was rendered for a local
    rehearsal against that root, so a URL under it is exactly what belongs
    there and is allowed; a localhost or ``file://`` URL pointing anywhere
    else is still caught.
    """
    if isinstance(value, str):
        if value.startswith("http://127.0.0.1") or value.startswith("file://"):
            if root is not None and _under(value, root):
                return
            problems.append(f"{where}: disallowed URL left in a rendered body -> {value}")
    elif isinstance(value, dict):
        for k, v in value.items():
            _check_urls(problems, f"{where}.{k}", v, root)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            _check_urls(problems, f"{where}[{i}]", v, root)


def _check_under_root(problems: list[str], where: str, value: object, expected_location: str) -> None:
    """Flag a URI-looking string, anywhere nested, that strays from ``expected_location``.

    Catches a stray ``metadata["snapshots"][i]["manifest-list"]`` (or any
    other nested reference) even when the body's own ``location`` and
    ``metadata-location`` are correct.
    """
    if isinstance(value, str):
        if "://" in value and not _under(value, expected_location):
            problems.append(f"{where}: {value!r} is not under {expected_location!r}")
    elif isinstance(value, dict):
        for k, v in value.items():
            _check_under_root(problems, f"{where}.{k}", v, expected_location)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            _check_under_root(problems, f"{where}[{i}]", v, expected_location)


def verify_tree(
    group: str,
    *,
    dest: Path | None = None,
    root: str | None = None,
    tables_dir: Path | None = None,
) -> list[str]:
    """Problems with the rendered tree under ``dest``, one line each.

    Besides the shape of each body, every load-table body is compared with
    the table it describes under ``tables_dir`` (defaulting as ``render``'s
    does): its ``metadata-location``, ``table-uuid`` and
    ``current-snapshot-id`` must be the ones the table on disk has now.
    Without that, a body rendered before its table was rebuilt verifies
    clean and then serves an old snapshot. A table with no directory under
    ``tables_dir`` is itself a problem: a tree cannot be verified against
    nothing.
    """
    import build_catalog  # local: keeps duckdb/fastavro off this module's import path

    _require_rest_catalog(group)
    dest = Path(dest) if dest is not None else layout.catalog_build_dir(group)
    tables_dir = Path(tables_dir) if tables_dir is not None else (layout.REPO / "build" / "tables")
    tables = layout.tables_in_group(group)
    if not tables:
        return []  # same guard as keys(): nothing to verify, nothing to crash on
    _namespace, table_keys = _table_keys(group, tables)
    expected_keys = keys(group, tables)
    load_table_keys = {key for _, _, key in table_keys}

    keys_path = dest / KEYS_FILE
    if not keys_path.is_file():
        return [f"missing {KEYS_FILE} under {dest}"]
    key_map = json.loads(keys_path.read_text())

    problems: list[str] = []
    bodies: dict[str, dict] = {}

    for key in expected_keys:
        rel = key_map.get(key)
        if rel is None:
            problems.append(f"{key}: no file was rendered for this key")
            continue
        path = dest / rel
        if not path.is_file():
            problems.append(f"{key}: file missing at {rel}")
            continue
        try:
            body = json.loads(path.read_text())
        except json.JSONDecodeError:
            problems.append(f"{key}: body is not valid JSON")
            continue
        if not isinstance(body, dict):
            problems.append(f"{key}: body is not a JSON object")
            continue
        bodies[key] = body
        _check_urls(problems, key, body, root)

    # Scan every OTHER body the tree carries too (not just the expected
    # keys), so a stray response is still checked for a disallowed URL.
    expected_key_set = set(expected_keys)
    for key, rel in key_map.items():
        if key in expected_key_set:
            continue  # already handled above
        path = dest / rel
        if not path.is_file():
            continue
        try:
            body = json.loads(path.read_text())
        except json.JSONDecodeError:
            continue
        _check_urls(problems, key, body, root)

    config_key = "v1/config"
    if config_key in bodies:
        body = bodies[config_key]
        if "defaults" not in body or "overrides" not in body:
            problems.append(f"{config_key}: missing defaults or overrides")
        elif "prefix" in (body.get("overrides") or {}):
            problems.append(f"{config_key}: overrides sets a prefix")

    for name, underscored, key in table_keys:  # ordered, not the load_table_keys set
        body = bodies.get(key)
        if body is None:
            continue  # already reported above as missing
        if "metadata" not in body:
            problems.append(f"{key}: load-table body is missing metadata")
            continue
        metadata = body["metadata"]
        for required in sorted(REQUIRED_METADATA_KEYS):
            if required not in metadata:
                problems.append(f"{key}: metadata is missing required key {required!r}")

        expected_location = layout.table_location(name, root=root)
        metadata_location = body.get("metadata-location")
        if not _under(metadata_location, expected_location):
            problems.append(
                f"{key}: metadata-location {metadata_location!r} is not under "
                f"{expected_location!r}"
            )
        location = metadata.get("location")
        if not _under(location, expected_location):
            problems.append(
                f"{key}: metadata[\"location\"] {location!r} is not under "
                f"{expected_location!r}"
            )
        _check_under_root(problems, f"{key}.metadata", metadata, expected_location)

        # The body against the table it describes: a body rendered before
        # the table was rebuilt is well-formed and wrong.
        table_dir = tables_dir / name
        if not (table_dir / "metadata").is_dir():
            problems.append(
                f"{key}: no table directory for {name} at {table_dir}, "
                f"so this body cannot be verified against it"
            )
        else:
            disk_name, disk = build_catalog.current_metadata(table_dir)
            disk_metadata_location = f"{expected_location}/metadata/{disk_name}"
            if metadata_location != disk_metadata_location:
                problems.append(
                    f"{key}: metadata-location {metadata_location!r} is not {name}'s "
                    f"current {disk_metadata_location!r} -- re-render the tree"
                )
            for field in ("table-uuid", "current-snapshot-id"):
                if metadata.get(field) != disk.get(field):
                    problems.append(
                        f"{key}: metadata[{field!r}] is {metadata.get(field)!r}, but {name} "
                        f"on disk has {disk.get(field)!r} -- re-render the tree"
                    )

        if "current-snapshot-id" in metadata and "snapshots" in metadata:
            snapshot_ids = {
                s.get("snapshot-id") for s in metadata["snapshots"] if isinstance(s, dict)
            }
            if metadata["current-snapshot-id"] not in snapshot_ids:
                problems.append(
                    f"{key}: current-snapshot-id {metadata['current-snapshot-id']!r} "
                    f"is not among this body's snapshots"
                )

    for key in key_map:
        parts = key.split("/")
        if len(parts) == 5 and parts[0] == "v1" and parts[1] == "namespaces" and parts[3] == "tables":
            if key not in load_table_keys:
                problems.append(f"{key}: load-table key for a table not in the group")

    return problems


# --------------------------------------------------------------------- serve
@contextlib.contextmanager
def serve(
    group: str,
    *,
    dest: Path | None = None,
    port: int | None = None,
    root: str | None = None,
    tables_dir: Path | None = None,
    tables: list[str] | None = None,
):
    port = port or range_server.free_port()
    base = f"http://127.0.0.1:{port}"
    root = root or base
    # Not layout.catalog_build_dir(group): that is what publish uploads from,
    # and this render stamps every URL with `base`. See rehearsal_dir.
    dest = Path(dest) if dest is not None else rehearsal_dir(group)
    tables_dir = Path(tables_dir) if tables_dir is not None else (layout.REPO / "build" / "tables")

    key_map = render(group, dest=dest, root=root, tables=tables, tables_dir=tables_dir)

    catalog_url = layout.catalog_base(group, root=base)
    catalog_prefix = catalog_url[len(base):].lstrip("/") + "/"
    table_re = re.compile(rf"^{re.escape(group)}/([^/]+)/table/(.+)$")
    access_log = dest / "_access.log"
    missing = dest / "__no_such_key__"

    def resolve(request_path: str) -> Path:
        clean = unquote(urlparse(request_path).path).lstrip("/")
        if clean.startswith(catalog_prefix):
            rel = key_map.get(clean[len(catalog_prefix):])
            if rel is not None:
                return dest / rel
        else:
            match = table_re.match(clean)
            if match:
                name, rest = match.groups()
                return tables_dir / name / rest
        return missing

    class Handler(range_server.RangeRequestHandler):
        def translate_path(self, path):
            return str(resolve(path))

        def log_request(self, code="-", size="-"):  # noqa: A002 - matches base signature
            headers = {
                k: v
                for k, v in self.headers.items()
                if k.lower() in ("range", "accept", "authorization", "user-agent", "host")
            }
            with access_log.open("a") as fh:
                fh.write(f"{self.command} {self.path} -> {code} {json.dumps(headers)}\n")

    # No `directory=` kwarg: `translate_path` is fully overridden below and
    # never consults `self.directory`, so passing one would be dead config.
    handler = functools.partial(Handler)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield base
    finally:
        server.shutdown()
        server.server_close()


# ----------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", metavar="GROUP", help="render the group's REST catalog tree")
    parser.add_argument("--verify", metavar="GROUP", help="verify an already-rendered tree")
    parser.add_argument("--keys", metavar="GROUP", help="print the object keys a render would produce")
    parser.add_argument("--root", help="base URL to render or verify against (default: the published root)")
    args = parser.parse_args(argv)

    if args.render:
        key_map = render(args.render, root=args.root)
        print(f"rendered {len(key_map)} keys into {layout.catalog_build_dir(args.render)}")
        return 0
    if args.verify:
        problems = verify_tree(args.verify, root=args.root)
        for problem in problems:
            print(problem)
        return 1 if problems else 0
    if args.keys:
        for key in keys(args.keys):
            print(key)
        return 0

    parser.error("pass one of --render, --verify or --keys")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
