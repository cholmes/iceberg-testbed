# NHD waterbodies, hydrologic region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-waterbody/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Standing water as polygons: lakes, reservoirs, ponds, playas, swamps and the wide parts of rivers that are mapped as area rather than line.

112,407 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

## What this describes

California's standing water is mostly not natural. The large polygons in this table are reservoirs behind dams, and the small ones are farm ponds, settling basins and the seasonal playas of the closed basins in the south east. `FCode` separates them: a lake or pond, a reservoir with its construction material and its purpose, a swamp or marsh, a playa, an estuary. A reservoir polygon is the surface at the mapped stage, not at today's stage, so the table says where water can be, not where it is.

Each waterbody is tied into the flow network through the flowlines drawn across it: a flowline with `FType = 558` and this waterbody's `Permanent_Identifier` in `WBArea_Permanent_Identifier` is the artificial path that carries flow from the inlet to the outlet.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-waterbody/table/metadata/2227a25e-1f44-422b-b25c-b714fa2f247b.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### The ten largest waterbodies, five shown

A full scan of two columns over every row. The geometry column is never fetched.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "GNIS_Name", round("AreaSqKm", 2) AS area_sq_km
FROM hydro.nhdplus_hr.nhd_waterbody
WHERE "GNIS_Name" IS NOT NULL
ORDER BY area_sq_km DESC
LIMIT 5;
```

Returns 5 rows; the first is GNIS_Name = Salton Sea, area_sq_km = 943.31.

## Schema

16 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `Permanent_Identifier` | `string` | USGS's 40-character globally-unique identifier for this lake or reservoir polygon; not unique here because features that straddle a VPU boundary are split and the pieces share one identifier. | [NHD Data Dictionary — Feature Classes, Permanent_Identifier](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `FDate` | `timestamp` | The date USGS last modified this feature's attribution. | [NHD Data Dictionary — Feature Classes, FDate](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `Resolution` | `int` | The nominal source scale this feature was captured or maintained at. Every flowline, waterbody and area feature in this release is Resolution=2 (High), consistent with this being the NHD *High Resolution* product. | [NHD Data Dictionary — Feature Domains, Resolution domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `GNIS_ID` | `string` | The permanent, unique number assigned by the Geographic Names Information System (GNIS) to the name applied to this feature, null when the feature has no GNIS name. | [NHD Data Dictionary — Feature Classes, GNIS_ID](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `GNIS_Name` | `string` | The GNIS-recognized proper name of this feature (for example a named creek, lake or canal), null when the feature has no official name. | [NHD Data Dictionary — Feature Classes, GNIS_Name](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `AreaSqKm` | `double` | The waterbody's area, in square kilometers, based on an Albers Equal Area projection (not the geometry as delivered here). | [NHD Data Dictionary — Feature Classes, AreaSqKm](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `Elevation` | `double` | The waterbody's water-surface elevation, relative to the vertical datum used for the source DEM (NAVD88 per the NHDPlus HR User's Guide), null when not surveyed. The documented domain runs from -400 to 9000 (units not stated on the domain page; context elsewhere in the guide implies meters). Not confirmed: The domain page gives only a min/max range (-400 to 9000) with no stated unit; the unit was not confirmed in a source actually opened for this column specifically. | [NHD Data Dictionary — Feature Domains, ElevationRange domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `ReachCode` | `string` | The 14-digit reach code assigned to this waterbody, whose first 8 digits are the wbd-hu8 HUC8 it falls in; null for waterbodies with no reach assignment. | [NHD Data Dictionary — Feature Classes, ReachCode](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `FType` | `int` | The 3-digit feature-type group this waterbody's FCode belongs to. | [NHD Data Dictionary — Feature Domains, FType groups](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `FCode` | `int` | The 5-digit feature code classifying this waterbody (for example a specific kind of stream, canal, pipeline, lake or reservoir). Decoded in full, including the attributes it implies (construction material, hydrographic category, and so on), by the nhd-fcode lookup table. | [NHD Data Dictionary — Feature Classes, FCode](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `VisibilityFilter` | `int` | The coarsest map scale at which USGS cartography still draws this feature; a larger number is a smaller-scale (more zoomed-out) map. 95,156 of 112,407 waterbodies here are VisibilityFilter=0 (not evaluated). | [NHD Data Dictionary — Feature Domains, VisibilityFilter domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `Shape_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). | [NHD Data Dictionary — Feature Classes, Shape_Length](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `Shape_Area` | `double` | The area of the polygon as stored, in the units of its coordinate reference system squared (NAD83 geographic, so square degrees, not square metres). | [NHD Data Dictionary — Feature Classes, Shape_Area](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `NHDPlusID` | `long` | The identifier shared with this waterbody's NHDPlus HR record; not a flowline identifier despite the field's generic alias in the data dictionary. | [NHD Data Dictionary — Feature Classes, NHDPlusID](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `VPUID` | `string` | The NHDPlus HR vector-processing unit (VPU) this row was processed in; matches a wbd-hu4 HUC4 code (one of the ten HU4 units making up hydrologic region 18). | [NHD Data Dictionary — Feature Classes, VPUID](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `geometry` | `geometry(EPSG:4269)` | The feature's multipolygon geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. | measured, see below |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`Resolution` ([NHD Data Dictionary — Feature Domains, Resolution domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `1`: Local (source scale finer than 1:12,000)
- `2`: High (source scale 1:24,000 to 1:12,000)
- `3`: Medium (source scale 1:100,000)

`FType` ([NHD Data Dictionary — Feature Domains, FType groups](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `361`: Playa
- `378`: IceMass
- `390`: LakePond
- `436`: Reservoir
- `466`: SwampMarsh
- `493`: Estuary

`VisibilityFilter` ([NHD Data Dictionary — Feature Domains, VisibilityFilter domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `0`: Not evaluated (no visibility scale has been assigned)
- `100000`: Visible at 1:100,000 or larger scale
- `1000000`: Visible at 1:1,000,000 or larger scale
- `2000000`: Visible at 1:2,000,000 or larger scale
- `24000`: Visible at 1:24,000 or larger scale
- `250000`: Visible at 1:250,000 or larger scale
- `50000`: Visible at 1:50,000 or larger scale
- `500000`: Visible at 1:500,000 or larger scale
- `5000000`: Visible at 1:5,000,000 or larger scale

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.nhd_waterbody) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `medium`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- 25 of the 112,407 geometries fail `ST_IsValid` in DuckDB 2.0.1, as published. Nothing was repaired.
- `Elevation` has no stated unit. The NHD feature-domains page gives the `ElevationRange` domain as a range of -400 to 9000 and names no unit; the User's Guide implies metres elsewhere but not for this column, so this catalog publishes the column as a stated gap rather than asserting metres.
- The Z coordinate the source carries on this layer was dropped with the rest, so the elevation of a waterbody is only in the `Elevation` column, not in its geometry.
- 407 flowlines name a `WBArea_Permanent_Identifier` that matches neither this table nor `nhd-area`.

## Sources

- [NHD Data Dictionary: feature classes (NHDWaterbody)](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes)
- [NHD Data Dictionary: feature domains (ElevationRange, ReservoirType)](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)
