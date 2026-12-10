# NHD area features, hydrologic region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-area/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-area/table/metadata/7078876c-bf0e-4d02-abbc-978ca475a6fb.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

No column of this table measured unique, so nothing here identifies a row on its own. The joins below still hold; they just do not promise one match.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhd-flowline` | ManyToOne | `nhd_flowline."WBArea_Permanent_Identifier" = nhd_area."Permanent_Identifier"` where `WBArea_Permanent_Identifier IS NOT NULL` |
| `nhd-fcode` | ManyToOne | `nhd_area."FCode" = nhd_fcode."FCode"` |
| `wbd-hu4` | ManyToOne | `nhd_area."VPUID" = wbd_hu4."HUC4"` |

This table is `nhd_area` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**It shares a namespace with the waterbodies.** A flowline's `WBArea_Permanent_Identifier` can match either this table or `nhd-waterbody`: 65,911 flowlines match here and 89,079 match there. A client resolving the reference has to try both, and 407 match neither.

**FType here is not the waterbody FType.** The same `nhd-fcode` lookup decodes both tables, but the codes that occur differ: area features carry codes for rapids, dam structures, inundation areas and wash, which never appear on a waterbody.

## Recipes

Each one was run against the published table and states what it returned.

### The largest named area features

`GNIS_Name` is populated on a minority of rows. The largest named feature is the Pacific Ocean: the coastline is in this table as an area feature, so an area sum over the table is dominated by it.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "GNIS_Name", round("AreaSqKm", 3) AS area_sq_km, "FCode"
FROM hydro.nhdplus_hr.nhd_area
WHERE "GNIS_Name" IS NOT NULL
ORDER BY area_sq_km DESC, "Permanent_Identifier", "NHDPlusID"
LIMIT 5;
```

Returns 5 rows; the first is GNIS_Name = Pacific Ocean, area_sq_km = 3738.454, FCode = 44500.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `medium`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `nhd-area-tiles` | visual | [NHD area features, hydrologic region 18 (California): vector tiles](./nhd-area.pmtiles) | 18.1 MB |
| `styles/default` | style, default | [Water-surface areas by type (NHD area features, hydrologic region 18 (California))](./styles/default.json) | 1.7 kB |
| `thumbnail` | thumbnail | [NHD area features, hydrologic region 18 (California): thumbnail](./nhd-area.thumb.jpg) | 141.9 kB |

## Related collections

- [NHDPlus HR flowlines, hydrologic region 18 (California)](../nhd-flowline/collection.json)
- [NHD feature code lookup](../nhd-fcode/collection.json)
- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.nhd_area`, Iceberg format version 3, current snapshot `92843507077891825`.
