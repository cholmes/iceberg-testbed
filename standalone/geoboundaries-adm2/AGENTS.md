# CGAZ ADM2 - Second-Level Administrative Boundaries: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/table/metadata/3dc318a0-9acf-47ef-9bcb-d519dd110a60.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**shapeType is the filter, not the row count.** Reading every row as one of the world's second-level units overcounts by 334. The stand-ins exist so that a global map has no holes, and they are first-level units wearing an ADM2 slot.

**Sorted in space, so a bbox predicate prunes.** The source was written in 193 row groups of 256 rows in spatial order. The Iceberg conversion kept the row order but rewrote the row groups: the four data files here hold 54 row groups of 30 to 3,719 rows. A bounding-box filter still reads some of them rather than all 98 MB, at a coarser grain than the source's. A reader that drops the statistics gets the right answer at full cost.

**What separates this from the ADM0 table.** Both are geoBoundaries CGAZ, same release, nearly the same columns. This level has a `shapeID` and many rows of simplified geometry, and it needs a `shapeType` filter before the rows mean what their name says. ADM0 has no `shapeID`, 218 rows of much denser geometry averaging about 430 kB each on disk, and every row is already a country or a disputed area. Use this one for subnational work; use ADM0 when a country outline has to be detailed.

## Recipes

Each one was run against the published table and states what it returned.

### How many rows are really ADM2 units

`shapeType` counted, alongside the unnamed rows in each class. The 312 ADM1 rows and the 2 ADM0 rows are stand-ins for countries with no second-level data.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT "shapeType", count(*) AS rows, count(*) FILTER (WHERE "shapeName" IS NULL) AS unnamed
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/table')
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 4 rows; the first is shapeType = ADM2, rows = 49015, unnamed = 37.

### The countries with the most second-level units

Genuine ADM2 rows only. The ranking reflects how finely each country subdivides itself, not its size.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT "shapeGroup", count(*) AS units
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/table')
WHERE "shapeType" = 'ADM2'
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is shapeGroup = BRA, units = 5570.

### Where the unnamed units are

The rows with no `shapeName`. They have geometry and a `shapeID`, so they are usable; they just cannot be labelled.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT "shapeGroup", count(*) AS unnamed_units
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/table')
WHERE "shapeName" IS NULL
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 3 rows; the first is shapeGroup = JPN, unnamed_units = 24.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `global`, `medium`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual, data | [Second-Level Administrative Boundaries, vector tiles to zoom 9](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/adm2.pmtiles) | 101.4 MB |
| `style-default` | style, default | [Second-level unit area](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/styles/default.json) | 1.0 kB |
| `style-units-per-country` | style | [Second-level units in this country](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/styles/units-per-country.json) | 981 B |
| `style-source-level` | style | [What each polygon really is](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/styles/source-level.json) | 912 B |
| `style-compactness` | style | [Outline compactness](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/styles/compactness.json) | 966 B |
| `thumbnail` | thumbnail | [Second-Level Administrative Boundaries, rendered from the default style](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/adm2.thumb.png) | 684.4 kB |

## Provenance

[geoBoundaries CGAZ downloads (upstream source)](https://www.geoboundaries.org/globalDownloads.html).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.geoboundaries_adm2`, Iceberg format version 3, current snapshot `6004872539197687556`.
