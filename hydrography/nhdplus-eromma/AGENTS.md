# NHDPlus HR EROM mean annual flow estimates, hydrologic region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-eromma/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-eromma/table/metadata/v1.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`NHDPlusID` is unique over this table, so it identifies a row.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhd-flowline` | OneToOne | `nhdplus_eromma."NHDPlusID" = nhd_flowline."NHDPlusID"` |
| `wbd-hu4` | ManyToOne | `nhdplus_eromma."VPUID" = wbd_hu4."HUC4"` |

This table is `nhdplus_eromma` in the attached catalog.

## Coordinates

This table has no geometry column. To map it, join it to one that has (see the join keys above) and take the geometry from there.

## Quirks

**Six flows, one reach.** `QAMA` through `QFMA` are not alternatives to choose between; they are a pipeline. Comparing two of them on the same row measures the size of one correction. `QDMA` equals `QCMA` on every row nationwide in this release, because the transfers table it applies is empty.

**It joins one for one but it is not the flowline table.** `NHDPlusID` is unique here and every row matches a flowline, so a join from this side neither duplicates nor drops. The other direction is not total: 71,538 flowlines have no EROM row, so start from the flowlines with a LEFT JOIN. The claim check below is both facts. It still has no geometry: to map a modelled flow you need the flowline's line.

## Recipes

Each one was run against the published table and states what it returned.

### Modelled flow on a named river

Three tables: the flowline for the name, EROM for the flow, and the value-added attributes for the stream order that makes the number interpretable.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

WITH reach AS (
  SELECT "NHDPlusID", "GNIS_Name"
  FROM hydro.nhdplus_hr.nhd_flowline
  WHERE "GNIS_Name" = 'Sacramento River'
  ORDER BY "NHDPlusID"
  LIMIT 5
)
SELECT r."GNIS_Name", v."StreamOrde", round(e."QEMA", 1) AS mean_annual_cfs
FROM reach r
JOIN hydro.nhdplus_hr.nhdplus_eromma e ON e."NHDPlusID" = r."NHDPlusID"
JOIN hydro.nhdplus_hr.nhdplus_flowline_vaa v ON v."NHDPlusID" = r."NHDPlusID"
ORDER BY mean_annual_cfs DESC, r."NHDPlusID";
```

Returns 5 rows; the first is GNIS_Name = Sacramento River, StreamOrde = 10, mean_annual_cfs = 37064.6.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `no-geometry`, `large`, `attribute-table`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |

## Related collections

- [NHDPlus HR flowlines, hydrologic region 18 (California)](../nhd-flowline/collection.json)
- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.nhdplus_eromma`, Iceberg format version 3, current snapshot `9134190591839650982`.
