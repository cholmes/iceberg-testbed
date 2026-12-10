# FEMA Flood Zones, 2009: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/table/metadata/cb53f4b7-634b-4247-8180-63a48e49f158.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `EPSG:2263`.
A projected system, so coordinates are in its own linear unit rather than in degrees. A bbox read from the manifest bounds is in that unit too, and reprojecting is the consumer's job: DuckDB's `ST_Transform` with the spatial extension loaded does it.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**The bounds in the manifest are feet, not degrees.** `proj:code` is `EPSG:2263`. The eastings run past a million feet and the northings in the hundreds of thousands, so a client that reads the manifest's geometry bounds as longitude and latitude gets coordinates off the globe rather than a county on Long Island. `ST_Area` returns square US survey feet, so divide by 43,560 for acres.

**A spatial predicate has to project the other side.** Comparing this geometry to a longitude-latitude point needs the point transformed to EPSG:2263 first, and DuckDB 2.0 needs `SET geometry_always_xy = true` before `ST_Transform` will accept longitude-latitude input. Without the projection the predicate is comparing feet to degrees and matches nothing.

**Eight columns, and three of them encode absence.** Only `mangrove-extent-annual`, at five columns, is narrower, and `nhdplus-catchment` is the catalog's other eight-column table. Two of its eight columns (`V_DATUM`, `LEN_UNIT`) carry a blank space in place of a value and one (`STATIC_BFE`) carries a sentinel number, so three of the eight need a filter before use.

## Recipes

Each one was run against the published table and states what it returned.

### Zones, and where the elevation sentinel falls

Every zone designation counted, alongside how many of its polygons carry `-9999` in `STATIC_BFE`. The two columns together say which zones have a determined base flood elevation.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT "FLD_ZONE", count(*) AS polygons,
       count(*) FILTER (WHERE "STATIC_BFE" = -9999) AS bfe_sentinel
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/table')
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is FLD_ZONE = 0.2 PCT ANNUAL CHANCE FLOOD HAZARD, polygons = 2082, bfe_sentinel = 2082.

### How many acres are inside the Special Flood Hazard Area

`ST_Area` on an EPSG:2263 geometry returns square US survey feet; 43,560 of those are an acre. The polygons tile the county without overlapping: summing their areas and unioning them first give the same answer, so this is the mapped footprint.

```sql
INSTALL iceberg; LOAD iceberg; INSTALL spatial; LOAD spatial;

SELECT "SFHA_TF", count(*) AS polygons,
       round(sum(ST_Area(geometry)) / 43560.0) AS acres
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/table')
GROUP BY 1
ORDER BY acres DESC, 1
LIMIT 3;
```

Returns 2 rows; the first is SFHA_TF = T, polygons = 2705, acres = 116505.0.

### Which zone covers a given longitude and latitude

The point is transformed into the table's CRS before the predicate runs. This location is in the bay-side part of the county and returns a zone that does carry a base flood elevation, in feet on NAVD88.

```sql
INSTALL iceberg; LOAD iceberg; INSTALL spatial; LOAD spatial;
SET geometry_always_xy = true;

SELECT "FLD_ZONE", "STATIC_BFE", "V_DATUM", "LEN_UNIT"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/table')
WHERE ST_Contains(geometry, ST_Transform(ST_Point(-73.402518, 40.644598), 'OGC:CRS84', 'EPSG:2263'))
ORDER BY "OBJECTID"
LIMIT 3;
```

Returns 1 row; the first is FLD_ZONE = AE, STATIC_BFE = 8.0, V_DATUM = NAVD88, LEN_UNIT = FEET.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `projected-crs`, `epsg-2263`, `us-survey-foot`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `flood-zones-tiles` | visual, data | [flood-zones (vector tiles)](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/flood-zones.pmtiles) | 5.5 MB |
| `styles/default` | style, default | [FEMA Flood Zones, 2009 by flood zone](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/styles/default.json) | 1.2 kB |
| `styles/sfha` | style | [FEMA Flood Zones, 2009: special flood hazard area](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/styles/sfha.json) | 924 B |
| `thumbnail` | thumbnail | [FEMA Flood Zones, 2009: thumbnail](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/flood-zones.thumb.jpg) | 78.7 kB |

## Provenance

[Original source](https://eh-gis.ehamptonny.gov/arcgis/rest/services/MapServiceForOpenGov/MapServer/36).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.east_hampton_flood_zones`, Iceberg format version 3, current snapshot `8333191250042570717`.
