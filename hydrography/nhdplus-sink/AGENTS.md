# NHDPlus HR sinks, hydrologic region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-sink/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-sink/table/metadata/d76951b7-6bb3-4787-bbd1-d536fbe31140.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

No column of this table measured unique, so nothing here identifies a row on its own. The joins below still hold; they just do not promise one match.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhdplus-catchment` | ManyToOne | `nhdplus_sink."NHDPlusID" = nhdplus_catchment."NHDPlusID"` |
| `wbd-hu4` | ManyToOne | `nhdplus_sink."VPUID" = wbd_hu4."HUC4"` |

This table is `nhdplus_sink` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Eighteen of these sinks are watershed centroids.** The sinks with `PurpCode = 'SH'` are HU12 polygon minimum points or centroids, per the User's Guide table 30, and they carry the same `NHDPlusID` as the `wbd-hu12` row they stand for. That is the only place in this group where a WBD table and an NHDPlus table share an identifier, The User's Guide documents a link through other columns, setting `SourceFC = 'WBD_Subwatershed'` and `FeatureID` to the HU12 polygon's NHDPlusID on the rows its closed-HU12 step adds. That these rows' own `NHDPlusID` matches `wbd-hu12` was found by joining the two.

**Burn and Catchment are flags, not measurements.** `Burn` says whether the sink was burned into the elevation grid during processing and `Catchment` whether a catchment was delineated for it. Neither is a property of the landscape.

## Recipes

Each one was run against the published table and states what it returned.

### A sink and the catchment delineated for it

The join that shows what a sink is for: the catchment rows whose `SourceFC` is `NHDPlusSink` are the land draining to these points rather than to a reach.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT s."PurpCode", s."StatusFlag", round(c."AreaSqKm", 3) AS catchment_sq_km
FROM hydro.nhdplus_hr.nhdplus_sink s
JOIN hydro.nhdplus_hr.nhdplus_catchment c
  ON c."NHDPlusID" = s."NHDPlusID" AND c."SourceFC" = 'NHDPlusSink'
ORDER BY catchment_sq_km DESC, s."NHDPlusID", s."GridCode", c."GridCode"
LIMIT 5;
```

Returns 5 rows; the first is PurpCode = SC, StatusFlag = N, catchment_sq_km = 354.93.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `points`, `medium`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `nhdplus-sink-tiles` | visual | [NHDPlus HR sinks, hydrologic region 18 (California): vector tiles](./nhdplus-sink.pmtiles) | 1.0 MB |
| `styles/default` | style, default | [Sinks by purpose code (NHDPlus HR sinks, hydrologic region 18 (California))](./styles/default.json) | 2.4 kB |
| `thumbnail` | thumbnail | [NHDPlus HR sinks, hydrologic region 18 (California): thumbnail](./nhdplus-sink.thumb.jpg) | 74.9 kB |

## Related collections

- [NHDPlus HR catchments, hydrologic region 18 (California)](../nhdplus-catchment/collection.json)
- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.nhdplus_sink`, Iceberg format version 3, current snapshot `1153147103327374992`.
