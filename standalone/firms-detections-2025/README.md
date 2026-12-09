# Active Fire Detections (MODIS and VIIRS)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

58,352,900 rows. Produced by [NASA LANCE FIRMS](https://firms.modaps.eosdis.nasa.gov/). The data covers 2000-11-01 to 2026-11-26; the current snapshot was committed 2026-12-03.

**Licence:** `CC0-1.0`. `CC0-1.0` is a practical mapping rather than a quote. NASA's Earth Science Data and Information System states that data from NASA-led missions carries no restrictions on use or redistribution, which is a policy statement rather than a CC0 dedication.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/table/metadata/49c737ac-5884-460c-aa04-2f1fec9dfbea.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "acq_datetime", "acq_date", "sensor"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/table/metadata/49c737ac-5884-460c-aa04-2f1fec9dfbea.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is acq_datetime = 2025-03-11 05:18:00, acq_date = 2025-03-11, sensor = VIIRS_SNPP.

## Schema

19 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `acq_datetime` | `timestamp` | Acquisition time in UTC, composed here from the published acq_date and acq_time. This is the satellite OVERPASS time, so it records when the fire was seen, not when it started or ended. | [table:columns.acq_datetime](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `acq_date` | `date` | Acquisition date as published, UTC. | [table:columns.acq_date](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `sensor` | `string` | MODIS, VIIRS_SNPP, VIIRS_NOAA20 or VIIRS_NOAA21. The single most important grouping column: resolution, confidence encoding and the brightness columns all differ by sensor, so a query that mixes them without saying so is usually wrong. MODIS runs from November 2000, VIIRS from January 2012. See the [MODIS](https://www.earthdata.nasa.gov/data/instruments/modis) and [VIIRS](https://www.earthdata.nasa.gov/data/instruments/viirs) instrument pages. | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `satellite` | `string` | Platform name: Terra, Aqua, Suomi-NPP, NOAA-20 or NOAA-21. Expanded here from the short codes FIRMS publishes. Each platform has its own overpass times, which is what makes detection counts a function of how many satellites were flying that year as much as of how much burned. | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `instrument` | `string` | MODIS or VIIRS. The sensor family behind `sensor`. | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `quality` | `string` | `sp` for science-quality, `nrt` for near-real-time. NRT rows are published within hours and are later replaced by SP rows, roughly three to four months behind. NRT geolocation is less accurate and NRT rows carry no `type`. Filter on this column whenever consistency matters more than freshness. | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `version` | `string` | Collection and processing designation exactly as published, for example `2.0NRT` or `6.1`. Changes here mark upstream algorithm revisions, so a long time series can span more than one. | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `brightness` | `double` | MODIS channel 21/22 brightness temperature, kelvin. NULL for VIIRS rows. Defined in the [MODIS fire user guide](https://modis-fire.umd.edu/files/MODIS_C6_C6.1_Fire_User_Guide_1.0.pdf). | [FIRMS active fire data attributes](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `bright_t31` | `double` | MODIS channel 31 brightness temperature, kelvin. NULL for VIIRS rows. Used with `brightness` in the MODIS detection algorithm; the contrast between the two is what separates a fire from a hot background. | [FIRMS active fire data attributes](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `bright_ti4` | `double` | VIIRS I-4 channel brightness temperature, kelvin. NULL for MODIS rows. The VIIRS analogue of `brightness`, and NOT interchangeable with it. | [FIRMS active fire data attributes](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `bright_ti5` | `double` | VIIRS I-5 channel brightness temperature, kelvin. NULL for MODIS rows. The VIIRS analogue of `bright_t31`. | [FIRMS active fire data attributes](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `scan` | `double` | Along-scan footprint of the pixel at the detection. Kilometres for MODIS, metres for VIIRS -- the units differ by sensor. Grows away from nadir, so a detection at the swath edge covers several times the ground a nadir detection does. | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `track` | `double` | Along-track footprint of the pixel. Kilometres for MODIS, metres for VIIRS, as `scan`. Multiply the two for the approximate ground area the detection represents. | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `frp` | `double` | Fire radiative power in megawatts: the rate at which the pixel radiates energy, which scales with how much biomass is burning per unit time. It is the closest thing in this table to fire intensity, and it is what to sum when you want a measure of fire ACTIVITY rather than a count of flagged pixels. Integrate FRP over time to approximate total radiated energy and hence fuel consumed. Not comparable pixel-for-pixel across sensors of different resolution, and suppressed by cloud and heavy smoke. Derivation is in the [MODIS fire user guide](https://modis-fire.umd.edu/files/MODIS_C6_C6.1_Fire_User_Guide_1.0.pdf). | [MODIS collection 6.1 fire product user guide](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `daynight` | `string` | `D` for a daytime overpass, `N` for night. Worth splitting on: night detections have a cleaner thermal background and behave differently from daytime ones, and the day/night mix shifts with latitude and season. | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `confidence` | `string` | As published, and NOT comparable across instruments. MODIS gives an integer 0-100; VIIRS gives `l` (low), `n` (nominal) or `h` (high). No crosswalk is published here because none is documented upstream. It is a measure of how sure the ALGORITHM is that the pixel is a fire, not of how large or how real the fire is, and it is intended for filtering rather than for weighting. A common starting point is to drop `l` and MODIS below 30 for analysis. Defined in the [FIRMS FAQ](https://www.earthdata.nasa.gov/data/tools/firms/faq). | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `confidence_pct` | `int` | Numeric confidence 0-100, added here so MODIS rows can be filtered arithmetically. MODIS rows only; NULL for VIIRS, which has no numeric equivalent. Never coalesce this with a VIIRS category to make one scale. | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `type` | `int` | 0 vegetation fire, 1 active volcano, 2 other static land source (gas flares, industrial heat), 3 offshore. NULL for EVERY near-real-time row, because FIRMS does not attribute type in near-real-time -- so a filter on `type = 0` silently drops the most recent months unless you also allow NULL. Defined in the [FIRMS FAQ](https://www.earthdata.nasa.gov/data/tools/firms/faq). | [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |
| `geometry` | `geometry(OGC:CRS84)` | Detection centre point (CRS84). The centre of the flagged PIXEL, not the located fire: the true source can be anywhere inside the footprint that `scan` and `track` describe, and is often smaller than one pixel. Do not read the coordinate as a fire perimeter or a point ignition. | [FIRMS active fire data attributes](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json) |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`sensor` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `MODIS (satellite=Aqua)`: 2632704
- `MODIS (satellite=Terra)`: 1076068
- `VIIRS_NOAA20 (satellite=NOAA-20)`: 18466569
- `VIIRS_NOAA21 (satellite=NOAA-21)`: 17671021
- `VIIRS_SNPP (satellite=Suomi-NPP)`: 18506538

`satellite` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `Aqua`: 2632704
- `NOAA-20`: 18466569
- `NOAA-21`: 17671021
- `Suomi-NPP`: 18506538
- `Terra`: 1076068

`quality` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `nrt`: 17671021
- `sp`: 40681879

`daynight` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `D`: 43763522
- `N`: 14589378

`type` ([https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json)):

- `0`: vegetation fire
- `1`: active volcano
- `2`: other static land source (gas flares, industrial heat)
- `3`: offshore
- `null`: not attributed (every near-real-time row)

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `points`, `very-large`, `timestamp`, `date`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.
