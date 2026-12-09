# NHDPlus HR flowlines, hydrologic region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table/metadata/b4f84a2e-5889-48ad-8045-dcd2f8629276.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`NHDPlusID` is unique over this table, so it identifies a row.

Joins that need an expression rather than a column:

- `huc8`: `SUBSTRING(ReachCode, 1, 8)`. The HUC8 the reach code begins with.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhdplus-flowline-vaa` | OneToOne | `nhdplus_flowline_vaa."NHDPlusID" = nhd_flowline."NHDPlusID"` |
| `nhdplus-eromma` | OneToOne | `nhdplus_eromma."NHDPlusID" = nhd_flowline."NHDPlusID"` |
| `nhdplus-catchment` | ManyToOne | `nhd_flowline."NHDPlusID" = nhdplus_catchment."NHDPlusID"` |
| `nhdplus-flow` | ManyToOne | `nhdplus_flow."FromNHDPID" = nhd_flowline."NHDPlusID"` where `FromNHDPID <> 0` |
| `nhdplus-flow` | ManyToOne | `nhdplus_flow."ToNHDPID" = nhd_flowline."NHDPlusID"` where `ToNHDPID <> 0` |
| `nhd-waterbody` | ManyToOne | `nhd_flowline."WBArea_Permanent_Identifier" = nhd_waterbody."Permanent_Identifier"` where `WBArea_Permanent_Identifier IS NOT NULL` |
| `nhd-area` | ManyToOne | `nhd_flowline."WBArea_Permanent_Identifier" = nhd_area."Permanent_Identifier"` where `WBArea_Permanent_Identifier IS NOT NULL` |
| `nhd-fcode` | ManyToOne | `nhd_flowline."FCode" = nhd_fcode."FCode"` |
| `wbd-hu8` | ManyToOne | `SUBSTRING(nhd_flowline."ReachCode", 1, 8) = wbd_hu8."HUC8"` |
| `wbd-hu4` | ManyToOne | `nhd_flowline."VPUID" = wbd_hu4."HUC4"` |

This table is `nhd_flowline` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Nothing here is unique except NHDPlusID.** `Permanent_Identifier` is the NHD identifier and is unique in practice, but `NHDPlusID` is the one this group's joins use and the one measured unique over the table. `ReachCode` is not unique: several flowlines share a reach.

**FCode and FType are two depths of the same classification.** `FType` is the broad class (460 StreamRiver, 336 CanalDitch, 558 ArtificialPath, 334 Connector) and `FCode` refines it with the attributes behind it. Join `FCode` to `nhd-fcode` rather than hard coding either; the lookup is 122 rows and decodes every code used here.

**A flowline through a lake is drawn, not observed.** `FType = 558` (ArtificialPath) is a line USGS drew through a waterbody so the network stays connected. It has a length and a reach code, and it is not a stream. `WBArea_Permanent_Identifier` names the waterbody or area feature it runs through.

## Recipes

Each one was run against the published table and states what it returned.

### Decode the feature code

`FCode` is an integer. `nhd-fcode` is the 122-row lookup that says what each one is, and it is published here as a table so a client can join rather than carry a copy of the domain.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT f."GNIS_Name", f."FCode", c."Description", round(f."LengthKM", 3) AS length_km
FROM hydro.nhdplus_hr.nhd_flowline f
JOIN hydro.nhdplus_hr.nhd_fcode c ON c."FCode" = f."FCode"
WHERE f."GNIS_Name" IS NOT NULL
ORDER BY f."NHDPlusID"
LIMIT 5;
```

Returns 5 rows; the first is GNIS_Name = Dominguez Channel, FCode = 55800, Description = Artificial Path, length_km = 10.182.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `lines`, `large`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `nhd-flowline-tiles` | visual | [NHDPlus HR flowlines, hydrologic region 18 (California): vector tiles](./nhd-flowline.pmtiles) | 617.3 MB |
| `styles/default` | style, default | [Flowlines by feature type (NHDPlus HR flowlines, hydrologic region 18 (California))](./styles/default.json) | 6.2 kB |
| `thumbnail` | thumbnail | [NHDPlus HR flowlines, hydrologic region 18 (California): thumbnail](./nhd-flowline.thumb.jpg) | 546.5 kB |

## Related collections

- [NHDPlus HR flowline value-added attributes, hydrologic region 18 (California)](../nhdplus-flowline-vaa/collection.json)
- [NHDPlus HR EROM mean annual flow estimates, hydrologic region 18 (California)](../nhdplus-eromma/collection.json)
- [NHDPlus HR catchments, hydrologic region 18 (California)](../nhdplus-catchment/collection.json)
- [NHDPlus HR flow network (flowline to flowline), hydrologic region 18 (California)](../nhdplus-flow/collection.json)
- [NHD waterbodies, hydrologic region 18 (California)](../nhd-waterbody/collection.json)
- [NHD area features, hydrologic region 18 (California)](../nhd-area/collection.json)
- [NHD feature code lookup](../nhd-fcode/collection.json)
- [Watershed Boundary Dataset HU8 subbasins, region 18 (California)](../wbd-hu8/collection.json)
- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.nhd_flowline`, Iceberg format version 3, current snapshot `4575606952991933562`.
