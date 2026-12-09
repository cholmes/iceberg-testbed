# Hydrography: related Iceberg tables behind a static catalog

Status: written by Claude on 2026-12-09 from the owner's instructions of
2026-12-08 ("start with source coop ... USGS hydro stuff in relations for the
static one, with great stac catalog", "keep rolling with all of these"). The
owner has not read this document. Every choice below that the owner did not
state is marked **(my call)** and is theirs to overturn.

## Intent

Show a set of Iceberg tables that relate to each other, published so that
anyone can attach to them once and join across them with no credentials and no
running service. A reader should be able to do three things:

1. Attach DuckDB to one URL and see every table as `hydro.nhdplus_hr.<table>`.
2. Point icebird or Portolan Browser at the same URL and list the tables.
3. Open the STAC catalog and learn, without reading prose, which column is a
   key and which table joins to which.

The owner prefers static files over a running REST service, and needs Iceberg
v3 native geometry. What is built here sets a pattern others will copy, so the
layout follows the rule the testbed already states: data a publisher controls
sits beside its metadata.

## Goals

- A second group in the testbed catalog, `hydrography`, holding 15 tables from
  USGS NHDPlus High Resolution for California, each beside its STAC collection
  under `hydrography/<name>/collection.json` and `hydrography/<name>/table/`.
- A static tree of JSON files that answers the read endpoints of the Iceberg
  REST catalog protocol, so `ATTACH ... (TYPE iceberg)` works against plain
  object storage.
- Relations between the tables recorded in the STAC documents in a form a
  program can read, and in one semantic-model document for the group.
- A check, run after publishing, that attaches anonymously over HTTPS and runs
  the joins.
- Each spatial collection is pleasant to browse: PMTiles overview, a default
  style, a thumbnail, column descriptions, source and license.

## Non-goals

- No writes through the catalog. It is read-only by construction.
- No appends or history on these tables. One snapshot each.
- No national coverage. California (hydrologic region 18) only.
- No row-level access control. That is a later experiment.
- No change to the 13 `standalone` tables.

## Anti-goals

- A catalog that only DuckDB can read because it leans on a DuckDB quirk. If a
  second reader (icebird, PyIceberg) cannot use it, say so in the README with
  the reason; do not hide it.
- Relations stated in the metadata that the data does not bear out. Every
  declared key was measured; where a key is not unique it is not declared as a
  primary key.
- Inventing a Portolan field where an existing extension has one.

## The data

Source: USGS NHDPlus High Resolution, the ten HU4 file geodatabases
`NHDPLUS_H_18NN_HU4_GDB.zip` for NN = 01..10, from
`https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHDPlusHR/Beta/GDB/`.
Public domain (USGS). Citation: Moore and others, 2025, USGS Scientific
Investigations Report 2025-5031, https://doi.org/10.3133/sir20255031; data DOI
https://doi.org/10.5066/P9WF0BQI. NHDPlus HR is frozen (no updates since
February 2025); 3DHP supersedes it but its identifiers are documented as not
persistent and its value-added tables are incomplete, which is why this demo
uses NHDPlus HR **(my call, from the research)**.

Already on disk, measured on 2026-12-08/09 (scripts in the "Left to the
builder" section): `build/hydro/merged/<name>.parquet`, 4.4 GB in total.

| Collection folder | Iceberg table | Source layer | Rows | Geometry | Key | Key unique |
|---|---|---|---|---|---|---|
| nhd-flowline | nhd_flowline | NHDFlowline | 1,943,065 | lines | NHDPlusID | yes |
| nhdplus-catchment | nhdplus_catchment | NHDPlusCatchment | 1,829,200 | polygons | NHDPlusID | no (2 groups, 5 rows, genuinely different polygons) |
| nhd-waterbody | nhd_waterbody | NHDWaterbody | 112,407 | polygons | Permanent_Identifier | no (26 groups, features on a unit boundary) |
| nhd-area | nhd_area | NHDArea | 13,245 | polygons | Permanent_Identifier | no (21 groups, same reason) |
| nhdplus-sink | nhdplus_sink | NHDPlusSink | 29,270 | points | NHDPlusID | no (3 duplicates) |
| nhdplus-flowline-vaa | nhdplus_flowline_vaa | NHDPlusFlowlineVAA | 1,871,527 | none | NHDPlusID | yes |
| nhdplus-flow | nhdplus_flow | NHDPlusFlow | 2,726,386 | none | (FromNHDPID, ToNHDPID) edge list | not checked |
| nhdplus-eromma | nhdplus_eromma | NHDPlusEROMMA | 1,871,527 | none | NHDPlusID | yes |
| nhd-fcode | nhd_fcode | NHDFCode | 122 | none | FCode | yes |
| wbd-hu2 … wbd-hu12 | wbd_hu2 … wbd_hu12 | WBDHU2 … WBDHU12 | 3 / 13 / 19 / 131 / 1,024 / 4,453 | polygons | HUC2 … HUC12 | yes |

Facts the builder must carry into the documents:

- Coordinates are NAD83, EPSG:4269, kept as the source has them **(my call)**.
  A pilot showed `gpio convert iceberg` records `geometry(EPSG:4269)` and
  DuckDB 2.0.1 reads it. Every other testbed table is `OGC:CRS84`, so these
  are the first to exercise a non-default CRS. If a target reader cannot
  handle it, the fallback is to reproject to OGC:CRS84 and say so.
- Geometry is 2D. The source flowlines carry M (a 0 to 100 measure along the
  reach) and some units carry Z (unit 1801: 0 to 1,612 m on flowlines); both
  were dropped because GeoParquet has no M dimension. Each affected collection
  says this.
- `OBJECTID` was dropped. Identifier columns stored as DOUBLE in the source
  were cast to BIGINT after checking the cast is lossless: `NHDPlusID`
  everywhere, `FromNHDPID`/`ToNHDPID`, and on the VAA table `FromNode`,
  `ToNode`, `HydroSeq`, `LevelPathI`, `TerminalPa`, `UpLevelPat`,
  `UpHydroSeq`, `DnLevelPat`, `DnHydroSeq`, `DnMinorHyd`.
- Watershed layers hold one row per HUC code (the copy with the latest
  `LoadDate`); the geodatabases repeat boundary polygons across units, and a
  few rows belong to neighbouring regions (codes not starting `18`), kept.
- `nhd-fcode` is one copy of a lookup that is identical in all ten units.

Measured relations (the numbers go in the documents):

| From | To | On | Result |
|---|---|---|---|
| nhdplus_flowline_vaa | nhd_flowline | NHDPlusID | 1:1 for every VAA row; 71,538 flowlines have no VAA row |
| nhdplus_eromma | nhd_flowline | NHDPlusID | same as VAA |
| nhdplus_catchment | nhd_flowline | NHDPlusID | 1,827,335 flowlines have a catchment; 115,730 do not |
| nhdplus_sink | nhdplus_catchment | NHDPlusID | 29,158 of 29,270 sinks match; a sink's id is a catchment id |
| nhdplus_flow | nhd_flowline | FromNHDPID, ToNHDPID | every non-zero endpoint matches; `0` marks a headwater (From) or outlet (To) |
| nhd_flowline | nhd_waterbody / nhd_area | WBArea_Permanent_Identifier = Permanent_Identifier | 89,079 to a waterbody, 65,911 to an area, 407 to neither |
| nhd_flowline, nhd_waterbody, nhd_area | nhd_fcode | FCode | all rows match |
| nhd_flowline | wbd_hu8 | first 8 characters of ReachCode = HUC8 | 12 of 1,943,065 do not match |
| nhd_waterbody | wbd_hu8 | first 8 characters of ReachCode = HUC8 | 3 of 101,165 non-null do not match |
| wbd_hu12 → hu10 → hu8 → hu6 → hu4 → hu2 | | code prefix | every child matches its parent |
| any table with VPUID | wbd_hu4 | VPUID = HUC4 | all rows match |

`wbd_hu12.NHDPlusID` matches almost nothing here and is documented as not a
usable key.

## The layout

```
<root>/
  catalog.json                         root, now with two child groups
  standalone/ ...                      unchanged
  hydrography/
    catalog.json                       the group
    nhdplus-hr.osi.yaml                semantic model: tables, keys, relations
    iceberg-rest/
      v1/config
      v1/namespaces
      v1/namespaces/nhdplus_hr
      v1/namespaces/nhdplus_hr/tables
      v1/namespaces/nhdplus_hr/tables/nhd_flowline      one per table
    nhd-flowline/
      collection.json
      table/{metadata,data}
      nhd-flowline.pmtiles, style, thumbnail            beside the collection, not in table/
    ...
```

- Group name `hydrography` **(my call)**. It names what the data is and leaves
  room for 3DHP later without implying a product.
- The catalog tree sits inside its group at `iceberg-rest/` **(my call)**. The
  earlier design reserved a top-level path for a catalog; putting it inside
  the group keeps one group self-contained and lets a second group have its
  own catalog. The attach URI is `<root>/hydrography/iceberg-rest`.
- Namespace `nhdplus_hr`; table names are the folder names with `-` replaced
  by `_` **(my call)**, so they need no quoting in SQL. `iceberg:table_id` is
  `nhdplus_hr.<table>`.
- Nothing but Iceberg's own files sits under `table/`.

Verified on 2026-12-08 against the Source Cooperative gateway with throwaway
keys: a key that is both an object and a prefix is served (`v1/namespaces` and
`v1/namespaces/<ns>/tables` both return 200 as `application/json`), query
strings are ignored, CORS is open. A local spike showed DuckDB 2.0.1 attaches
to such a tree with:

```sql
ATTACH 'hydro' AS hydro (TYPE iceberg,
  URI 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none',
  DISABLE_MULTI_TABLE_COMMIT true);
```

(The spike is at
`/private/tmp/claude-501/s/397999502111/scratchpad/static-catalog-spike/`:
`freeze.py` renders the tree, `static_server.py` serves it. Take the exact
option spelling from there and from the DuckDB docs, not from this page.)
DuckDB reads the table metadata inline from the load-table response and never
fetches `metadata.json` through the catalog, so each load-table file must be
regenerated whenever its table's metadata changes. These tables do not change.

## Approaches

**Where the catalog lives.** (a) Static files beside the data on Source
Cooperative, chosen by the owner as the first demo. (b) A hosted catalog
(LakehouseBox), the second demo, where the data must live in the service's
bucket. (c) Cloudflare R2 Data Catalog or S3 Tables, ruled out because neither
allows anonymous reads.

**How relations are recorded.** The research (file
`/private/tmp/claude-501/s/397999502111/scratchpad/relations-proposal/proposal.md`,
which the builder must read and whose sources the builder must re-check)
compared a minimal STAC-only convention, an external semantic model, and a
hybrid. Chosen **(my call, following the research)**: the hybrid.

- One Apache Ossie semantic-model document for the group,
  `hydrography/nhdplus-hr.osi.yaml`, linked from the group catalog. It is the
  authority: datasets, primary keys, and relationships including the
  derived-key joins (`SUBSTRING(ReachCode, 1, 8) = HUC8`).
- On each collection, a short summary generated from that model: the
  collection's own primary key (`table:primary_key`, only where measured
  unique) and its relationships (the field the existing
  `portolan-sdi/stac-osi-extension` defines for this, if it defines one; if it
  does not, the smallest addition consistent with that extension, clearly
  marked as a proposal), plus a plain link to each related collection.
- Prose in each collection's description with the measured match counts.

Caveats the README must state: Apache Ossie is an incubating project with no
release, and its schema may change; `table:primary_key` is merged but not yet
released. If either cannot be used without failing validation
(`portolan check`), keep the document and the links, and carry the summary in
the description instead. The draft issue for the Portolan spec in the
proposal file is for the owner to open; do not open it.

**How the tables are written.** Spatial tables go through the existing path
(`gpio sort hilbert`, `gpio convert iceberg`), as the 10 static `standalone`
tables did. `gpio convert iceberg` refuses a file with no geometry column
(verified), so the four non-spatial tables are written the way the versioned
tables are: DuckDB writes them through the repository's local
`scripts/rest_catalog.py`, sorted by their key, and `scripts/relocate.py`
moves them to the published root **(my call)**. This also means the group
holds tables from two writers, which is worth one line in the README.

## What changes in the repository

- `scripts/tables.json`: a second group, `hydrography`, and 15 entries, with a
  way to say which namespace and catalog a table belongs to and which tables
  have no geometry.
- `scripts/convert.sh`: takes the group from the table's entry instead of the
  literal `standalone`.
- `scripts/build_catalog.py`: collections for tables with no geometry (the
  spatial extent of the group, no `table:primary_geometry`); the relation
  summary and links; the catalog fields of the Iceberg extension
  (`iceberg:catalog_type`, `iceberg:catalog_uri` and whatever the extension
  defines for a REST catalog); the group catalog links the semantic model.
- New `scripts/static_catalog.py`: renders `iceberg-rest/v1/**` for a group
  from the tables' current metadata, and can verify a rendered tree against
  them.
- `scripts/publish.py`: uploads a group's catalog tree after its tables and
  before its STAC documents, with `application/json` on keys that have no
  extension; the two existing known gaps close here because a second group
  makes them real (group catalogs for groups with tables only; listing past
  1,000 keys).
- `scripts/readback.py`: tables with no geometry; and a second mode that
  attaches to the published catalog anonymously and runs the join checks in
  the relations table above, comparing against committed expected counts.
- New build script for the source step (download, per-unit conversion, merge),
  consolidated from the pilot scripts, so the tables are reproducible from the
  USGS URLs.
- README: the catalog section, the attach recipe, what was verified with which
  reader, and the caveats above. Tiles, styles and thumbnails via the
  repository's existing conventions and the Portolan skills.

## Constraints

- AWS profile `source-coop-svc`, no `--endpoint-url`, a current AWS CLI
  (`uvx --from awscli aws`); uploads are additive under `hydrography/`.
- DuckDB 2.0.1 for every write and check.
- The published collection paths are permanent once announced.
- Public bucket: nothing but the data and its metadata is uploaded.
- About 4.5 GB of new objects.

## Left to the builder

- Sorting and file sizes per table, following the choices the testbed already
  documents (Hilbert sort, row-group and file-size targets).
- Whether exact duplicate rows in `nhd_waterbody`, `nhd_area` and
  `nhdplus_sink` (features repeated across unit boundaries) are identical in
  every column but `VPUID`; if they are, keep one and declare the key; if not,
  keep all and do not.
- The exact Ossie document and the summary field's shape, after reading the
  Ossie schema and the stac-osi-extension as they are today.
- Testing icebird and PyIceberg against the published catalog, and reporting
  honestly what each can and cannot do.
- Pilot scripts to consolidate:
  `/private/tmp/claude-501/s/397999502111/scratchpad/hydro-pilot/`
  (`download.sh`, `pipeline.py`, `merge.py`, `merge_wbd.py`,
  `measure_merged.py`, `relations.py`), and measurements in
  `build/hydro/merged/relations.json`.

## For the owner to decide later

- Opening the Portolan spec issue on relations.
- Whether EPSG:4269 stays or the tables are reprojected to CRS84.
- Whether the catalog tree belongs inside the group or at a top-level path.
