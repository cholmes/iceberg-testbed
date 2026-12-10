# Watershed Boundary Dataset HU8 subbasins, region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu8/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The WBD level the rest of the group actually reaches: the first eight characters of a flowline's or waterbody's `ReachCode` are a HUC8 in this table.

131 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

A subbasin is the scale at which American water management mostly happens: it is roughly the drainage of one river's named stretch, a few thousand square kilometres, and it is the unit federal reports aggregate to. Salinas, Upper San Joaquin, Middle Fork Feather, Death Valley-Lower Amargosa: these are subbasins, and a Californian who follows water news will recognise most of the 131 names.

The reach code was designed for this. USGS builds it as the subbasin's HUC8 followed by a six-digit number assigned within that subbasin, so every reach already carries its subbasin in its identifier and no spatial join is needed to summarise to this level.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu8/table/metadata/af7f6205-cdd7-4fe3-bdda-aa9d6836c4a8.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### The five largest subbasins

Two columns of the whole table, sorted.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "HUC8", "Name", round("AreaSqKm") AS area_sq_km
FROM hydro.nhdplus_hr.wbd_hu8
ORDER BY area_sq_km DESC, "HUC8"
LIMIT 5;
```

Returns 5 rows; the first is HUC8 = 18100100, Name = Southern Mojave, area_sq_km = 22958.0.

## Schema

15 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

Every description below was read from [www.usgs.gov: watershed-boundary-dataset-wbd-data-dictionary](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `TNMID` | `string` | A unique 38-character brace-wrapped GUID for this element in The National Map database. |
| `MetaSourceID` | `string` | The identifier of the WBD metadata record describing this feature's lineage; generated and assigned automatically, and shared by every feature that record covers rather than unique per feature. |
| `SourceDataDesc` | `string` | A free-text description of the base data used to update or change this polygon. |
| `SourceOriginator` | `string` | The agency that created the base data used to improve this polygon. |
| `SourceFeatureID` | `string` | A unique code identifying the parent feature if this polygon resulted from a split or merge of an earlier one. |
| `LoadDate` | `timestamp` | The date this record was loaded into the official USGS WBD database. |
| `AreaSqKm` | `double` | The hydrologic unit's area, in square kilometers, including any noncontributing area, calculated from the polygon's intrinsic GIS area. |
| `AreaAcres` | `double` | The hydrologic unit's area, in acres, including any noncontributing area. |
| `GNIS_ID` | `int` | The GNIS feature-name identifier this hydrologic unit's name is drawn from, when it has one. |
| `Name` | `string` | The hydrologic unit's officially-recognized name, built from GNIS feature names following the WBD naming protocol. |
| `States` | `string` | The two-letter postal abbreviation(s) of the U.S. state(s), or bordering country, this hydrologic unit falls within or touches, comma-separated when more than one (for example CA,NV,OR or CA,MX). |
| `HUC8` | `string` | The unique 8-digit hydrologic unit code identifying this subbasin. |
| `Shape_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). |
| `Shape_Area` | `double` | The area of the polygon as stored, in the units of its coordinate reference system squared (NAD83 geographic, so square degrees, not square metres). |
| `geometry` | `geometry(EPSG:4269)` | The feature's multipolygon geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. |

`Shape_Length`, `Shape_Area`: read from [www.usgs.gov: national-hydrography-dataset-nhd-data-dictionary-feature-classes](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes).

`geometry`: read from the data, and the query is below.

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.wbd_hu8) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `small`, `watershed-boundary`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- 12 of the 1,943,065 flowlines have a reach code whose first eight characters match no row here. They are a rounding error, and an inner join drops them silently.
- The table covers three regions. A count over it is not a count over California, because region 16 and 17 subbasins are included where the HU4 downloads reached them.
- `GNIS_ID` is null on every row.

## Suggested uses

- Summarising flowlines or waterbodies by subbasin, which the first eight characters of a `ReachCode` give you directly.
- Labelling a map at the scale American water reporting uses.

## Uses this data does not support

- Inner-joining reach codes to it and assuming nothing is lost. Twelve flowlines have a prefix no row here matches.
- Treating the 131 subbasins as California's. Three regions are represented.

## Sources

- [NHD Data Dictionary: feature classes (ReachCode)](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes). States that a reach code is the HUC8 followed by randomly assigned sequential numbers unique within that HUC8.
- [Watershed Boundary Dataset Data Dictionary](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary)

<!-- claim-check: Every HUC8 in this table is distinct, so the reach-code prefix join cannot multiply rows.
SELECT "HUC8", count(*) AS rows_sharing_this_code
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu8/table')
GROUP BY 1 HAVING count(*) > 1;
-->
