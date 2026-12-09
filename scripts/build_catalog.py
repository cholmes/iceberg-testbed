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
from functools import cache
from urllib.parse import urljoin
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import fastavro

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hydro_source  # noqa: E402
import layout  # noqa: E402
import relations  # noqa: E402

HERE = Path(__file__).resolve().parent.parent

ICEBERG_EXT = "https://schemas.portolan-sdi.org/incubating/iceberg/v1.1.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
PROJ_EXT = "https://stac-extensions.github.io/projection/v2.0.0/schema.json"
FILE_EXT = "https://stac-extensions.github.io/file/v2.1.0/schema.json"
OSI_EXT = "https://portolan-sdi.github.io/stac-osi-extension/v0.1.1/schema.json"
OSI_VERSION = "0.3.0.dev0"
ICEBERG_MEDIA_TYPE = "application/vnd.apache.iceberg+json"
SEMANTIC_MODEL_MEDIA_TYPE = "application/yaml"
PMTILES_MEDIA_TYPE = "application/vnd.pmtiles"
STYLE_MEDIA_TYPE = "application/vnd.mapbox.style+json"
THUMBNAIL_MEDIA_TYPE = "image/jpeg"

# The fallback license for a group whose tables have no source collection to
# inherit one from. The group's own `tables.json` entry is read first; this
# exists only so a group with neither fails by name rather than writing a
# collection with no license.
GROUP_LICENSE: dict[str, str] = {"hydrography": "public-domain"}

# A geographic CRS states its bounds in longitude and latitude, so the table's
# own manifest bounds are already a STAC bbox. EPSG:4269 (NAD83) is one, which
# is why the Iceberg spec's Hilbert frame for it is in degrees.
LONLAT_CRS = ("OGC:CRS84", "EPSG:4326", "EPSG:4269")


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
    # An attribute table has no geometry column: every geometry-derived fact
    # below comes back empty rather than raising.
    geom = geoms[0] if geoms else None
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
            if geom is not None and geom["id"] in lower and geom["id"] in upper:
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
    if geom is not None:
        row_groups, codec, geo_types = con.execute(
            "select count(distinct (file_name, row_group_id)), any_value(compression),"
            " list_sort(list_distinct(flatten(list(geo_types)))) from parquet_metadata(?)"
            " where path_in_schema = ?",
            [paths, geom["name"]],
        ).fetchone()
    else:
        # No geometry column to read `geo_types` from, so the same two file
        # facts are counted over every column instead.
        row_groups, codec = con.execute(
            "select count(distinct (file_name, row_group_id)), any_value(compression)"
            " from parquet_metadata(?)",
            [paths],
        ).fetchone()
        geo_types = []
    all_bytes = sum(p.stat().st_size for p in table_dir.rglob("*") if p.is_file())

    return {
        "metadata_name": metadata_name,
        "metadata": metadata,
        "schema": schema,
        "geometry": geom,
        "crs": crs_of(geom["type"]) if geom is not None else None,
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


def lonlat_bbox(name: str, facts: dict, source: dict | None = None) -> list[float]:
    """The table's bbox in longitude and latitude.

    A table in a geographic CRS (CRS84, EPSG:4326, EPSG:4269) states it in its
    own manifest bounds. For a projected table the bounds are in the table's
    units, so the source collection's bbox (the same rows) is used instead; a
    projected table with no source collection to fall back to is an error
    rather than a silent wrong answer, because `group_bbox` is built from this.
    """
    if facts["crs"] not in LONLAT_CRS:
        if source is None:
            raise SystemExit(
                f"{name}: CRS {facts['crs']} is not geographic and there is no source "
                "collection to take a longitude/latitude bbox from"
            )
        return source["extent"]["spatial"]["bbox"][0]
    if facts["native_bounds"]:
        return [round(v, 6) for v in facts["native_bounds"]]
    if source is not None:
        return source["extent"]["spatial"]["bbox"][0]
    raise SystemExit(
        f"{name}: CRS {facts['crs']} is geographic, but no data file carries geometry "
        "bounds in the manifest and there is no source collection to fall back to"
    )


@cache
def _group_bbox(group: str) -> tuple[float, ...]:
    boxes = [
        lonlat_bbox(name, table_facts(name, layout.entry(name)))
        for name in layout.tables_in_group(group)
        if layout.is_spatial(name)
    ]
    if not boxes:
        raise SystemExit(f"group {group!r} has no spatial table to take an extent from")
    return (
        round(min(b[0] for b in boxes), 6),
        round(min(b[1] for b in boxes), 6),
        round(max(b[2] for b in boxes), 6),
        round(max(b[3] for b in boxes), 6),
    )


def group_bbox(group: str) -> list[float]:
    """The union of the group's spatial tables' bboxes, rounded to six places.

    This is the extent a collection with no geometry states: STAC requires
    one, and the honest answer for an attribute table is the footprint of the
    tables it joins to. Measured once per group and handed out as a fresh list,
    so the four documents that state it cannot share one object.
    """
    return list(_group_bbox(group))


USGS_CITATION = (
    "Cite Moore and others, 2025, USGS Scientific Investigations Report 2025-5031, "
    "`https://doi.org/10.3133/sir20255031`; the data DOI is "
    "`https://doi.org/10.5066/P9WF0BQI`."
)

# Measured on the ten source geodatabases: `NHDFlowline` carries both an M
# measure and a (nominal, all-zero) Z in every unit; `NHDWaterbody` and
# `NHDArea` carry Z and no M. No other layer carries either, so no other
# collection claims anything was dropped.
SOURCE_HAS_MZ: dict[str, str] = {
    "nhd-flowline": "zm",
    "nhd-waterbody": "z",
    "nhd-area": "z",
}

# The source geometry column, as the geodatabase spells it: measured per
# layer, `SHAPE` on the two NHDPlus layers and `Shape` on the rest.
SOURCE_GEOMETRY_COLUMN: dict[str, str] = {
    "nhdplus-catchment": "SHAPE",
    "nhdplus-sink": "SHAPE",
}


def group_license(group: str) -> str:
    """The license every table in the group carries, from `tables.json` then `GROUP_LICENSE`."""
    license_id = layout.config()["groups"][group].get("license") or GROUP_LICENSE.get(group)
    if not license_id:
        raise SystemExit(
            f"group {group!r} has no license in tables.json and none in GROUP_LICENSE"
        )
    return license_id


def catalog_table(name: str) -> str:
    """The table's name inside its namespace, as a query against the catalog spells it."""
    return layout.table_id(name).split(".")[-1]


def table_title(name: str) -> str:
    """The collection title for a table with no source collection to take one from."""
    return layout.entry(name).get("title") or name


def invalid_geometry_count(name: str) -> tuple[int, int] | None:
    """``(invalid, rows)`` for the table's current snapshot, from its sidecar.

    Read from ``build/tables/<name>.snapshots.json``: the snapshot entry
    whose ``snapshot_id`` is the document's own ``current_snapshot_id``,
    then its ``invalid_geometries`` (how many geometries DuckDB 2.0.1's
    ``ST_IsValid`` rejects) and ``rows``.

    ``None`` -- say nothing -- when there is no sidecar, when it has no
    entry for the current snapshot, or when that entry's
    ``invalid_geometries`` is absent, ``null`` (a table with no geometry at
    all) or zero.
    """
    path = layout.build_dir(name).parent / f"{name}.snapshots.json"
    if not path.exists():
        return None
    doc = json.loads(path.read_text())
    current = str(doc.get("current_snapshot_id"))
    for snapshot in doc.get("snapshots", []):
        if str(snapshot.get("snapshot_id")) != current:
            continue
        invalid = snapshot.get("invalid_geometries")
        if not isinstance(invalid, int) or invalid <= 0:
            return None
        return invalid, snapshot.get("rows", 0)
    return None


def preparation_paragraph(name: str) -> str:
    """The `**Source and preparation.**` paragraph a hydrography collection carries.

    Every claim here is about what the build did to this one table: what was
    read, what was dropped and what was renamed.
    """
    entry = layout.entry(name)
    layer = entry["source_layer"]
    units = hydro_source.UNITS
    base_url = hydro_source.ZIP_URL.rsplit("/", 1)[0]
    casts = hydro_source.BIGINT_CASTS.get(name, ())

    sentences = [
        f"**Source and preparation.** USGS NHDPlus High Resolution for hydrologic "
        f"region 18 (California), layer `{layer}` of each HU4 file geodatabase "
        f"`NHDPLUS_H_<unit>_HU4_GDB.zip` for units {units[0]} to {units[-1]}, "
        f"downloaded from `{base_url}/`.",
        "Public domain, produced by the U.S. Geological Survey.",
        USGS_CITATION,
        "NHDPlus HR is frozen: USGS has published no update to it since February 2025.",
    ]
    if layout.is_spatial(name):
        sentences.append(
            "Coordinates are NAD83, EPSG:4269, as the source has them; nothing was reprojected."
        )

    mz = SOURCE_HAS_MZ.get(name)
    if mz == "zm":
        sentences.append(
            "Geometry is 2D. The source layer carries an M measure and a Z, and DuckDB 2.0.1 "
            "cannot write the M: an XYM or XYZM geometry copied to Parquet with the spatial "
            "extension loaded comes back as a plain `BLOB` that the GeoParquet `geo` metadata "
            "does not list as a geometry column at all, while the same geometry without M "
            "round-trips as `GEOMETRY`. Neither format is the obstacle: GeoParquet's WKB "
            "geometry encoding and Iceberg's own `geometry` type both allow an M coordinate. "
            "This writer is what loses it. "
            "The build therefore forced every layer to 2D with `ST_Force2D`, Z included (the Z "
            "values sampled were 0). The cost is linear referencing: M in NHD is the measure "
            "along the reach, so an event cannot be located by measure from this table."
        )
    elif mz == "z":
        sentences.append(
            "Geometry is 2D. The source layer carries a Z (the Z values sampled were 0), which "
            "DuckDB 2.0.1 does write, but `ST_Force2D` was applied to every layer so that every "
            "table in the group has the same dimensionality."
        )

    invalid = invalid_geometry_count(name)
    if invalid is not None:
        rejected, rows = invalid
        sentences.append(
            f"DuckDB 2.0.1's `ST_IsValid` rejects {rejected:,} of this table's {rows:,} "
            f"geometries; the source has them so and nothing was repaired, so a reader "
            f"that needs valid geometry should wrap the column in `ST_MakeValid`."
        )

    sentences.append("`OBJECTID` was dropped.")
    if casts:
        columns = ", ".join(f"`{c}`" for c in casts)
        verb = "was" if len(casts) == 1 else "were"
        sentences.append(
            f"The identifier column{'' if len(casts) == 1 else 's'} {columns} {verb} cast "
            "from DOUBLE to BIGINT, after checking on every row that no value differs from "
            "its own floor."
        )

    if layout.is_spatial(name):
        source_column = SOURCE_GEOMETRY_COLUMN.get(name, "Shape")
        sentences.append(
            f"The geometry column was renamed to `geometry` from the source's `{source_column}`."
        )

    if name.startswith("wbd-hu"):
        huc = f"HUC{name.removeprefix('wbd-hu')}"
        sentences.append(
            f"The ten geodatabases repeat boundary polygons across units, so one row per "
            f"`{huc}` code was kept: the copy with the latest `LoadDate`, tie-broken by vertex "
            "count and then by unit number."
        )
        sentences.append(
            "Codes that do not start with `18` belong to watersheds in neighbouring regions "
            "that reach across the region 18 boundary; they were kept rather than filtered out."
        )
    if name == "nhd-fcode":
        sentences.append(
            "This lookup is identical in all ten units, so one copy of it was kept."
        )
    if name == "wbd-hu12":
        sentences.append(
            "Its `NHDPlusID` matches almost nothing here: 15 of the 4,453 rows match a "
            "catchment and none match a flowline, so it is not a usable key; join on `HUC12`."
        )

    return " ".join(sentences)


def column_table(facts: dict, name: str) -> list[dict]:
    """`table:columns`, in schema order, with a description where there is one."""
    descriptions = (
        relations.column_descriptions(name)
        if layout.has_rest_catalog(layout.group_of(name))
        else {}
    )
    columns = []
    for field in facts["schema"]["fields"]:
        column = {"name": field["name"], "type": type_name(field["type"])}
        if field["name"] in descriptions:
            column["description"] = descriptions[field["name"]]
        columns.append(column)
    return columns


def relation_summary(name: str) -> tuple[list[dict], str]:
    """`related` links to the other tables, and the `**Relations.**` paragraph."""
    links = [
        {
            "rel": "related",
            "href": f"../{other}/collection.json",
            "type": "application/json",
            "title": table_title(other),
        }
        for other in relations.related_tables(name)
    ]

    bullets = []
    for relation in relations.relations_of(name):
        other = relation["to"] if relation["from"] == name else relation["from"]
        # Qualified with the catalog's own table names, so a bullet pastes
        # straight into a query against the attached catalog.
        pairs = ", ".join(
            f"{relations.column_sql(relation['from'], from_column, catalog_table(relation['from']))} = "
            f"{relations.column_sql(relation['to'], to_column, catalog_table(relation['to']))}"
            for from_column, to_column in zip(relation["from_columns"], relation["to_columns"])
        )
        # The left side of the join is always the relation's `from` table, so
        # the sentence says which table that is rather than leaving it to the
        # reader to work out.
        joins = (
            f"This table joins to `{other}`"
            if relation["from"] == name
            else f"`{other}` joins to this table"
        )
        where = relation.get("from_where")
        bullets.append(
            f"- {joins} ({relation['cardinality']}) on `{pairs}`"
            + (f", over the rows where `{where}`" if where else "")
            + f". {relation['description']}"
        )

    prose = (
        "**Relations.** Every count below was measured by joining the tables as written. The "
        "cardinality says how matched rows pair up, not coverage: where any row goes "
        "unmatched the bullet says how many. The join is written with the catalog's table "
        "names, so it can be pasted into a query against the attached catalog; a `WHERE` "
        "filter is quoted as it is declared, unqualified.\n" + "\n".join(bullets)
    )
    return links, prose


def no_geometry_paragraph(name: str) -> str:
    """The paragraph an attribute table carries in place of its geometry facts.

    Each join column is named with the table it reaches, so a reader cannot
    mistake the list for one composite key.
    """
    joins: list[str] = []
    for relation in relations.relations_of(name):
        side = "from_columns" if relation["from"] == name else "to_columns"
        other = relation["to"] if relation["from"] == name else relation["from"]
        for column in relation[side]:
            pair = f"`{column}` to `{other}`"
            if pair not in joins:
                joins.append(pair)
    joined = ", ".join(joins) or "the keys the relations below name"
    return (
        "**No geometry.** This table carries no geometry column, so the spatial extent stated "
        "here is the whole group's footprint rather than this table's. To put a row on a map, "
        f"join {joined}. The group's footprint reaches past hydrologic region 18 because "
        "`wbd-hu2` keeps the whole of the two neighbouring regions whose polygons touch it."
    )


def local_visual_assets(entry: dict) -> dict:
    """The tiles, style and thumbnail cut from this table, where they exist on disk.

    Unlike `source_visual_assets`, these were made from this table's own rows,
    so each `href` is relative to the collection. A file that is not in the
    working tree is simply absent: the PMTiles and thumbnails are published to
    the bucket but gitignored.

    Only a group whose tiles this repo cuts itself has any, so a stray local
    file under `standalone/` can never reach one of those 13 collections.
    """
    name = entry["name"]
    if not layout.has_rest_catalog(layout.group_of(name)):
        return {}
    specs = {
        f"{name}-tiles": ("pmtiles", PMTILES_MEDIA_TYPE, ["visual"]),
        "styles/default": ("style", STYLE_MEDIA_TYPE, ["style", "default"]),
        "thumbnail": ("thumbnail", THUMBNAIL_MEDIA_TYPE, ["thumbnail"]),
    }
    assets = {}
    for key, (kind, media_type, roles) in specs.items():
        path = layout.tiles_path(name, kind)
        if not (HERE / path).exists():
            continue
        asset = {
            "href": "./" + path.removeprefix(layout.collection_dir(name) + "/"),
            "type": media_type,
            "roles": roles,
        }
        if kind == "pmtiles":
            # One layer, named after the Parquet file `portolan add` cut it from.
            asset["pmtiles:layers"] = [name]
            asset["description"] = (
                "Vector tiles cut from this table's own rows with "
                "`portolan add --pmtiles` and tippecanoe."
            )
        assets[key] = asset
    return assets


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
    group = layout.group_of(name)
    group_config = layout.config()["groups"][group]
    facts = table_facts(name, entry)
    expected_location = layout.table_location(name)
    if facts["metadata"].get("location", "").rstrip("/") != expected_location.rstrip("/"):
        print(
            f"::warning::{name}: local metadata location "
            f"{facts['metadata'].get('location')} != {expected_location} "
            "(the local files have not been relocated to this location yet)"
        )
    # A hydrography table has no source collection: everything the `**Source.**`
    # paragraph, the title, the license, the providers and the temporal extent
    # would come from is in `tables.json` and in `preparation_paragraph`.
    source_url = f"{layout.config()['source_root']}/{entry['source']}" if entry.get("source") else None
    source = fetch_json(source_url) if source_url else None
    metadata_url = f"{expected_location}/metadata/{facts['metadata_name']}"
    snapshots, snapshot_text = snapshot_lines(name)
    n_snapshots = len(facts["metadata"]["snapshots"])

    # Deletion vectors remove rows without removing data files, so the live
    # count of a table with deletes is the snapshot history's, not the files'.
    live_rows = snapshots[-1]["rows"] if snapshots else facts["rows"]
    geometry_types = ", ".join(facts["geometry_types"]) or "not recorded"
    written = (
        "**The table, as written.** "
        f"{live_rows:,} rows"
        + (f" ({facts['rows']:,} before deletes)" if live_rows != facts["rows"] else "")
        + f" in {facts['data_files']} data file{'s' if facts['data_files'] != 1 else ''} "
        f"({mb(facts['data_bytes'])}, {facts['row_groups']} row group{'s' if facts['row_groups'] != 1 else ''}, {facts['codec']}). "
        + (
            f"Geometry column `{facts['geometry']['name']}` of type `{facts['geometry']['type']}`, holding {geometry_types}. "
            if facts["geometry"]
            else ""
        )
        # Said beside the column's type, where a reader meets it: without the
        # source collection's own note there is nowhere else for it to go.
        + (
            f"DuckDB 2.0.1 prints that type as `GEOMETRY('{facts['crs']}')` only with the "
            "spatial extension loaded; without it the printed type carries the whole PROJJSON. "
            if facts["geometry"] and source is None
            else ""
        )
        + f"{len(facts['schema']['fields'])} top-level columns. "
        f"{n_snapshots} snapshot{'s' if n_snapshots != 1 else ''}"
        + (f", {facts['delete_files']} delete file{'s' if facts['delete_files'] != 1 else ''} in the current one. " if facts["delete_files"] else ". ")
        + (
            f"{facts['files_with_bounds']} of {facts['data_files']} data files carry geometry bounds in the manifest."
            if facts["geometry"]
            else ""
        )
    ).rstrip()
    parts = [entry["tests"]]
    if source is not None:
        first_paragraph = source.get("description", "").strip().split("\n\n")[0]
        # A relative Markdown link pointed into the source catalog; here it leads nowhere.
        first_paragraph = re.sub(r"\[([^\]]+)\]\((?!https?://)[^)]+\)", r"\1", first_paragraph)
        parts.append(
            f"**Source.** {source.get('title', entry['source'])}. {first_paragraph}"
            + (f" {entry['source_note']}" if entry.get("source_note") else "")
        )
    else:
        parts.append(preparation_paragraph(name))
    parts.append(written)
    if not facts["geometry"]:
        parts.append(no_geometry_paragraph(name))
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
        "title": source.get("title", name) if source else table_title(name),
        "description": "\n\n".join(parts),
        "keywords": [layout.group_of(name), layout.history_keyword(name), *entry["keywords"]],
        "license": source.get("license", "other") if source else group_license(group),
        "providers": [
            *(source.get("providers", []) if source else group_config.get("providers", [])),
            {
                "name": "Iceberg testbed",
                "roles": ["processor"],
                "description": "Converted the published GeoParquet to an Apache Iceberg v3 table.",
                "url": "https://github.com/cholmes/iceberg-testbed",
            },
        ],
        "extent": {
            "spatial": {
                "bbox": [
                    lonlat_bbox(name, facts, source)
                    if facts["geometry"]
                    else group_bbox(group)
                ]
            },
            # A live table holds a recent window, not the source's whole
            # archive, so its own manifest time bounds are the honest extent.
            "temporal": (
                {"interval": [facts["time_extent"]]}
                if entry.get("live") and facts["time_extent"]
                else source["extent"]["temporal"] if source
                # NHDPlus HR's last release, open-ended: the data is frozen and
                # carries no per-feature date.
                else {"interval": [group_config["temporal"]]}
            ),
        },
        "proj:code": facts["crs"],
        "iceberg:catalog_type": "static",
        "iceberg:authorization_type": "none",
        "iceberg:table_id": layout.table_id(name),
        "iceberg:metadata_location": metadata_url,
        "iceberg:format_version": facts["metadata"]["format-version"],
        "iceberg:current_snapshot_id": str(facts["metadata"]["current-snapshot-id"]),
        "table:primary_geometry": facts["geometry"]["name"] if facts["geometry"] else None,
        "table:row_count": live_rows,
        "table:columns": column_table(facts, name),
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
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": group_config["title"]},
        ],
    }
    if not facts["geometry"]:
        del collection["proj:code"]
        del collection["table:primary_geometry"]
        # Nothing projection-shaped is left for a validator to check.
        collection["stac_extensions"].remove(PROJ_EXT)
    if source_url is not None:
        collection["links"].append(
            {"rel": "via", "href": source_url, "type": "application/json", "title": "The source collection this table was converted from"}
        )

    if layout.has_rest_catalog(group):
        # One `ATTACH` of the static tree reaches every table in the group, and
        # the semantic model is where its keys and joins are written down.
        model_url = layout.semantic_model_url(group)
        collection["stac_extensions"].append(OSI_EXT)
        collection["iceberg:catalog_uri"] = layout.catalog_base(group)
        collection["osi:version"] = OSI_VERSION
        collection["osi:semantic_model_href"] = model_url
        primary_key = relations.primary_key(name)
        if primary_key is not None:
            collection["table:primary_key"] = primary_key
        collection["assets"]["semantic-model"] = {
            "href": model_url,
            "type": SEMANTIC_MODEL_MEDIA_TYPE,
            "title": "Apache Ossie semantic model for the group",
            "roles": ["osi", "semantic-model"],
        }
        related_links, relation_prose = relation_summary(name)
        collection["links"].append(
            {
                "rel": "osi-semantic-model",
                "href": model_url,
                "type": SEMANTIC_MODEL_MEDIA_TYPE,
                "title": "Apache Ossie semantic model for the group",
            }
        )
        collection["links"].extend(related_links)
        collection["description"] += "\n\n" + relation_prose

    if source is not None:
        collection["assets"].update(source_visual_assets(entry, source, source_url))
    collection["assets"].update(local_visual_assets(entry))
    if f"{name}-tiles" in collection["assets"]:
        collection["links"].append(
            {
                "rel": "pmtiles",
                "href": collection["assets"][f"{name}-tiles"]["href"],
                "type": PMTILES_MEDIA_TYPE,
                "title": "Vector tiles cut from this table",
                "pmtiles:layers": collection["assets"][f"{name}-tiles"]["pmtiles:layers"],
            }
        )
    if any("file:size" in a for a in collection["assets"].values()):
        collection["stac_extensions"].append(FILE_EXT)
    for link in (source or {}).get("links", []):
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


def root_description(summaries: list[dict], children: dict[str, list]) -> str:
    """The root catalog's description: what is here, and how a client reads it.

    The two groups are read differently, so the description says so rather
    than claiming one access path for everything.
    """
    total_rows = sum(s["rows"] for s in summaries)
    row_counts = [s["rows"] for s in summaries] or [0]
    no_geometry = sum(1 for s in summaries if not layout.is_spatial(s["name"]))
    crs_count = len({s.get("crs") for s in summaries if s.get("crs")})
    versioned = sum(1 for s in summaries if layout.is_versioned(s["name"]))
    live = sum(1 for s in summaries if layout.entry(s["name"]).get("live"))
    return (
        f"{len(summaries)} static Apache Iceberg v3 tables, {total_rows:,} rows in all, "
        "for testing Iceberg support in Portolan and in browser clients. Each table is real "
        "published data, hosted on Source Cooperative, and none of them needs a catalog "
        f"server to read. The {len(children.get('standalone', []))} tables in `standalone` "
        "are unrelated to each "
        "other and each is read from its own `metadata.json` URL; there is no catalog over "
        f"them. The {len(children.get('hydrography', []))} tables in `hydrography` are "
        "NHDPlus HR tables that join to each other, so besides their own `metadata.json` URLs "
        "they are also reachable through a static Iceberg REST catalog at "
        f"`{layout.catalog_base('hydrography')}`: a tree of JSON files that answers the "
        "protocol's read endpoints, so one `ATTACH` with no credentials and no running "
        "service reaches all of them. Their keys and the joins between them are written down "
        "in an Apache Ossie semantic model that every collection in the group links to. The "
        f"tables are chosen to differ: {min(row_counts):,} rows to {max(row_counts):,}, points, "
        f"lines and polygons, {no_geometry} attribute tables with no geometry at all, "
        f"{crs_count} coordinate reference systems, and "
        + (
            f"{versioned} table with a snapshot history"
            if versioned == 1
            else f"{versioned} tables with snapshot histories"
        )
        + (
            f", {live} of which a scheduled job appends a new snapshot to every day."
            if live
            else "."
        )
    )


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
        if info.get("semantic_model"):
            # A STAC Catalog has no assets, so the model is a link here and an
            # asset on each collection.
            links.append(
                {
                    "rel": "osi-semantic-model",
                    "href": f"./{info['semantic_model']}",
                    "type": SEMANTIC_MODEL_MEDIA_TYPE,
                    "title": "Apache Ossie semantic model for the group",
                }
            )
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

    write_json(
        HERE / "catalog.json",
        {
            "type": "Catalog",
            "stac_version": "1.1.0",
            "id": "iceberg-testbed",
            "title": "Iceberg testbed",
            "description": root_description(summaries, children),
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
            f"{groups} | {size} | {s['crs'] or '—'} | {', '.join(s['geometry_types']) or '—'} | {snaps} | {', '.join(s['keywords'])} |"
        )
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    (HERE / "TABLES.md").write_text(
        f"# Tables\n\nMeasured from the tables as written, {stamp}. Rebuild with `scripts/build_catalog.py`.\n\n" + "\n".join(lines) + "\n"
    )
    write_json(HERE / "build" / "summary.json", summaries)


if __name__ == "__main__":
    main()
