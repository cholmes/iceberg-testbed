# Active Fire Detections, 2025 (MODIS and VIIRS)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

A closed year of NASA FIRMS active fire detections: the MODIS and VIIRS thermal anomalies FIRMS published worldwide for 2025, in one snapshot that is never written to again. It is by far the largest table in this catalog, and the only way to use it is to prune.

58,352,900 rows. Produced by [NASA LANCE FIRMS](https://firms.modaps.eosdis.nasa.gov/). Calendar year 2025, one partition of the source archive. One snapshot, never appended to.

**Licence:** `CC0-1.0`. The [publisher's own terms](https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-guidance) are the licence. NASA's own words, on the Earthdata data use and citation guidance the collection's `rel: license` link points at: "Unless the content is marked with a use restriction or license, data provided from a NASA-led mission are licensed as Creative Commons Zero (CC0)." The same page asks that data users cite what they used, which it calls strongly urged rather than required.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

One row is one satellite pixel that a fire-detection algorithm flagged as anomalously hot: a 1 km MODIS footprint from Terra or Aqua, or a 375 m VIIRS footprint from Suomi-NPP, NOAA-20 or NOAA-21. A detection is not a fire. One fire produces many detections across overpasses and sensors, a gas flare produces one every day, and a fire under cloud produces none.

The table is the 2025 slice of a year-partitioned archive that runs from 2000 to 2026. Because 2025 is finished, NASA has replaced most of its near-real-time rows with science-quality ones, so this table holds both kinds and the `quality` column says which. Rows are ordered along a Hilbert curve over the geometry, which is what makes a bounding-box filter cheap.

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

Every description below was read from [data.source.coop: firms-catalog](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `acq_datetime` | `timestamp` | Acquisition time in UTC, composed here from the published acq_date and acq_time. This is the satellite OVERPASS time, so it records when the fire was seen, not when it started or ended. |
| `acq_date` | `date` | Acquisition date as published, UTC. |
| `sensor` | `string` | MODIS, VIIRS_SNPP, VIIRS_NOAA20 or VIIRS_NOAA21. The single most important grouping column: resolution, confidence encoding and the brightness columns all differ by sensor, so a query that mixes them without saying so is usually wrong. MODIS runs from November 2000, VIIRS from January 2012. See the [MODIS](https://www.earthdata.nasa.gov/data/instruments/modis) and [VIIRS](https://www.earthdata.nasa.gov/data/instruments/viirs) instrument pages. |
| `satellite` | `string` | Platform name: Terra, Aqua, Suomi-NPP, NOAA-20 or NOAA-21. Expanded here from the short codes FIRMS publishes. Each platform has its own overpass times, which is what makes detection counts a function of how many satellites were flying that year as much as of how much burned. |
| `instrument` | `string` | MODIS or VIIRS. The sensor family behind `sensor`. |
| `quality` | `string` | `sp` for science-quality, `nrt` for near-real-time. NRT rows are published within hours and are later replaced by SP rows, roughly three to four months behind. NRT geolocation is less accurate and NRT rows carry no `type`. Filter on this column whenever consistency matters more than freshness. |
| `version` | `string` | Collection and processing designation exactly as published, for example `2.0NRT` or `61.03`. Changes here mark upstream algorithm revisions, so a long time series can span more than one. |
| `brightness` | `double` | MODIS channel 21/22 brightness temperature, kelvin. NULL for VIIRS rows. Defined in the [MODIS fire user guide](https://modis-fire.umd.edu/files/MODIS_C6_C6.1_Fire_User_Guide_1.0.pdf). |
| `bright_t31` | `double` | MODIS channel 31 brightness temperature, kelvin. NULL for VIIRS rows. Used with `brightness` in the MODIS detection algorithm; the contrast between the two is what separates a fire from a hot background. |
| `bright_ti4` | `double` | VIIRS I-4 channel brightness temperature, kelvin. NULL for MODIS rows. The VIIRS analogue of `brightness`, and NOT interchangeable with it. |
| `bright_ti5` | `double` | VIIRS I-5 channel brightness temperature, kelvin. NULL for MODIS rows. The VIIRS analogue of `bright_t31`. |
| `scan` | `double` | Along-scan footprint of the pixel at the detection, in kilometres for both sensors: MODIS runs 1.0 to 4.8 km, VIIRS 0.32 to 0.8 km. Grows away from nadir, so a detection at the swath edge covers several times the ground a nadir detection does. |
| `track` | `double` | Along-track footprint of the pixel, in kilometres for both sensors as `scan` is: MODIS 1.0 to 2.0 km, VIIRS 0.36 to 0.78 km. Multiply the two for the approximate ground area the detection represents. |
| `frp` | `double` | Fire radiative power in megawatts: the rate at which the pixel radiates energy, which scales with how much biomass is burning per unit time. It is the closest thing in this table to fire intensity, and it is what to sum when you want a measure of fire ACTIVITY rather than a count of flagged pixels. Integrate FRP over time to approximate total radiated energy and hence fuel consumed. Not comparable pixel-for-pixel across sensors of different resolution, and suppressed by cloud and heavy smoke. Derivation is in the [MODIS fire user guide](https://modis-fire.umd.edu/files/MODIS_C6_C6.1_Fire_User_Guide_1.0.pdf). |
| `daynight` | `string` | `D` for a daytime overpass, `N` for night. Worth splitting on: night detections have a cleaner thermal background and behave differently from daytime ones, and the day/night mix shifts with latitude and season. |
| `confidence` | `string` | As published, and NOT comparable across instruments. MODIS gives an integer 0-100; VIIRS gives `l` (low), `n` (nominal) or `h` (high). No crosswalk is published here because none is documented upstream. It is a measure of how sure the ALGORITHM is that the pixel is a fire, not of how large or how real the fire is, and it is intended for filtering rather than for weighting. A common starting point is to drop `l` and MODIS below 30 for analysis. Defined in the [FIRMS FAQ](https://www.earthdata.nasa.gov/data/tools/firms/faq). |
| `confidence_pct` | `int` | Numeric confidence 0-100, added here so MODIS rows can be filtered arithmetically. MODIS rows only; NULL for VIIRS, which has no numeric equivalent. Never coalesce this with a VIIRS category to make one scale. |
| `type` | `int` | 0 vegetation fire, 1 active volcano, 2 other static land source (gas flares, industrial heat), 3 offshore. NULL for EVERY near-real-time row, because FIRMS does not attribute type in near-real-time -- so a filter on `type = 0` silently drops the most recent months unless you also allow NULL. Defined in the [FIRMS FAQ](https://www.earthdata.nasa.gov/data/tools/firms/faq). |
| `geometry` | `geometry(OGC:CRS84)` | Detection centre point (CRS84). The centre of the flagged PIXEL, not the located fire: the true source can be anywhere inside the footprint that `scan` and `track` describe, and is often smaller than one pixel. Do not read the coordinate as a fire perimeter or a point ignition. |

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

## Known limitations

- `confidence` mixes two incompatible encodings in one VARCHAR column: MODIS writes an integer from 0 to 100 and VIIRS writes a letter, `l`, `n` or `h`. No crosswalk between them is published. `confidence_pct` is the numeric column, and it is only populated where the source value was numeric.
- `type` is NULL on every near-real-time row. FIRMS does not attribute a detection to a fire type until a scene is finalised, so the NULLs track the `quality` column rather than marking a data gap.
- `version` holds three differently shaped strings in this one year (`2`, `2.0NRT`, `61.03`), reflecting the different processing pipelines that feed the same column.
- `sensor`, `satellite` and `instrument` are three granularities of the same five-platform fleet. Grouping by one without the others will either double-count a platform or lose it.
- A fire's size and intensity are not in here. `frp` is the fire radiative power of the pixel at the moment of overpass, and `brightness`, `bright_t31`, `bright_ti4` and `bright_ti5` are channel temperatures, half of them MODIS-only and half VIIRS-only.

## Suggested uses

- Testing whether a client prunes: this is the table where the difference between reading statistics and reading data is seconds against minutes.
- Fire activity over a region and a time window in 2025, as detection counts rather than as burned area.
- Checking how a reader handles a column whose values use two encodings, and a column that is NULL for a documented reason.

## Uses this data does not support

- Counting fires. A detection is a hot pixel at one overpass; fires span many, and flares repeat daily.
- Burned-area estimation. Use a burned-area product; this is active fire detection.
- Comparing counts between MODIS and VIIRS platforms directly. Different pixel sizes and overpass times give different detection rates for the same fire.
- Averaging `confidence`. Nineteen rows in twenty are VIIRS letters; only the MODIS rows hold a number.

## Sources

- [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)
- [NASA Earthdata data use and citation guidance](https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-guidance). Where the `CC0-1.0` field comes from, in NASA's own words, and the page this collection links as its licence.
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json). The full year-partitioned archive, 2000 to 2026, from which this table is the 2025 partition.
