# Global Oil Infrastructure Tracker: oil and NGL pipelines (June 2026)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/gem-oil-ngl-pipelines/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Global Energy Monitor's oil and natural gas liquids pipeline projects, one row per project or segment, carried here in 54 columns, second only to `sandy-parcels` among the table in the catalog: 54 columns, including a DATE and a BOOLEAN beside the routes.

1,926 rows. Produced by [Global Energy Monitor](https://globalenergymonitor.org/). The data is dated 2026-06-01; the current snapshot was committed 2026-12-03.

**Licence:** `CC-BY-4.0`. The [publisher's own terms](https://creativecommons.org/licenses/by/4.0/) are the licence. The Portolan source catalog publishes this tracker under CC BY 4.0. GEM's own tracker page carries no licence text, only the recommended citation "Global Oil Infrastructure Tracker, Global Energy Monitor, June 2026 release".

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

A row is a pipeline project as GEM's researchers describe it, not a surveyed pipe. It carries a status (operating, proposed, construction, cancelled, retired, idle, shelved, mothballed), a fuel, owners and parents, start and end places, a capacity in whatever unit the source reported and again in barrels of oil equivalent per day, and a route where GEM could establish one.

GEM researches from government filings, company reports and press, so the table is a reading of the public record. The `route_accuracy` column is GEM's own statement of how literally the line should be taken: some routes are traced alignments and others are a straight line between two endpoints.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/gem-oil-ngl-pipelines/table/metadata/7df9ffd9-0667-42b3-9b63-50c2cbd7ad72.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "project_id", "fuel", "start_state_province"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/gem-oil-ngl-pipelines/table/metadata/7df9ffd9-0667-42b3-9b63-50c2cbd7ad72.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is project_id = P6259, fuel = NGL, start_state_province = Valparaíso.

## Schema

54 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

Every description below was read from [data.source.coop: oil-and-gas](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `project_id` | `string` | A unique ID for each project (all the phases, segments, expansions, etc. belonging to the same overall pipeline do not necessarily share a ProjectID, but they should share the same PipelineName) Source column: "ProjectID". |
| `fuel` | `string` | GEM's fuel classification (Oil, Gas, NGL, or other fuel types). This oil-and-NGL extract carries only Oil, on 1,634 rows, and NGL, on 292. Source column: "Fuel". |
| `start_state_province` | `string` | State or province pipeline starts in Source column: "StartState/Province". |
| `start_prefecture_district` | `string` | Prefecture or district the pipeline starts in Source column: "StartPrefecture/District". |
| `end_state_province` | `string` | State or province the pipeline ends in Source column: "EndState/Province". |
| `countries_or_areas` | `string` | Countries that the pipeline passes through, in order from beginning to end (where possible); note Hong Kong and Macao are recognized as sovereign states here Separated by commas, in order from the pipeline's start to its end. Source column: "CountriesOrAreas". |
| `wiki` | `string` | Link to project's GEM.wiki page Link to the project's GEM.wiki page. Source column: "Wiki". |
| `pipeline_name` | `string` | Name of the pipeline (or pipeline system, when it has multiple pieces, phases, segments, or expansions) Source column: "PipelineName". |
| `segment_name` | `string` | Name of the pipeline segment (which can be a segment of a bigger pipeline system/network, or an expansion project) Source column: "SegmentName". |
| `status` | `string` | Operating, Proposed, Retired, Construction, Shelved, Cancelled, Idle, or Mothballed If there have been no development updates in the two years following the project's proposal, then the status is assumed to be "Shelved". If there have been no development updates in the 4 years following the project's proposal or longer, the status is assumed to be "Cancelled". If Shelved, Cancelled, or Retired, these are associated with ShelvedYear, CancelledYear, and StopYear Lower case in the data. Source column: "Status". |
| `owner` | `string` | Auto-filled: direct owner name(s), percent ownership if available; here "owner" means lowest level of ownership that we're able to find in our research. Source column: "Owner". |
| `parent` | `string` | Parent company name(s) and percent ownership where available, based on owner list. Data from the GEM Ownership Tracker. Source column: "Parent". |
| `owner_entity_ids` | `string` | Specific owner entity ID from the GEM Ownership Tracker. Separated by semicolons. 282 rows hold text instead of an ID: 'unknown' on 281 and 'Iraq Ministry of Oil' on one. Source column: "OwnerEntityIDs". |
| `proposal_year` | `int` | Year the project was first proposed Source column: "ProposalYear". |
| `construction_year` | `int` | Year construction began, or (if Status="Proposed") expected to begin Source column: "ConstructionYear". |
| `diameter` | `string` | Pipeline's diameter (without units); when multiple values are reported, they are separated by a comma Text, because it can hold several values separated by a comma; use diameter_max_mm for a single number. Source column: "Diameter". |
| `diameter_units` | `string` | Pipeline's diameter units Source column: "DiameterUnits". |
| `start_year1` | `int` | First year operations initiated, or expected to initiate Source column: "StartYear1". |
| `start_year2` | `int` | Year operations re-initiated, or are expected to re-initiate Source column: "StartYear2". |
| `start_year3` | `int` | Year operations re-initiated, or are expected to re-initiate Source column: "StartYear3". |
| `cancelled_year` | `int` | If Status=Cancelled, the year this became true Source column: "CancelledYear". |
| `delay_type` | `string` | Either Presumed or Confirmed. Presumed is when there's no concrete evidence or announcement of the delay; Confirmed is when there has been reporting or a statement by the pipeline owners Source column: "DelayType". |
| `stop_year` | `int` | Year operations ended (if Status="Mothballed", Status="Idle", or Status="Retired") or the year the project was cancelled (if Status="Cancelled"). If Status="Cancelled" due to 4-year rule* (as opposed to a formal cancellation), then StopYear="presumed" GEM's dictionary says this can hold the text presumed instead of a year for some 4-year-rule cancellations; this release has none. Source column: "StopYear". |
| `shelved_year` | `int` | If Status=Shelved, the year this became true Source column: "ShelvedYear". |
| `capacity` | `double` | Maximum potential capacity Number as reported, in the unit given by capacity_units; GEM's thousands-separator commas are stripped before casting. Source column: "Capacity". |
| `capacity_units` | `string` | Units that "Capacity" is reported in (e.g., bpd, mtpa, Mb/d, bph, Tn/d, m3/day, m3/month, m3/year, thousand m3/year) Units are mixed (for example bpd, mtpa, Mb/d, bph, Tn/d); compare capacity_boed, not capacity. Source column: "CapacityUnits". |
| `capacity_boed` | `double` | Capacity converted to barrels of oil equivalent (BOE) per day GEM writes -- where no conversion is possible; stored here as NULL. Source column: "CapacityBOEd". |
| `length_known` | `double` | Publicly available length (without units) Source column: "LengthKnown". |
| `length_known_units` | `string` | Publicly available length units (mi or km) Source column: "LengthKnownUnits". |
| `length_known_km` | `double` | Publicly available length, converted to km GEM writes -- where no published length is known; stored here as NULL. Source column: "LengthKnownKm". |
| `length_estimate_km` | `double` | Estimated length in km, calculated from route coordinates GEM writes -- where there is no route to measure; stored here as NULL. Source column: "LengthEstimateKm". |
| `length_merged_km` | `double` | Merge between LengthKnownKm and LengthEstimateKm (LengthKnownKm is prioritized when available; otherwise LengthEstimateKm is used) GEM writes -- where neither length exists; stored here as NULL. Source column: "LengthMergedKm". |
| `fuel_source` | `string` | Name of oil or gas field, or pipeline, the fuel is sourced from Source column: "FuelSource". |
| `start_location` | `string` | Town, city, or village the pipeline starts in Source column: "StartLocation". |
| `start_country_or_area` | `string` | Country the pipeline starts in Source column: "StartCountryOrArea". |
| `start_sub_region` | `string` | Pipeline's start subregion. Regions and subregions are as defined by the United Nations Statistics Division, in their M49 specification. Source column: "StartSubRegion". |
| `start_region` | `string` | Pipeline's start region. Regions and subregions are as defined by the United Nations Statistics Division, in their M49 specification. Source column: "StartRegion". |
| `end_location` | `string` | Town, city, or village the pipeline ends in Source column: "EndLocation". |
| `end_prefecture_district` | `string` | Prefecture or district the pipeline ends in Source column: "EndPrefecture/District". |
| `end_country_or_area` | `string` | Country the pipeline ends in Source column: "EndCountryOrArea". |
| `cost_usd` | `double` | Cost of construction converted to USD GEM writes -- where no cost is known; stored here as NULL. Source column: "CostUSD". |
| `end_region` | `string` | Pipeline's end region. Regions and subregions are as defined by the United Nations Statistics Division, in their M49 specification. Source column: "EndRegion". |
| `cost_euro` | `double` | Cost of construction converted to Euro GEM writes -- where no cost is known; stored here as NULL. Source column: "CostEuro". |
| `other_language_primary_pipeline_name` | `string` | Primary name in other relevant search language. Source column: "OtherLanguagePrimaryPipelineName". |
| `end_sub_region` | `string` | Pipeline's end subregion. Regions and subregions are as defined by the United Nations Statistics Division, in their M49 specification. Source column: "EndSubRegion". |
| `route_type` | `string` | Identifies the type of route; choose from: Mapped route (at any accuracy); Not mapped (but could be — route or endpoints are known); Capacity expansion only; Bidirectionality upgrade only; Unavailable (cannot find route). Source column: "RouteType". |
| `route_accuracy` | `string` | low: basic point A to point B connection medium: route is not a straight line, but hasn't been traced high: route has been digitally traced in GIS software or the shapefile has been obtained from a reliable source very high (within meters): route has been traced to within meters of the actual alignment no route: we don't have a route for it, either because it's unavailabe/unknown or is a capacity/directionality expansion Lower case in the data. Source column: "RouteAccuracy". |
| `cost` | `double` | Cost of the project (either estimated or actual) Number as reported, in the currency given by cost_units; GEM's thousands-separator commas are stripped before casting. Source column: "Cost". |
| `cost_units` | `string` | Cost units/currency. Normally a 3-letter code (USD, EUR, RMB); one row carries the free-text 'AUPound', and 1,673 rows are null. Source column: "CostUnits". |
| `last_updated` | `date` | Date this was last checked/updated (filled in by Researcher) Source column: "LastUpdated". |
| `diameter_max_mm` | `double` | Derived. The largest number found in diameter, converted to millimetres (inches times 25.4) when diameter_units is in or mm; NULL otherwise, including when units are blank. Source column: "Diameter" with "DiameterUnits". |
| `crosses_border` | `boolean` | Derived. True when countries_or_areas lists more than one country or area (it contains a comma), false when it lists one. GEM does not publish this flag. Source column: "CountriesOrAreas". |
| `geometry` | `geometry(OGC:CRS84)` | Pipeline route as a MultiLineString in CRS84 (longitude, latitude). NULL where GEM supplies no route. Source: the geometry of the GEM GeoPackage; not a column of the workbook. |
| `bbox` | `struct` | Bounding box covering column (xmin, ymin, xmax, ymax) of geometry, for spatial filtering. Derived. NULL where geometry is NULL. |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`fuel` ([table:columns.fuel](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json)):

- `NGL`: 292
- `Oil`: 1634

`status` ([table:columns.status](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json)):

- `cancelled`: 100
- `construction`: 78
- `idle`: 20
- `mothballed`: 12
- `operating`: 1533
- `proposed`: 112
- `retired`: 53
- `shelved`: 18

`delay_type` ([table:columns.delay_type](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json)):

- `confirmed`: 39
- `null`: 1854
- `presumed`: 33

`route_type` ([table:columns.route_type](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json)):

- `Bidirectionality upgrade only`: 1
- `Capacity expansion only`: 20
- `Mapped route (at any accuracy)`: 1551
- `Not mapped (but could be — route or endpoints are known)`: 344
- `Unavailable (cannot find route)`: 10

`route_accuracy` ([table:columns.route_accuracy](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json)):

- `high`: 436
- `low`: 587
- `medium`: 357
- `no route`: 370
- `very high (within meters)`: 176

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `lines`, `multilinestring`, `wide-schema`, `date`, `boolean`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- 371 of the 1,926 projects have no geometry and no bbox. GEM tracks projects whose route it cannot establish, and those rows are complete in every other respect. A spatial query silently drops them.
- `capacity_units` is free text: 9 distinct unit strings occur in the one column, among them `bpd` and `mtpa`. Comparing `capacity` across rows is meaningless; `capacity_boed` is the column GEM normalises for that.
- `diameter` is text and can hold several comma-separated values for a project built in stages. `diameter_max_mm` is the numeric column.
- `fuel_source` is high-cardinality free text, 518 distinct values. It is a note about where the oil comes from, not a code list to group by.
- GEM's `--` placeholder was turned into NULL in every numeric column at conversion time, so an absent number is a real NULL here and not a string.

## Suggested uses

- Testing a reader on a wide schema: 54 columns, of which a query should fetch only the ones it names.
- Asking which oil and NGL pipeline projects exist, who owns them and what state they are in, with `project_id` as the key back to GEM's ownership data.
- Checking that a client reads Parquet DATE and BOOLEAN as themselves.

## Uses this data does not support

- Routing, engineering or digging. `route_accuracy` says some lines are straight segments between endpoints, and none of this is a surveyed alignment.
- Counting projects after a spatial filter. 371 projects have no geometry and are dropped without a warning.
- Summing or ranking `capacity` directly. The unit changes between rows.

## Sources

- [Global Oil Infrastructure Tracker, Global Energy Monitor](https://globalenergymonitor.org/projects/global-oil-infrastructure-tracker/). The tracker page and its download form; this table is the June 2026 release.
- [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json). Carries GEM's definition of all 54 columns.
