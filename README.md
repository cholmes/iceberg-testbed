# Iceberg testbed

A STAC catalog of **static Apache Iceberg v3 tables with native geometry
columns**, built to test Iceberg support in
[Portolan](https://www.portolan-sdi.org/) and in browser clients.

Every table is real public data, converted from GeoParquet and hosted on
[Source Cooperative](https://source.coop/portolan-mirrors/iceberg-testbed).
There is no catalog server. A client needs one URL, the table's
`metadata.json`, and reads everything else by HTTP range request. The 15
`hydrography` tables can also be reached through a static Iceberg REST
catalog, which is a tree of JSON files and still no server.

It is the companion of the [wild Zarr testbed](https://github.com/cholmes/zarr-testbed).
That one describes other people's stores. This one had to make its own data,
because geospatial Iceberg tables that a browser can reach are still rare.

> **Status, 2026-12-09.** All 28 tables are published. The 13 `standalone`
> tables read back correctly with DuckDB `iceberg_scan` over HTTPS, the
> versioned ones at every snapshot. The 15 `hydrography` tables read back over
> HTTPS too, and all 26 declared joins between them return the recorded row
> counts through one anonymous `ATTACH` to the published REST catalog tree.
> DuckDB 2.0.1, icebird 0.10.4 and PyIceberg 0.12.0 have each been pointed at
> that tree; what each one could do is below. Browser outcomes are not
> measured yet. [`STATUS.md`](STATUS.md) has the last liveness check.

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
| [`hydrography`](hydrography/catalog.json) | 15 | `gpio convert iceberg` (11 tables), and DuckDB through the same REST catalog in this repository, then relocated (4 tables) |
| fixtures (external link) | 7 | iceberg-go, by Colton Loftus |

The `standalone` tables are unrelated to each other and each is read from its
own `metadata.json` URL. The `hydrography` tables join to each other, so they
also have a static Iceberg REST catalog in front of them that one `ATTACH`
reaches with no credentials.

[`TABLES.md`](TABLES.md) has the measured facts for every table: rows, data
files, row groups, size, CRS, geometry types and snapshots, for both groups.
`scripts/build_catalog.py` writes it from the tables as written.

### The standalone tables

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

### The hydrography tables

The `hydrography` group is one dataset cut into 15 tables: USGS NHDPlus High
Resolution for hydrologic region 18 (California), built from the ten HU4 file
geodatabases `NHDPLUS_H_18NN_HU4_GDB.zip` for NN = 01 to 10. It is public
domain, produced by the U.S. Geological Survey, and frozen: USGS has published
no update to NHDPlus HR since February 2025. The 15 tables hold 10,402,392
rows in 3.2 GB of data files, and they join to each other, which is what the
`standalone` tables cannot test. Cite Moore and others, 2025, USGS Scientific
Investigations Report 2025-5031,
<https://doi.org/10.3133/sir20255031>; the data DOI is
<https://doi.org/10.5066/P9WF0BQI>.

Eleven of the 15 carry geometry, in NAD83, **EPSG:4269**, as the source has
it; nothing was reprojected. Four carry none at all, and a client has to join
them to a table that does to map them. Geometry is **2D**. DuckDB 2.0.1 cannot
write an M: an XYM or XYZM geometry copied to Parquet with the spatial
extension loaded comes back as a plain `BLOB` that the GeoParquet `geo`
metadata does not list as a geometry column at all, while the same geometry
without M round-trips as `GEOMETRY`. Z alone does survive. Neither format is
the obstacle: GeoParquet's WKB geometry encoding and Iceberg's own `geometry`
type both allow an M coordinate. This writer is what loses it. The build
therefore forced every layer to 2D
with `ST_Force2D`, Z included, so that every table in the group has the same
dimensionality; the Z values sampled were 0. The cost is linear referencing: M
in NHD is the measure along the reach, so an event cannot be located by
measure from these tables. In the source, only `nhd-flowline` carries an M;
it, `nhd-waterbody` and `nhd-area` carry a Z, and the other eight spatial
layers are already 2D, so those three collections are the ones that say this.
The geometry column is named `geometry` in all 11, renamed from the source's
`Shape` or `SHAPE`, because a demo whose point is joining tables should not
ask which table spells it which way. `OBJECTID` was dropped, and the
identifier columns that the source stores as DOUBLE were cast to BIGINT after
checking on every row that no value differs from its own floor.

DuckDB 2.0.1's `ST_IsValid` rejects a few of the geometries because the source
has them so, and nothing was repaired: 3,746 of `nhdplus-catchment`'s
1,829,200, 25 of `nhd-waterbody`'s 112,407, and 12 of `nhd-area`'s 13,245.

The group holds tables from two writers. The 11 spatial tables were written by
`gpio convert iceberg`. The 4 with no geometry were written by DuckDB through
`scripts/rest_catalog.py`, because `gpio convert iceberg` refuses a file with
no geometry column.

| Table | Rows | Size | Geometry | What it is |
| ----- | ---: | ---: | -------- | ---------- |
| [`nhd-flowline`](hydrography/nhd-flowline/collection.json) | 1,943,065 | 489.9 MB | multilinestring | Flowline segments: more rows than any other table in the group that carries geometry, and the table most of the others join against. |
| [`nhdplus-catchment`](hydrography/nhdplus-catchment/collection.json) | 1,829,200 | 1,984.1 MB | multipolygon | Catchment polygons joined to the flowlines by `NHDPlusID`: most flowlines have exactly one, 115,730 have none, and a few identifiers repeat here, so `NHDPlusID` is not a key. |
| [`nhd-waterbody`](hydrography/nhd-waterbody/collection.json) | 112,407 | 53.1 MB | multipolygon | Lake and reservoir polygons. |
| [`nhd-area`](hydrography/nhd-area/collection.json) | 13,245 | 40.1 MB | multipolygon | Polygons for areal water features too wide to draw as a flowline, such as braided streams and inundation areas. |
| [`nhdplus-sink`](hydrography/nhdplus-sink/collection.json) | 29,270 | 0.6 MB | point | Points marking where a flow network terminates without reaching a flowline, such as a sinkhole or terminal basin. |
| [`nhdplus-flowline-vaa`](hydrography/nhdplus-flowline-vaa/collection.json) | 1,871,527 | 218.9 MB | none | Value-added attributes (stream order, slope, total upstream drainage area) keyed by `NHDPlusID`, with no geometry of its own. |
| [`nhdplus-flow`](hydrography/nhdplus-flow/collection.json) | 2,726,386 | 95.6 MB | none | The upstream/downstream flow network between flowlines: the largest attribute-only table in the group. |
| [`nhdplus-eromma`](hydrography/nhdplus-eromma/collection.json) | 1,871,527 | 251.7 MB | none | Modeled runoff and streamflow estimates (EROM) keyed by `NHDPlusID`. |
| [`nhd-fcode`](hydrography/nhd-fcode/collection.json) | 122 | 15.8 kB | none | The lookup decoding every FCode used elsewhere in the group into a description and the attributes behind it, such as hydrographic category, construction material and operational status. |
| [`wbd-hu2`](hydrography/wbd-hu2/collection.json) | 3 | 6.3 MB | multipolygon | Region-level watershed boundary polygons, the coarsest level of the WBD hierarchy. |
| [`wbd-hu4`](hydrography/wbd-hu4/collection.json) | 13 | 6.4 MB | multipolygon | Subregion watershed boundary polygons. Every NHDPlus table's `VPUID` is one of these `HUC4` codes. |
| [`wbd-hu6`](hydrography/wbd-hu6/collection.json) | 19 | 5.8 MB | multipolygon | Basin watershed boundary polygons. |
| [`wbd-hu8`](hydrography/wbd-hu8/collection.json) | 131 | 13.0 MB | multipolygon | Subbasin watershed boundary polygons, the level a flowline's `ReachCode` begins with. |
| [`wbd-hu10`](hydrography/wbd-hu10/collection.json) | 1,024 | 29.4 MB | multipolygon | Watershed boundary polygons. |
| [`wbd-hu12`](hydrography/wbd-hu12/collection.json) | 4,453 | 51.3 MB | multipolygon | Subwatershed boundary polygons, the finest level of the WBD hierarchy in this group. |

Rows and sizes are read back from each table's `metadata.json`, Avro
manifests and Parquet footers, and the collection descriptions carry the rest:
data files, row groups, compression codec, column count, and which data files
carry geometry bounds.

### Tiles and styles

Seven `standalone` collections carry the PMTiles, the styles and the
thumbnail of the collection they came from. They are referenced in place on
the source catalog, not copied, so the styles keep working: a Portolan style
names its tiles relative to itself. Each is the source publisher's own
rendering of the dataset this table was converted from, not cut from this
table -- nobody has measured the two against each other. Where a difference
is known, the collection says so: `gem-oil-ngl-pipelines`'s `tiles_note`
states that the borrowed tiles can only show the rows that have a route,
because its table also carries rows with no geometry at all.

The other six are conversions of part of a source collection, and the source's
visuals showed somebody else's rows: the census tiles covered every state
though the table is California, the aerodrome tiles were worldwide though the
table is a regional edit history, both FIRMS collections pointed at the same
tiles and the same thumbnail, and the mangrove tiles held every year from
1985. These six now have **tiles, a style and a thumbnail of their own**, cut
from the table they describe — see "Our own tiles" below.

A client that prefers tiles over tables will draw the tiles first. Portolan
Browser does, in the order tiles, Iceberg, GeoParquet. To test an Iceberg
read, ask for the `iceberg` asset by name.

Every `standalone` collection links to the collection its data came from with
a `via` link, and keeps that collection's license and providers. The original
catalogs are the Portolan mirrors of geoBoundaries, NASA FIRMS, Global Energy
Monitor, Global Mangrove Watch, UNOSAT, the US Census, OpenStreetMap
aerodromes, and the open data of Sandy, Utah and East Hampton, New York.

The `hydrography` tiles are different: there is no source catalog to borrow
them from, so they were cut from this data. `scripts/tiles.py` runs
`portolan add --pmtiles`, which drives tippecanoe 2.31.0, over a copy of each
spatial table's prepared Parquet. It works on a copy because `portolan add`
rewrites an input Parquet in place when the file carries no bbox covering
column.

Only the PMTiles it produces are published. The other two artifacts it writes
are replaced, because neither says anything true about the table:

* The **style** it writes paints every feature a flat `#3388ff`, identically
  on all 11 siblings. `scripts/visuals.py` writes each collection's own
  data-driven style instead — flowlines by feature type with the width the
  type implies, water bodies and water-surface areas by feature type,
  catchments by drainage-area quartiles, sinks by purpose code, and the six
  watershed levels each in their own hue, from the specifications in
  `scripts/hydro_styles.py` — and `tiles.install()` calls it rather than
  copying the placeholder, so a re-cut cannot put the flat colour back. Run
  `python scripts/visuals.py --check` to see whether any committed style is
  out of date.
* The **thumbnail** it draws comes from a leading subset of the rows, which on
  a large Hilbert-sorted table shows a few patches of California rather than
  the table. `scripts/thumbs.py` renders instead from the finished
  PMTiles archive with chiitiler and MapLibre GL Native — a 3:2 frame, a pale
  Esri World Light Gray basemap, and the blank probe the
  `portolan-thumbnails` skill specifies. chiitiler imports `node:sqlite`, so
  it needs Node 24.12 or newer; `node --version` on the machine that built
  this reports v22.23.2 and a newer Node was named by path.

All 11 are published with their PMTiles, from 1.0 MB for `nhdplus-sink` to
1,244.8 MB for `nhdplus-catchment`, with a `styles/default.json` and with a
thumbnail.

### Our own tiles

The six standalone collections above are cut by the same machinery, with a
second cutter: `scripts/tile_source.py` exports the rows each collection's
tiling plan selects as line-delimited GeoJSON, and `scripts/tiles.py` hands
that to tippecanoe. The plans, the styles and the framing live in
`scripts/standalone_styles.py`; `scripts/visuals.py` is the registry both
groups go through.

| collection | zooms | PMTiles | cut from |
| --- | --- | --- | --- |
| `osm-airfield-features` | 0–11 | 38.3 MB | every row |
| `census-blocks-ca` | 0–11 | 47.4 MB | every row |
| `mangrove-extent-annual` | 0–8 | 25.3 MB | every row of the current snapshot |
| `firms-detections-2025` | 0–6 | 20.3 MB | a uniform 1-in-20 sample of 58,352,900 |
| `firms-detections-live` | 0–6 | 6.4 MB | every row of the published table |
| `airports-edits` | 0–10 | 0.6 MB | every row |

Every archive starts at zoom 0, so the first view a browser draws — the
collection's full extent — is never blank. `firms-detections-2025` is the
only sampled one: 58 million points cannot be tiled into anything a reader
can load, the sample is a hash over six measured columns so it is the same
sample every run, and both the asset description and the style's legend say
so. `firms-detections-live` is the only collection cut from the **published**
table rather than the local build, because a scheduled job appends to it and
the local build is only the seed.

Each `hydrography` and own-visuals `standalone` collection's
`styles/default.json` is committed to this
repository. The PMTiles and the thumbnails are not, ever: they are uploaded to
the bucket and git-ignored, never committed, like the tables themselves.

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
`standalone` collection references in place, from the catalogs the data came
from, follow the same reasoning. A table's published location is
`<root>/<group>/<name>/table`, so the root `catalog.json` still lives at
`https://data.source.coop/portolan-mirrors/iceberg-testbed/catalog.json`.

The `hydrography` group has the same layout, and two things beside it that a
group of related tables needs: the semantic model
[`nhdplus-hr.osi.yaml`](hydrography/nhdplus-hr.osi.yaml) and the static
Iceberg REST catalog under `iceberg-rest/`. Its tiles, styles and thumbnails
sit in the collection folder, beside `collection.json` and `table/`. The next
section draws the whole tree.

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

## Attaching to the catalog

The 15 `hydrography` tables are fronted by a tree of JSON files that answers
the Iceberg REST Catalog protocol's read endpoints. Nothing runs: each response
body is one stored object, rendered once by
`scripts/static_catalog.py --render hydrography` and uploaded as it is. The 19
objects of the tree are up, each answering HTTP 200 as `application/json` with
`access-control-allow-origin: *`.

```
hydrography/
├── catalog.json                              the group
├── nhdplus-hr.osi.yaml                       the semantic model: tables, keys, relations
├── iceberg-rest/                             the attach URI
│   └── v1/
│       ├── config
│       ├── namespaces
│       ├── namespaces/nhdplus_hr
│       ├── namespaces/nhdplus_hr/tables
│       └── namespaces/nhdplus_hr/tables/nhd_flowline      one per table, 15 of them
├── nhd-flowline/
│   ├── collection.json
│   ├── table/                                <- the Iceberg `location`
│   │   ├── metadata/
│   │   └── data/
│   ├── nhd-flowline.pmtiles
│   └── styles/default.json                   nine collections also carry a .thumb.jpg
└── ... (15 collections)
```

`v1/namespaces`, `v1/namespaces/nhdplus_hr` and
`v1/namespaces/nhdplus_hr/tables` are each an object and a prefix at the same
time. Object storage serves that; a POSIX filesystem cannot hold it, which is
why the renderer writes the bodies into `_responses/` and a
flat `keys.json` map of object key to file, and `scripts/publish.py` uploads
from that map with `Content-Type: application/json` on every extensionless
key.

The namespace is `nhdplus_hr` and each table is its collection's folder name
with `-` replaced by `_`, so nothing needs quoting in SQL. One `ATTACH`
reaches all 15, with no credentials:

```sql
INSTALL iceberg; LOAD iceberg; LOAD spatial; LOAD httpfs;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  URI 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none',
  DISABLE_MULTI_TABLE_COMMIT true);
```

That is the statement `scripts/readback.py` itself issues. `URI` is the option
to use: `ENDPOINT` still works but is deprecated, and giving both is an error
("Both 'uri' and deprecated 'endpoint' were provided … use only 'uri'"). Of
the four options, `TYPE iceberg` and `AUTHORIZATION_TYPE 'none'` are required.
Without the second, DuckDB defaults to `oauth2`, asks for a secret, and given
one issues a `POST /v1/oauth/tokens` that no static tree can answer.
`ACCESS_DELEGATION_MODE` and `DISABLE_MULTI_TABLE_COMMIT` are optional on the
read path and kept because this is the statement that was proved. Against the
published tree the attach takes about a second, `SHOW ALL TABLES` lists all
15, and `typeof(geometry)` on `wbd_hu2` is `GEOMETRY('EPSG:4269')` with the
spatial extension loaded.

Three tables at once: the five subbasins with the most kilometres of
fifth-order or larger stream. It reads `LengthKM` from the flowlines,
`StreamOrde` from the value-added attributes, and the subbasin's name from the
watershed boundaries.

```sql
SELECT w."Name"                    AS subbasin,
       count(*)                    AS flowlines,
       round(sum(f."LengthKM"), 1) AS km_of_stream
FROM hydro.nhdplus_hr.nhd_flowline f
JOIN hydro.nhdplus_hr.nhdplus_flowline_vaa v
  ON v."NHDPlusID" = f."NHDPlusID"
JOIN hydro.nhdplus_hr.wbd_hu8 w
  ON SUBSTRING(f."ReachCode", 1, 8) = w."HUC8"
WHERE v."StreamOrde" >= 5
GROUP BY 1
ORDER BY km_of_stream DESC
LIMIT 5;
```

Run against the published catalog on 2026-12-09 it took 12.7 seconds and
returned:

| subbasin | flowlines | km_of_stream |
| -------- | --------: | -----------: |
| Salinas | 3,515 | 1,263.0 |
| Middle San Joaquin-Lower Chowchilla | 2,214 | 1,236.4 |
| Upper San Joaquin | 7,503 | 1,073.5 |
| Middle Fork Feather | 4,677 | 988.2 |
| Death Valley-Lower Amargosa | 1,571 | 943.7 |

Four things to know about reading this tree with DuckDB 2.0.1, each
reproduced against a static tree of this shape while this was built:

- The catalog answers the protocol's **read** endpoints only, and nothing
  else. There is no commit path, no OAuth endpoint and no write of any kind.
  `v1/config` carries `defaults` and `overrides`, both of which DuckDB
  requires, but no `prefix`: a `prefix` in `overrides` is honoured and inserts
  itself into every later path, so it is left out and the paths above have no
  prefix segment.
- DuckDB reads the table metadata **inline** from the load-table response and
  never fetches `metadata.json` or `version-hint.text` through the catalog.
  Dropping `metadata-location` from a load-table body still reads the table;
  dropping the inline `metadata` object fails at once. So each load-table
  object has to be re-rendered whenever its table's metadata changes. These
  tables do not change.
- Do **not** pass `SUPPORT_NESTED_NAMESPACES true`. With it, DuckDB walks
  `GET /v1/namespaces?parent=<ns>` recursively; object storage ignores the
  query string and returns the same body every time, so the walk never
  terminates. The default is off and resolves everything this catalog holds.
- Use `SHOW ALL TABLES`, or `SHOW TABLES FROM hydro.nhdplus_hr`. A bare
  `SHOW TABLES` after `USE hydro.nhdplus_hr` fails on DuckDB 2.0.1 for a
  reason that has nothing to do with this catalog: it resolves the internal
  name `duckdb_tables` as a table in the attached catalog, and that lookup
  404s. A listing fetches no load-table response, so `SHOW ALL TABLES` reports
  every column type as `UNKNOWN`; a statement that touches a table fetches
  that table's load-table object, every time, with no caching.

### What each reader could do with it

Three readers were pointed at the published tree on 2026-12-09, none of them
given any credential.

**DuckDB 2.0.1** does all of it. The `ATTACH` above takes about a second,
`SHOW ALL TABLES` lists the 15, a `SELECT` reads data files by range request,
the geometry column arrives as `GEOMETRY('EPSG:4269')` with the spatial
extension loaded, and the three-table join above returns in about 13 seconds.
`scripts/readback.py --joins hydrography` runs all 26 declared joins through
the same attach and every count matches `scripts/expected.json`; it was run
with no AWS environment, config or credentials to prove nothing but HTTPS is
involved.

**icebird 0.10.4** (the browser reader's engine, under Node) reads the tree
and the tables. `restCatalogConnect` against the same URI works,
`restCatalogListNamespaces` returns `nhdplus_hr`, `restCatalogListTables`
returns the 15, and `restCatalogLoadTable` reports format version 3.
`icebergRead` returns rows from `nhd_fcode`, and from `wbd_hu2` it returns the
`geometry(EPSG:4269)` column decoded into a MultiPolygon object.
`icebergQuery` answers `SELECT count(*)` on `nhd_fcode` with 122 and runs a
two-table join of `wbd_hu8` to `wbd_hu4` on a `SUBSTRING` of the HUC code.

**PyIceberg 0.12.0** can list and describe these tables but cannot read their
data. With default properties `load_catalog` fails: with no token configured
it sends `Authorization: Bearer None` (confirmed against a local server that
printed the request headers), and the Source Cooperative gateway answers HTTP
400 `invalid request: invalid auth scheme`, which surfaces as
`BadRequestError: RESTError 400`. One setting gets past that, `"auth":
{"type": "noop"}` in the catalog properties; then `load_catalog`,
`list_namespaces` and `list_tables` (15) work, and `nhd_fcode` and
`nhdplus_flow` load as format version 3 and give a schema. A scan of either
fails, because this version has no filesystem for plain HTTPS: PyArrow FileIO
raises `ValueError: Unrecognized filesystem type in URI: https`, and
`pyiceberg.io.fsspec.FsspecFileIO` raises `ValueError: No registered
filesystem for scheme: https`. A table with a geometry column does not even
load: `nhd_flowline` fails with `ValidationError: Could not parse
geometry(EPSG:4269) into a GeometryType`. These are observations of this
version against this catalog, not a verdict on where the type string should
have been handled.

## Relations

`scripts/relations.json` is the single source of truth for how the 15 tables
fit together: the key of each table that has one, the derived columns a join
needs (`huc8` as `SUBSTRING(ReachCode, 1, 8)`, and the same prefix trick down
the HUC hierarchy), a description of the columns worth describing, which is
also where the measured reason a non-unique identifier is not a key is
written down, and 26 relations. Each relation carries its two column lists,
its cardinality, a sentence of prose and `expected_matches`, the number of
rows that matched when it was measured.

Everything else is generated from that file. `scripts/semantic_model.py`
renders it into one [Apache Ossie](https://github.com/apache/ossie) document,
[`hydrography/nhdplus-hr.osi.yaml`](hydrography/nhdplus-hr.osi.yaml), which
every collection in the group links to with an `osi-semantic-model` link and a
`semantic-model` asset. `scripts/build_catalog.py` renders it into each
collection's `table:primary_key`, its plain STAC `related` links and its
`**Relations.**` paragraph, which writes each join out as SQL against the
attached catalog's own table names, so a bullet can be pasted into a query.
`scripts/readback.py --joins hydrography` turns the same file into one
`COUNT(*)` per relation, run over the attached catalog with the `ATTACH`
above, and compares each count to the one recorded in
`scripts/expected.json`.

The file name follows the STAC OSI extension, whose examples use `.osi.yaml`,
while the content is an Apache Ossie document, whose own repository's examples
use `.ossie.yaml`; neither project was found to mandate a suffix, so the
extension's spelling won.

Four things about this are worth knowing before copying it:

- **Apache Ossie is incubating and has no release.** Its schema lives at
  `core-spec/ossie-schema.json` on `main`, and `version` there is
  `{"const": "0.3.0.dev0"}`, so that is the only value that validates and
  that is what the document carries. The schema can change under it.
- **`table:primary_key` is in no release of the STAC table extension.** It is
  merged to the extension's `main`
  ([stac-extensions/table#15](https://github.com/stac-extensions/table/pull/15),
  "Add `table:primary_key`", merged 2026-11-17). The collections cite
  `https://stac-extensions.github.io/table/v1.2.0/schema.json`, which accepts
  the field; `v1.3.0` would reject it, because it adds
  `"patternProperties": {"^(?!table:)": {}}` with
  `"additionalProperties": false`.
- **No relationship field was invented.** The
  [STAC OSI extension](https://github.com/portolan-sdi/stac-osi-extension)
  (schema `https://portolan-sdi.github.io/stac-osi-extension/v0.1.1/schema.json`)
  defines
  `osi:version`, `osi:semantic_model_href`, `osi:metrics` and an experimental
  `osi:spatial`, and nothing for relationships; its README routes
  relationships to the attached OSI document instead. So the relations live in
  the Ossie document, in `related` links and in the collection prose, and
  nowhere else.
- **A key is declared only where it measured unique.** Ten tables declare
  one. Five do not. On four of them the identifier was measured and is not
  unique: `nhdplus-catchment`, because a few catchments were split after
  `NHDPlusID` was assigned to them; `nhd-waterbody` and `nhd-area`, because
  features that straddle a processing-unit boundary are split and the pieces
  share one `Permanent_Identifier`; and `nhdplus-sink`, because a few sinks
  were assigned a duplicate `NHDPlusID`. In every duplicate group the rows are
  distinct features, so none was dropped. The fifth, `nhdplus-flow`, is an
  edge list whose identity is the pair `(FromNHDPID, ToNHDPID)`; that pair was
  never checked for uniqueness, so no key is declared for it either.

## How the tables were made

```sh
# 1. Spatially order each source file, then convert it.
scripts/convert.sh            # gpio sort hilbert, then gpio convert iceberg --location <url>

# 2. Check every table against its source.
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/validate_tables.py

# 3. Write the STAC documents and TABLES.md from the tables as written.
uv run --no-project --with pyyaml --with "duckdb==2.0.1" --with fastavro python scripts/build_catalog.py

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
every `collection.json`, `--catalog GROUP` for that group's rendered Iceberg
REST catalog tree, `--extras GROUP` for its semantic model and tiles,
`--compare` to check local and published bytes against each other instead of
uploading, and `--dry-run` to print what would upload without uploading.
`--catalog GROUP` verifies the rendered tree against the tables it describes
before it uploads anything, so that one form needs the DuckDB and fastavro
pins: `uv run --no-project --with "duckdb==2.0.1" --with fastavro python
scripts/publish.py --catalog hydrography`.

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

The `hydrography` group starts a step earlier, because its source is ten file
geodatabases rather than one GeoParquet file per table:

```sh
# 1. Download the ten HU4 geodatabases and convert every layer to Parquet,
#    dropping OBJECTID, forcing the geometry to 2D and casting the identifier
#    columns to BIGINT; then merge each table's ten units into one file.
uv run --no-project --with "duckdb==2.0.1" python scripts/hydro_source.py --all

# 2. Rename the geometry column to `geometry` and order every spatial table
#    along one Hilbert curve fitted to all 11 at once, not to each file.
uv run --no-project --with "duckdb==2.0.1" python scripts/prepare_hydro.py

# 3. The 11 spatial tables, with gpio convert iceberg over the prepared files.
SOURCES=scripts/sources-hydro.tsv IN_DIR=build/hydro/prepared PRESORTED=1 scripts/convert.sh

# 4. The four tables with no geometry, written by DuckDB through
#    scripts/rest_catalog.py because gpio convert iceberg needs a geometry.
uv run --no-project --with "duckdb==2.0.1" python scripts/build_hydro_attribute_tables.py

# 5. The PMTiles for each of the 11 spatial collections, and the style this
#    repository writes for each.
#    `install` refuses to publish without a rendered thumbnail, so step 5b
#    comes first on a tree that has none.
#    Needs tippecanoe and Portolan 0.8.0 on PATH, or PORTOLAN=/path/to/portolan:
#    this step writes nothing with DuckDB, and a uv run with its own
#    environment put a broken Portolan 1.0.0a0 ahead of the working one here.
#    The interpreter still needs duckdb importable, because the script imports
#    prepare_hydro, which imports it.
python scripts/tiles.py --group hydrography

# 5b. The thumbnails, rendered from the archives cut above. Needs a chiitiler
#     server on Node 24.12 or newer; see scripts/thumbs.py.
CHIITILER_PORT=13681 CHIITILER_PROCESSES=1 CHIITILER_CACHE_METHOD=none \
    npx tsx src/main.ts &        # in a chiitiler checkout
python scripts/thumbs.py --group hydrography --port 13681

# 5c. The same two steps for the six standalone collections that have
#     visuals of their own. These need tippecanoe but not Portolan, and
#     they read the tables with DuckDB, so a uv run is fine here. Cutting
#     writes a GeoJSON export per collection under build/standalone/
#     tile-src/, which runs to about 2.6 GB for all six and can be deleted
#     afterwards.
uv run --no-project --with "duckdb==2.0.1" python scripts/tiles.py --group standalone
uv run --no-project --with "duckdb==2.0.1" python scripts/thumbs.py --group standalone --port 13681

# 6. The semantic model, and the REST catalog tree.
uv run --no-project --with pyyaml python scripts/semantic_model.py hydrography
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/static_catalog.py --render hydrography
```

## Checks

Pull requests run the tests, the document generator and `rashid`; a weekly job
checks the documented queries and the published tree. What each verifies, and
the one command that runs it locally: [docs/checks.md](docs/checks.md).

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
HTTPS and compares each one's row count and null-geometry count against
`scripts/expected.json`, the committed file of recorded facts per table and
per snapshot. It exits 1 if any check fails.

Three more checks cover the `hydrography` group:

```sh
# The rendered REST catalog tree before it is uploaded: every key rendered,
# every body valid JSON with the keys the protocol needs, every URL in it
# under the published root.
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/static_catalog.py --verify hydrography

# Attach the published catalog anonymously and count every declared join,
# comparing each to scripts/expected.json. --local-root URL runs the same
# checks against a tree served from somewhere else.
uv run --no-project --with "duckdb==2.0.1" python scripts/readback.py --joins hydrography

# The catalog tree's local bytes against the published ones.
uv run --no-project python scripts/publish.py --compare --catalog hydrography
```

## Scope

Vector tables served as static files and read without a catalog service. All
28 are published and checked over HTTPS. Four of the 15 `hydrography` tables
have no geometry column, and they are here because the other tables in their
group join to them. No running catalog service: the `hydrography` group's
Iceberg REST catalog is a tree of pre-rendered JSON objects answering the
protocol's read endpoints, and nothing can be written through it. No
partitioned tables yet (DuckDB's catalog-free writer ignores
`PARTITION_BY`), and no `geography` columns (DuckDB has no such type; the
linked fixtures have one).

It is not a Portolan-conformant catalog, and its subject is the table format.
The `standalone` tiles, styles and thumbnails are borrowed from the source
catalogs; the `hydrography` ones were cut from this data.

## License

The metadata and scripts in this repository are [CC0 1.0](LICENSE).

Each table keeps the license of its source, recorded in its collection's
`license` field and linked from it with `rel: "license"`. They range from CC0
to CC-BY-4.0 to ODbL, and some are `other`. Every collection carries a `via`
link to a page a person can read and a `canonical` link to the machine
document it was mirrored from, where there is one: follow them before you use
any of that data. The 15 `hydrography` collections share one `via`, the USGS
[NHDPlus High Resolution page](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution),
because their source is a USGS download rather than another catalog; the
citation is in each collection's description.

## Credits

The logo is the Apache Iceberg mark, from the project's official logo
(<https://iceberg.apache.org>, Apache-2.0). Apache Iceberg and its logo are
trademarks of the Apache Software Foundation; this catalog is not an ASF
project. See [NOTICE](NOTICE).
