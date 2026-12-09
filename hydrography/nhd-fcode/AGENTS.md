# NHD feature code lookup: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-fcode/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-fcode/table/metadata/v1.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`FCode` is unique over this table, so it identifies a row.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhd-flowline` | ManyToOne | `nhd_flowline."FCode" = nhd_fcode."FCode"` |
| `nhd-waterbody` | ManyToOne | `nhd_waterbody."FCode" = nhd_fcode."FCode"` |
| `nhd-area` | ManyToOne | `nhd_area."FCode" = nhd_fcode."FCode"` |

This table is `nhd_fcode` in the attached catalog.

## Coordinates

This table has no geometry column. To map it, join it to one that has (see the join keys above) and take the geometry from there.

## Quirks

**A single space is not null.** Nine of the twelve columns use a literal one-character space string as a "not applicable to this FCode" marker, alongside true SQL nulls, in the same column. `CanalDitchType` has 95 rows of `' '` and 25 of `NULL`. A consumer that coalesces or trims the two together will report an attribute as present where the source says it does not apply.

**FCode is unique, FType is not a column here.** One row per code. The broad type is the code's own leading digits rather than a separate column, so joining a feature's `FType` to this table will not work; join on `FCode`.

## Recipes

Each one was run against the published table and states what it returned.

### Tell the blank marker from a null

The one query that makes the sentinel visible, so a client can decide what to do about it before it writes a `COALESCE`.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT count(*) FILTER (WHERE "CanalDitchType" IS NULL) AS nulls,
       count(*) FILTER (WHERE "CanalDitchType" = ' ')   AS blank_markers,
       count(*) FILTER (WHERE "CanalDitchType" <> ' ')  AS real_values
FROM hydro.nhdplus_hr.nhd_fcode;
```

Returns 1 row; the first is nulls = 25, blank_markers = 95, real_values = 2.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `no-geometry`, `tiny`, `attribute-table`, `lookup-table`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |

## Related collections

- [NHDPlus HR flowlines, hydrologic region 18 (California)](../nhd-flowline/collection.json)
- [NHD waterbodies, hydrologic region 18 (California)](../nhd-waterbody/collection.json)
- [NHD area features, hydrologic region 18 (California)](../nhd-area/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.nhd_fcode`, Iceberg format version 3, current snapshot `3329541668470607650`.
