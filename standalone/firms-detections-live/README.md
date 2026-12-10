# Active Fire Detections, a growing table of appended snapshots (MODIS and VIIRS)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The table that is still being written. A scheduled workflow appends a snapshot of newer NASA FIRMS fire detections whenever it runs, so its snapshot list, its row count and its temporal extent are different every time somebody looks.

Small enough to scan whole, and bigger after every run of its job: the row count, the snapshot list and the temporal extent are in [the collection JSON](collection.json) beside this document, as of the last append. Produced by [NASA LANCE FIRMS](https://firms.modaps.eosdis.nasa.gov/).

**Licence:** `CC0-1.0`. The [publisher's own terms](https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-guidance) are the licence. NASA's own words, on the Earthdata data use and citation guidance the collection's `rel: license` link points at: "Unless the content is marked with a use restriction or license, data provided from a NASA-led mission are licensed as Creative Commons Zero (CC0)." The same page asks that data users cite what they used, which it calls strongly urged rather than required.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

One row is one satellite pixel flagged as anomalously hot, the same unit as in `firms-detections-2025`. What differs is where the rows come from and when they arrive: this table is built from the FIRMS mirror's rolling seven-day window file rather than from the year archive, and each run appends the detections that have appeared since the last one.

Everything in it is near-real-time quality. FIRMS replaces near-real-time rows with science-quality ones in its own archive weeks later, and this table never rewrites a file it has published, so what is here is the first look at each detection and stays that way.

There is no catalog server over this table, and no metadata file worth naming here: a scheduled job publishes a new one on every run. A reader hands [the table's directory](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/table) to DuckDB's `iceberg_scan()`, which follows the `version-hint.text` beside the metadata to the current snapshot. A client that insists on a metadata location -- PyIceberg's `StaticTable`, for one -- should read that hint first, or take `iceberg:metadata_location` from the collection JSON beside this document, which the same job keeps current. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "acq_datetime", "acq_date", "sensor"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/table')
LIMIT 3;
```

Returns 3 rows; the first is acq_datetime = 2026-11-20 04:53:00, acq_date = 2026-11-20, sensor = VIIRS_NOAA21.

## Schema

19 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

Every description below was read from [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `acq_datetime` | `timestamp` | Acquisition time in UTC, composed here from the published acq_date and acq_time. This is the satellite OVERPASS time, so it records when the fire was seen, not when it started or ended. |
| `acq_date` | `date` | Acquisition date as published, UTC. |
| `sensor` | `string` | MODIS, VIIRS_SNPP, VIIRS_NOAA20 or VIIRS_NOAA21, of which the live window as published carries all but VIIRS_SNPP. The single most important grouping column: resolution, confidence encoding and the brightness columns all differ by sensor, so a query that mixes them without saying so is usually wrong. MODIS runs from November 2000, VIIRS from January 2012. See the [MODIS](https://www.earthdata.nasa.gov/data/instruments/modis) and [VIIRS](https://www.earthdata.nasa.gov/data/instruments/viirs) instrument pages. |
| `satellite` | `string` | Platform name: Terra, Aqua, Suomi-NPP, NOAA-20 or NOAA-21. Which of them appear depends on the window the live table holds; as published it carries all but Suomi-NPP. Expanded here from the short codes FIRMS publishes. Each platform has its own overpass times, which is what makes detection counts a function of how many satellites were flying that year as much as of how much burned. |
| `instrument` | `string` | MODIS or VIIRS. The sensor family behind `sensor`. |
| `quality` | `string` | `sp` for science-quality, `nrt` for near-real-time. Every row in this live window is `nrt`. NRT rows are published within hours and are later replaced by SP rows, roughly three to four months behind. NRT geolocation is less accurate and NRT rows carry no `type`. Filter on this column whenever consistency matters more than freshness. |
| `version` | `string` | Collection and processing designation exactly as published, for example `2.0NRT` or `6.1`. Changes here mark upstream algorithm revisions, so a long time series can span more than one. |
| `brightness` | `double` | MODIS channel 21/22 brightness temperature, kelvin. NULL for VIIRS rows. Defined in the [MODIS fire user guide](https://modis-fire.umd.edu/files/MODIS_C6_C6.1_Fire_User_Guide_1.0.pdf). |
| `bright_t31` | `double` | MODIS channel 31 brightness temperature, kelvin. NULL for VIIRS rows. Used with `brightness` in the MODIS detection algorithm; the contrast between the two is what separates a fire from a hot background. |
| `bright_ti4` | `double` | VIIRS I-4 channel brightness temperature, kelvin. NULL for MODIS rows. The VIIRS analogue of `brightness`, and NOT interchangeable with it. |
| `bright_ti5` | `double` | VIIRS I-5 channel brightness temperature, kelvin. NULL for MODIS rows. The VIIRS analogue of `bright_t31`. |
| `scan` | `double` | Along-scan footprint of the pixel at the detection, in kilometres for both sensors: MODIS about 1.0 to 4.8 km, VIIRS 0.32 to 0.8 km. Grows away from nadir, so a detection at the swath edge covers several times the ground a nadir detection does. |
| `track` | `double` | Along-track footprint of the pixel, in kilometres for both sensors as `scan` is. Multiply the two for the approximate ground area the detection represents. |
| `frp` | `double` | Fire radiative power in megawatts: the rate at which the pixel radiates energy, which scales with how much biomass is burning per unit time. It is the closest thing in this table to fire intensity, and it is what to sum when you want a measure of fire ACTIVITY rather than a count of flagged pixels. Integrate FRP over time to approximate total radiated energy and hence fuel consumed. Not comparable pixel-for-pixel across sensors of different resolution, and suppressed by cloud and heavy smoke. Derivation is in the [MODIS fire user guide](https://modis-fire.umd.edu/files/MODIS_C6_C6.1_Fire_User_Guide_1.0.pdf). |
| `daynight` | `string` | `D` for a daytime overpass, `N` for night. Worth splitting on: night detections have a cleaner thermal background and behave differently from daytime ones, and the day/night mix shifts with latitude and season. |
| `confidence` | `string` | As published, and NOT comparable across instruments. MODIS gives an integer 0-100; VIIRS gives `l` (low), `n` (nominal) or `h` (high). No crosswalk is published here because none is documented upstream. It is a measure of how sure the ALGORITHM is that the pixel is a fire, not of how large or how real the fire is, and it is intended for filtering rather than for weighting. A common starting point is to drop `l` and MODIS below 30 for analysis. Defined in the [FIRMS FAQ](https://www.earthdata.nasa.gov/data/tools/firms/faq). |
| `confidence_pct` | `int` | Numeric confidence 0-100, added here so MODIS rows can be filtered arithmetically. MODIS rows only; NULL for VIIRS, which has no numeric equivalent. Never coalesce this with a VIIRS category to make one scale. |
| `type` | `int` | 0 vegetation fire, 1 active volcano, 2 other static land source (gas flares, industrial heat), 3 offshore. NULL for EVERY near-real-time row, because FIRMS does not attribute type in near-real-time -- so a filter on `type = 0` silently drops the most recent months unless you also allow NULL. Defined in the [FIRMS FAQ](https://www.earthdata.nasa.gov/data/tools/firms/faq). |
| `geometry` | `geometry(OGC:CRS84)` | Detection centre point (CRS84). The centre of the flagged PIXEL, not the located fire: the true source can be anywhere inside the footprint that `scan` and `track` describe, and is often smaller than one pixel. Do not read the coordinate as a fire perimeter or a point ignition. |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`sensor` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `MODIS (satellite=Aqua)`: MODIS on Aqua, 1 km
- `MODIS (satellite=Terra)`: MODIS on Terra, 1 km
- `VIIRS_NOAA20 (satellite=NOAA-20)`: VIIRS on NOAA-20, 375 m
- `VIIRS_NOAA21 (satellite=NOAA-21)`: VIIRS on NOAA-21, 375 m
- `VIIRS_SNPP (satellite=Suomi-NPP)`: VIIRS on Suomi-NPP, 375 m

`satellite` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `Aqua`: NASA Aqua, carrying MODIS
- `NOAA-20`: NOAA-20, carrying VIIRS
- `NOAA-21`: NOAA-21, carrying VIIRS
- `Suomi-NPP`: Suomi-NPP, carrying VIIRS
- `Terra`: NASA Terra, carrying MODIS

`quality` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `nrt`: near-real-time, which every row of this table is
- `sp`: science-quality; no row here carries it, because this table never rewrites a file it has published

`daynight` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `D or N`: mixed, not separately measured

`type` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `0`: vegetation fire
- `1`: active volcano
- `2`: other static land source (gas flares, industrial heat)
- `3`: offshore
- `null`: not attributed (every near-real-time row)

## What this table exercises

The collection's own `keywords`: `versioned`, `snapshots`, `time-travel`, `append-only`, `points`, `growing`, `scheduled`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- Nothing about the current state of this table is stable. Its row count, its newest detection, its snapshot count and its `iceberg:metadata_location` all move. The collection JSON beside this document states what they were when it was last published, and the published documents' examples read a fixed snapshot for that reason.
- Every row is `quality = 'nrt'` and `type` is NULL on all of them, which is what near-real-time means: FIRMS has not finalised the scene. This table will never gain the science-quality correction, because appending is the only write it does.
- Overlapping runs can append the same detection twice. The rolling window is seven days long and a run takes the rows newer than the last one it saw, so a reader that needs distinct detections should deduplicate on `acq_datetime` and geometry rather than trust the row count.
- `confidence` mixes MODIS integers with VIIRS letters, as in the year table, and no crosswalk between them is published.
- The seven-day window is all the source file holds, so the oldest rows here are only as old as the first run. This is not an archive of the recent past; it is the accumulation of what the schedule happened to catch.

## Suggested uses

- Testing snapshot discovery and time travel against a table that really changes, rather than against a history staged in advance.
- Checking that a client rereads `version-hint.text` instead of caching a metadata location.
- Looking at recent fire activity, with the window and the duplication caveats above.

## Uses this data does not support

- Any analysis that has to be reproducible, unless it pins a snapshot id.
- Counting detections over time. The schedule, not the fires, decides what is here.
- Treating these as final detections. They are near-real-time rows that this table will never replace with their science-quality versions.

## Sources

- [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)
- [NASA Earthdata data use and citation guidance](https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-guidance). Where the `CC0-1.0` field comes from, in NASA's own words, and the page this collection links as its licence.
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json). This table reads its rolling seven-day window file rather than the year archive that `firms-detections-2025` was cut from.

<!-- claim-check: Every row of the seed snapshot is near-real-time quality.
SELECT count(*) AS science_quality_rows
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/table',
                  snapshot_from_id => 3062601579892459924)
WHERE quality <> 'nrt'
HAVING count(*) > 0;
-->
