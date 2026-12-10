# Standalone tables

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/catalog.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

13 unrelated tables, each chosen for one property a reader might not handle. They do not join to each other and there is no catalog over them: each is read from its own `metadata.json` URL.

Independent tables, each exercising one reader case. Ten were converted from a published GeoParquet file with `gpio convert iceberg` (geoparquet-io PR #1482), which writes through DuckDB's catalog-free Iceberg COPY; three were written by DuckDB through a small local REST catalog so they could gain a snapshot history. They range from 87 rows to 58 million, and cover points, lines, polygons, mixed geometry and 4 distinct `proj:code` values. One of them, `firms-detections-live`, is still being written: a scheduled workflow appends a snapshot of newer fire detections to it whenever it runs, without rewriting any file it has already published.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the attach recipes and what a client needs to know before reading the tables.

## What is in it

The group is a checklist rather than a dataset. Points, lines, polygons and mixed geometry in one column; two tables in US survey feet, on two different state planes; 218 country outlines that are only 218 rows but 94 MB of coordinates; 45 flood polygons of about 12 MB each; 58 million fire detections where only metadata-driven pruning makes a view affordable; a `MAP(string, string)` column of OpenStreetMap tags; an edit history of six snapshots carrying appends, a delete, overwrites and a schema change; and a table a scheduled job appends to, so its snapshot list changes under you.

Each table's `keywords` name the properties it tests, and its `description` says what the conversion did to it.

## Contents

| Title | Metadata | Documents | Size |
| --- | --- | --- | ---: |
| [Aerodromes of Switzerland (FOCA)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/collection.json) | [collection.json](ch-aerodromes/collection.json) | [README](ch-aerodromes/README.md) · [AGENTS](ch-aerodromes/AGENTS.md) | 87 rows |
| [Global Oil Infrastructure Tracker: oil and NGL pipelines (June 2026)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/gem-oil-ngl-pipelines/collection.json) | [collection.json](gem-oil-ngl-pipelines/collection.json) | [README](gem-oil-ngl-pipelines/README.md) · [AGENTS](gem-oil-ngl-pipelines/AGENTS.md) | 1,926 rows |
| [FEMA Flood Zones, 2009](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/collection.json) | [collection.json](east-hampton-flood-zones/collection.json) | [README](east-hampton-flood-zones/README.md) · [AGENTS](east-hampton-flood-zones/AGENTS.md) | 4,796 rows |
| [Parcels](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/collection.json) | [collection.json](sandy-parcels/collection.json) | [README](sandy-parcels/README.md) · [AGENTS](sandy-parcels/AGENTS.md) | 106,087 rows |
| [CGAZ ADM0 - Country Boundaries](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/collection.json) | [collection.json](geoboundaries-adm0/collection.json) | [README](geoboundaries-adm0/README.md) · [AGENTS](geoboundaries-adm0/AGENTS.md) | 218 rows |
| [CGAZ ADM2 - Second-Level Administrative Boundaries](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/collection.json) | [collection.json](geoboundaries-adm2/collection.json) | [README](geoboundaries-adm2/README.md) · [AGENTS](geoboundaries-adm2/AGENTS.md) | 49,349 rows |
| [Runways, taxiways and aprons (OpenStreetMap)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/collection.json) | [collection.json](osm-airfield-features/collection.json) | [README](osm-airfield-features/README.md) · [AGENTS](osm-airfield-features/AGENTS.md) | 527,293 rows |
| [2020 Census Counts — Blocks, California](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/collection.json) | [collection.json](census-blocks-ca/collection.json) | [README](census-blocks-ca/README.md) · [AGENTS](census-blocks-ca/AGENTS.md) | 519,723 rows |
| [Water extent: Flood, Pakistan, 30 June 2025 (FL20250630PAK)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/collection.json) | [collection.json](unosat-pakistan-flood-2025/collection.json) | [README](unosat-pakistan-flood-2025/README.md) · [AGENTS](unosat-pakistan-flood-2025/AGENTS.md) | 45 rows |
| [Active Fire Detections, 2025 (MODIS and VIIRS)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/collection.json) | [collection.json](firms-detections-2025/collection.json) | [README](firms-detections-2025/README.md) · [AGENTS](firms-detections-2025/AGENTS.md) | 58,352,900 rows |
| [Aerodrome edit history, Nordics, Iberia and the Alps (OpenStreetMap)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/collection.json) | [collection.json](airports-edits/collection.json) | [README](airports-edits/README.md) · [AGENTS](airports-edits/AGENTS.md) | 2,290 rows |
| [Mangrove extent, 2025 with the earlier releases as snapshots](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/collection.json) | [collection.json](mangrove-extent-annual/collection.json) | [README](mangrove-extent-annual/README.md) · [AGENTS](mangrove-extent-annual/AGENTS.md) | 1,551,714 rows |
| [Active Fire Detections, a growing table of appended snapshots (MODIS and VIIRS)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/collection.json) | [collection.json](firms-detections-live/collection.json) | [README](firms-detections-live/README.md) · [AGENTS](firms-detections-live/AGENTS.md) | grows with each run of its job |

## Quickstart

### Read three columns out of a wide table

54 columns of pipeline projects, from Global Energy Monitor. The query names three of them, so only those column chunks are fetched. The catalog's widest table is sandy-parcels, at 84 columns.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT project_id, fuel, countries_or_areas
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/gem-oil-ngl-pipelines/table')
WHERE fuel = 'NGL'
ORDER BY project_id
LIMIT 5;
```

Returns 5 rows; the first is project_id = P0797, fuel = NGL, countries_or_areas = Belgium, France, Germany, Luxembourg, Netherlands.

## Known limitations

- These 13 tables have no relationship to each other. A join across them is meaningless, which is the case the `hydrography` group covers.
- Each table is a mirror of a slice of somebody else's dataset, sometimes one partition of it: `census-blocks-ca` is California out of a national table and `firms-detections-2025` is one year out of an archive. The collection's `description` says which slice.
- Three of the tables are this repository's own staging rather than a plain mirror: `airports-edits` had rows deleted and a column rewritten to produce an edit history, `mangrove-extent-annual` holds three annual releases as overwrites rather than the full timeseries, and `firms-detections-live` accumulates whatever its schedule caught. Each collection's own README says so.

## Sources

- [Esri World Light Gray Canvas](https://www.esri.com/en-us/legal/terms/data-attributions). The pale street basemap under the 6 thumbnails this catalog draws for itself. Those thumbnails are drawn over the Esri World Light Gray basemap: Esri, HERE, Garmin, (c) OpenStreetMap contributors, and the GIS user community. Nothing published here is derived from it; it is context behind the data. The remaining 7 collections show their publisher's own image instead, which this credit does not cover and which carries whatever basemap that publisher chose.
