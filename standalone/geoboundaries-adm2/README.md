# CGAZ ADM2 - Second-Level Administrative Boundaries

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

49,349 rows. Produced by [geoBoundaries, William & Mary geoLab](https://www.geoboundaries.org/). The data is dated 2024-04-20; the current snapshot was committed 2026-12-03.

**Licence:** `CC-BY-4.0`. The [publisher's own terms](https://creativecommons.org/licenses/by/4.0/) are the licence. geoBoundaries states that the CGAZ release is licensed CC BY 4.0.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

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

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `shapeName` | `string` | Name of the administrative unit, carried through byte for byte as geoBoundaries published it. Not normalized, not transliterated, and not unique: 37 ADM2 rows have no name at all and 32 second-level units are called Washington. The names collection carries a folded form for searching. | [table:columns.shapeName](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json) |
| `shapeID` | `string` | geoBoundaries shape identifier, and the join key back to this file from the names collection. It is the numeric part of the source boundary's geoBoundaries boundaryID, then the letter B, then an integer unique to the shape within that boundary, for example 12653393B40111500734429 against boundaryID AFG-ADM1-12653393. The prefix is therefore constant for every unit of one country at one level, and changes only when the underlying source data changes. The 20 disputed-area rows instead carry DIS001 to DIS020. Unique within this file. | [table:columns.shapeID](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json) |
| `shapeGroup` | `string` | ISO 3166-1 alpha-3 code of the country the unit belongs to. The 20 disputed-area rows carry a geoBoundaries-internal code instead, 111 through 129, except Western Sahara which uses ESH. All 218 values appear in all three boundary files, which is what makes the composite seamless. | [table:columns.shapeGroup](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json) |
| `shapeType` | `string` | What the polygon actually is: ADM0 a country, ADM1 a first-level unit, ADM2 a second-level unit, DISP a disputed area. It is not always ADM2 in this file. CGAZ fills gaps with the next coarser level available for a country, and carries the disputed areas in all three files. Here: 49,015 ADM2, 312 ADM1, 20 DISP and 2 ADM0. | [data.source.coop: geoboundaries-catalog](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json) |
| `country_units` | `int` | Derived. How many rows of this file share this row's shapeGroup, which is how many level-2 units the composite holds for that country. Counted over this file only. | [table:columns.country_units](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json) |
| `area_km2` | `double` | Derived. Geodesic area of the polygon in square kilometres on the WGS 84 ellipsoid. Measured from the simplified CGAZ geometry, so it is not the unit's official area. Agrees to better than 0.01% with the NSIDC EASE-Grid 2.0 Global projection that geoBoundaries says it uses for its own published area statistics. | [data.source.coop: geoboundaries-catalog](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/AGENTS.md) |
| `perimeter_km` | `double` | Derived. Geodesic perimeter in kilometres on the WGS 84 ellipsoid, from the simplified CGAZ geometry. | [data.source.coop: geoboundaries-catalog](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/AGENTS.md) |
| `compactness` | `double` | Derived. Polsby-Popper ratio, 4*pi*area/perimeter^2. 1.0 for a circle, falling towards 0 as an outline gets long or fragmented, so it separates archipelagos and river-defined units from blocky inland ones. Computed on the simplified geometry, so it reads lower than it would on the full-resolution single-country files. | [table:columns.compactness](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json) |
| `bbox` | `struct` | GeoParquet 1.1 bbox covering struct, with xmin, ymin, xmax and ymax as doubles in CRS84. A reader prunes row groups on this without decoding any geometry. It is also the extent to fly a map to. | [table:columns.bbox](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json) |
| `geometry` | `geometry(OGC:CRS84)` | Polygon or MultiPolygon as WKB, in CRS84 (longitude, latitude on WGS 84). The upstream GeoPackage declares no CRS at all; these are the same coordinates with EPSG:4326 assigned, not reprojected. | [table:columns.geometry](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json) |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`shapeType` ([https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json)):

- `ADM0`: 2
- `ADM1`: 312
- `ADM2`: 49015
- `DISP`: 20

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `global`, `medium`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.
