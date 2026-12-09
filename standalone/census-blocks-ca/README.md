# 2020 Census Counts — Blocks

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

519,723 rows. Produced by [U.S. Census Bureau](https://www.census.gov/). The data is dated 2020-04-01; the current snapshot was committed 2026-12-03.

**Licence:** `CC0-1.0`. The [publisher's own terms](https://www.census.gov/about/policies/open-gov/open-data.html) are the licence. `CC0-1.0` is a practical mapping rather than a quote: Census data is a US government work in the public domain by statute (17 U.S.C. 105), and the Census Bureau does not itself label it CC0.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries why this table is in the catalog and what is published beside it.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/table/metadata/dec4d723-3072-4e55-ae41-fd6eb23e0635.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "geoid", "state", "pop_total"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/table/metadata/dec4d723-3072-4e55-ae41-fd6eb23e0635.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is geoid = 060371392001007, state = CA, pop_total = 99.

## Schema

25 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

Every description below was read from [data.source.coop: us-census-catalog](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `geoid` | `string` | 15-character 2020 census block GEOID — state (2) + county (3) + tract (6) + block (4), e.g. `020130001001000`. The geoheader's `GEOCODE` field, not its `GEOID` (which carries a `7500000US` summary-level prefix); the build asserts `GEOCODE == STATE \|\| COUNTY \|\| TRACT \|\| BLOCK` on every row. `substr(geoid, 1, 12)` is the block group, so blocks join the ACS block-group collections by prefix. |
| `state` | `string` | Two-letter USPS state or territory code (`MO`, `PR`, `GU`). Carried on every collection from the `STATEFP → USPS` lookup embedded in `tools/specs.py` rather than read off the boundary files, because the 2024 cartographic boundary block-group file has no `STUSPS` column while the tract, county and state files do. In the block collection this sits alongside the hive partition key `state_fips`, which carries the numeric FIPS code. |
| `pop_total` | `int` | Total population of the block, from the 2020 Decennial Census. Universe: total population. Table P1, cell 1 (`P0010001`) of [P1](https://data.census.gov/table/DECENNIALPL2020.P1). Read from the 2020 P.L. 94-171 redistricting file at the field position pinned in `docs/blocks-build-notes.md` against the Census Bureau's own R import scripts. A complete count, not a survey estimate, so there is no margin of error — but it is protected by the 2020 disclosure-avoidance system, which injects noise at the block level and exact-counts states. Blocks tile their state exhaustively: summed over the 50 states and DC this column equals 331,449,281, the published 2020 resident population, exactly. 28.97% of all 8,174,955 blocks have a population of 0 (measured). |
| `pop_white` | `int` | Population reporting White alone. Universe: total population. Table P1, cell 3 (`P0010003`) of [P1](https://data.census.gov/table/DECENNIALPL2020.P1) — a race-alone count, crossing Hispanic origin, so it is not comparable to `pop_white_nh`. |
| `pop_black` | `int` | Population reporting Black or African American alone. Universe: total population. Table P1, cell 4 (`P0010004`) of [P1](https://data.census.gov/table/DECENNIALPL2020.P1). Race alone, crossing Hispanic origin. |
| `pop_aian` | `int` | Population reporting American Indian and Alaska Native alone. Universe: total population. Table P1, cell 5 (`P0010005`) of [P1](https://data.census.gov/table/DECENNIALPL2020.P1). |
| `pop_asian` | `int` | Population reporting Asian alone. Universe: total population. Table P1, cell 6 (`P0010006`) of [P1](https://data.census.gov/table/DECENNIALPL2020.P1). |
| `pop_nhpi` | `int` | Population reporting Native Hawaiian and Other Pacific Islander alone. Universe: total population. Table P1, cell 7 (`P0010007`) of [P1](https://data.census.gov/table/DECENNIALPL2020.P1). |
| `pop_other` | `int` | Population reporting Some Other Race alone. Universe: total population. Table P1, cell 8 (`P0010008`) of [P1](https://data.census.gov/table/DECENNIALPL2020.P1). |
| `pop_two_plus` | `int` | Population reporting two or more races. Universe: total population. Table P1, cell 9 (`P0010009`) of [P1](https://data.census.gov/table/DECENNIALPL2020.P1). The seven race-alone columns plus this one sum exactly to `pop_total`; P1's cell 2 ("Population of one race") is an intermediate subtotal and is deliberately not carried, which is why the sum closes. |
| `pop_hispanic` | `int` | Population of Hispanic or Latino origin, of any race. Universe: total population. Table P2, cell 2 (`P0020002`) of [P2](https://data.census.gov/table/DECENNIALPL2020.P2). Hispanic origin is asked separately from race, so this crosses all seven race columns. |
| `pop_white_nh` | `int` | Population reporting White alone and not Hispanic or Latino. Universe: total population. Table P2, cell 5 (`P0020005`) of [P2](https://data.census.gov/table/DECENNIALPL2020.P2) — the not-Hispanic branch, so this is a subset of `pop_white` and the two are not interchangeable. |
| `vap_total` | `int` | Voting-age population: people 18 years and over. Universe: population 18 years and over. Table P3, cell 1 (`P0030001`) of [P3](https://data.census.gov/table/DECENNIALPL2020.P3). The table this column comes from is the one P.L. 94-171 exists to publish — the race detail behind redistricting — and `pop_total − vap_total` is the under-18 population. |
| `housing_units` | `int` | Total housing units in the block, occupied and vacant. Universe: housing units. Table H1, cell 1 (`H0010001`) of [H1](https://data.census.gov/table/DECENNIALPL2020.H1). A complete count of units, not of households. |
| `housing_occupied` | `int` | Occupied housing units. Universe: housing units. Table H1, cell 2 (`H0010002`) of [H1](https://data.census.gov/table/DECENNIALPL2020.H1). `housing_occupied + housing_vacant == housing_units` holds on every block in this collection; the build checks it (0 violations). |
| `housing_vacant` | `int` | Vacant housing units. Universe: housing units. Table H1, cell 3 (`H0010003`) of [H1](https://data.census.gov/table/DECENNIALPL2020.H1). Includes seasonal, for-rent and for-sale units, so it is not a measure of abandonment. |
| `group_quarters_pop` | `int` | Population living in group quarters — correctional facilities, juvenile facilities, nursing facilities, college/university housing, military quarters, other group quarters. Universe: population in group quarters. Table P5, cell 1 (`P0050001`) of [P5](https://data.census.gov/table/DECENNIALPL2020.P5). Group-quarters residents are included in `pop_total` but live in no housing unit, which is how a block can hold hundreds of people and few or no units. |
| `pct_white_nh` | `double` | `pop_white_nh` as a percent of `pop_total`, 2 decimals. Universe: total population. NULL where `pop_total` is 0 — 28.97% of blocks (measured), because roughly three in ten census blocks are unpopulated by design. That is a property of census blocks, not missing data: filter `pop_total > 0` before averaging. |
| `pct_black` | `double` | `pop_black` as a percent of `pop_total`, 2 decimals. Universe: total population — and note the numerator is race-alone, crossing Hispanic origin, unlike the ACS collections' `pct_black`. NULL where `pop_total` is 0 (28.97% of blocks, measured). |
| `pct_hispanic` | `double` | `pop_hispanic` as a percent of `pop_total`, 2 decimals. Universe: total population. NULL where `pop_total` is 0 (28.97% of blocks, measured). |
| `pct_vacant` | `double` | `housing_vacant` as a percent of `housing_units`, 2 decimals. Universe: housing units. NULL where the block has no housing units — 27.64% of blocks (measured). |
| `pop_density` | `double` | People per square kilometre of land area, rounded to 1 decimal: `pop_total / aland_sqkm`. NULL where `ALAND20` is 0 — a water-only block has no land to divide by; 2.92% of the 8,174,955 blocks are NULL on this column (measured). |
| `aland_sqkm` | `double` | Land area in square kilometres, rounded to 3 decimals. `ALAND20 / 1e6` from the TIGER/Line 2024 block file. Land only: water area is excluded, which is what makes it the right denominator for population density. |
| `geometry` | `geometry(OGC:CRS84)` | Boundary polygon (Polygon or MultiPolygon), WKB-encoded, in EPSG:4326 / OGC:CRS84 — the GeoParquet default CRS, written as an omitted `crs` key. TIGER/Line 2024 `TABBLOCK20`, which is **not** shoreline-clipped: a coastal block extends to the 3-mile limit. Generalized for mapping and point-in-polygon work, not for legal-boundary or precise-area work. |
| `bbox` | `struct` | GeoParquet 1.1 covering struct (`xmin`, `ymin`, `xmax`, `ymax`) for the row's geometry, with row-group statistics, so a spatial filter can skip most of the file over the network. Written by geoparquet-io, not by the Census Bureau. |

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `large`, `dense`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.
