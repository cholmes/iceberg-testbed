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
import hashlib
import json
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.request
from functools import cache
from urllib.parse import urljoin
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import fastavro

sys.path.insert(0, str(Path(__file__).resolve().parent))
import columns as column_descriptions  # noqa: E402
import hydro_source  # noqa: E402
import file_meta  # noqa: E402
from file_meta import local_file_meta, multihash, rfc3339  # noqa: E402
import layout  # noqa: E402
import relations  # noqa: E402
import thumbs  # noqa: E402
import visuals  # noqa: E402

HERE = Path(__file__).resolve().parent.parent

ICEBERG_EXT = "https://schemas.portolan-sdi.org/incubating/iceberg/v1.1.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
PROJ_EXT = "https://stac-extensions.github.io/projection/v2.0.0/schema.json"
FILE_EXT = "https://stac-extensions.github.io/file/v2.1.0/schema.json"
OSI_EXT = "https://portolan-sdi.github.io/stac-osi-extension/v0.1.1/schema.json"
# The Portolan profile this catalog conforms to. Declaring the versioned URI
# is the profile's one signal of specification version (PORTO-CORE-006/007),
# and every catalog and collection carries exactly one.
PORTOLAN_EXT = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
# Defines the `rel:"pmtiles"` link relation, so it is declared wherever one is
# written rather than only where a file:size happens to appear.
WEB_MAP_LINKS_EXT = "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json"
OSI_VERSION = "0.3.0.dev0"
ICEBERG_MEDIA_TYPE = "application/vnd.apache.iceberg+json"
SEMANTIC_MODEL_MEDIA_TYPE = "application/yaml"
PMTILES_MEDIA_TYPE = "application/vnd.pmtiles"
STYLE_MEDIA_TYPE = "application/vnd.mapbox.style+json"
THUMBNAIL_MEDIA_TYPE = "image/jpeg"
MARKDOWN_MEDIA_TYPE = "text/markdown"

# The project URLs live in `scripts/tables.json`, so the STAC links and the
# generated documents build them from one configuration.
REPO_URL = layout.repo_url()
ISSUES_URL = layout.issues_url()

# The one provider that hosts these files, and the only one this catalog adds.
# It is last in every collection's providers list and carries the only `host`
# role, which is what the profile requires (PORTO-CORE-047) and what makes the
# official-versus-mirror derivation come out as "mirror": the producer is
# always somebody else.
HOST_PROVIDER: dict = {
    "name": "Iceberg testbed",
    "roles": ["processor", "host"],
    "description": (
        "Converted the published data to an Apache Iceberg v3 table and hosts the tables, "
        "their metadata and this catalog on Source Cooperative. Reach the maintainers "
        "through the repository's issue tracker."
    ),
    "url": ISSUES_URL,
}

# How large a referenced file this build is willing to download in order to
# hash it. The styles and thumbnails of the source collections are a few
# kilobytes; their PMTiles run from 84 kB to 7 GB, and hashing those on every
# build would cost hours of transfer for a field the spec only recommends.
REMOTE_HASH_LIMIT = 16_000_000

# How long a cached measurement of a referenced file is trusted without
# re-asking the server, in seconds. Past this, `remote_file_meta` revalidates
# (one HEAD) before reusing it; within it, a rebuild costs no request, which
# is what keeps a build run twice in an hour -- and the test suite -- off the
# network. Six hours bounds how long a republished upstream file can keep its
# old size in this catalog, which with one publish a day at most means no
# published size is ever a day stale.
REMOTE_CACHE_TTL = 6 * 3600

# Every request this build makes carries this, in seconds. One server that
# accepts a connection and then says nothing would otherwise stall the whole
# build with no way out but Ctrl-C.
HTTP_TIMEOUT = 30

# The fallback license for a group whose tables have no source collection to
# inherit one from. The group's own `tables.json` entry is read first; this
# exists only so a group with neither fails by name rather than writing a
# collection with no license.
# "other" rather than an SPDX identifier: NHDPlus HR is a work of the U.S.
# Geological Survey, which states that its data is in the U.S. public domain,
# and no SPDX identifier says that -- CC0-1.0 is a waiver the publisher never
# applied. The profile's own answer for a licence with no SPDX id is "other"
# plus a `rel:"license"` link to the publisher's statement, which
# `groups.hydrography.license_page` in tables.json carries.
GROUP_LICENSE: dict[str, str] = {"hydrography": "other"}

# A geographic CRS states its bounds in longitude and latitude, so the table's
# own manifest bounds are already a STAC bbox. EPSG:4269 (NAD83) is one, which
# is why the Iceberg spec's Hilbert frame for it is in degrees.
LONLAT_CRS = ("OGC:CRS84", "EPSG:4326", "EPSG:4269")


def fetch_json(url: str) -> dict:
    cache = HERE / "build" / "cache" / url.replace("://", "_").replace("/", "_")
    if cache.exists():
        return json.loads(cache.read_text())
    with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT) as response:  # noqa: S310 - https URL from our own config
        body = response.read().decode()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(body)
    return json.loads(body)


def _remote_cache_path(url: str) -> Path:
    key = url.replace("://", "_").replace("/", "_")
    return HERE / "build" / "cache" / "remote" / f"{key}.json"


def _read_remote_cache(cache: Path) -> dict | None:
    """One cache entry as ``{"meta": ..., "validator": ...}``, or ``None``.

    An entry written before this file carried validators is a bare meta dict;
    it is read as an entry with no validator, which simply means the first
    build after the upgrade revalidates it.
    """
    if not cache.exists():
        return None
    try:
        entry = json.loads(cache.read_text())
    except ValueError:
        return None
    if not isinstance(entry, dict):
        return None
    if "meta" in entry:
        return entry
    return {"meta": entry, "validator": None, "measured": 0}


def _write_remote_cache(cache: Path, meta: dict, validator: str | None, measured: int) -> None:
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"meta": meta, "validator": validator, "measured": measured}))


def remote_file_meta(url: str) -> dict:
    """`file:size` (and `file:checksum` where affordable) of a file served over https.

    The size is the `Content-Length` the server reports for the href this
    catalog publishes, measured rather than copied from whatever the source
    collection claimed: a copied size is the one that goes stale (PTL-LIV-002).
    A file at or under `REMOTE_HASH_LIMIT` is downloaded and hashed as well;
    a larger one is sized only, because this catalog does not host those bytes.

    Cached under `build/cache/remote/`, like `fetch_json`'s source documents,
    but -- unlike a source document, which is a new URL when it changes -- a
    file's bytes change underneath an href that stays the same string. So the
    cache is a measurement plus the validator the server gave for the bytes
    measured (its `ETag`, or failing that its `Last-Modified`, or failing both
    its `Content-Length`), and an entry older than `REMOTE_CACHE_TTL` is
    re-asked: same validator, reuse the measurement and do not transfer the
    bytes again; different validator, measure the file again. One `HEAD` per
    referenced file per six hours is the price of never republishing a size
    the file no longer has.

    A measurement that cannot be made at all (no network, a refusing server)
    yields nothing and says so, rather than publishing a number nobody
    checked. A measurement that cannot be *re*checked keeps the cached value
    and says so, because output that silently shrinks when the network is
    unavailable is worse than output a day out of date.
    """
    cache = _remote_cache_path(url)
    entry = _read_remote_cache(cache)
    now = int(time.time())
    if entry is not None and now - int(entry.get("measured") or 0) < REMOTE_CACHE_TTL:
        return dict(entry["meta"])
    try:
        head = urllib.request.Request(url, method="HEAD")  # noqa: S310 - https URL from our own config
        with urllib.request.urlopen(head, timeout=HTTP_TIMEOUT) as response:  # noqa: S310
            headers = response.headers
            length = headers.get("Content-Length")
            validator = headers.get("ETag") or headers.get("Last-Modified") or length
        size = int(length) if length is not None else None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        if entry is not None:
            print(f"::warning::could not revalidate {url}: {exc}; keeping the cached measurement")
            return dict(entry["meta"])
        print(f"::warning::could not measure {url}: {exc}")
        return {}

    if entry is not None and validator is not None and entry.get("validator") == validator:
        # Still the same bytes: keep the measurement and restart its clock, so
        # the next build inside the window asks nothing.
        _write_remote_cache(cache, entry["meta"], validator, now)
        return dict(entry["meta"])

    meta: dict = {}
    if size is not None and size > 0:
        meta["file:size"] = size
    if size is not None and size <= REMOTE_HASH_LIMIT:
        try:
            digest = hashlib.sha256()
            with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT) as response:  # noqa: S310
                read = 0
                for chunk in iter(lambda: response.read(1 << 20), b""):
                    digest.update(chunk)
                    read += len(chunk)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            # The size is the server's own answer and stands; the checksum is
            # not cached, so the next build tries the transfer again.
            print(f"::warning::could not hash {url}: {exc}")
            return meta
        if read == size:
            meta["file:checksum"] = multihash(digest.digest())
    _write_remote_cache(cache, meta, validator, now)
    return meta


def document_links() -> list[dict]:
    """The `describedby` and `agents` links every catalog and collection carries.

    The same two relative hrefs at all 31 levels; `layout.document_paths()` is
    the matching list of files, so the publisher and the wave that writes the
    documents use one definition of where they live.
    """
    titles = {
        "README.md": "README: what this is, its licence and where it came from",
        "AGENTS.md": "AGENTS.md: the keys, the quirks and queries that run",
    }
    rels = {"README.md": "describedby", "AGENTS.md": "agents"}
    return [
        {
            "rel": rels[doc],
            "href": layout.doc_href(doc),
            "type": MARKDOWN_MEDIA_TYPE,
            "title": titles[doc],
        }
        for doc in layout.DOCUMENTS
    ]


def navigation_links(path: str) -> list[dict]:
    """The navigation links every catalog and collection carries.

    The profile's navigation contract asks for four targets on every object:
    this object in a data browser, the repository that maintains the
    metadata, that repository's issue tracker, and the page a reader visits
    for the hosted catalog. `vcs` and `issues` are already on the root, so
    these two complete the set at every level. `path` is the object's path
    under the published root, `""` for the root catalog itself.
    """
    json_url = layout.published_json_url(path)
    return [
        {
            "rel": "alternate",
            "href": layout.browser_url(json_url),
            "type": "text/html",
            "title": "Open in the Portolan data browser",
        },
        {
            "rel": "about",
            "href": layout.hosting_page(),
            "type": "text/html",
            "title": "This catalog on Source Cooperative",
        },
    ]


def provider_list(upstream: list[dict]) -> list[dict]:
    """The upstream providers, then this catalog's host provider, last.

    Every `host` role is stripped from the upstream list, because this catalog
    hosts the files it publishes and the profile allows exactly one host,
    listed last. An upstream provider whose only role was `host` therefore
    drops out entirely: it hosts the source collection, not these tables.
    """
    out = []
    for provider in upstream:
        roles = [role for role in provider.get("roles", []) if role != "host"]
        if not roles:
            continue
        out.append({**provider, "roles": roles})
    out.append(dict(HOST_PROVIDER))
    return out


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


#: The Iceberg primitive types that carry a time, and so can be compared with
#: a collection's declared temporal extent.
TIME_TYPES = ("date", "timestamp", "timestamptz")

#: Columns whose values are when the record was maintained rather than when
#: the data was observed, so the declared extent is not expected to contain
#: them. Each needs a reason, in `record_time_columns` in tables.json.
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def time_micros(raw: bytes, kind: str) -> int:
    """One Iceberg single-value bound, as microseconds since the epoch.

    A `date` bound is a 4-byte day count and a `timestamp`/`timestamptz` bound
    is an 8-byte microsecond count, both little-endian and both signed. Mixing
    the two up reads a date in 1970 as a timestamp 50,000 years out, so the
    field's declared type picks the width.
    """
    if kind == "date":
        return struct.unpack("<i", raw[:4])[0] * 86_400_000_000
    return struct.unpack("<q", raw[:8])[0]


def micros_rfc3339(value: int) -> str:
    return (EPOCH + timedelta(microseconds=value)).strftime("%Y-%m-%dT%H:%M:%SZ")


def table_facts(name: str, entry: dict | None = None) -> dict:
    table_dir = layout.build_dir(name)
    metadata_name, metadata = current_metadata(table_dir)
    schema = next(s for s in metadata["schemas"] if s["schema-id"] == metadata["current-schema-id"])
    geoms = geometry_fields(schema)
    # An attribute table has no geometry column: every geometry-derived fact
    # below comes back empty rather than raising.
    geom = geoms[0] if geoms else None
    snapshot = next(s for s in metadata["snapshots"] if s["snapshot-id"] == metadata["current-snapshot-id"])

    # The table's own temporal extent, read from the same manifest bounds.
    # The source collection's extent spans the whole archive (FIRMS starts in
    # 2000), which is wildly wrong for a table holding one year of it, so a
    # table that carries the time its rows describe names that column as
    # `time_column` in tables.json and the extent is measured rather than
    # inherited. A live table names it under `live`, where the append job
    # reads it too.
    time_column = (entry or {}).get("time_column") or ((entry or {}).get("live") or {}).get("time_column")
    # Every date or timestamp column, so `temporal_extent_holds()` can check
    # the declared interval against each of them rather than against one.
    time_fields = {
        f["id"]: (f["name"], f["type"])
        for f in schema["fields"]
        if f["type"] in TIME_TYPES
    }
    time_field = next((i for i, (n, _) in time_fields.items() if n == time_column), None)
    if time_column and time_field is None:
        raise SystemExit(
            f"{name}: tables.json names time_column {time_column!r}, which is not a "
            f"date or timestamp column of the table (it has {sorted(n for n, _ in time_fields.values())})"
        )
    time_lo: int | None = None
    time_hi: int | None = None
    measured: dict[str, list[int]] = {}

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
            for field_id, (column, kind) in time_fields.items():
                if field_id not in lower or field_id not in upper:
                    # A column added by a later schema has no bound in the
                    # files written before it existed.
                    continue
                one = time_micros(lower[field_id], kind)
                two = time_micros(upper[field_id], kind)
                was = measured.get(column)
                measured[column] = (
                    [one, two] if was is None else [min(was[0], one), max(was[1], two)]
                )
                if field_id == time_field:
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
            [micros_rfc3339(v) for v in (time_lo, time_hi)]
            if time_lo is not None and time_hi is not None
            else None
        ),
        "time_columns": {c: [micros_rfc3339(v) for v in pair] for c, pair in sorted(measured.items())},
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


def table_title(name: str, source: dict | None = None) -> str:
    """The collection's title.

    A `title` on the table's own `tables.json` entry wins: it is this
    catalog's statement about what the table holds, and for a table that is
    one partition, one year or one region of its source collection the
    source's own title is the wrong one -- two collections converted from the
    same source would otherwise carry the same title and be impossible to
    tell apart in a listing. Failing that, the source collection's title, and
    failing that (the hydrography group, which has no source collection) the
    name.
    """
    own = layout.entry(name).get("title")
    if own:
        return own
    if source is not None:
        return source.get("title", name)
    return name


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
    """`table:columns`, in schema order, every entry described and sourced.

    The descriptions come from `scripts/columns.json` through
    `scripts/columns.py`, which carries the publisher's page each one was
    read from. A column with no entry there is a `SystemExit` rather than an
    undescribed column: a published schema a reader cannot interpret is the
    defect this file exists to prevent.
    """
    return describe_columns(
        name,
        [{"name": f["name"], "type": type_name(f["type"])} for f in facts["schema"]["fields"]],
    )


def describe_columns(name: str, columns: list[dict]) -> list[dict]:
    """The same `table:columns` entries with a description on each.

    Shared with `relocate_live_collection()`, whose columns come from the
    committed document rather than from a local build, so the live table's
    schema is described from the same file as the other 27.
    """
    described = column_descriptions.table(name)
    out, missing = [], []
    for column in columns:
        text = column_descriptions.description(name, column["name"])
        if text is None:
            missing.append(column["name"])
            out.append(dict(column))
            continue
        out.append({**column, "description": text})
    if missing:
        raise SystemExit(
            f"{name}: no description for {', '.join(missing)} -- "
            f"add them to scripts/columns.json (it describes {len(described)} columns here)"
        )
    return out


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


def local_visual_assets(entry: dict, source: dict | None = None) -> dict:
    """The tiles, style and thumbnail cut from this table, where they exist on disk.

    Unlike `source_visual_assets`, these were made from this table's own rows,
    so each `href` is relative to the collection -- and every size and
    checksum below is measured from the file this repository publishes, which
    is the whole point: a number about our own bytes cannot go stale when
    somebody else republishes theirs.

    A file that is not in the working tree is simply absent: the PMTiles and
    thumbnails are published to the bucket but gitignored.

    Only a collection `layout.has_own_visuals()` names has any, so a stray
    local file under a borrowing collection's directory can never reach it.
    """
    name = entry["name"]
    title = table_title(name, source)
    if not layout.has_own_visuals(name):
        return {}
    specs = {
        f"{name}-tiles": ("pmtiles", PMTILES_MEDIA_TYPE, ["visual"]),
        "styles/default": ("style", STYLE_MEDIA_TYPE, ["style", "default"]),
        "thumbnail": ("thumbnail", THUMBNAIL_MEDIA_TYPE, ["thumbnail"]),
    }
    # One title and description per kind, so no asset is published nameless.
    # Built per kind as the loop reaches a file that exists, and every
    # sentence about the style or the tiles comes from the spec module that
    # wrote them, so no description can outlive what it describes.
    plan = visuals.tiling(name)
    frame = visuals.framing(name)

    def said(kind: str) -> tuple[str, str]:
        if kind == "pmtiles":
            tool = (
                "`portolan add --pmtiles`, which drives tippecanoe"
                if visuals.module_of(name).CUTTER == "portolan"
                else "tippecanoe"
            )
            # What the archive holds, where that is not simply every row:
            # a reader comparing the tiles with the table has to be told.
            # "Cut from", not "holds": tippecanoe thins by density at the
            # zooms where features overlap, so the archive is not a row
            # count. A plan that tiles only some of the rows says so.
            holds = plan.get("holds", "It is cut from every row of the table.")
            minzoom, maxzoom = visuals.tile_zoom(name)
            return (
                f"{title}: vector tiles",
                f"Vector tiles cut from this table's own rows with {tool}, "
                f"zoom {minzoom} to {maxzoom}. {holds}",
            )
        if kind == "style":
            # The legend in words, from the one module that writes the style,
            # so the description cannot describe colours the style stopped
            # using.
            return (f"{visuals.style_name(name)} ({title})", visuals.legend(name))
        where = f" Framed on {frame['where']}." if frame.get("where") else ""
        return (
            f"{title}: thumbnail",
            "A still of the default style over this table's own tiles, framed 3:2 "
            f"over a pale street basemap (Esri World Light Gray -- {thumbs.BASEMAP_CREDIT}; "
            "`https://www.esri.com/en-us/legal/terms/data-attributions`)."
            + where,
        )

    assets = {}
    for key, (kind, media_type, roles) in specs.items():
        path = layout.tiles_path(name, kind)
        if not (HERE / path).exists():
            continue
        asset = {
            "href": "./" + path.removeprefix(layout.collection_dir(name) + "/"),
            "type": media_type,
            "roles": roles,
            "title": said(kind)[0],
            "description": said(kind)[1],
        }
        if kind == "pmtiles":
            # One layer, named after the Parquet file `portolan add` cut it from.
            asset["pmtiles:layers"] = [name]
        # Measured from the file this repository holds, which is the file it
        # publishes, so the declared size is the size the href serves.
        asset.update(local_file_meta(HERE / path))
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
        "stac_extensions": [PORTOLAN_EXT, ICEBERG_EXT, TABLE_EXT, PROJ_EXT],
        "id": name,
        "title": table_title(name, source),
        "description": "\n\n".join(parts),
        "keywords": [layout.group_of(name), layout.history_keyword(name), *entry["keywords"]],
        "license": source.get("license", "other") if source else group_license(group),
        # The table's own current snapshot time: what this copy of the data is
        # as of, and a value a rebuild that changes nothing cannot churn.
        "updated": rfc3339(facts["snapshot"]["timestamp-ms"]),
        "providers": provider_list(
            source.get("providers", []) if source else group_config.get("providers", [])
        ),
        "extent": {
            "spatial": {
                "bbox": [
                    lonlat_bbox(name, facts, source)
                    if facts["geometry"]
                    else group_bbox(group)
                ]
            },
            # A table that holds a window of its source's archive, or one that
            # grows, states the window: the source collection's extent covers
            # everything the source ever published. Its own manifest time
            # bounds are the honest answer, and `temporal_extent_holds()`
            # checks every other collection's declared extent against the
            # table's time columns rather than trusting the source.
            "temporal": (
                {"interval": [facts["time_extent"]]}
                if facts["time_extent"]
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
                "description": (
                    "The table's current metadata.json: its schema, its snapshot history and "
                    "the manifest list a reader follows to the data files. Hand it to DuckDB's "
                    "`iceberg_scan()` or PyIceberg's `StaticTable` to read the table with no "
                    "catalog server."
                ),
                "roles": ["data", "metadata"],
                # Measured on the local metadata.json, the same bytes this
                # build publishes.
                **local_file_meta(layout.build_dir(name) / "metadata" / facts["metadata_name"]),
            }
        },
        "links": [
            {"rel": "root", "href": "../../catalog.json", "type": "application/json", "title": "Iceberg testbed"},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": group_config["title"]},
            *document_links(),
            *navigation_links(layout.collection_path(name)),
        ],
    }
    if not facts["geometry"]:
        del collection["proj:code"]
        del collection["table:primary_geometry"]
        # Nothing projection-shaped is left for a validator to check.
        collection["stac_extensions"].remove(PROJ_EXT)
    collection["links"].extend(provenance_links(entry, group_config, source, source_url))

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
            "description": (
                "One YAML document for the whole group: every table's keys and every join "
                "between them, measured against the tables as written. The same file is "
                "linked from each collection in the group."
            ),
            "roles": ["osi", "semantic-model"],
            **local_file_meta(HERE / layout.semantic_model_path(group)),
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

    if source is not None and not layout.has_own_visuals(name):
        # Borrowed visuals, referenced in place. A collection whose own tiles
        # this catalog cuts takes none of them: two tilesets of the same
        # table would leave a reader to guess which one is the data, and the
        # borrowed one is the one whose bytes somebody else republishes.
        collection["assets"].update(source_visual_assets(entry, source, source_url))
    collection["assets"].update(local_visual_assets(entry, source))
    collection["links"].extend(pmtiles_links(collection))
    if any(link["rel"] == "pmtiles" for link in collection["links"]):
        # The extension that defines the rel, declared wherever the rel is used.
        collection["stac_extensions"].append(WEB_MAP_LINKS_EXT)
    if any("file:size" in a for a in collection["assets"].values()):
        collection["stac_extensions"].append(FILE_EXT)
    collection["links"].extend(license_links(collection, group_config, source, source_url, entry))
    temporal_extent_holds(name, collection, facts)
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
        "updated": collection["updated"],
    }
    return collection, summary


def _with_source_description(said_here: str, asset: dict) -> str:
    """What this build says about a referenced file, then what the source said.

    The source's own description is the only sentence that says what the file
    shows, so it is kept rather than replaced; this build's sentence comes
    first because `tiles_note` refers back to it.
    """
    theirs = (asset.get("description") or "").strip()
    return f"{said_here} {theirs}" if theirs else said_here


def _is_visual_asset(asset: dict) -> bool:
    """Is this asset a tileset, a style or a thumbnail?

    The one test for "a picture of the data", used both to pick the assets
    worth borrowing from a source collection and to clear the ones a live
    collection carried before this build.
    """
    return (
        asset.get("type") in (PMTILES_MEDIA_TYPE, STYLE_MEDIA_TYPE)
        or "thumbnail" in (asset.get("roles") or [])
    )


def source_visual_assets(entry: dict, source: dict, source_url: str) -> dict:
    """The source collection's PMTiles, styles and thumbnail, referenced in place.

    Nothing is copied. Each href is made absolute against the source
    collection, which also keeps the styles working: a Portolan style names
    its tiles relative to itself (`pmtiles://../x.pmtiles`).

    The tiles were cut from the source collection, not from this table, and
    nobody has measured the two against each other: the default sentence
    below says only what is known -- that the picture is the source
    publisher's own rendering of the dataset this table was converted from.
    `tiles_note` in tables.json is here for a measured difference small
    enough to state in a sentence; `gem-oil-ngl-pipelines` uses one today,
    because its table carries rows with no geometry that the borrowed tiles
    cannot show. A difference big enough that the picture is of other data is
    not a note -- the six collections that had one were given `own_visuals`
    and tiles cut from their own rows instead.

    Nothing about the file's own bytes is copied either: `file:size` and
    `file:checksum` are re-measured against the rewritten href, because a
    copied size is the one that goes stale when the source republishes
    (PTL-LIV-002). Anything the source left unsaid -- a nameless thumbnail,
    a style with no description -- is said here.
    """
    note = entry.get("tiles_note")
    title = source.get("title", entry["name"])
    assets = {}
    for key, asset in source.get("assets", {}).items():
        media_type = asset.get("type", "")
        roles = list(asset.get("roles", []))
        if not _is_visual_asset(asset):
            continue
        copied = dict(asset)
        copied["href"] = urljoin(source_url, asset["href"])
        # The projection extension dropped `proj:epsg` at v2.0.0; an asset
        # copied with it fails the schema this collection declares.
        epsg = copied.pop("proj:epsg", None)
        if epsg is not None and "proj:code" not in copied:
            copied["proj:code"] = f"EPSG:{epsg}"
        if media_type == PMTILES_MEDIA_TYPE:
            # A PMTiles asset carries the `visual` role; some source
            # collections typed theirs as data only.
            if "visual" not in roles:
                roles = ["visual", *roles]
                copied["roles"] = roles
            copied.setdefault("title", f"{title}: vector tiles")
            copied["description"] = _with_source_description(
                "Vector tiles published with the source collection, referenced in place. "
                + (
                    note
                    or "They are the source publisher's own rendering of the "
                    "dataset this table was converted from, hosted in the "
                    "publisher's catalog, not cut from this table."
                ),
                asset,
            )
            # The layers a client should show, from the source's own
            # `rel:"pmtiles"` link when the asset itself does not say.
            if not copied.get("pmtiles:layers"):
                layers = _source_pmtiles_layers(source, source_url, copied["href"])
                if layers:
                    copied["pmtiles:layers"] = layers
        if "thumbnail" in roles:
            copied.setdefault("title", f"{title}: thumbnail")
            # `tiles_note` is written about the tiles, so it says "They"; a
            # thumbnail is one picture, and needs the sentence before it to be
            # about the tiles for that to parse.
            copied["description"] = _with_source_description(
                "Thumbnail published with the source collection, referenced in place. "
                + (
                    f"It is published beside that collection's own vector tiles. {note}"
                    if note
                    else "It is the source publisher's own rendering of the "
                    "dataset this table was converted from, hosted in the "
                    "publisher's catalog, not cut from this table."
                ),
                asset,
            )
        if "style" in roles:
            copied.setdefault("title", f"{title}: map style")
            copied.setdefault(
                "description",
                "A MapLibre GL style published with the source collection, referenced "
                "in place; it draws the source collection's tiles.",
            )
        copied.pop("file:size", None)
        copied.pop("file:checksum", None)
        copied.update(remote_file_meta(copied["href"]))
        assets[key] = copied
    return assets


def pmtiles_links(collection: dict) -> list[dict]:
    """One `rel:"pmtiles"` link per PMTiles asset, however the asset is keyed.

    web-map-links is how a client learns which tile archives to draw and which
    layers to show; the asset alone does not register them (PTL-VIZ-003). The
    layer list comes from the asset, which is the only place that knows it.
    """
    links = []
    for key, asset in collection["assets"].items():
        if asset.get("type") != PMTILES_MEDIA_TYPE:
            continue
        layers = asset.get("pmtiles:layers")
        if not layers:
            raise SystemExit(
                f"{collection['id']}: PMTiles asset {key!r} names no pmtiles:layers, so the "
                "rel:'pmtiles' link cannot say which layers a client should draw"
            )
        links.append(
            {
                "rel": "pmtiles",
                "href": asset["href"],
                "type": PMTILES_MEDIA_TYPE,
                "title": asset.get("title") or "Vector tiles for this collection",
                "pmtiles:layers": layers,
            }
        )
    return links


def provenance_links(
    entry: dict, group_config: dict, source: dict | None, source_url: str | None
) -> list[dict]:
    """Where this copy came from: a page for a person, a document for a client.

    Every collection here is a mirror -- the producer is always somebody else --
    so the profile asks for at least one `rel:"via"` link a person can read,
    and the rule reports every `via` whose type is not `text/html`. The source
    collection's own `via` page is that link; the machine document moves to
    `rel:"canonical"`, which is what it always was.

    A table with no source collection (the hydrography group) takes its page
    from `source_page` on its own entry or on its group.
    """
    links: list[dict] = []
    name = entry["name"]
    if source_url is not None and source is not None:
        links.append(
            {
                "rel": "canonical",
                "href": source_url,
                "type": "application/json",
                "title": "The source collection this table was converted from",
            }
        )
        for link in source.get("links", []):
            if link.get("rel") == "via" and link.get("type") == "text/html":
                links.append(
                    {
                        "rel": "via",
                        "href": urljoin(source_url, link["href"]),
                        "type": "text/html",
                        "title": link.get("title")
                        or "The source the mirror this table was converted from reads",
                    }
                )
                break
    page = entry.get("source_page") or group_config.get("source_page")
    if page:
        links.append(
            {
                "rel": "via",
                "href": page,
                "type": "text/html",
                "title": "The publisher's page for this data",
            }
        )
    if not any(link["rel"] == "via" for link in links):
        raise SystemExit(
            f"{name}: no text/html via link; the source collection has none, so give the "
            "table (or its group) a `source_page` in scripts/tables.json"
        )
    return links


def license_links(
    collection: dict,
    group_config: dict,
    source: dict | None,
    source_url: str | None,
    entry: dict | None = None,
) -> list[dict]:
    """A `rel:"license"` link, absolute, for every collection.

    The source collection's own licence link is the licence text; a relative
    one is resolved against the source so it still leads somewhere from here.
    Where the source links nothing -- which is every hydrography table, and
    was both FIRMS tables -- the terms are linked from `license_page`, on the
    table in `tables.json` or on its group.

    A declaration with nothing to read is the failure this guards: `license:
    "other"` says outright that no SPDX identifier fits, and even a licence
    that does name one (`CC0-1.0` on the FIRMS tables) states a mapping
    somebody made rather than the publisher's own words. So the link is
    required of every collection, which is what lets the root say so.
    """
    links = []
    for link in (source or {}).get("links", []):
        if link.get("rel") != "license":
            continue
        href = link.get("href", "")
        if not href:
            continue
        copied = {**link, "href": urljoin(source_url, href) if source_url else href}
        copied.setdefault("title", "The licence this data is published under")
        links.append(copied)
    page = (entry or {}).get("license_page") or group_config.get("license_page")
    if not links and page:
        links.append(
            {
                "rel": "license",
                "href": page,
                "type": "text/html",
                "title": "The publisher's statement of the terms this data is under",
            }
        )
    if not links:
        raise SystemExit(
            f"{collection['id']}: neither this catalog nor the source collection links the "
            "licence text; give the table or its group a `license_page` in scripts/tables.json"
        )
    return links


def temporal_extent_holds(name: str, collection: dict, facts: dict) -> None:
    """Fail the build on a declared temporal extent the table's own data escapes.

    `firms-detections-2025` declared 2000-11-01 to 2026-11-26, inherited from
    a source collection that mirrors the whole FIRMS archive, while the table
    holds the year 2025. A `time_column` in tables.json fixes that one at the
    cause; this is the check that finds the next one, over every date and
    timestamp column of every table.

    A column that records when the record was last maintained rather than
    when the data was observed is expected to fall outside: NHD's `FDate` is
    2001 to 2019 under a 2025 release, and the catalog says so once, in
    `record_time_columns` in tables.json, with the reason.
    """
    interval = collection["extent"]["temporal"]["interval"][0]
    exempt = layout.config().get("record_time_columns", {})
    lo, hi = interval[0], interval[1]
    for column, (first, last) in facts["time_columns"].items():
        if column in exempt:
            continue
        if (lo is not None and first < lo) or (hi is not None and last > hi):
            raise SystemExit(
                f"{name}: the declared temporal extent {lo} to {hi} does not contain column "
                f"{column!r}, which runs {first} to {last}. Either name it as the table's "
                f"`time_column` in scripts/tables.json so the extent is measured from it, or "
                f"record it in `record_time_columns` with the reason it is not an observation time."
            )


def _source_pmtiles_layers(source: dict, source_url: str, href: str) -> list[str]:
    """`pmtiles:layers` from the source collection's own `rel:"pmtiles"` link."""
    for link in source.get("links", []):
        if link.get("rel") != "pmtiles":
            continue
        if urljoin(source_url, link.get("href", "")) != href:
            continue
        layers = link.get("pmtiles:layers")
        if isinstance(layers, list) and layers:
            return layers
    return []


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
        # Written by the append job, which owns this document; `None` until the
        # first append after that field was introduced.
        "updated": doc.get("updated"),
        "live": True,
    }


#: What a TABLES.md cell says in place of a count only the daily append moves.
GROWS = "grows"


def tables_row(summary: dict) -> str:
    """One TABLES.md row.

    A live table's row count and snapshot count are not stated here.
    `scripts/append_live.py` appends a snapshot most days without ever running
    this generator, so either number would be wrong from that append until the
    next human rebuild -- the same reason `newest_updated` and
    `root_description` leave a live table out, and TABLES.md has no check to
    catch it going stale. The two cells say the table grows instead, and the
    note under the table says where the current numbers are.
    """
    live = layout.is_live(summary["name"])
    # A live table has no local build to measure either, so those cells are
    # empty rather than a stale or invented number.
    files = "—" if summary["data_files"] is None else str(summary["data_files"])
    groups = "—" if summary["row_groups"] is None else str(summary["row_groups"])
    size = "—" if summary["table_bytes"] is None else mb(summary["table_bytes"])
    rows = GROWS if live else f"{summary['rows']:,}"
    snaps = GROWS if live else ("—" if summary["snapshots"] is None else str(summary["snapshots"]))
    return (
        f"| [`{summary['name']}`]({summary['group']}/{summary['name']}/collection.json) | "
        f"{summary['group']} | {rows} | {files} | {groups} | {size} | {summary['crs'] or '—'} | "
        f"{', '.join(summary['geometry_types']) or '—'} | {snaps} | {', '.join(summary['keywords'])} |"
    )


def tables_markdown(summaries: list[dict], stamp: str) -> str:
    """The whole of TABLES.md: the facts table the repository README links to."""
    lines = [
        "| Table | Group | Rows | Data files | Row groups | Size | CRS | Geometry | Snapshots | What it tests |",
        "| ----- | ----- | ---: | ---------: | ---------: | ---: | --- | -------- | --------: | ------------- |",
        *(tables_row(s) for s in summaries),
    ]
    live = [s["name"] for s in summaries if layout.is_live(s["name"])]
    if live:
        lines += [
            "",
            f"A `{GROWS}` cell is a table a scheduled job appends to, outside any run of "
            "this generator: " + ", ".join(f"`{n}`" for n in live) + ". Its row count and "
            "its snapshot list are in its own `collection.json`, which that job rewrites "
            "and republishes on every run.",
        ]
    return (
        f"# Tables\n\nMeasured from the tables as written, {stamp}. "
        "Rebuild with `scripts/build_catalog.py`.\n\n" + "\n".join(lines) + "\n"
    )


def _keep_unmeasurable(assets: dict, committed: dict) -> dict:
    """Committed file metadata an unmeasurable rebuild would otherwise drop.

    The same rule the iceberg asset above follows, for the source collection's
    referenced files: a committed `file:size`/`file:checksum` stands when it
    describes the href this asset still carries and this build could not
    measure that href. Nothing is ever copied from the source collection
    itself (PTL-LIV-002) -- these values are an earlier build's own
    measurement, held in the one place that has it, the committed document.
    """
    for key, asset in assets.items():
        was = committed.get(key, {})
        if was.get("href") != asset.get("href") or "file:size" in asset:
            continue
        for field in ("file:size", "file:checksum"):
            if field in was:
                asset[field] = was[field]
    return assets


def relocate_live_collection(doc: dict, name: str) -> dict:
    """A moved, conformant copy of a live table's collection.

    Everything the append job owns -- the description's ``**Live.**`` line,
    ``table:row_count``, ``extent``, ``iceberg:current_snapshot_id`` and the
    metadata location it points at -- is left exactly as committed: this
    function never measures the table, because in CI there is no local build to
    measure and a freshly measured number would roll the last append back.

    Everything that is the same generated metadata on all 28 collections --
    the profile URI, the document links, the providers, the provenance and
    licence links, the PMTiles registration, the asset titles and the file
    metadata -- is rewritten from the same helpers the other 27 use, so this
    collection does not lag them. Those depend on `tables.json` and on the
    source collection, not on the table's data files.
    """
    old_url = doc["iceberg:metadata_location"]
    basename = old_url.rsplit("/", 1)[-1]
    new_url = f"{layout.table_location(name)}/metadata/{basename}"
    group = layout.group_of(name)
    entry = layout.entry(name)
    group_config = layout.config()["groups"][group]
    out = dict(doc)
    out["iceberg:metadata_location"] = new_url
    out["keywords"] = [group, layout.history_keyword(name), *entry["keywords"]]
    # The schema is the append job's; the descriptions are this build's, from
    # the same scripts/columns.json the other 27 collections read.
    out["table:columns"] = describe_columns(name, doc["table:columns"])

    source_url = (
        f"{layout.config()['source_root']}/{entry['source']}" if entry.get("source") else None
    )
    source = fetch_json(source_url) if source_url else None

    # The iceberg asset: the append job owns the href; this build says what the
    # file is and measures the bytes that href serves.
    iceberg = {
        **doc["assets"]["iceberg"],
        "href": new_url,
        "description": (
            "The table's current metadata.json: its schema, its snapshot history and the "
            "manifest list a reader follows to the data files. A new one is published by "
            "every append."
        ),
    }
    # A fresh measurement wins. Where none can be made, the committed values
    # stand only if they describe this very href -- the append job measured
    # the file it uploaded, and dropping that would publish a collection with
    # less file metadata than the one it replaces, purely because this build
    # had no network. Where the href itself changed, the committed values
    # describe a different file and must go, measured or not.
    measured = remote_file_meta(new_url)
    if measured or doc["assets"]["iceberg"].get("href") != new_url:
        for field in ("file:size", "file:checksum"):
            iceberg.pop(field, None)
    iceberg.update(measured)
    # The visuals are this build's, whoever they belong to: a collection
    # that has since been given its own tiles must not keep the borrowed
    # assets the last append wrote, and a borrowed asset must not keep a
    # size the source has since changed. Everything else the append job
    # wrote is carried over untouched.
    out["assets"] = {
        key: value for key, value in doc["assets"].items() if not _is_visual_asset(value)
    }
    out["assets"]["iceberg"] = iceberg
    if layout.has_own_visuals(name):
        ours = local_visual_assets(entry, source)
        # The PMTiles and the thumbnail are git-ignored, so a checkout that
        # has not cut them -- CI, where the append job runs -- would
        # register the style alone and silently publish a collection with
        # its tiles taken away. What the last build wrote about a file of
        # ours stands until a build that holds the file says otherwise.
        for key, asset in doc["assets"].items():
            if _is_visual_asset(asset) and asset["href"].startswith("./"):
                ours.setdefault(key, asset)
        out["assets"].update(ours)
    elif source is not None:
        out["assets"].update(
            _keep_unmeasurable(source_visual_assets(entry, source, source_url), doc["assets"])
        )
    out["title"] = table_title(name, source)

    out["providers"] = provider_list(
        source.get("providers", []) if source else group_config.get("providers", [])
    )
    out["links"] = [
        {"rel": "root", "href": "../../catalog.json", "type": "application/json", "title": "Iceberg testbed"},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": group_config["title"]},
        *document_links(),
        *navigation_links(layout.collection_path(name)),
        *provenance_links(entry, group_config, source, source_url),
        *pmtiles_links(out),
        *license_links(out, group_config, source, source_url, entry),
    ]

    extensions = [PORTOLAN_EXT, *(e for e in doc.get("stac_extensions", []) if e != PORTOLAN_EXT)]
    for extension, needed in (
        (WEB_MAP_LINKS_EXT, any(link["rel"] == "pmtiles" for link in out["links"])),
        (FILE_EXT, any("file:size" in a for a in out["assets"].values())),
    ):
        if needed and extension not in extensions:
            extensions.append(extension)
    out["stac_extensions"] = extensions

    # `updated` is the append job's to write, from the snapshot it commits.
    # Until the next append writes one, it is derived from the published
    # metadata.json the document itself names -- the same snapshot, the same
    # derivation, no clock.
    if not out.get("updated"):
        updated = published_snapshot_time(new_url)
        if updated:
            out["updated"] = updated
    return out


def published_snapshot_time(metadata_url: str) -> str | None:
    """The commit time of the current snapshot of a published metadata.json.

    Read from the document the collection names, so it is a fact about the
    data rather than about when this script ran. `None` when the document
    cannot be read; the field is then left out rather than invented.
    """
    try:
        metadata = fetch_json(metadata_url)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        print(f"::warning::could not read {metadata_url}: {exc}")
        return None
    return file_meta.snapshot_time(metadata)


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


#: Counts a group's `tables.json` description may interpolate, so that a
#: number stated there is measured from the tables rather than typed by hand.
#: `{proj_codes}` is the number of distinct `proj:code` values in the group.
#: Distinct `proj:code` values, not "coordinate reference systems": the
#: catalog publishes both `OGC:CRS84` and `EPSG:4326`, which are the same
#: datum with a different axis order, so any count of "systems" has two
#: defensible answers and neither can be checked. A count of the identifiers
#: published has one answer, and a reader can check it.
GROUP_DESCRIPTION_COUNTS = ("proj_codes", "tables", "spatial", "aspatial")


def group_description(group: str, info: dict, summaries: list[dict]) -> str:
    """The group's description with its counts filled in from the tables."""
    text = info["description"]
    mine = [s for s in summaries if s["group"] == group]
    spatial = [s for s in mine if layout.is_spatial(s["name"])]
    values = {
        "proj_codes": len({s["crs"] for s in mine if s.get("crs")}),
        "tables": len(mine),
        "spatial": len(spatial),
        "aspatial": len(mine) - len(spatial),
    }
    for token in GROUP_DESCRIPTION_COUNTS:
        text = text.replace("{" + token + "}", str(values[token]))
    left = re.findall(r"\{([a-z_]+)\}", text)
    if left:
        raise SystemExit(
            f"groups.{group}.description asks for {', '.join(left)}, "
            f"which build_catalog.group_description() does not measure"
        )
    return text


def root_description(summaries: list[dict], children: dict[str, list]) -> str:
    """The root catalog's description: what is here, and how a client reads it.

    The two groups are read differently, so the description says so rather
    than claiming one access path for everything.

    The stated row total excludes a live table, for the same reason
    `newest_updated` does: `scripts/append_live.py` rewrites and uploads the
    live table's own collection.json every day without this generator ever
    running, so a total that included its row count would be wrong from the
    moment of every append until the next human rebuild. Counting only the
    tables this build itself measures makes that impossible rather than
    merely unlikely; the live table's growth is named in its own clause
    instead of being folded into a number that would go stale under it.
    """
    built = [s for s in summaries if not layout.is_live(s["name"])]
    total_rows = sum(s["rows"] for s in built)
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
        f"{crs_count} distinct `proj:code` values, and "
        + (
            f"{versioned} table with a snapshot history"
            if versioned == 1
            else f"{versioned} tables with snapshot histories"
        )
        + (
            # Not "every day": the published table has gained two snapshots in
            # six days, so the honest statement is that the job appends when it
            # runs. Its cadence is the schedule's business, not the catalog's.
            f", {live} of which a scheduled job appends a new snapshot to whenever it runs; its "
            "growing row count is left out of the total above."
            if live
            else "."
        )
        + external_sentence()
    )


def external_sentence() -> str:
    """What the `related` links at the root are, for a reader who follows one.

    The external catalogs are linked but not maintained here, and the counts
    above do not include them; the description says so rather than leaving a
    crawler's reader to work out why the tree holds more collections than the
    first sentence claims.
    """
    wild = layout.config().get("wild", [])
    if not wild:
        return ""
    titles = "; ".join(w["title"] for w in wild)
    one = len(wild) == 1
    return (
        " Every count above is of this catalog's own tables. The root also carries "
        + ("a `related` link to one further Iceberg catalog" if one
           else f"`related` links to {len(wild)} further Iceberg catalogs")
        + " that this repository neither maintains nor counts here: "
        + titles
        + "."
    )


def rest_catalog_link(group: str) -> dict:
    """The link that hands a reader the group's static Iceberg REST catalog.

    Neither the Iceberg STAC extension (v1.1.0) nor the Portolan profile
    (v0.3.0) defines a relation for an Iceberg catalog -- the extension carries
    the URI as the `iceberg:catalog_uri` field on each collection and defines
    no link rel at all -- so the rel is this catalog's own, named after what it
    points at. The href is the protocol's `/v1/config` document, because the
    base URI is a key prefix that object storage answers 404 for; the title
    says what to ATTACH and that no credentials are needed.
    """
    return {
        "rel": "iceberg-rest-catalog",
        "href": layout.catalog_config_url(group),
        "type": "application/json",
        "title": (
            f"Static Iceberg REST catalog for the {group} tables: ATTACH "
            f"'{layout.catalog_base(group)}' (namespace {layout.namespace_of(layout.tables_in_group(group)[0])}) "
            "-- a tree of JSON files on object storage, no credentials and no running service"
        ),
    }


def rest_catalog_links(groups) -> list[dict]:
    """One `iceberg-rest-catalog` link per group that has one, in group order."""
    return [rest_catalog_link(group) for group in groups if layout.has_rest_catalog(group)]


def lost_asset_keys(previous: Path, collection: dict) -> list[str]:
    """Asset keys the committed document has that this rebuild does not."""
    if not previous.is_file():
        return []
    try:
        old = json.loads(previous.read_text())
    except ValueError:
        return []
    return sorted(set(old.get("assets", {})) - set(collection.get("assets", {})))


def warn_about_lost_assets(name: str, previous: Path, collection: dict) -> None:
    """Say when a rebuild publishes fewer assets than the committed document.

    The PMTiles and thumbnails this repository cuts are gitignored, so a clone
    that does not hold them rebuilds the hydrography collections without their
    tiles, style and thumbnail assets -- and without the `rel:"pmtiles"` link
    and web-map-links registration that go with them. This build cannot invent
    the files; it can refuse to lose them quietly. Run a check against the
    staged tree rather than a rebuilt one.
    """
    lost = lost_asset_keys(previous, collection)
    if lost:
        print(
            f"::warning::{name}: this build drops {', '.join(lost)}, which the committed "
            f"collection carries -- the files are not in this working tree (they are "
            f"gitignored). Do not commit or publish this rebuild."
        )


def newest_updated(summaries: list[dict]) -> str | None:
    """The newest `updated` among these tables, or `None` if none states one.

    RFC 3339 instants in UTC with a fixed format, so the string order is the
    time order.

    A live table is left out, and that is the whole point of this function
    existing for the two catalogs only. `scripts/append_live.py` rewrites and
    uploads one document a day -- the live table's own collection.json -- and
    nothing else. A catalog whose `updated` came from that table would
    therefore be wrong from the moment of every append until the next time a
    human rebuilds the catalog: a parent asserting an older `updated` than the
    child it links to. Deriving these two values only from tables this
    generator itself writes makes that impossible rather than merely unlikely;
    the price is that the catalogs' `updated` does not advance when the live
    table grows, which is honest -- those two documents genuinely do not
    change when it does.
    """
    values = [s["updated"] for s in summaries if s.get("updated") and not s.get("live")]
    return max(values) if values else None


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
        warn_about_lost_assets(name, new_path, collection)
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

    root_links = [
        {"rel": "root", "href": "./catalog.json", "type": "application/json", "title": "Iceberg testbed"},
        {
            "rel": "self",
            "href": f"{layout.published_root()}/catalog.json",
            "type": "application/json",
            "title": "Iceberg testbed",
        },
        *document_links(),
        *navigation_links(""),
        {
            "rel": "icon",
            "href": layout.logo_href(),
            "type": layout.LOGO_MEDIA_TYPE,
            "title": "Iceberg testbed logo",
        },
        {"rel": "vcs", "href": REPO_URL, "type": "text/html", "title": "The repository that builds this catalog"},
        {"rel": "issues", "href": ISSUES_URL, "type": "text/html", "title": "Report a problem with this catalog"},
    ]
    for group, info in layout.config()["groups"].items():
        if not children[group]:
            continue
        links = [
            {"rel": "root", "href": "../catalog.json", "type": "application/json", "title": "Iceberg testbed"},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": "Iceberg testbed"},
            *document_links(),
            *navigation_links(f"{group}/catalog.json"),
        ]
        if layout.has_rest_catalog(group):
            links.append(rest_catalog_link(group))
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
                "stac_extensions": [PORTOLAN_EXT],
                "id": f"iceberg-testbed-{group}",
                "title": info["title"],
                "description": group_description(group, info, summaries),
                # The newest snapshot time among the group's own tables.
                "updated": newest_updated(
                    [s for s in summaries if s["group"] == group]
                ),
                "providers": provider_list(info.get("providers", [])),
                "links": links,
            },
        )
        root_links.append({"rel": "child", "href": f"./{group}/catalog.json", "type": "application/json", "title": info["title"]})
    # Every group that has one, not the one group that has one today: the root
    # is the only document a crawler starts at, and a second such group linked
    # from its own catalog alone would be reachable only by chance.
    root_links += rest_catalog_links(group for group in layout.config()["groups"] if children[group])
    for wild in layout.config().get("wild", []):
        # `related`, not `child`: this catalog does not maintain that tree, and
        # a crawler that took it for a child would count its collections as
        # this catalog's and validate them against this catalog's promises.
        root_links.append(
            {
                "rel": "related",
                "href": wild["href"],
                "type": "application/json",
                "title": wild["title"],
            }
        )

    write_json(
        HERE / "catalog.json",
        {
            "type": "Catalog",
            "stac_version": "1.1.0",
            "stac_extensions": [PORTOLAN_EXT],
            "id": "iceberg-testbed",
            "title": "Iceberg testbed",
            "description": root_description(summaries, children),
            "updated": newest_updated(summaries),
            "providers": provider_list([]),
            "links": root_links,
        },
    )

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    (HERE / "TABLES.md").write_text(tables_markdown(summaries, stamp))
    write_json(HERE / "build" / "summary.json", summaries)

    # The 62 README.md and AGENTS.md files, written from the documents above
    # plus the authored content under scripts/docs/. Imported here rather
    # than at module scope because it needs PyYAML and this module's other
    # callers do not.
    import documents

    written = documents.write_all()
    print(f"ok   {len(written)} documents written from scripts/docs/ and the catalog")


if __name__ == "__main__":
    main()
