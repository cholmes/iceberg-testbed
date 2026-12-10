# Iceberg testbed: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/catalog.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Two groups, read two different ways. A `standalone` table is read from its own `metadata.json` URL, which its collection carries in `iceberg:metadata_location`. The `hydrography` tables are read the same way individually, and also through one static Iceberg REST catalog that reaches all 15 of them. Both recipes are below, and both run against the published data with no credential.

## Recipes

Each one was run against the published tables and states what it returned.

### Attach the hydrography catalog

The second access path. `ENDPOINT` rather than `URI`, because DuckDB 1.5.6 rejects `URI` and both accept `ENDPOINT`; `AUTHORIZATION_TYPE 'none'` because without it DuckDB asks for an OAuth secret that a tree of stored files cannot issue. The namespace is `nhdplus_hr` and each table is its collection's folder name with hyphens turned into underscores.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "Name", "HUC2", round("AreaSqKm") AS area_sq_km
FROM hydro.nhdplus_hr.wbd_hu2
ORDER BY area_sq_km DESC, "HUC2";
```

Returns 3 rows; the first is Name = Pacific Northwest Region, HUC2 = 17, area_sq_km = 836517.0.
