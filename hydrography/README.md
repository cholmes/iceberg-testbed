# Hydrography: NHDPlus HR for California

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/catalog.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

15 tables that describe where water goes in California: every mapped stream, canal and ditch, the lakes and reservoirs they run through, the patch of land that drains into each one, and the nested watershed boundaries those patches sit inside. They are published so that one `ATTACH` reaches all 15 and the joins between them are written down.

15 tables from USGS NHDPlus High Resolution for hydrologic region 18 (California), published so that one `ATTACH` reaches all of them and the joins between them are written down. 11 carry geometry in EPSG:4269; 4 are attribute tables with none. A static tree of JSON files under `iceberg-rest/` answers the read endpoints of the Iceberg REST catalog protocol, so a client attaches to plain object storage with no credentials and no running service. The keys and the relations are recorded in one Apache Ossie semantic model and summarised on each collection.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the attach recipes and what a client needs to know before reading the tables.

## What is in it

The National Hydrography Dataset Plus High Resolution is the United States' surface water network: a mapped line for each stream reach, a polygon for each waterbody, and a directed graph saying which reach flows into which. This group holds hydrologic region 18, which USGS defines as the drainage that discharges to the Pacific within California together with the closed basins draining into California: most of the state, and parts of Nevada and Oregon with it. Region 18 is a good place to ask "what is upstream of this point": the state moves much of its water hundreds of kilometres through the network these tables describe, and the same `NHDPlusID` that joins a flowline to its catchment here is the identifier the federal water agencies use to attach gauge readings, water rights and modelled flows.

The ten HU4 units that make up region 18 were downloaded as separate file geodatabases and merged, so a query crosses unit boundaries without a union.

## Contents

| Title | Metadata | Documents | Size |
| --- | --- | --- | ---: |
| [NHDPlus HR flowlines, hydrologic region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/collection.json) | [collection.json](nhd-flowline/collection.json) | [README](nhd-flowline/README.md) · [AGENTS](nhd-flowline/AGENTS.md) | 1,943,065 rows |
| [NHDPlus HR catchments, hydrologic region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-catchment/collection.json) | [collection.json](nhdplus-catchment/collection.json) | [README](nhdplus-catchment/README.md) · [AGENTS](nhdplus-catchment/AGENTS.md) | 1,829,200 rows |
| [NHD waterbodies, hydrologic region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-waterbody/collection.json) | [collection.json](nhd-waterbody/collection.json) | [README](nhd-waterbody/README.md) · [AGENTS](nhd-waterbody/AGENTS.md) | 112,407 rows |
| [NHD area features, hydrologic region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-area/collection.json) | [collection.json](nhd-area/collection.json) | [README](nhd-area/README.md) · [AGENTS](nhd-area/AGENTS.md) | 13,245 rows |
| [NHDPlus HR sinks, hydrologic region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-sink/collection.json) | [collection.json](nhdplus-sink/collection.json) | [README](nhdplus-sink/README.md) · [AGENTS](nhdplus-sink/AGENTS.md) | 29,270 rows |
| [NHDPlus HR flowline value-added attributes, hydrologic region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flowline-vaa/collection.json) | [collection.json](nhdplus-flowline-vaa/collection.json) | [README](nhdplus-flowline-vaa/README.md) · [AGENTS](nhdplus-flowline-vaa/AGENTS.md) | 1,871,527 rows |
| [NHDPlus HR flow network (flowline to flowline), hydrologic region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flow/collection.json) | [collection.json](nhdplus-flow/collection.json) | [README](nhdplus-flow/README.md) · [AGENTS](nhdplus-flow/AGENTS.md) | 2,726,386 rows |
| [NHDPlus HR EROM mean annual flow estimates, hydrologic region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-eromma/collection.json) | [collection.json](nhdplus-eromma/collection.json) | [README](nhdplus-eromma/README.md) · [AGENTS](nhdplus-eromma/AGENTS.md) | 1,871,527 rows |
| [NHD feature code lookup](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-fcode/collection.json) | [collection.json](nhd-fcode/collection.json) | [README](nhd-fcode/README.md) · [AGENTS](nhd-fcode/AGENTS.md) | 122 rows |
| [Watershed Boundary Dataset HU2 regions touching region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu2/collection.json) | [collection.json](wbd-hu2/collection.json) | [README](wbd-hu2/README.md) · [AGENTS](wbd-hu2/AGENTS.md) | 3 rows |
| [Watershed Boundary Dataset HU4 subregions, region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu4/collection.json) | [collection.json](wbd-hu4/collection.json) | [README](wbd-hu4/README.md) · [AGENTS](wbd-hu4/AGENTS.md) | 13 rows |
| [Watershed Boundary Dataset HU6 basins, region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu6/collection.json) | [collection.json](wbd-hu6/collection.json) | [README](wbd-hu6/README.md) · [AGENTS](wbd-hu6/AGENTS.md) | 19 rows |
| [Watershed Boundary Dataset HU8 subbasins, region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu8/collection.json) | [collection.json](wbd-hu8/collection.json) | [README](wbd-hu8/README.md) · [AGENTS](wbd-hu8/AGENTS.md) | 131 rows |
| [Watershed Boundary Dataset HU10 watersheds, region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/collection.json) | [collection.json](wbd-hu10/collection.json) | [README](wbd-hu10/README.md) · [AGENTS](wbd-hu10/AGENTS.md) | 1,024 rows |
| [Watershed Boundary Dataset HU12 subwatersheds, region 18 (California)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/collection.json) | [collection.json](wbd-hu12/collection.json) | [README](wbd-hu12/README.md) · [AGENTS](wbd-hu12/AGENTS.md) | 4,453 rows |

## Quickstart

### Read one table through the catalog

The three region-level watershed polygons the group covers, by name and area. It is the shortest statement that proves the attach works and that geometry arrives typed.

```sql
INSTALL iceberg; LOAD iceberg; LOAD spatial;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "Name", "HUC2", round("AreaSqKm") AS area_sq_km, typeof(geometry) AS geometry_type
FROM hydro.nhdplus_hr.wbd_hu2
ORDER BY area_sq_km DESC, "HUC2";
```

Returns 3 rows; the first is Name = Pacific Northwest Region, HUC2 = 17, area_sq_km = 836517.0, geometry_type = GEOMETRY('EPSG:4269').

## Known limitations

- Geometry is 2D. The source carries an M measure on the flowlines, which is the distance along the reach that linear referencing needs, and DuckDB 2.0.1 cannot write one: an XYM or XYZM geometry copied to Parquet with the spatial extension loaded comes back as a plain `BLOB` that the GeoParquet metadata does not list as a geometry column at all. The build forced every layer to 2D so that the 15 tables agree. Events cannot be located by measure from these tables.
- Coordinates are NAD83 (`EPSG:4269`), as USGS published them. Nothing was reprojected. Against a WGS 84 layer the two differ by about a metre in this region, which is below the resolution of the data and above the tolerance of an exact spatial join.
- Some geometries fail `ST_IsValid` in DuckDB 2.0.1 because the source has them so, and nothing was repaired: 3,746 of `nhdplus-catchment`'s 1,829,200, 25 of `nhd-waterbody`'s 112,407 and 12 of `nhd-area`'s 13,245.
- The hydrographic features are hydrologic region 18 only. A flowline that leaves the region, and the network above a reach whose headwaters are in Oregon or Nevada, are not here. The watershed boundary tables are not restricted that way: they carry the whole of any unit that touches the region, so `wbd-hu2` through `wbd-hu10` also hold rows for regions 16 and 17.
- `OBJECTID` was dropped from every table, and the identifier columns the source stores as DOUBLE were cast to BIGINT after checking on every row that no value differs from its own floor.

## Suggested uses

- Testing an Iceberg client against related tables: whether it can attach a REST catalog with no credentials, resolve a namespace, and join across tables it discovers rather than ones it was told about.
- Tracing a stream network: `nhdplus-flow` gives the upstream and downstream flowline of each reach it covers, which is the graph a "what is above this point" query walks. 71,538 flowlines have no row in it.
- Summarising anything that carries a reach code or a HUC to a watershed, at any of the six WBD levels.

## Uses this data does not support

- Regulatory or flood work. Nothing here was repaired or validated for that purpose, some geometries are invalid as published, and the release is frozen at February 2025.
- Linear referencing by measure, which the lost M coordinate makes impossible from these tables. Use the USGS source geodatabases.
- Anything outside California. The region boundary is a hydrologic one, not a state one, but it is still a boundary, and the network is cut at it.

## Accuracy

USGS states the resolution rather than an error figure: every flowline, waterbody and area feature in this release carries `Resolution = 2`, which the NHD feature-domains page defines as source scale 1:24,000 to 1:12,000. No per-feature uncertainty is published, and none is derived here. What can be checked is published as data: the invalid-geometry counts above were measured with `ST_IsValid`, and the match counts on every declared join were measured by running the join.

## Known biases

- Mapping effort is not uniform. `VisibilityFilter` records the smallest map scale at which USGS draws a feature, and 1,792,730 of the 1,943,065 flowlines carry 0, which means "not evaluated" rather than "always visible": a client that filters on it will silently drop most of the network.
- `GNIS_Name` is populated only where a feature has an official name. 267,146 of the 1,943,065 flowlines carry one. Named reaches are the ones somebody has catalogued, so an analysis restricted to named features is an analysis of a curated seventh of the network rather than of the network. Length is not the difference: mean `LengthKM` is 0.4496 named against 0.4331 unnamed.
- 2,576 flowlines (0.14% of the VAA table) carry placeholder values across several value-added attributes at once, because their processing unit was finished before its downstream neighbour existed. They are a non-random subset: they sit at unit boundaries.

## Sources

- [USGS, NHDPlus High Resolution](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution). The product page, and the `via` link of every collection in this group.
- [Moore and others, 2025, User's Guide for the NHDPlus HR, USGS SIR 2025-5031](https://doi.org/10.3133/sir20255031). The citation for this data, and the source of most of the column meanings.
- [NHDPlus HR data release, doi:10.5066/P9WF0BQI](https://doi.org/10.5066/P9WF0BQI)
- [NHD Data Dictionary: feature classes](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes)
- [NHD Data Dictionary: feature domains](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)
- [Watershed Boundary Dataset Data Dictionary](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary)
- [USGS Techniques and Methods 11-A3, federal guidelines for the WBD](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf). Where the full HUType and HUMod code tables are, which neither web dictionary gives.
- [USGS copyrights and credits](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits). The licence statement: "USGS-authored or produced data and information are considered to be in the U.S. Public Domain."
- [Esri World Light Gray Canvas](https://www.esri.com/en-us/legal/terms/data-attributions). The pale street basemap under every thumbnail in this group. Credit: Esri, HERE, Garmin, (c) OpenStreetMap contributors, and the GIS user community. Nothing published here is derived from it; it is context behind the water.

<!-- claim-check: The value-added attributes join to the flowlines one for one: no NHDPlusID appears twice in nhdplus-flowline-vaa.
SELECT "NHDPlusID", count(*) AS rows_sharing_this_id
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flowline-vaa/table')
GROUP BY 1 HAVING count(*) > 1;
-->
