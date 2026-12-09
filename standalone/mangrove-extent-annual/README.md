# Annual mangrove extent, vector

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

1,551,714 rows. Produced by [Global Mangrove Watch](https://www.globalmangrovewatch.org). The data covers 1985-01-01 to 2025-12-31; the current snapshot was committed 2026-12-03.

**Licence:** `CC-BY-4.0`. The [publisher's own terms](https://creativecommons.org/licenses/by/4.0/) are the licence. Bunting and others produced the v4.1.12 timeseries and published it on Zenodo under CC BY 4.0.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/table/metadata/v3.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "cntry_iso3", "cntry_name", "cntry_id"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/table/metadata/v3.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is cntry_iso3 = TON, cntry_name = Tonga, cntry_id = 132.

## Schema

5 columns. The geometry is in `geom`, `proj:code` `EPSG:4326`.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `cntry_iso3` | `string` | ISO 3166-1 alpha-3 code of the country the polygon falls in, plus four producer codes: ATF_EI (Europa Island), ATF_GI (Glorioso Islands), MUS_CA (Chagos Archipelago), and BES_B (Bonaire). | [table:columns.cntry_iso3](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/collection.json) |
| `cntry_name` | `string` | English name of the country or territory. | [table:columns.cntry_name](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/collection.json) |
| `cntry_id` | `int` | Producer's numeric country id. The producer does not document it. Join on cntry_iso3 instead. Not confirmed: The producer does not document this numeric id (stated directly in the source's own column description); join on cntry_iso3 instead. | [data.source.coop: annual-extent](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/collection.json) |
| `year` | `int` | Which annual release (1985-2025) the row's geometry belongs to. Not a column of the source GeoParquet, where the year is instead a Hive partition key (year=YYYY/ in the file path); added as a real column here because this Iceberg table holds the releases as overwrite snapshots (one per year) rather than as separate partitioned files, so the year has to be stored to tell the current snapshot's rows apart if ever queried without time-travel. | [github.com: build_mangrove_annual.py](https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_mangrove_annual.py) |
| `geom` | `geometry(EPSG:4326)` | Mangrove polygon in EPSG:4326 (WGS 84 longitude and latitude), stored as a native Parquet GEOMETRY column. | [table:columns.geom](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/collection.json) |

## What this table exercises

The collection's own `keywords`: `versioned`, `snapshots`, `time-travel`, `overwrite`, `polygons`, `annual-releases`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.
