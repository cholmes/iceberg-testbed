# NHD feature code lookup

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-fcode/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The lookup that turns an `FCode` integer into English. Every flowline, waterbody and area feature in the group carries an `FCode`, and this is the only table that says what one means.

122 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

## What this describes

NHD does not classify a feature with a word. It classifies with a five-digit code whose first three digits are the feature type (460 stream or river, 336 canal or ditch, 390 lake or pond) and whose last two select among the attributes that type can carry. A canal's code says whether it is lined and what it is for; a reservoir's says its construction material and whether it is above or below ground. The code is compact, and it is unreadable without this table.

Publishing the domain as a table rather than as prose is the point: a client joins to it instead of shipping a copy of the code list that goes stale.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-fcode/table/metadata/v1.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### Five codes and what they mean

One data file, one row group, 15.8 kB: the whole table arrives in a single read.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "FCode", "Description", "HydrographicCategory"
FROM hydro.nhdplus_hr.nhd_fcode
ORDER BY "FCode"
LIMIT 5;
```

Returns 5 rows; the first is FCode = 30700, Description = Area to be Submerged, HydrographicCategory =  .

## Schema

12 columns and no geometry column: this table is mapped by joining it to one that has geometry.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `FCode` | `int` | The 5-digit feature code this row decodes, shared by every flowline, waterbody and area table in the group (122 codes used across the group's spatial tables, all present here). | [NHD Data Dictionary — Feature Classes, FCode](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `Description` | `string` | The full plain-text name of this feature code (for example 'StreamRiver: Hydrographic Category = Perennial'), combining the base feature type with the sub-attributes that distinguish this particular code within it. | [NHD Data Dictionary — Feature Domains, FCode domain descriptions](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `CanalDitchType` | `string` | For CanalDitch codes (FType 336), which kind of canal or ditch this is; a single space ' ' (not a true null) marks codes where this attribute does not apply, distinct from the 25 rows that are genuinely null. | [NHD Data Dictionary — Feature Domains, CanalDitchType domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `ConstructionMaterial` | `string` | For DamWeir and some Reservoir codes, the predominant material of construction. | [NHD Data Dictionary — Feature Domains, ConstructionMaterial domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `HydrographicCategory` | `string` | For StreamRiver and LakePond codes, how much of the year the feature holds water. | [NHD Data Dictionary — Feature Domains, HydrographicCategory domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `InundationControlStatus` | `string` | For InundationArea codes, whether flooding at the feature is controlled. | [NHD Data Dictionary — Feature Domains, InundationControlStatus domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `OperationalStatus` | `string` | For Pipeline and similar codes, the feature's operational status. In this release every non-null value is the ' ' not-applicable sentinel (95 rows); no code here actually has a decoded operational status, and 27 rows are null. Not confirmed: The domain's real value set (for example In Use / Not in Use / Under Construction / Abandoned) was not confirmed in the pages opened, because no row in this data has a non-sentinel, non-null value to check against it. | [NHD Data Dictionary — Feature Domains, OperationalStatus domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `PipelineType` | `string` | For Pipeline codes (FType 428), what the pipeline is used for. | [NHD Data Dictionary — Feature Domains, PipelineType domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `PositionalAccuracy` | `string` | For UndergroundConduit codes, how confidently the feature's location is known. | [NHD Data Dictionary — Feature Domains, PositionalAccuracy domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `RelationshipToSurface` | `string` | For Pipeline codes, how the pipeline relates to the ground surface. | [NHD Data Dictionary — Feature Domains, RelationshipToSurface domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `ReservoirType` | `string` | For Reservoir codes (FType 436), what the reservoir is used for. | [NHD Data Dictionary — Feature Domains, ReservoirType domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `Stage` | `string` | For LakePond codes, what water-level condition the feature's mapped extent represents. | [NHD Data Dictionary — Feature Domains, Stage domain (inferred from LakePond FCode descriptions)](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`CanalDitchType` ([NHD Data Dictionary — Feature Domains, CanalDitchType domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `Aqueduct`: Transports domestic or industrial water by gravity
- `Stormwater`: Conveys stormwater runoff

`ConstructionMaterial` ([NHD Data Dictionary — Feature Domains, ConstructionMaterial domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `Earthen`: Built from earth/soil
- `Nonearthen`: Built from concrete, brick, stone, etc.

`HydrographicCategory` ([NHD Data Dictionary — Feature Domains, HydrographicCategory domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `Ephemeral`: Water only during or after a local rainstorm or heavy snowmelt
- `Intermittent`: Water for part of the year, more than just after rainstorms
- `Perennial`: Water throughout the year except infrequent severe drought

`InundationControlStatus` ([NHD Data Dictionary — Feature Domains, InundationControlStatus domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `Controlled`: Flooding is controlled (for example by a levee or dam)
- `Not Controlled`: Flooding is not controlled

`PipelineType` ([NHD Data Dictionary — Feature Domains, PipelineType domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `Aqueduct`: Carries water by gravity
- `General Case`: General-purpose pipeline
- `Penstock`: Carries water to a hydroelectric turbine
- `Siphon`: Siphon pipeline
- `Stormwater`: Carries stormwater

`PositionalAccuracy` ([NHD Data Dictionary — Feature Domains, PositionalAccuracy domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `Approximate`: Positioned to within about 0.1 inch at map scale
- `Definite`: Precisely located
- `Indefinite`: Location not well constrained

`RelationshipToSurface` ([NHD Data Dictionary — Feature Domains, RelationshipToSurface domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `Abovewater`: Above the water surface
- `At or Near`: At or near the surface
- `Elevated`: Elevated above the surface
- `Underground`: Below ground
- `Underwater`: Below the water surface

`ReservoirType` ([NHD Data Dictionary — Feature Domains, ReservoirType domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `Aquaculture`: Fish/shellfish farming pond
- `Cooling Pond`: Industrial cooling water
- `Decorative Pool`: Ornamental pool
- `Disposal`: Waste disposal reservoir
- `Evaporator`: Natural evaporation to harvest mineral concentrates
- `Filtration Pond`: Water filtration
- `Settling Pond`: Sediment settling
- `Sewage Treatment Pond`: Sewage treatment
- `Swimming Pool`: Swimming pool
- `Tailings Pond`: Mine tailings storage
- `Treatment`: General water treatment
- `Water Storage`: General water storage

`Stage` ([NHD Data Dictionary — Feature Domains, Stage domain (inferred from LakePond FCode descriptions)](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `Average water Elevation`: Mapped at average water elevation
- `Date of Photography`: Mapped at the water level on the date aerial photography was taken
- `Flood Elevation`: Mapped at flood elevation
- `High Water Elevation`: Mapped at high water
- `Normal Pool`: Mapped at normal pool elevation
- `Spillway Elevation`: Mapped at spillway elevation

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `no-geometry`, `tiny`, `attribute-table`, `lookup-table`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- This holds the codes used in region 18, not the whole national NHD domain. A code from another region will not resolve here.
- `OperationalStatus` is a single space on all 95 of its non-null rows and null on the other 27, so no code in this release carries a decoded operational status. Its real value set could not be confirmed against any data, and the column is published as a stated gap.
- `Stage` is populated for the codes that have a stage and blank for the rest, which is a different blank from null.

## Sources

- [NHD Data Dictionary: feature domains](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains). The FCode and FType group definitions and every sub-attribute domain this table's columns come from.

<!-- claim-check: FCode identifies a row: the lookup has no duplicate code.
SELECT "FCode", count(*) AS rows_sharing_this_code
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-fcode/table')
GROUP BY 1 HAVING count(*) > 1;
-->
