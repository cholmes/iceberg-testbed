# NHDPlus HR flowlines, hydrologic region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Every mapped stream, river, canal, ditch and connector in hydrologic region 18, as a line. This is the spine of the group: nine of the other fourteen tables join to it, and the four that carry no geometry of their own are only mappable through it.

1,943,065 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

## What this describes

A flowline is one reach of moving water: the segment between two confluences, or between a confluence and a lake outlet. Cut that way, California's surface drainage comes to just under two million segments, from the Sacramento below Shasta down to a ditch behind a field in the Imperial Valley. The lines are not all natural. `FCode` separates a stream or river from a canal or ditch, a pipeline, an artificial path drawn through a lake to keep the network connected, and a connector drawn where the water goes underground or the mapping stops. In a state that moves much of its water through aqueducts, that distinction is the difference between a watershed and a plumbing diagram, and a query that ignores it gets both at once.

`LengthKM` is the reach's length as USGS computed it, and `ReachCode` is its address: the first eight characters are the subbasin it drains, which is how a flowline is summarised to a watershed without a spatial join.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table/metadata/b4f84a2e-5889-48ad-8045-dcd2f8629276.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### Five named reaches

Reads one row group of one data file: the metadata says which file, the file's footer says which row group, and only those bytes move.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "GNIS_Name", "ReachCode", round("LengthKM", 3) AS length_km
FROM hydro.nhdplus_hr.nhd_flowline
WHERE "GNIS_Name" IS NOT NULL
LIMIT 5;
```

Returns 5 rows; the first is GNIS_Name = Eagle Creek, ReachCode = 18040010003765, length_km = 0.129.

## Schema

19 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `Permanent_Identifier` | `string` | USGS's 40-character globally-unique identifier (GUID) for this flowline feature in The National Map, independent of NHDPlusID. | [NHD Data Dictionary — Feature Classes, Permanent_Identifier](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `FDate` | `timestamp` | The date USGS last modified this feature's attribution. | [NHD Data Dictionary — Feature Classes, FDate](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `Resolution` | `int` | The nominal source scale this feature was captured or maintained at. Every flowline, waterbody and area feature in this release is Resolution=2 (High), consistent with this being the NHD *High Resolution* product. | [NHD Data Dictionary — Feature Domains, Resolution domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `GNIS_ID` | `string` | The permanent, unique number assigned by the Geographic Names Information System (GNIS) to the name applied to this feature, null when the feature has no GNIS name. | [NHD Data Dictionary — Feature Classes, GNIS_ID](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `GNIS_Name` | `string` | The GNIS-recognized proper name of this feature (for example a named creek, lake or canal), null when the feature has no official name. | [NHD Data Dictionary — Feature Classes, GNIS_Name](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `LengthKM` | `double` | The length of the flowline, in kilometers, computed by USGS when the data were in an Albers Equal Area projection (not from the geometry as delivered here). | [NHD Data Dictionary — Feature Classes, LengthKM](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `ReachCode` | `string` | The 14-digit reach identifier for this flowline: the first 8 digits are its wbd-hu8 HUC8, the last 6 are a sequential number assigned within that HUC8 (not necessarily in any particular order). | [NHD Data Dictionary — Feature Classes, ReachCode](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `FlowDir` | `int` | Whether a flow direction has been established for this flowline relative to how its vertices were digitized. 71,538 flowlines (the ones with no VAA or EROM row, and InNetwork=0) are FlowDir=0. | [NHD Data Dictionary — Feature Domains, HydroFlowDirections domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `WBArea_Permanent_Identifier` | `string` | The Permanent_Identifier of the nhd-waterbody or nhd-area polygon this flowline runs through; null when it runs through neither. | [NHD Data Dictionary — Feature Classes, WBArea_Permanent_Identifier](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `FType` | `int` | The 3-digit feature-type group this flowline's FCode belongs to (the first 3 digits of FCode). | [NHD Data Dictionary — Feature Domains, FType groups](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `FCode` | `int` | The 5-digit feature code classifying this flowline (for example a specific kind of stream, canal, pipeline, lake or reservoir). Decoded in full, including the attributes it implies (construction material, hydrographic category, and so on), by the nhd-fcode lookup table. | [NHD Data Dictionary — Feature Classes, FCode](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `MainPath` | `int` | A legacy NHD geometric-network field marking the main path at a confluence or divergence. Every one of the 1,943,065 flowlines here is MainPath=0 (Unspecified); it is not populated in this release and StreamOrde/StreamCalc/Divergence in nhdplus-flowline-vaa are the fields NHDPlus HR actually uses for this. | [NHD Data Dictionary — Feature Domains, MainPath domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `InNetwork` | `int` | Whether this flowline is part of the NHDPlus HR hydrologic network (and so has a row in nhdplus-flowline-vaa and nhdplus-eromma). 71,538 of 1,943,065 flowlines are InNetwork=0. | [NHD Data Dictionary — Feature Classes, InNetwork](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `VisibilityFilter` | `int` | The coarsest map scale at which USGS cartography still draws this feature; a larger number is a smaller-scale (more zoomed-out) map. 1,792,730 of 1,943,065 flowlines here are VisibilityFilter=0 (not evaluated), so most flowlines carry no cartographic-scale hint at all. | [NHD Data Dictionary — Feature Domains, VisibilityFilter domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains) |
| `Shape_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). | [NHD Data Dictionary — Feature Classes, Shape_Length](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `NHDPlusID` | `long` | The unique identifier for this flowline, found only in NHDPlus HR (not plain NHD); the key every VAA, EROM and catchment row joins back to. | [NHD Data Dictionary — Feature Classes, NHDPlusID](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `VPUID` | `string` | The NHDPlus HR vector-processing unit (VPU) this row was processed in; matches a wbd-hu4 HUC4 code (one of the ten HU4 units making up hydrologic region 18). | [NHD Data Dictionary — Feature Classes, VPUID](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `Enabled` | `int` | Whether this feature can participate in an Esri geometric network. Every one of the 1,943,065 flowlines here is Enabled=1; the field is a legacy ArcGIS artifact, not an NHDPlus HR analytic attribute. | [NHD Data Dictionary — Feature Classes, Enabled; Feature Domains, Enabled domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `geometry` | `geometry(EPSG:4269)` | The feature's multilinestring geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. | measured, see below |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`Resolution` ([NHD Data Dictionary — Feature Domains, Resolution domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `1`: Local (source scale finer than 1:12,000)
- `2`: High (source scale 1:24,000 to 1:12,000)
- `3`: Medium (source scale 1:100,000)

`FlowDir` ([NHD Data Dictionary — Feature Domains, HydroFlowDirections domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `0`: Uninitialized (no flow direction established)
- `1`: WithDigitized (flows in the direction the line was digitized)

`FType` ([NHD Data Dictionary — Feature Domains, FType groups](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `334`: Connector
- `336`: CanalDitch
- `420`: UndergroundConduit
- `428`: Pipeline
- `460`: StreamRiver
- `558`: ArtificialPath
- `566`: Coastline

`MainPath` ([NHD Data Dictionary — Feature Domains, MainPath domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `0`: Unspecified
- `1`: Confluence Main
- `2`: Divergence Main
- `3`: Both Confluence Main and Divergence Main

`InNetwork` ([NHD Data Dictionary — Feature Classes, InNetwork](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes)):

- `0`: Not in the NHDPlus network
- `1`: In the NHDPlus network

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

`Enabled` ([NHD Data Dictionary — Feature Classes, Enabled; Feature Domains, Enabled domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes)):

- `0`: Not enabled
- `1`: Enabled

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.nhd_flowline) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `lines`, `large`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- The M coordinate is gone. In the source, a flowline's M is the measure along the reach, which is how NHD locates an event (a gauge, a dam, a water-quality sample) on a line. DuckDB 2.0.1 cannot write it, so this table cannot place an event by measure. `FromMeas` and `ToMeas` in the value-added attributes are the reach's own measure endpoints and survive; the per-vertex measures do not.
- `MainPath` is 0 on every row and `Enabled` is 1 on every row. Both are legacy ArcGIS geometric-network fields. What NHDPlus HR actually uses for the same purpose is `StreamOrde` and `Divergence` in `nhdplus-flowline-vaa`.
- `VisibilityFilter` is 0 on 1,792,730 of the 1,943,065 rows, and 0 means "not evaluated", not "always visible". Filtering on it drops most of the network.
- 71,538 flowlines have no row in `nhdplus-flowline-vaa` and none in `nhdplus-eromma`, so stream order and modelled flow are missing for them. 115,730 have no catchment.

## Sources

- [NHD Data Dictionary: feature classes (NHDFlowline)](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes). Where Permanent_Identifier, ReachCode, LengthKM, FCode, FType and VPUID are defined.
- [NHD Data Dictionary: feature domains](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains). The Resolution, MainPath, VisibilityFilter and HydroFlowDirections domains.

<!-- claim-check: NHDPlusID identifies a flowline: no two rows of this table share one.
SELECT "NHDPlusID", count(*) AS rows_sharing_this_id
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table')
GROUP BY 1 HAVING count(*) > 1;
-->
