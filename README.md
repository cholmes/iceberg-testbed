# Iceberg testbed

A STAC catalog of **static Apache Iceberg v3 tables with native geometry
columns**, built to test Iceberg support in
[Portolan](https://www.portolan-sdi.org/) and in browser clients.

Every table is real published data, converted from GeoParquet and hosted on
[Source Cooperative](https://source.coop/portolan-mirrors/iceberg-testbed).
There is no catalog server. A client needs one URL, the table's
`metadata.json`, and reads everything else by HTTP range request.

It is the companion of the [wild Zarr testbed](https://github.com/cholmes/zarr-testbed).
That one describes other people's stores. This one had to make its own data,
because geospatial Iceberg tables that a browser can reach are still rare.

> **Status, 2026-12-04.** All 13 tables are published and read back correctly
> with DuckDB `iceberg_scan` over HTTPS, the versioned ones at every snapshot.
> Browser outcomes are not measured yet. [`STATUS.md`](STATUS.md) has the last
> liveness check.

**The catalog:**

- Root document: <https://data.source.coop/portolan-mirrors/iceberg-testbed/catalog.json>
- The same documents are in this repository, so
  <https://raw.githubusercontent.com/cholmes/iceberg-testbed/refs/heads/main/catalog.json>
  works too.

## Why this exists

Portolan catalogs can describe Iceberg tables with the
[STAC Iceberg extension](https://schemas.portolan-sdi.org/incubating/iceberg/v1.1.0/schema.json),
and Iceberg v3 is the first format version with a geometry type that carries a
CRS. Three pieces of software are being written against that at the same time:

- a writer, [`gpio convert iceberg`](https://github.com/geoparquet/geoparquet-io/pull/1482),
  which turns GeoParquet into an Iceberg v3 table that can be served as static
  files;
- a browser reader in Portolan Browser,
  [portolan-browser#150](https://github.com/portolan-sdi/portolan-browser/pull/150),
  built on [icebird](https://github.com/hyparam/icebird);
- an Iceberg layer for the [`@cngeo` map widgets](https://github.com/cholmes/cng-map-widgets).

Each needs tables to read that differ from one another. A reader that works on
a 3,000-row fixture says little about 58 million rows, a projected CRS, a
45-row table of 12 MB geometries, or a table with a delete in its history.
This catalog holds those cases in a form a client can be pointed at.

The existing fixtures,
[Colton Loftus's Iceberg geospatial test fixtures](https://data.source.coop/c-loftus/iceberg-geo-test-fixtures/catalog.json),
are small tables written with iceberg-go. They are linked from the root
catalog as a second group. The tables here add real data at real sizes, and a
second writer: DuckDB.

## How it is organized

| Group | Tables | Written by |
| ----- | -----: | ---------- |
| [`standalone`](standalone/catalog.json) | 13 | `gpio convert iceberg` (10 tables), which uses DuckDB's catalog-free `COPY ... (FORMAT iceberg)`, and DuckDB through a small REST catalog in this repository, then relocated (3 tables) |
| fixtures (external link) | 7 | iceberg-go, by Colton Loftus |

[`TABLES.md`](TABLES.md) has the measured facts for every table: rows, data
files, row groups, size, CRS, geometry types and snapshots.

### The tables

| Table | Rows | Size | What it tests |
| ----- | ---: | ---: | ------------- |
| `ch-aerodromes` | 87 | 28 kB | The smallest case. One small read draws all of it. |
| `gem-oil-ngl-pipelines` | 1,926 | 19 MB | Lines, in a table 54 columns wide. One row group: a control for the default layout. |
| `east-hampton-flood-zones` | 4,796 | 21 MB | `geometry(EPSG:2263)`, in US survey feet. A client must reproject. |
| `sandy-parcels` | 106,087 | 22 MB | `geometry(EPSG:3566)`, 84 columns. |
| `geoboundaries-adm0` | 218 | 94 MB | Few rows, very large geometries. |
| `geoboundaries-adm2` | 49,349 | 98 MB | Global polygons in 4 data files. |
| `osm-airfield-features` | 527,293 | 86 MB | Mixed geometry types, a `map<string, string>` column, a timestamp. |
| `census-blocks-ca` | 519,723 | 308 MB | Dense polygons. Cannot be drawn whole. |
| `unosat-pakistan-flood-2025` | 45 | 554 MB | Rows of about 12 MB each, and `timestamptz` columns. |
| `firms-detections-2025` | 58,352,900 | 1.16 GB | The largest: 18 data files, 1,584 row groups. |

### The versioned tables

| Table | Snapshots | What it tests |
| ----- | --------: | ------------- |
| `airports-edits` | 6 | An edit history: two appends, a delete written as a v3 deletion vector, an update, added columns, and a rename with a drop. 2,290 live rows. |
| `mangrove-extent-annual` | 3 | Global Mangrove Watch extents for 2023, 2024 and 2025, each replacing the last wholesale. Time travel shows an older year's extent. |
| `firms-detections-live` | grows daily | The only table here that is never the same twice: a scheduled workflow appends one snapshot of new fire detections per run. |

#### The live table

`firms-detections-live` is kept growing by
[`.github/workflows/append-live.yml`](.github/workflows/append-live.yml),
daily. Each run reads the FIRMS mirror's rolling 7-day window file
(`year=<YYYY>/live.parquet`, 13.8 MB), takes only the detections newer than
the table's own watermark, Hilbert-orders them and commits them as one new
snapshot. The watermark is read from the current snapshot's manifest bounds —
a few kB, not a table scan — which is also what makes a re-run idempotent: no
newer rows means no commit and no upload.

It deliberately does **not** read the mirror's year archive. That file is
sorted purely along a Hilbert curve, so a time predicate prunes about 5% of
its 530 row groups; one day of detections costs roughly 500 MB of range reads
against it, versus 13.8 MB for the window file.

The published table is **append-only**. A run adds data files, a manifest, a
manifest list and a new `metadata.json`, and moves `version-hint.text`; it
never rewrites a file that is already public, because clients cache them and
their lengths are recorded in manifest lists the run does not touch. To do
that it fetches only the published `metadata.json`, stages a copy whose
`location` points at a local directory while every existing snapshot keeps its
`https://` manifest-list path, lets DuckDB append, and then rewrites the
`file://` paths in the newly written files alone.

`scripts/dryrun_live.py` rehearses the whole loop against a local
Range-capable server, including the nothing-new no-op, and checks after every
run that previously published files are still byte-identical.

### Tiles and styles

Every collection also carries the PMTiles, the styles and the thumbnail of the
collection it came from. They are referenced in place on the source catalog,
not copied, so the styles keep working: a Portolan style names its tiles
relative to itself.

This gives each table a styled reference to compare an Iceberg read against.
For eight tables the tiles show the same features as the table. For five they
do not, and the PMTiles asset's `description` says how: the census tiles cover
every state, the FIRMS tiles hold the latest detections, the aerodrome tiles
are worldwide, and the mangrove tiles hold every year from 1985.

A client that prefers tiles over tables will draw the tiles first. Portolan
Browser does, in the order tiles, Iceberg, GeoParquet. To test an Iceberg
read, ask for the `iceberg` asset by name.

Every collection links to the collection its data came from with a `via`
link, and keeps that collection's license and providers. The original
catalogs are the Portolan mirrors of geoBoundaries, NASA FIRMS, Global Energy
Monitor, Global Mangrove Watch, UNOSAT, the US Census, OpenStreetMap
aerodromes, and the open data of Sandy, Utah and East Hampton, New York.

## Where the data lives

When a publisher controls the data, the table sits in the same folder as
the collection that describes it, so a collection folder holds its
`collection.json` and its Iceberg table together, in a `table/`
subdirectory:

```
catalog.json
standalone/
├── catalog.json
├── ch-aerodromes/
│   ├── collection.json
│   └── table/                  <- the Iceberg `location`
│       ├── metadata/
│       └── data/
├── firms-detections-live/
│   ├── collection.json
│   └── table/
└── ... (13 collections)
```

Data stays where it already is, and the collection only points at it, when
the table already exists somewhere else. The fixtures linked from this
catalog are that case, and the tiles, styles and thumbnails every
collection here references in place, from the catalogs the data came from,
follow the same reasoning. A table's published location is
`<root>/standalone/<name>/table`, so the root `catalog.json` still lives at
`https://data.source.coop/portolan-mirrors/iceberg-testbed/catalog.json`.

`table/` exists because of an Iceberg convention: a table owns everything
under its `location`, the directory its own metadata names. A maintenance
job such as Spark's `remove_orphan_files` walks a table's `location` and
deletes any file there that the metadata does not reference. A
`collection.json` or a thumbnail placed directly beside `metadata/` and
`data/`, instead of one level up, would be exactly such a file, so this
layout keeps every non-Iceberg file out of `location` and in the collection
folder that contains it.

A published collection's path is therefore permanent. "Relocating" a table
means rewriting its metadata so every file in it points at a new location:
`metadata.json`, every manifest list, every manifest, and every Puffin
footer, each restating lengths bottom-up. That rewrite happens once, when
the table is first published, and it writes the collection's own path into
every one of those files. Renaming a collection or moving it to a different
group later means relocating its table all over again, so the path a
collection is published under is the path it keeps. Other publishers who
copy this layout should pick that path once, for the same reason.

## How the tables were made

```sh
# 1. Spatially order each source file, then convert it.
scripts/convert.sh            # gpio sort hilbert, then gpio convert iceberg --location <url>

# 2. Check every table against its source.
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/validate_tables.py

# 3. Write the STAC documents and TABLES.md from the tables as written.
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/build_catalog.py

# 4. Upload every table, or one, and the STAC documents, to Source Cooperative.
export AWS_PROFILE=source-coop-svc
uv run --no-project python scripts/publish.py --all --stac
```

`scripts/sources.tsv` lists each table's source file and layout options.
`scripts/tables.json` holds the catalog's own words: groups, keywords and
what each table tests. Every number in a collection is read back from the
table's `metadata.json`, Avro manifests and Parquet footers.

`scripts/publish.py` is the one script that uploads: `--table NAME` for one
table, `--all` for every table, `--stac` to also upload `catalog.json` and
every `collection.json`, `--compare` to check local and published bytes
against each other instead of uploading, `--legacy` with `--compare` to
compare against the pre-migration prefix, and `--dry-run` to print what
would upload without uploading.

Uploading needs AWS CLI v2 at 2.23 or newer, or v1 at 1.37 or newer. An older
CLI sends a `Content-MD5` header that the Source Cooperative gateway refuses
("There were headers present in the request which were not signed").
`scripts/publish.py` sets `AWS_REQUEST_CHECKSUM_CALCULATION=when_required`
and `AWS_RESPONSE_CHECKSUM_VALIDATION=when_required` on every `aws` call it
makes to avoid that header, but those two environment variables do nothing
on an older CLI, so the upload still fails there. Run a current CLI without
installing it as `uvx --from awscli aws`.

The versioned tables need more. DuckDB 2.0.1 cannot append to a table it wrote
without a catalog, so `scripts/rest_catalog.py` is a minimal Iceberg REST
catalog over a local directory. DuckDB attaches to it and does all the real
writing: data files, manifests and deletion vectors.
`scripts/build_airports_edits.py` and `scripts/build_mangrove_annual.py` drive
it, and `scripts/relocate.py` rewrites the recorded `file://` paths to the
published URL.

```sh
# The versioned tables, each re-runnable from scratch.
uv run --no-project --with "duckdb==2.0.1" python scripts/build_airports_edits.py
uv run --no-project --with "duckdb==2.0.1" python scripts/build_mangrove_annual.py
uv run --no-project --with "duckdb==2.0.1" python scripts/build_firms_live_seed.py

# Rehearse each one over real HTTP from its own recorded location, then stamp
# the published URL and write <name>.snapshots.json.
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/finalize.py --versioned

# The live table's daily loop, rehearsed locally end to end.
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/dryrun_live.py
```

## What building it has shown so far

These came from converting real data. They are being fixed in
[geoparquet-io#1482](https://github.com/geoparquet/geoparquet-io/pull/1482) or
written up there.

**DuckDB's Iceberg writer takes its layout from table properties, and ignores
everything else without an error.** `COMPRESSION zstd`, `ROW_GROUP_SIZE` and
`FILE_SIZE_BYTES` on the `COPY` are accepted and do nothing. The output is
Snappy in one data file. The properties
`write.parquet.compression-codec`, `write.parquet.row-group-size-bytes` and
`write.target-file-size-bytes` do work. Before the converter exposed them,
tables came out 1.5 to 2 times the size of their source. After, 0.91 to 1.12
times.

**A spatial sort does nothing for a one-file table.** The manifest holds one
set of bounds per data file. With one file that is the whole table's extent,
and no reader can skip anything from the manifest. The sort pays off only when
the table is also split into several files.

**Even then, how much it pays depends on the geometries.** Measured as the sum
of per-file bounding-box areas over the area of their union, where 1.0 means
no overlap: 1.10 for the flood extents, 1.37 for the fire points, 2.2 to 2.6
for country and airfield polygons, and 6.4 for California's census blocks.

**Row-group size is a rough target.** A 4 MB target gave row groups averaging
0.45 to 3.0 MB on disk across six tables, and 17.9 MB on the table whose rows
are 12 MB each, because a row cannot be split.

**An Iceberg `DELETE` in v3 is a deletion vector, and row counts from data
files then overstate the table.** `airports-edits` has 3,006 rows in its data
files and 2,290 live rows. A client that sums `record_count` reports the wrong
number.

## Checking the tables

```sh
node scripts/check-tables.mjs    # needs only Node; writes STATUS.md
```

For each table it fetches `metadata.json` as a browser on another origin
would, checks the CORS header, checks that the current snapshot is the one the
collection names, and asks for a byte range of the manifest list. A scheduled
workflow runs it weekly.

```sh
uv run --no-project --with "duckdb==2.0.1" python scripts/readback.py
```

`scripts/readback.py` reads every snapshot of every published table over
HTTPS, all 13, and compares each one's row count and null-geometry count
against `scripts/expected.json`, the committed file of recorded facts per
table and per snapshot. It exits 1 if any check fails.

## Scope

Vector tables with a geometry column, served as static files and read without
a catalog service. No REST catalogs, no partitioned tables yet (DuckDB's
catalog-free writer ignores `PARTITION_BY`), and no `geography` columns
(DuckDB has no such type; the linked fixtures have one).

It is not a Portolan-conformant catalog. Its tiles, styles and thumbnails are
borrowed from the source catalogs, and its subject is the table format.

## License

The metadata and scripts in this repository are [CC0 1.0](LICENSE).

Each table keeps the license of its source, recorded in its collection's
`license` field. They range from CC0 to CC-BY-4.0 to ODbL, and some are
`other`. Follow the `via` link before you use any of the data.
