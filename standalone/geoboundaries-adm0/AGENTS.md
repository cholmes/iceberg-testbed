# CGAZ ADM0 - Country Boundaries: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/table/metadata/7880e4da-1ebb-40ee-971a-17441ce683d2.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**There is no shapeID at this level.** CGAZ ADM0 publishes no `shapeID` column at all, so `shapeGroup` is the only join key here. `geoboundaries-adm2` in this catalog does have `shapeID`, which means a query written against one level does not move to the other unchanged.

**One country per row group.** The source GeoParquet was sorted and written one country per row group; the Iceberg conversion did not keep that shape. The three data files here hold 31 row groups of 1 to 24 rows, so a predicate on `shapeGroup` still prunes, but it fetches a row group of a few megabytes rather than one country. A reader that ignores row-group statistics pays the full 94 MB for the same answer.

**What separates this from the ADM2 table.** Same publisher, same release, same ten-ish columns, different read problem. This level is few rows and enormous geometries, with no `shapeID`, and every row is a country or a disputed area. ADM2 is 49,349 rows of simplified geometry, has a `shapeID`, and mixes genuine second-level units with stand-ins that have to be filtered out by `shapeType`. Use this one for country outlines and read it with row group pruning; use ADM2 for subnational work and filter it first.

## Recipes

Each one was run against the published table and states what it returned.

### Countries and disputed areas

`shapeType` is the column to filter on to separate a recognised country from a disputed area; `shapeGroup` gives it away too, since the disputed rows carry a sequence number instead of an ISO code. Attribute columns only, so this is a cheap read.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT "shapeType", count(*) AS units
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/table')
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 2 rows; the first is shapeType = ADM0, units = 198.

### The disputed areas and their shapeGroup values

These are the rows whose `shapeGroup` is not an ISO 3166-1 code. A join on that column has to account for them.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT "shapeName", "shapeGroup"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/table')
WHERE "shapeType" = 'DISP'
ORDER BY "shapeName"
LIMIT 5;
```

Returns 5 rows; the first is shapeName = Abyei, shapeGroup = 111.

### How many vertices the largest countries carry

The expensive query on this table, and the point of it: 218 outlines, and reading their geometry takes about thirty seconds over the network because the coordinates are not simplified.

```sql
INSTALL iceberg; LOAD iceberg; INSTALL spatial; LOAD spatial;

SELECT "shapeName", ST_NPoints(geometry) AS vertices
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/table')
ORDER BY vertices DESC, "shapeName"
LIMIT 5;
```

Returns 5 rows; the first is shapeName = Canada, vertices = 528021.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `huge-geometries`, `few-rows`, `antimeridian`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual, data | [Country Boundaries, vector tiles to zoom 6](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/adm0.pmtiles) | 7.1 MB |
| `style-default` | style, default | [Country area](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/styles/default.json) | 1.0 kB |
| `style-status` | style | [Recognized boundary or disputed area](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/styles/status.json) | 843 B |
| `style-adm1-units` | style | [First-level units per country](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/styles/adm1-units.json) | 968 B |
| `style-compactness` | style | [Outline compactness](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/styles/compactness.json) | 966 B |
| `thumbnail` | thumbnail | [Country Boundaries, rendered from the default style](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/adm0.thumb.png) | 201.2 kB |

## Provenance

[geoBoundaries CGAZ downloads (upstream source)](https://www.geoboundaries.org/globalDownloads.html).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.geoboundaries_adm0`, Iceberg format version 3, current snapshot `3506319276217092881`.
