# Aerodromes (OpenStreetMap): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/table/metadata/v10.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**The row count and the file row count disagree.** The data files hold 3,006 rows and the live table holds fewer, because snapshot 3 retired rows with a v3 deletion vector rather than rewriting files. A reader that sums `record_count` across data files without applying the delete files reports the larger number, and nothing errors. This and `mangrove-extent-annual` are the two tables here where that gap is wide.

**The update did not reach the rows appended after it.** Snapshot 4 normalised the military flag to `yes`. Snapshot 5 then appended Alpine aerodromes straight from OSM, so the current table holds 96 rows reading `yes`, 24 reading `airfield` and 1 reading `base`. The normalisation is visible in the history and incomplete in the result, which is what an ordinary table looks like after an ordinary migration.

**Pin a snapshot id to see a column before it changed.** `snapshot_from_id` reads the table as it was. Snapshot `3354394847785927796` is the first append and holds 970 rows; `2604579925901461413` is the second and holds the raw OSM military values before snapshot 4 touched them.

**What separates this from osm-airfield-features.** Both come from OpenStreetMap through Overture and share the licence. This table holds the aerodrome outline, one row per airfield, for three European regions, and exists for its snapshot history. The other holds what is inside an airfield, 527,293 runways, taxiways and aprons worldwide in one snapshot, and exists for its mixed geometry types and its tag map. Join `aerodrome_osm_id` there to `osm_id` here, and expect most of the world to have no match.

## Recipes

Each one was run against the published table and states what it returned.

### The three regions, and how much is tagged

Each append brought one region. `military_flagged` and `surface_known` count the rows that carry those tags, which is a small minority.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT region, count(*) AS rows, count(military) AS military_flagged,
       count(surface) AS surface_known
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/table')
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 3 rows; the first is region = nordics, rows = 903, military_flagged = 58, surface_known = 35.

### The military flag as the current snapshot has it

Three values survive the normalisation: `yes` from snapshot 4's update, and the raw OSM `airfield` and `base` on rows appended after it.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT coalesce(military, 'not tagged') AS military, count(*) AS rows
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/table')
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 4 rows; the first is military = not tagged, rows = 2169.

### The same flag two snapshots earlier

Pinned to the second append, before the update ran. The values are the raw OSM ones, and nothing reads `yes`.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT coalesce(military, 'not tagged') AS military, count(*) AS rows
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/table',
                  snapshot_from_id => 2604579925901461413)
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 3 rows; the first is military = not tagged, rows = 1620.

### The columns snapshot 5 added and snapshot 6 filled

`review_note` and `reviewed_on` do not exist in the source data or in the first four snapshots. They were added to stage a schema change and then written to.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT region, count(*) AS rows, min(reviewed_on) AS reviewed
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/table')
WHERE review_note IS NOT NULL
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 3;
```

Returns 1 row; the first is region = nordics, rows = 529, reviewed = 2026-12-01.

## Why this table is in the catalog

It was converted to exercise `versioned`, `snapshots`, `time-travel`, `append`, `delete`, `update`, `schema-evolution`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual | [OpenStreetMap aerodromes, PMTiles (layer: osm-aerodromes)](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.pmtiles) | 67.1 MB |
| `style-class` | style, default | [Overture aerodrome class](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/class.json) | 3.9 kB |
| `style-codes` | style | [Codes tagged in OpenStreetMap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/codes.json) | 3.3 kB |
| `style-ourairports-match` | style | [Matched to OurAirports](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/ourairports-match.json) | 3.2 kB |
| `style-mapped-as` | style | [Mapped as outline or point](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/mapped-as.json) | 2.8 kB |
| `style-last-edited` | style | [Year last edited in OpenStreetMap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/last-edited.json) | 3.2 kB |
| `style-unmatched` | style | [In OpenStreetMap but not in OurAirports](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/unmatched.json) | 4.2 kB |
| `thumbnail` | thumbnail | [Thumbnail rendered from the default style](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/thumbnail.png) | 185.2 kB |

## Provenance

[Overture Maps base theme, infrastructure type, subtype airport (from OpenStreetMap) (original source)](https://docs.overturemaps.org/guides/base/infrastructure/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.airports_edits`, Iceberg format version 3, current snapshot `2381349815093578897`.
