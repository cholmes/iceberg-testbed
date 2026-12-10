# Water extent: Flood, Pakistan, 30 June 2025 (FL20250630PAK): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/table/metadata/6eaacac9-a516-4022-973f-512ca1a6df2d.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Forty-five features is not a small read.** The rows average over 10 MB of coordinates each, spread across 13 data files. A `SELECT *` here moves half a gigabyte. Query the attribute columns and the table answers in seconds; touch `geometry` and it does not. Validating all 45 geometries took about a hundred seconds over the network here, which is why no published example on this collection does it.

**The classification lives in two columns.** Check `Water_Class` and `Water_Clas` together. No row populates both, so `coalesce` over the pair is the way to read the classification, and the two columns use different vocabularies.

**Timestamps carry a zone.** `Sensor_Date` is a `timestamptz`, which is the property this collection's `keywords` name and which no other table in the group claims. The values come back rendered in the session's zone, so two readers in two zones print different strings for the same instant.

## Recipes

Each one was run against the published table and states what it returned.

### Which source layer each row came from

The merge, visible: one Sentinel-1 Punjab layer contributes 23 of the 45 features, six more layers contribute three each and four contribute one. Attribute columns only, so this is a fast query on a slow table.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT source_layer, count(*) AS features, min("Sensor_Date") AS first_sensor_date
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/table')
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is source_layer = S1_20250710_FloodExtent_Punjab, features = 23, first_sensor_date = 2025-07-10 02:00:00+02:00.

### The rows whose class is in the truncated twin column

The three rows that carry "Reference Water" in `Water_Clas` while `Water_Class` is NULL. The value is outside the domain the schema publishes for `Water_Class`.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT source_layer, "Water_Clas", "Water_Class"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/table')
WHERE "Water_Clas" IS NOT NULL
ORDER BY source_layer, "Water_Clas", "Water_Class"
LIMIT 3;
```

Returns 3 rows; the first is source_layer = S2_20250601_WaterExtent_Swat, Water_Clas = Reference Water, Water_Class = None.

### The area UNOSAT reported, without reading a geometry

`Area_ha` was computed upstream. Summing it double-counts, because flood extents for the same area on different dates are separate rows, and it is the cheap way to see the order of magnitude.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT round(sum("Area_ha")) AS hectares, count(*) AS features,
       count(DISTINCT source_layer) AS layers
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/table');
```

Returns 1 row; the first is hectares = 4665632.0, features = 45, layers = 11.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `huge-geometries`, `timestamptz`, `few-rows`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `fl20250630pak-water-extent-tiles` | visual | [Vector tiles (PMTiles)](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/fl20250630pak-water-extent.pmtiles) | 136.1 MB |
| `styles/default` | style, default | [Water extent by Water_Class](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/styles/default.json) | 887 B |
| `thumbnail` | thumbnail | [Thumbnail](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/fl20250630pak-water-extent.thumb.jpg) | 129.0 kB |

## Provenance

[Original source](https://data.humdata.org/dataset/satellite-detected-flood-extent-in-punjab-province-pakistan-10-july-2025).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.unosat_pakistan_flood_2025`, Iceberg format version 3, current snapshot `3299161927176703741`.
