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
from urllib.parse import urljoin
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import fastavro

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402

HERE = Path(__file__).resolve().parent.parent

ICEBERG_EXT = "https://schemas.portolan-sdi.org/incubating/iceberg/v1.1.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
PROJ_EXT = "https://stac-extensions.github.io/projection/v2.0.0/schema.json"
FILE_EXT = "https://stac-extensions.github.io/file/v2.1.0/schema.json"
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
    """Map a published URI recorded in the table back to its local file.

    The prefix comes from the table's own current ``metadata["location"]``,
    not from config, so this works both before and after the collection (and
    the table itself) have moved to their new published location.
    """
    _, metadata = current_metadata(table_dir)
    prefix = f"{metadata['location'].rstrip('/')}/"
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


def table_facts(name: str, entry: dict | None = None) -> dict:
    table_dir = layout.build_dir(name)
    metadata_name, metadata = current_metadata(table_dir)
    schema = next(s for s in metadata["schemas"] if s["schema-id"] == metadata["current-schema-id"])
    geoms = geometry_fields(schema)
    if not geoms:
        raise SystemExit(f"{name}: no geometry column in the current schema")
    geom = geoms[0]
    snapshot = next(s for s in metadata["snapshots"] if s["snapshot-id"] == metadata["current-snapshot-id"])

    # A live table's own temporal extent, read from the same manifest bounds.
    # The source collection's extent spans the whole archive (FIRMS starts in
    # 2000), which would be wildly wrong for a table holding a recent window.
    time_column = ((entry or {}).get("live") or {}).get("time_column")
    time_field = (
        next((f["id"] for f in schema["fields"] if f["name"] == time_column), None)
        if time_column
        else None
    )
    time_lo: int | None = None
    time_hi: int | None = None

    data_files, delete_files, bounds = [], 0, []
    for manifest in read_avro(local_path(table_dir, name, snapshot["manifest-list"])):
        for row in read_avro(local_path(table_dir, name, manifest["manifest_path"])):
            if row["status"] == 2:  # deleted
                continue
            data_file = row["data_file"]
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
            if time_field is not None and time_field in lower and time_field in upper:
                # An Iceberg timestamp bound is int64 microseconds since epoch.
                one = struct.unpack("<q", lower[time_field][:8])[0]
                two = struct.unpack("<q", upper[time_field][:8])[0]
                time_lo = one if time_lo is None else min(time_lo, one)
                time_hi = two if time_hi is None else max(time_hi, two)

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
        "time_extent": (
            [
                (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=v))
                .strftime("%Y-%m-%dT%H:%M:%SZ")
                for v in (time_lo, time_hi)
            ]
            if time_lo is not None and time_hi is not None
            else None
        ),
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
    path = layout.build_dir(name).parent / f"{name}.snapshots.json"
    if not path.exists():
        return [], ""
    doc = json.loads(path.read_text())
    lines = []
    for i, s in enumerate(doc["snapshots"], 1):
        line = f"{i}. `{s['snapshot_id']}` ({s['operation']}, {s['rows']:,} rows)"
        if s["description"]:
            line += f": {s['description']}"
        lines.append(line)
    return doc["snapshots"], "\n".join(lines)


def include_snapshot_section(versioned: bool, snapshot_text: str) -> bool:
    """The '**Snapshots, oldest first.**' section belongs only on a table with
    history: a single-snapshot table's sidecar exists too (every table has
    one), but listing its one snapshot is pointless noise."""
    return versioned and bool(snapshot_text)


def build_collection(entry: dict) -> tuple[dict, dict]:
    name = entry["name"]
    facts = table_facts(name, entry)
    expected_location = layout.table_location(name)
    if facts["metadata"].get("location", "").rstrip("/") != expected_location.rstrip("/"):
        print(
            f"::warning::{name}: local metadata location "
            f"{facts['metadata'].get('location')} != {expected_location} "
            "(the local files have not been relocated to this location yet)"
        )
    source_url = f"{layout.config()['source_root']}/{entry['source']}"
    source = fetch_json(source_url)
    metadata_url = f"{expected_location}/metadata/{facts['metadata_name']}"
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
    if include_snapshot_section(layout.is_versioned(name), snapshot_text):
        parts.append("**Snapshots, oldest first.**\n\n" + snapshot_text)
    if entry.get("outcome"):
        parts.append(f"**Browser outcome.** {entry['outcome']}")
    if entry.get("live"):
        # The line `scripts/append_live.py` replaces after every append. Seeded
        # here so the collection is complete before the first CI run.
        parts.append(
            f"**Live.** {n_snapshots} snapshots, {live_rows:,} rows, "
            f"newest detection {facts['time_extent'][1] if facts['time_extent'] else 'unknown'}, "
            "seeded (no append yet)."
        )

    collection = {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [ICEBERG_EXT, TABLE_EXT, PROJ_EXT],
        "id": name,
        "title": source.get("title", name),
        "description": "\n\n".join(parts),
        "keywords": [layout.group_of(name), layout.history_keyword(name), *entry["keywords"]],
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
            # A live table holds a recent window, not the source's whole
            # archive, so its own manifest time bounds are the honest extent.
            "temporal": (
                {"interval": [facts["time_extent"]]}
                if entry.get("live") and facts["time_extent"]
                else source["extent"]["temporal"]
            ),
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
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": layout.config()["groups"][layout.group_of(name)]["title"]},
            {"rel": "via", "href": source_url, "type": "application/json", "title": "The source collection this table was converted from"},
        ],
    }
    collection["assets"].update(source_visual_assets(entry, source, source_url))
    if any("file:size" in a for a in collection["assets"].values()):
        collection["stac_extensions"].append(FILE_EXT)
    for link in source.get("links", []):
        if link.get("rel") == "license" and link.get("href", "").startswith("http"):
            collection["links"].append(link)
    summary = {
        "name": name,
        "group": layout.group_of(name),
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


PMTILES_MEDIA_TYPE = "application/vnd.pmtiles"
STYLE_MEDIA_TYPE = "application/vnd.mapbox.style+json"


def source_visual_assets(entry: dict, source: dict, source_url: str) -> dict:
    """The source collection's PMTiles, styles and thumbnail, referenced in place.

    Nothing is copied. Each href is made absolute against the source
    collection, which also keeps the styles working: a Portolan style names
    its tiles relative to itself (`pmtiles://../x.pmtiles`).

    The tiles were cut from the source collection, not from this table, so
    where the two hold different rows `tiles_note` in tables.json says how.
    """
    note = entry.get("tiles_note")
    assets = {}
    for key, asset in source.get("assets", {}).items():
        media_type = asset.get("type", "")
        roles = asset.get("roles", [])
        if media_type not in (PMTILES_MEDIA_TYPE, STYLE_MEDIA_TYPE) and "thumbnail" not in roles:
            continue
        copied = dict(asset)
        copied["href"] = urljoin(source_url, asset["href"])
        if media_type == PMTILES_MEDIA_TYPE:
            copied["description"] = (
                "Vector tiles published with the source collection, referenced in place. "
                + (note or "They show the same features as this table.")
            )
        assets[key] = copied
    return assets


def write_json(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def live_summary(entry: dict, doc: dict) -> dict:
    """A TABLES.md row for a live table, read from its own committed collection.

    A live table grows in CI, where there is no local build to measure, and
    `scripts/append_live.py` owns its collection.json. The numbers that need
    the data files (file count, row groups, bytes) are therefore unavailable
    here and are left as None rather than guessed; rows and snapshots come
    from what the last append wrote.
    """
    snapshots = None
    for part in doc.get("description", "").split("\n\n"):
        if part.startswith("**Live.**"):
            try:
                snapshots = int(part.split()[1])
            except (IndexError, ValueError):
                pass
    return {
        "name": entry["name"],
        "group": layout.group_of(entry["name"]),
        "rows": doc.get("table:row_count", 0),
        "data_files": None,
        "row_groups": None,
        "table_bytes": None,
        "crs": doc.get("proj:code", "OGC:CRS84"),
        "geometry_types": ["Point"],
        "snapshots": snapshots,
        "keywords": entry["keywords"],
        "metadata_url": doc.get("iceberg:metadata_location", ""),
        "live": True,
    }


def relocate_live_collection(doc: dict, name: str) -> dict:
    """A moved copy of a live table's collection, touching only what the move changes.

    Everything the append job owns -- the description's ``**Live.**`` line,
    ``table:row_count``, ``extent`` and ``iceberg:current_snapshot_id`` -- is
    left exactly as committed. Only the location-derived fields and the
    parent link's group title move.
    """
    old_url = doc["iceberg:metadata_location"]
    basename = old_url.rsplit("/", 1)[-1]
    new_url = f"{layout.table_location(name)}/metadata/{basename}"
    group = layout.group_of(name)
    group_title = layout.config()["groups"][group]["title"]
    out = dict(doc)
    out["iceberg:metadata_location"] = new_url
    out["assets"] = {**doc["assets"], "iceberg": {**doc["assets"]["iceberg"], "href": new_url}}
    out["keywords"] = [group, layout.history_keyword(name), *layout.entry(name)["keywords"]]
    out["links"] = [
        {**link, "title": group_title} if link.get("rel") == "parent" else link
        for link in doc["links"]
    ]
    return out


def committed_collection(name: str) -> Path | None:
    """Where the table's collection.json sits in the working tree today.

    Checks the new, layout-derived path first, then falls back to wherever it
    might still be sitting from before a group regroup -- the old group
    folder the migration has not yet moved it out of.
    """
    current = HERE / layout.collection_path(name)
    if current.exists():
        return current
    skip = {"build", "scripts", "docs", "tests", "node_modules"}
    matches = [
        p
        for p in HERE.glob(f"*/{name}/collection.json")
        if p.relative_to(HERE).parts[0] not in skip
    ]
    if len(matches) > 1:
        found = ", ".join(str(p) for p in matches)
        raise SystemExit(f"{name}: collection.json found in more than one place: {found}")
    return matches[0] if matches else None


def main() -> None:
    only_built = "--only-built" in sys.argv
    seed_live = "--seed-live" in sys.argv
    summaries, children = [], {group: [] for group in layout.config()["groups"]}
    for entry in layout.config()["tables"]:
        name = entry["name"]
        group = layout.group_of(name)
        new_path = HERE / layout.collection_path(name)
        # A live table's collection.json is rewritten by every CI append (new
        # metadata location, snapshot id, row count, temporal end). Regenerating
        # it from a local build would silently roll those back, so the
        # committed document is only relocated (never rebuilt) and linked into
        # the catalog. `--seed-live` is the one-time bootstrap, run against
        # the freshly built seed.
        if entry.get("live") and not seed_live:
            old_path = committed_collection(name)
            if old_path is not None:
                doc = json.loads(old_path.read_text())
                moved = relocate_live_collection(doc, name)
                if new_path != old_path or moved != doc:
                    write_json(new_path, moved)
                    print(f"live {name}: collection relocated to {new_path.relative_to(HERE)}")
                else:
                    print(f"live {name}: collection left alone (the append workflow owns it)")
                children[group].append((name, moved["title"]))
                summaries.append(live_summary(entry, moved))
                continue
            raise SystemExit(
                f"{name}: live table has no committed collection; pass --seed-live to bootstrap one"
            )
        if not (layout.build_dir(name) / "metadata").exists():
            if only_built:
                print(f"skip {name}: not built")
                continue
            raise SystemExit(f"{name}: not built (pass --only-built to skip)")
        collection, summary = build_collection(entry)
        write_json(new_path, collection)
        children[group].append((name, collection["title"]))
        summaries.append(summary)
        print(f"ok   {name}: {summary['rows']:,} rows, {summary['data_files']} files, {summary['row_groups']} row groups")

        snapshots_list, _ = snapshot_lines(name)
        if snapshots_list:
            snap_entries = [{"snapshot_id": s["snapshot_id"], "rows": s["rows"]} for s in snapshots_list]
        else:
            snap_entries = [{"snapshot_id": collection["iceberg:current_snapshot_id"], "rows": summary["rows"]}]
        layout.update_expected(name, rows=summary["rows"], snapshots=snap_entries)

    root_links = [{"rel": "root", "href": "./catalog.json", "type": "application/json", "title": "Iceberg testbed"}]
    for group, info in layout.config()["groups"].items():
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
    for wild in layout.config().get("wild", []):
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
                "three coordinate reference systems, and three tables with snapshot histories, "
                "one of which a scheduled job appends a new snapshot to every day."
            ),
            "links": root_links,
        },
    )

    lines = [
        "| Table | Group | Rows | Data files | Row groups | Size | CRS | Geometry | Snapshots | What it tests |",
        "| ----- | ----- | ---: | ---------: | ---------: | ---: | --- | -------- | --------: | ------------- |",
    ]
    for s in summaries:
        # A live table has no local build to measure, so those cells are empty
        # rather than a stale or invented number.
        files = "—" if s["data_files"] is None else str(s["data_files"])
        groups = "—" if s["row_groups"] is None else str(s["row_groups"])
        size = "—" if s["table_bytes"] is None else mb(s["table_bytes"])
        snaps = "—" if s["snapshots"] is None else str(s["snapshots"])
        lines.append(
            f"| [`{s['name']}`]({s['group']}/{s['name']}/collection.json) | {s['group']} | {s['rows']:,} | {files} | "
            f"{groups} | {size} | {s['crs']} | {', '.join(s['geometry_types'])} | {snaps} | {', '.join(s['keywords'])} |"
        )
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    (HERE / "TABLES.md").write_text(
        f"# Tables\n\nMeasured from the tables as written, {stamp}. Rebuild with `scripts/build_catalog.py`.\n\n" + "\n".join(lines) + "\n"
    )
    write_json(HERE / "build" / "summary.json", summaries)


if __name__ == "__main__":
    main()
