# Mangrove extent, 2025 with the earlier releases as snapshots

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Global Mangrove Watch's annual mangrove extent, held as an initial load and two whole-table overwrites: the current snapshot is the 2025 release, and time travel reaches the 2024 and 2023 ones underneath it.

1,551,714 rows. Produced by [Global Mangrove Watch](https://www.globalmangrovewatch.org). Global Mangrove Watch v4.1.12. The current snapshot is the 2025 extent; the collection lists the three snapshots and the release each one loaded.

**Licence:** `CC-BY-4.0`. The [publisher's own terms](https://creativecommons.org/licenses/by/4.0/) are the licence. Bunting and others produced the v4.1.12 timeseries and published it on Zenodo under CC BY 4.0.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

One row is one mangrove polygon in one annual release, with the ISO code, the name and a numeric id of the country it falls in. The source maps mangrove extent from radar and optical imagery for every year from 1985 to 2025; this table carries the 2023, 2024 and 2025 releases, one per snapshot.

Indonesia dominates: 288,686 of the current snapshot's polygons, against 132,147 for Australia and 115,223 for Mexico. 133 countries appear in the 2025 release.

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

Every description below was read from [data.source.coop: annual-extent](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `cntry_iso3` | `string` | ISO 3166-1 alpha-3 code of the country the polygon falls in, plus four producer codes: ATF_EI (Europa Island), ATF_GI (Glorioso Islands), MUS_CA (Chagos Archipelago), and BES_B (Bonaire). |
| `cntry_name` | `string` | English name of the country or territory. |
| `cntry_id` | `int` | Producer's numeric country id. The producer does not document it. Join on cntry_iso3 instead. Not confirmed: The producer does not document this numeric id (stated directly in the source's own column description); join on cntry_iso3 instead. |
| `year` | `int` | Which annual release the row's geometry belongs to. The producer publishes 1985 to 2025; this table carries three of those releases as snapshots, 2023, 2024 and 2025, so time travel reaches 2023 and 2024 and no earlier year. Not a column of the source GeoParquet, where the year is instead a Hive partition key (year=YYYY/ in the file path); added as a real column here because the releases arrive as whole-table snapshots rather than as separate partitioned files, so the year has to be stored to tell the current snapshot's rows apart if ever queried without time-travel. |
| `geom` | `geometry(EPSG:4326)` | Mangrove polygon in EPSG:4326 (WGS 84 longitude and latitude), stored as a native Parquet GEOMETRY column. |

`year`: read from [github.com: build_mangrove_annual.py](https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_mangrove_annual.py).

## What this table exercises

The collection's own `keywords`: `versioned`, `snapshots`, `time-travel`, `overwrite`, `polygons`, `annual-releases`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- Polygon counts are not a proxy for area. A later release can hold more polygons than an earlier one because its map is more fragmented rather than because mangroves grew; the source's own guide warns against reading the count as extent, and this table carries no area column at all.
- `year` is not a column of the upstream GeoParquet. There it is a Hive partition key in the file path. It exists here as a real column because these releases were loaded as whole-table overwrites rather than as partitions, and it was added by this repository's build script.
- `cntry_id` is a numeric country identifier the producer does not document. The schema marks it unconfirmed; `cntry_iso3` is the column to join on.
- Only three of the forty-one annual releases are here. The full 1985 to 2025 timeseries is in the source collection, year-partitioned; this table exists to hold a snapshot history, not the archive.
- The geometry column is named `geom` rather than `geometry`, which is the name every other table in this group uses.

## Suggested uses

- Testing time travel across overwrite snapshots, and testing that deletion vectors are applied: the live row count and the file row count differ by nearly three times here.
- Mapping where mangroves were in 2023, 2024 or 2025, by pinning the snapshot that holds that year.
- Comparing one country's mangrove geometry between two releases, with the fragmentation caveat in mind.

## Uses this data does not support

- Reading polygon counts as mangrove extent or as change over time.
- Timeseries analysis. Three releases is not the 1985 to 2025 series; the source collection has that.
- Joining on `cntry_id`. It is undocumented; use `cntry_iso3`.

## Sources

- [Global Mangrove Watch](https://www.globalmangrovewatch.org)
- [The v4.1.12 release on Zenodo](https://zenodo.org/records/21346457)
- [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/collection.json). Holds all forty-one annual releases, year-partitioned, and warns against reading polygon counts as area.
