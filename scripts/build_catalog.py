"""Build the STAC catalog for the Iceberg testbed.

Reads scripts/tables.json and the tables under build/tables/, and writes
catalog.json, one sub-catalog per group, one collection.json per table, and
TABLES.md (the facts table the README links to).

Every number in a collection is measured from the table as written: the
metadata.json, the Avro manifests and the Parquet footers of the data files.
Nothing is copied from the conversion logs.

    uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/build_catalog.py
"""

from __future__ import annotations

import glob
import json
import os
import re
import struct
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import fastavro

HERE = Path(__file__).resolve().parent.parent
CONFIG = json.loads((HERE / "scripts" / "tables.json").read_text())
ROOT = CONFIG["root"]
TABLES = HERE / "build" / "tables"

ICEBERG_EXT = "https://schemas.portolan-sdi.org/incubating/iceberg/v1.1.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
PROJ_EXT = "https://stac-extensions.github.io/projection/v2.0.0/schema.json"
ICEBERG_MEDIA_TYPE = "application/vnd.apache.iceberg+json"


def fetch_json(url: str) -> dict:
    cache = HERE / "build" / "cache" / url.replace("://", "_").replace("/", "_")
    if cache.exists():
        return json.loads(cache.read_text())
    with urllib.request.urlopen(url) as response:  # noqa: S310 - https URL from our own config
        body = response.read().decode()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(body)
    return json.loads(body)


def current_metadata(table_dir: Path) -> tuple[str, dict]:
    """The metadata.json the table's version hint names, else the newest one."""
    meta_dir = table_dir / "metadata"
    hint = meta_dir / "version-hint.text"
    candidates = []
    if hint.exists():
        value = hint.read_text().strip()
        candidates = [f"{value}.metadata.json", f"v{value}.metadata.json"]
    for name in candidates:
        if (meta_dir / name).exists():
            return name, json.loads((meta_dir / name).read_text())
    files = sorted(meta_dir.glob("*.metadata.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        raise SystemExit(f"{table_dir}: no metadata.json")
    return files[-1].name, json.loads(files[-1].read_text())


def local_path(table_dir: Path, name: str, uri: str) -> Path:
    """Map a published URI recorded in the table back to its local file."""
    prefix = f"{ROOT}/tables/{name}/"
    if not uri.startswith(prefix):
        raise SystemExit(f"{name}: {uri} is not under {prefix}")
    return table_dir / uri[len(prefix) :]


def type_name(iceberg_type) -> str:
    if isinstance(iceberg_type, dict):
        return iceberg_type.get("type", "struct")
    return iceberg_type


def geometry_fields(schema: dict) -> list[dict]:
    return [
        f
        for f in schema["fields"]
        if isinstance(f["type"], str) and f["type"].startswith(("geometry", "geography"))
    ]


def crs_of(geometry_type: str) -> str:
    """`geometry(EPSG:3566)` -> `EPSG:3566`; a bare `geometry` is OGC:CRS84."""
    if "(" not in geometry_type:
        return "OGC:CRS84"
    return geometry_type[geometry_type.index("(") + 1 : geometry_type.rindex(")")].split(",")[0].strip()


def read_avro(path: Path) -> list[dict]:
    with path.open("rb") as handle:
        return list(fastavro.reader(handle))


def table_facts(name: str) -> dict:
    table_dir = TABLES / name
    metadata_name, metadata = current_metadata(table_dir)
    schema = next(s for s in metadata["schemas"] if s["schema-id"] == metadata["current-schema-id"])
    geoms = geometry_fields(schema)
    if not geoms:
        raise SystemExit(f"{name}: no geometry column in the current schema")
    geom = geoms[0]
    snapshot = next(s for s in metadata["snapshots"] if s["snapshot-id"] == metadata["current-snapshot-id"])

    data_files, delete_files, bounds = [], 0, []
    for manifest in read_avro(local_path(table_dir, name, snapshot["manifest-list"])):
        for entry in read_avro(local_path(table_dir, name, manifest["manifest_path"])):
            if entry["status"] == 2:  # deleted
                continue
            data_file = entry["data_file"]
            if data_file["content"] != 0:
                delete_files += 1
                continue
            data_files.append(data_file)
            lower = {b["key"]: b["value"] for b in data_file["lower_bounds"] or []}
            upper = {b["key"]: b["value"] for b in data_file["upper_bounds"] or []}
            if geom["id"] in lower and geom["id"] in upper:
                lo = struct.unpack("<2d", lower[geom["id"]][:16])
                hi = struct.unpack("<2d", upper[geom["id"]][:16])
                bounds.append((lo[0], lo[1], hi[0], hi[1]))

    paths = [str(local_path(table_dir, name, f["file_path"])) for f in data_files]
    con = duckdb.connect()
    row_groups, codec, geo_types = con.execute(
        "select count(distinct (file_name, row_group_id)), any_value(compression),"
        " list_sort(list_distinct(flatten(list(geo_types)))) from parquet_metadata(?)"
        " where path_in_schema = ?",
        [paths, geom["name"]],
    ).fetchone()
    all_bytes = sum(p.stat().st_size for p in table_dir.rglob("*") if p.is_file())

    return {
        "metadata_name": metadata_name,
        "metadata": metadata,
        "schema": schema,
        "geometry": geom,
        "crs": crs_of(geom["type"]),
        "snapshot": snapshot,
        "rows": sum(f["record_count"] for f in data_files),
        "data_files": len(data_files),
        "delete_files": delete_files,
        "data_bytes": sum(f["file_size_in_bytes"] for f in data_files),
        "table_bytes": all_bytes,
        "row_groups": row_groups,
        "codec": codec,
        "geometry_types": geo_types or [],
        "files_with_bounds": len(bounds),
        "native_bounds": (
            [min(b[0] for b in bounds), min(b[1] for b in bounds), max(b[2] for b in bounds), max(b[3] for b in bounds)]
            if bounds
            else None
        ),
    }


def lonlat_bbox(name: str, facts: dict, source: dict) -> list[float]:
    """The table's bbox in longitude and latitude.

    A table in CRS84 or EPSG:4326 states it in its own manifest bounds. For a
    projected table the bounds are in the table's units, so the source
    collection's bbox (the same rows) is used instead.
    """
    if facts["crs"] in ("OGC:CRS84", "EPSG:4326") and facts["native_bounds"]:
        return [round(v, 6) for v in facts["native_bounds"]]
    return source["extent"]["spatial"]["bbox"][0]


def mb(n: int) -> str:
    return f"{n / 1e6:,.1f} MB" if n >= 1e5 else f"{n / 1e3:,.1f} kB"


def snapshot_lines(name: str) -> tuple[list[dict], str]:
    path = TABLES / f"{name}.snapshots.json"
    if not path.exists():
        return [], ""
    doc = json.loads(path.read_text())
    lines = []
    for i, s in enumerate(doc["snapshots"], 1):
        lines.append(f"{i}. `{s['snapshot_id']}` ({s['operation']}, {s['rows']:,} rows): {s['description']}")
    return doc["snapshots"], "\n".join(lines)


def build_collection(entry: dict) -> tuple[dict, dict]:
    name = entry["name"]
    facts = table_facts(name)
    source_url = f"{CONFIG['source_root']}/{entry['source']}"
    source = fetch_json(source_url)
    metadata_url = f"{ROOT}/tables/{name}/metadata/{facts['metadata_name']}"
    snapshots, snapshot_text = snapshot_lines(name)
    n_snapshots = len(facts["metadata"]["snapshots"])

    first_paragraph = source.get("description", "").strip().split("\n\n")[0]
    # A relative Markdown link pointed into the source catalog; here it leads nowhere.
    first_paragraph = re.sub(r"\[([^\]]+)\]\((?!https?://)[^)]+\)", r"\1", first_paragraph)
    # Deletion vectors remove rows without removing data files, so the live
    # count of a table with deletes is the snapshot history's, not the files'.
    live_rows = snapshots[-1]["rows"] if snapshots else facts["rows"]
    geometry_types = ", ".join(facts["geometry_types"]) or "not recorded"
    parts = [
        entry["tests"],
        f"**Source.** {source.get('title', entry['source'])}. {first_paragraph}"
        + (f" {entry['source_note']}" if entry.get("source_note") else ""),
        "**The table, as written.** "
        f"{live_rows:,} rows"
        + (f" ({facts['rows']:,} before deletes)" if live_rows != facts["rows"] else "")
        + f" in {facts['data_files']} data file{'s' if facts['data_files'] != 1 else ''} "
        f"({mb(facts['data_bytes'])}, {facts['row_groups']} row group{'s' if facts['row_groups'] != 1 else ''}, {facts['codec']}). "
        f"Geometry column `{facts['geometry']['name']}` of type `{facts['geometry']['type']}`, holding {geometry_types}. "
        f"{len(facts['schema']['fields'])} top-level columns. "
        f"{n_snapshots} snapshot{'s' if n_snapshots != 1 else ''}"
        + (f", {facts['delete_files']} delete file{'s' if facts['delete_files'] != 1 else ''} in the current one. " if facts["delete_files"] else ". ")
        + f"{facts['files_with_bounds']} of {facts['data_files']} data files carry geometry bounds in the manifest.",
    ]
    if snapshot_text:
        parts.append("**Snapshots, oldest first.**\n\n" + snapshot_text)
    if entry.get("outcome"):
        parts.append(f"**Browser outcome.** {entry['outcome']}")

    collection = {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [ICEBERG_EXT, TABLE_EXT, PROJ_EXT],
        "id": name,
        "title": source.get("title", name),
        "description": "\n\n".join(parts),
        "keywords": [entry["group"], *entry["keywords"]],
        "license": source.get("license", "other"),
        "providers": [
            *source.get("providers", []),
            {
                "name": "Iceberg testbed",
                "roles": ["processor"],
                "description": "Converted the published GeoParquet to an Apache Iceberg v3 table.",
                "url": "https://github.com/cholmes/iceberg-testbed",
            },
        ],
        "extent": {
            "spatial": {"bbox": [lonlat_bbox(name, facts, source)]},
            "temporal": source["extent"]["temporal"],
        },
        "proj:code": facts["crs"],
        "iceberg:catalog_type": "static",
        "iceberg:authorization_type": "none",
        "iceberg:table_id": f"testbed.{name.replace('-', '_')}",
        "iceberg:metadata_location": metadata_url,
        "iceberg:format_version": facts["metadata"]["format-version"],
        "iceberg:current_snapshot_id": str(facts["metadata"]["current-snapshot-id"]),
        "table:primary_geometry": facts["geometry"]["name"],
        "table:row_count": live_rows,
        "table:columns": [{"name": f["name"], "type": type_name(f["type"])} for f in facts["schema"]["fields"]],
        "assets": {
            "iceberg": {
                "href": metadata_url,
                "type": ICEBERG_MEDIA_TYPE,
                "title": f"Iceberg v{facts['metadata']['format-version']} table metadata",
                "roles": ["data", "metadata"],
            }
        },
        "links": [
            {"rel": "root", "href": "../../catalog.json", "type": "application/json", "title": "Iceberg testbed"},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": CONFIG["groups"][entry["group"]]["title"]},
            {"rel": "via", "href": source_url, "type": "application/json", "title": "The source collection this table was converted from"},
        ],
    }
    for link in source.get("links", []):
        if link.get("rel") == "license" and link.get("href", "").startswith("http"):
            collection["links"].append(link)
    summary = {
        "name": name,
        "group": entry["group"],
        "rows": live_rows,
        "data_files": facts["data_files"],
        "row_groups": facts["row_groups"],
        "table_bytes": facts["table_bytes"],
        "crs": facts["crs"],
        "geometry_types": facts["geometry_types"],
        "snapshots": n_snapshots,
        "keywords": entry["keywords"],
        "metadata_url": metadata_url,
    }
    return collection, summary


def write_json(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def main() -> None:
    only_built = "--only-built" in sys.argv
    summaries, children = [], {group: [] for group in CONFIG["groups"]}
    for entry in CONFIG["tables"]:
        if not (TABLES / entry["name"] / "metadata").exists():
            if only_built:
                print(f"skip {entry['name']}: not built")
                continue
            raise SystemExit(f"{entry['name']}: not built (pass --only-built to skip)")
        collection, summary = build_collection(entry)
        write_json(HERE / entry["group"] / entry["name"] / "collection.json", collection)
        children[entry["group"]].append((entry["name"], collection["title"]))
        summaries.append(summary)
        print(f"ok   {entry['name']}: {summary['rows']:,} rows, {summary['data_files']} files, {summary['row_groups']} row groups")

    root_links = [{"rel": "root", "href": "./catalog.json", "type": "application/json", "title": "Iceberg testbed"}]
    for group, info in CONFIG["groups"].items():
        if not children[group]:
            continue
        links = [
            {"rel": "root", "href": "../catalog.json", "type": "application/json", "title": "Iceberg testbed"},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": "Iceberg testbed"},
        ]
        links += [
            {"rel": "child", "href": f"./{name}/collection.json", "type": "application/json", "title": title}
            for name, title in children[group]
        ]
        write_json(
            HERE / group / "catalog.json",
            {
                "type": "Catalog",
                "stac_version": "1.1.0",
                "id": f"iceberg-testbed-{group}",
                "title": info["title"],
                "description": info["description"],
                "links": links,
            },
        )
        root_links.append({"rel": "child", "href": f"./{group}/catalog.json", "type": "application/json", "title": info["title"]})
    for wild in CONFIG.get("wild", []):
        root_links.append({"rel": "child", "href": wild["href"], "type": "application/json", "title": wild["title"]})

    total_rows = sum(s["rows"] for s in summaries)
    write_json(
        HERE / "catalog.json",
        {
            "type": "Catalog",
            "stac_version": "1.1.0",
            "id": "iceberg-testbed",
            "title": "Iceberg testbed",
            "description": (
                f"{len(summaries)} static Apache Iceberg v3 tables with native geometry columns, "
                f"{total_rows:,} rows in all, for testing Iceberg support in Portolan and in browser clients. "
                "Each table is real published data converted from GeoParquet, hosted on Source Cooperative "
                "and readable with no catalog server: a client needs only the metadata.json URL. "
                "The tables are chosen to differ: 87 rows to 58 million, points, lines and polygons, "
                "three coordinate reference systems, and two tables with snapshot histories."
            ),
            "links": root_links,
        },
    )

    lines = [
        "| Table | Group | Rows | Data files | Row groups | Size | CRS | Geometry | Snapshots | What it tests |",
        "| ----- | ----- | ---: | ---------: | ---------: | ---: | --- | -------- | --------: | ------------- |",
    ]
    for s in summaries:
        lines.append(
            f"| [`{s['name']}`]({s['group']}/{s['name']}/collection.json) | {s['group']} | {s['rows']:,} | {s['data_files']} | "
            f"{s['row_groups']} | {mb(s['table_bytes'])} | {s['crs']} | {', '.join(s['geometry_types'])} | {s['snapshots']} | {', '.join(s['keywords'])} |"
        )
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    (HERE / "TABLES.md").write_text(
        f"# Tables\n\nMeasured from the tables as written, {stamp}. Rebuild with `scripts/build_catalog.py`.\n\n" + "\n".join(lines) + "\n"
    )
    write_json(HERE / "build" / "summary.json", summaries)


if __name__ == "__main__":
    main()
