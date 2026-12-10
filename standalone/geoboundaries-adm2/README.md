# CGAZ ADM2 - Second-Level Administrative Boundaries

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Second-level administrative units worldwide from the geoBoundaries CGAZ composite: counties, districts, municipalities and communes, spatially sorted so a regional view reads a fraction of the table.

49,349 rows. Produced by [geoBoundaries, William & Mary geoLab](https://www.geoboundaries.org/). The data is dated 2024-04-20; the current snapshot was committed 2026-12-03.

**Licence:** `CC-BY-4.0`. The [publisher's own terms](https://creativecommons.org/licenses/by/4.0/) are the licence. geoBoundaries publishes no single licence for CGAZ. It states that gbOpen is "available under licenses compatible with [CC-BY 4.0] or [ODbL]", aims for full CC BY compatibility in 2027, and asks for attribution to geoBoundaries. The CC-BY-4.0 identifier here follows the Portolan source catalog this table was converted from.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

A row is the unit one level below a province or state: a US county, a Brazilian municipality, a French commune. Brazil contributes 5,570 rows, Romania 3,235, the United States 3,231, Mexico 2,457 and China 2,370, which is as much a statement about how each country subdivides itself as about geography.

Beside the geometry each row carries `shapeID`, the parent country's `shapeGroup`, how many units that country has (`country_units`), and measured `area_km2`, `perimeter_km` and `compactness`.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/table/metadata/3dc318a0-9acf-47ef-9bcb-d519dd110a60.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "shapeName", "shapeID", "shapeGroup"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/table/metadata/3dc318a0-9acf-47ef-9bcb-d519dd110a60.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is shapeName = Antarctica, shapeID = 39004313B39422738209134, shapeGroup = ATA.

## Schema

10 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

Every description below was read from [data.source.coop: geoboundaries-catalog](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `shapeName` | `string` | Name of the administrative unit, carried through byte for byte as geoBoundaries published it. Not normalized, not transliterated, and not unique: 37 ADM2 rows have no name at all and 31 second-level units are called Washington. The names collection carries a folded form for searching. |
| `shapeID` | `string` | geoBoundaries shape identifier, and the join key back to this file from the names collection. It is the numeric part of the source boundary's geoBoundaries boundaryID, then the letter B, then an integer unique to the shape within that boundary, for example 12653393B40111500734429 against boundaryID AFG-ADM1-12653393. The prefix is therefore constant for every unit of one country at one level, and changes only when the underlying source data changes. The 20 disputed-area rows instead carry DIS001 to DIS020. Unique within this file. |
| `shapeGroup` | `string` | ISO 3166-1 alpha-3 code of the country the unit belongs to. The 20 disputed-area rows carry a geoBoundaries-internal code instead, 111 through 129, except Western Sahara which uses ESH. All 218 values appear in all three boundary files, which is what makes the composite seamless. |
| `shapeType` | `string` | What the polygon actually is: ADM0 a country, ADM1 a first-level unit, ADM2 a second-level unit, DISP a disputed area. It is not always ADM2 in this file. CGAZ fills gaps with the next coarser level available for a country, and carries the disputed areas in all three files. Here: 49,015 ADM2, 312 ADM1, 20 DISP and 2 ADM0. |
| `country_units` | `int` | Derived. How many rows of this file share this row's shapeGroup, which is how many level-2 units the composite holds for that country. Counted over this file only. |
| `area_km2` | `double` | Derived. Geodesic area of the polygon in square kilometres on the WGS 84 ellipsoid. Measured from the simplified CGAZ geometry, so it is not the unit's official area. Agrees to better than 0.01% with the NSIDC EASE-Grid 2.0 Global projection that geoBoundaries says it uses for its own published area statistics. |
| `perimeter_km` | `double` | Derived. Geodesic perimeter in kilometres on the WGS 84 ellipsoid, from the simplified CGAZ geometry. |
| `compactness` | `double` | Derived. Polsby-Popper ratio, 4*pi*area/perimeter^2. 1.0 for a circle, falling towards 0 as an outline gets long or fragmented, so it separates archipelagos and river-defined units from blocky inland ones. Computed on the simplified geometry, so it reads lower than it would on the full-resolution single-country files. |
| `bbox` | `struct` | GeoParquet 1.1 bbox covering struct, with xmin, ymin, xmax and ymax as doubles in CRS84. A reader prunes row groups on this without decoding any geometry. It is also the extent to fly a map to. |
| `geometry` | `geometry(OGC:CRS84)` | Polygon or MultiPolygon as WKB, in CRS84 (longitude, latitude on WGS 84). The upstream GeoPackage declares no CRS at all; these are the same coordinates with EPSG:4326 assigned, not reprojected. |

`area_km2`, `perimeter_km`: read from [data.source.coop: geoboundaries-catalog](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/AGENTS.md).

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`shapeType` ([https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json)):

- `ADM0`: 2
- `ADM1`: 312
- `ADM2`: 49015
- `DISP`: 20

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `global`, `medium`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- 334 of the 49,349 units are not second-level units. 312 are first-level units standing in for countries that publish no second-level breakdown, 20 are disputed areas and 2 are whole countries. Any query that means "counties and municipalities" has to filter `shapeType = 'ADM2'`, which leaves 49,015 rows.
- 37 rows have no `shapeName`: 24 in Japan, 12 in Turkmenistan and 1 in China. They are otherwise real rows with valid geometry.
- `shapeName` is not unique. 31 units in the table are called "Washington", and 26 each are called "Jefferson" and "Franklin". Join on `shapeID`. The claim check below is the count.
- 843 of the 49,349 geometries were repaired from upstream invalidity before publication. One repair, Sabaya in Bolivia, changed the measured area by about 10%, because a self-overlapping ring had been cancelling part of the polygon's signed area. The `area_km2` column here is therefore not always the figure the source GeoPackage would give.
- The geometry is the CGAZ simplified composite, so unit boundaries do not close exactly against the unsimplified country outlines in `geoboundaries-adm0`.

## Suggested uses

- Testing whether a client prunes row groups on a spatially sorted global table: a regional bbox should read far less than 98 MB.
- Subnational joins and choropleths, on `shapeID`, after filtering `shapeType = 'ADM2'`.
- Comparing how countries subdivide themselves, from `country_units`.

## Uses this data does not support

- Counting the world's second-level units from the row count. 334 rows are something else.
- Joining or labelling on `shapeName`. It repeats and is sometimes absent.
- Area measurement that has to match the upstream file. 843 geometries were repaired here and at least one changed area by about 10%.

## Sources

- [geoBoundaries CGAZ downloads](https://www.geoboundaries.org/globalDownloads.html)
- [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json). Documents the row-group layout, the stand-in rows, the unnamed rows and the geometry repairs.
