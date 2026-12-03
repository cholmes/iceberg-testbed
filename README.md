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

> **Status, 2026-12-03: work in progress.** The tables are built and
> validated locally. The upload to Source Cooperative, the second versioned
> table and the measured browser outcomes are not done yet. Until the upload
> lands, the table URLs in the collections return 404.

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
catalog as a third group. The tables here add real data at real sizes, and a
second writer: DuckDB.

## How it is organized

| Group | Tables | Written by |
| ----- | -----: | ---------- |
| [`single-snapshot`](single-snapshot/catalog.json) | 10 | `gpio convert iceberg`, which uses DuckDB's catalog-free `COPY ... (FORMAT iceberg)` |
| [`versioned`](versioned/catalog.json) | 2 planned, 1 built | DuckDB, through a small REST catalog in this repository, then relocated |
| fixtures (external link) | 7 | iceberg-go, by Colton Loftus |

[`TABLES.md`](TABLES.md) has the measured facts for every table: rows, data
files, row groups, size, CRS, geometry types and snapshots.

### Single snapshot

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

### Versioned

| Table | Snapshots | What it tests |
| ----- | --------: | ------------- |
| `airports-edits` | 6 | An edit history: two appends, a delete written as a v3 deletion vector, an update, added columns, and a rename with a drop. 2,290 live rows. |
| `mangrove-extent-annual` | 3 | Not built yet. Global Mangrove Watch extents for 2023, 2024 and 2025, each replacing the last. |

Every collection links to the collection its data came from with a `via`
link, and keeps that collection's license and providers. The original
catalogs are the Portolan mirrors of geoBoundaries, NASA FIRMS, Global Energy
Monitor, Global Mangrove Watch, UNOSAT, the US Census, OpenStreetMap
aerodromes, and the open data of Sandy, Utah and East Hampton, New York.

## How the tables were made

```sh
# 1. Spatially order each source file, then convert it.
scripts/convert.sh            # gpio sort hilbert, then gpio convert iceberg --location <url>

# 2. Check every table against its source.
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/validate_tables.py

# 3. Write the STAC documents and TABLES.md from the tables as written.
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/build_catalog.py
```

`scripts/sources.tsv` lists each table's source file and layout options.
`scripts/tables.json` holds the catalog's own words: groups, keywords and
what each table tests. Every number in a collection is read back from the
table's `metadata.json`, Avro manifests and Parquet footers.

The versioned tables need more. DuckDB 2.0.1 cannot append to a table it wrote
without a catalog, so `scripts/rest_catalog.py` is a minimal Iceberg REST
catalog over a local directory. DuckDB attaches to it and does all the real
writing: data files, manifests and deletion vectors.
`scripts/build_airports_edits.py` and `scripts/build_mangrove_annual.py` drive
it, and `scripts/relocate.py` rewrites the recorded `file://` paths to the
published URL.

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

## Scope

Vector tables with a geometry column, served as static files and read without
a catalog service. No REST catalogs, no partitioned tables yet (DuckDB's
catalog-free writer ignores `PARTITION_BY`), and no `geography` columns
(DuckDB has no such type; the linked fixtures have one).

It is not a Portolan-conformant catalog. It has no thumbnails, styles or
PMTiles, because its subject is the table format.

## License

The metadata and scripts in this repository are [CC0 1.0](LICENSE).

Each table keeps the license of its source, recorded in its collection's
`license` field. They range from CC0 to CC-BY-4.0 to ODbL, and some are
`other`. Follow the `via` link before you use any of the data.
