# Watershed Boundary Dataset HU4 subregions, region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu4/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu4/table/metadata/b2971af7-13cc-4ad9-be25-3809be2858cf.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`HUC4` is unique over this table, so it identifies a row.

Joins that need an expression rather than a column:

- `huc2`: `SUBSTRING(HUC4, 1, 2)`. The HUC2 the subregion code begins with.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `wbd-hu6` | ManyToOne | `SUBSTRING(wbd_hu6."HUC6", 1, 4) = wbd_hu4."HUC4"` |
| `wbd-hu2` | ManyToOne | `SUBSTRING(wbd_hu4."HUC4", 1, 2) = wbd_hu2."HUC2"` |
| `nhd-flowline` | ManyToOne | `nhd_flowline."VPUID" = wbd_hu4."HUC4"` |
| `nhdplus-catchment` | ManyToOne | `nhdplus_catchment."VPUID" = wbd_hu4."HUC4"` |
| `nhd-waterbody` | ManyToOne | `nhd_waterbody."VPUID" = wbd_hu4."HUC4"` |
| `nhd-area` | ManyToOne | `nhd_area."VPUID" = wbd_hu4."HUC4"` |
| `nhdplus-sink` | ManyToOne | `nhdplus_sink."VPUID" = wbd_hu4."HUC4"` |
| `nhdplus-flowline-vaa` | ManyToOne | `nhdplus_flowline_vaa."VPUID" = wbd_hu4."HUC4"` |
| `nhdplus-eromma` | ManyToOne | `nhdplus_eromma."VPUID" = wbd_hu4."HUC4"` |
| `wbd-hu12` | ManyToOne | `wbd_hu12."VPUID" = wbd_hu4."HUC4"` |

This table is `wbd_hu4` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**VPUID elsewhere in the group is one of these codes.** `nhd-flowline`, `nhdplus-catchment`, `nhdplus-flowline-vaa` and the rest carry a `VPUID`, the vector processing unit the row was built in. Every one of those values is a `HUC4` in this table, which makes this the table that says which download a row came from.

**The join from the flowlines is on VPUID, not on a reach code prefix.** A flowline's `ReachCode` prefix gives its HUC8, and the first four characters of that give a HUC4. `VPUID` gives the same answer more directly and is what this group's semantic model declares.

## Recipes

Each one was run against the published table and states what it returned.

### How many flowlines came from each processing unit

The `VPUID` join, which is also a check on the merge: ten units with flowlines means all ten geodatabases are present.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT u."Name" AS subregion, count(*) AS flowlines
FROM hydro.nhdplus_hr.nhd_flowline f
JOIN hydro.nhdplus_hr.wbd_hu4 u ON u."HUC4" = f."VPUID"
GROUP BY 1
ORDER BY flowlines DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is subregion = Sacramento, flowlines = 474166.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `tiny`, `watershed-boundary`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `wbd-hu4-tiles` | visual | [Watershed Boundary Dataset HU4 subregions, region 18 (California): vector tiles](./wbd-hu4.pmtiles) | 2.8 MB |
| `styles/default` | style, default | [Subregion boundaries by area (Watershed Boundary Dataset HU4 subregions, region 18 (California))](./styles/default.json) | 1.2 kB |
| `thumbnail` | thumbnail | [Watershed Boundary Dataset HU4 subregions, region 18 (California): thumbnail](./wbd-hu4.thumb.jpg) | 49.5 kB |

## Related collections

- [Watershed Boundary Dataset HU6 basins, region 18 (California)](../wbd-hu6/collection.json)
- [Watershed Boundary Dataset HU2 regions touching region 18 (California)](../wbd-hu2/collection.json)
- [NHDPlus HR flowlines, hydrologic region 18 (California)](../nhd-flowline/collection.json)
- [NHDPlus HR catchments, hydrologic region 18 (California)](../nhdplus-catchment/collection.json)
- [NHD waterbodies, hydrologic region 18 (California)](../nhd-waterbody/collection.json)
- [NHD area features, hydrologic region 18 (California)](../nhd-area/collection.json)
- [NHDPlus HR sinks, hydrologic region 18 (California)](../nhdplus-sink/collection.json)
- [NHDPlus HR flowline value-added attributes, hydrologic region 18 (California)](../nhdplus-flowline-vaa/collection.json)
- [NHDPlus HR EROM mean annual flow estimates, hydrologic region 18 (California)](../nhdplus-eromma/collection.json)
- [Watershed Boundary Dataset HU12 subwatersheds, region 18 (California)](../wbd-hu12/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.wbd_hu4`, Iceberg format version 3, current snapshot `895075999954520381`.
