# CGAZ ADM0 - Country Boundaries

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

One polygon per country, from the geoBoundaries CGAZ composite: 218 outlines holding about 10 million vertices between them, so the row count says nothing about what a read costs.

218 rows. Produced by [geoBoundaries, William & Mary geoLab](https://www.geoboundaries.org/). The data is dated 2024-04-20; the current snapshot was committed 2026-12-03.

**Licence:** `CC-BY-4.0`. The [publisher's own terms](https://creativecommons.org/licenses/by/4.0/) are the licence. geoBoundaries publishes no single licence for CGAZ. It states that gbOpen is "available under licenses compatible with [CC-BY 4.0] or [ODbL]", that it aims for full CC BY compatibility in 2027, and that a CGAZ user should follow the terms of the release and its inputs. The CC-BY-4.0 identifier on this collection follows the Portolan source catalog this table was converted from, not a statement on geoboundaries.org.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

A row is a country or a disputed area, dissolved to a single outline. The Portolan source catalog attributes the outlines to the US Department of State's Large Scale International Boundaries file and says they carry far more detail than the CGAZ first and second levels; geoboundaries.org itself says only that disputed areas follow US Department of State definitions, and describes all CGAZ layers as simplified and gap filled. Measured here, Canada carries 528,021 vertices, Russia 417,837 and the United States 334,663. 198 rows are recognised countries and 20 are disputed areas carried as polygons of their own.

Beside each outline the table holds counts of the first and second level units inside it (`adm1_units`, `adm2_units`) and three measured shape figures (`area_km2`, `perimeter_km`, `compactness`).

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/table/metadata/7880e4da-1ebb-40ee-971a-17441ce683d2.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "shapeName", "shapeGroup", "shapeType"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/table/metadata/7880e4da-1ebb-40ee-971a-17441ce683d2.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is shapeName = Antarctica, shapeGroup = ATA, shapeType = ADM0.

## Schema

10 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

Every description below was read from [data.source.coop: geoboundaries-catalog](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `shapeName` | `string` | Name of the administrative unit, carried through byte for byte as geoBoundaries published it. Not normalized, not transliterated, and not unique: 37 ADM2 rows have no name at all and 31 second-level units are called Washington. The names collection carries a folded form for searching. |
| `shapeGroup` | `string` | ISO 3166-1 alpha-3 code of the country the unit belongs to. The 20 disputed-area rows carry a geoBoundaries-internal code instead, 111 through 129, except Western Sahara which uses ESH. All 218 values appear in all three boundary files, which is what makes the composite seamless. |
| `shapeType` | `string` | What the polygon actually is: ADM0 a country, ADM1 a first-level unit, ADM2 a second-level unit, DISP a disputed area. It is not always ADM0 in this file. CGAZ fills gaps with the next coarser level available for a country, and carries the disputed areas in all three files. Here: 198 ADM0 and 20 DISP. |
| `adm1_units` | `int` | Derived. How many rows the ADM1 collection holds for this shapeGroup. 1 means the composite has no first-level breakdown for that country and carries its ADM0 polygon in the ADM1 file instead. Ranges from 1 to 83. |
| `adm2_units` | `int` | Derived. How many rows the ADM2 collection holds for this shapeGroup. Ranges from 1 to 5,570, the latter being Brazil. |
| `area_km2` | `double` | Derived. Geodesic area of the polygon in square kilometres on the WGS 84 ellipsoid. Measured from the simplified CGAZ geometry, so it is not the unit's official area. Agrees with the NSIDC EASE-Grid 2.0 Global projection that geoBoundaries says it uses for its own published area statistics to better than 0.01% on 211 of the 218 ADM0 rows, and to better than 0.4% on all of them; the outliers are units with long straight-line borders. |
| `perimeter_km` | `double` | Derived. Geodesic perimeter in kilometres on the WGS 84 ellipsoid, from the simplified CGAZ geometry. |
| `compactness` | `double` | Derived. Polsby-Popper ratio, 4*pi*area/perimeter^2. 1.0 for a circle, falling towards 0 as an outline gets long or fragmented, so it separates archipelagos and river-defined units from blocky inland ones. Computed on the simplified geometry, so it reads lower than it would on the full-resolution single-country files. |
| `bbox` | `struct` | GeoParquet 1.1 bbox covering struct, with xmin, ymin, xmax and ymax as doubles in CRS84. A reader prunes row groups on this without decoding any geometry. It is also the extent to fly a map to. |
| `geometry` | `geometry(OGC:CRS84)` | Polygon or MultiPolygon as WKB, in CRS84 (longitude, latitude on WGS 84). The upstream GeoPackage declares no CRS at all; these are the same coordinates with EPSG:4326 assigned, not reprojected. |

`area_km2`, `perimeter_km`: read from [data.source.coop: geoboundaries-catalog](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/AGENTS.md).

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`shapeType` ([https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/collection.json](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/collection.json)):

- `ADM0`: 198
- `DISP`: 20

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `huge-geometries`, `few-rows`, `antimeridian`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- 20 of the 218 units are disputed areas, `shapeType = 'DISP'`, and their `shapeGroup` is a sequence number rather than an ISO 3166-1 code: Abyei is `111`, Aksai Chin `112`. A join on `shapeGroup` against an ISO code list silently drops them.
- 87 of the 218 upstream geometries were not OGC-valid and were repaired with `ST_MakeValid` and `ST_CollectionExtract` before publication. This copy is valid; the original GeoPackage is not, so an area or a vertex count computed here can differ slightly from one computed on the source.
- Any query that touches `geometry` reads tens of megabytes. Counting vertices across the table takes about half a minute over the network against a few seconds for the same query on the attribute columns.
- Boundaries are a political statement. geoBoundaries composites country submissions against a US State Department file, and carrying a disputed area as a row is itself a choice.

## Suggested uses

- Testing that a reader uses row-group statistics. 218 units in 94 MB is the case where fetching one row cheaply and fetching the table are visibly different operations.
- Country outlines at full detail, when a simplified boundary would lose the coastline.
- Checking how a client handles very large single geometries, including a multipolygon that crosses the antimeridian.

## Uses this data does not support

- Web mapping at low zoom. These outlines are unsimplified; the source catalog publishes a simplified display file for that, at 7.5 MB against 104.
- Treating `shapeGroup` as an ISO 3166-1 code without filtering `shapeType`. 20 rows carry a sequence number instead.
- Any authority about where a border runs. This is one composite of several sources, and the disputed rows exist because the question is open.

## Sources

- [geoBoundaries CGAZ downloads](https://www.geoboundaries.org/globalDownloads.html)
- [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/collection.json). Documents the row-group layout, the display file, and that CGAZ ADM0 publishes no shapeID.

<!-- claim-check: shapeGroup is unique across the 198 country rows, so it is usable as a key for them.
SELECT "shapeGroup", count(*) AS units
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/table')
WHERE "shapeType" = 'ADM0'
GROUP BY 1
HAVING count(*) > 1;
-->
