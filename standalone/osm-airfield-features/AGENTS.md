# Runways, taxiways and aprons (OpenStreetMap): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/table/metadata/0755361d-4cfa-4b1d-a9d9-1e946162945d.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**The tags column is a MAP, not JSON.** `source_tags['surface']` subscripts it; `json_extract` does not. Counting keys rather than tag sets needs `unnest(map_keys(source_tags))`. A reader with no `MAP` type fails on this table and on `airports-edits`, and on nothing else here.

**One geometry column, four geometry types.** `geometry_kind` is the column to branch on: `line` for runways and taxiways, `area` for aprons and drawn runway outlines, `point` for helipads and gates mapped as nodes. A client that reads the first feature's type and assumes the rest match will mis-handle most of the table.

**It is not the aerodrome table.** This table holds what is inside an airfield. The aerodrome outlines and their ICAO and IATA codes are in `airports-edits` in this catalog, which is a regional subset of the same OSM source with an edit history on top. Join on `aerodrome_osm_id` to `osm_id` there, and expect most features here to have no match, because `airports-edits` covers three regions and this table covers the world.

## Recipes

Each one was run against the published table and states what it returned.

### How many features of each geometry kind

The first thing to know before any spatial predicate: which rows are lines, which are areas and which are points.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT geometry_kind, count(*) AS features
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/table')
GROUP BY 1
ORDER BY features DESC, 1
LIMIT 5;
```

Returns 3 rows; the first is geometry_kind = line, features = 380880.

### How much of the table carries a surface tag

`surface_class` is derived from the OSM `surface` key. The largest class is the absence of one.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT surface_class, count(*) AS features
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/table')
GROUP BY 1
ORDER BY features DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is surface_class = not tagged, features = 408659.

### The most common keys in the tags map

`map_keys` then `unnest`, which is the only way to count keys rather than whole tag sets. These are the OSM keys Overture passed through, promoted columns included: `aeroway` is on every row, and `ref`, `surface` and `width` sit in the map as well as in a column of their own.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT key, count(*) AS features
FROM (
  SELECT unnest(map_keys(source_tags)) AS key
  FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/table')
)
GROUP BY 1
ORDER BY features DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is key = aeroway, features = 527293.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `mixed-geometry`, `map-column`, `timestamp`, `share-alike`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual | [OpenStreetMap airfield features, PMTiles (layer: osm-airfield-features)](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/osm-airfield-features.pmtiles) | 131.5 MB |
| `style-class` | style, default | [Feature type](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/class.json) | 4.9 kB |
| `style-surface` | style | [Surface (paved or unpaved)](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/surface.json) | 4.4 kB |
| `style-runways-surface` | style | [Runways only, by surface](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/runways-surface.json) | 5.0 kB |
| `style-linked` | style | [Inside a mapped aerodrome outline](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/linked.json) | 4.1 kB |
| `style-last-edited` | style | [Year last edited in OpenStreetMap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/last-edited.json) | 4.4 kB |
| `thumbnail` | thumbnail | [Thumbnail rendered from the default style](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/thumbnail.png) | 60.7 kB |

## Provenance

[Overture Maps base theme, infrastructure type, subtype airport (from OpenStreetMap) (original source)](https://docs.overturemaps.org/guides/base/infrastructure/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.osm_airfield_features`, Iceberg format version 3, current snapshot `6410760095484626917`.
