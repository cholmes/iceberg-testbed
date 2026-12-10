# NHDPlus HR flow network (flowline to flowline), hydrologic region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flow/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flow/table/metadata/v1.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

No column of this table measured unique, so nothing here identifies a row on its own. The joins below still hold; they just do not promise one match.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhd-flowline` | ManyToOne | `nhdplus_flow."FromNHDPID" = nhd_flowline."NHDPlusID"` where `FromNHDPID <> 0` |
| `nhd-flowline` | ManyToOne | `nhdplus_flow."ToNHDPID" = nhd_flowline."NHDPlusID"` where `ToNHDPID <> 0` |

This table is `nhdplus_flow` in the attached catalog.

## Coordinates

This table has no geometry column. To map it, join it to one that has (see the join keys above) and take the geometry from there.

## Quirks

**Zero means "nothing on this side".** Every declared join from this table to `nhd-flowline` carries a `<> 0` filter for that reason. An unfiltered join on `FromNHDPID` silently drops the headwaters and an unfiltered join on `ToNHDPID` drops the outlets, and neither raises an error.

**It has the most rows in the group and is cheap for its size.** 2.7 million rows in 95.6 MB, because every column is a number or a short string and there is no geometry. The whole table is about twenty-five average catchment row groups, so a full aggregate here is cheap next to anything touching the catchment geometry.

## Recipes

Each one was run against the published table and states what it returned.

### One step downstream of a named reach

Walking the network is this join repeated. Reduce to the reaches you care about first; the edge table is large and the flowline table is larger.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

WITH start AS (
  SELECT "NHDPlusID", "GNIS_Name"
  FROM hydro.nhdplus_hr.nhd_flowline
  WHERE "GNIS_Name" = 'Kings River'
  ORDER BY "NHDPlusID"
  LIMIT 3
)
SELECT s."GNIS_Name" AS reach, e."ToNHDPID" AS flows_into, e."Direction"
FROM start s
JOIN hydro.nhdplus_hr.nhdplus_flow e ON e."FromNHDPID" = s."NHDPlusID"
WHERE e."ToNHDPID" <> 0
ORDER BY s."NHDPlusID", e."ToNHDPID"
LIMIT 5;
```

Returns 3 rows; the first is reach = Kings River, flows_into = 50001000027256, Direction = 709.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `no-geometry`, `large`, `attribute-table`, `network`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |

## Related collections

- [NHDPlus HR flowlines, hydrologic region 18 (California)](../nhd-flowline/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.nhdplus_flow`, Iceberg format version 3, current snapshot `3016304800482806653`.
