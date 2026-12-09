# Global Oil Infrastructure Tracker: oil and NGL pipelines (June 2026)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/gem-oil-ngl-pipelines/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

1,926 rows. Produced by [Global Energy Monitor](https://globalenergymonitor.org/). The data is dated 2026-06-01; the current snapshot was committed 2026-12-03.

**Licence:** `CC-BY-4.0`. The [publisher's own terms](https://creativecommons.org/licenses/by/4.0/) are the licence. Global Energy Monitor states: "Licensed CC BY 4.0. Attribute Global Energy Monitor."

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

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

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `project_id` | `string` | A unique ID for each project (all the phases, segments, expansions, etc. belonging to the same overall pipeline do not necessarily share a ProjectID, but they should share the same PipelineName) Source column: "ProjectID". | [table:columns.project_id](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `fuel` | `string` | Oil, Gas, NGL, or other fuel types Source column: "Fuel". | [table:columns.fuel](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `start_state_province` | `string` | State or province pipeline starts in Source column: "StartState/Province". | [table:columns.start_state_province](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `start_prefecture_district` | `string` | Prefecture or district the pipeline starts in Source column: "StartPrefecture/District". | [table:columns.start_prefecture_district](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `end_state_province` | `string` | State or province the pipeline ends in Source column: "EndState/Province". | [table:columns.end_state_province](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `countries_or_areas` | `string` | Countries that the pipeline passes through, in order from beginning to end (where possible); note Hong Kong and Macao are recognized as sovereign states here Separated by commas, in order from the pipeline's start to its end. Source column: "CountriesOrAreas". | [table:columns.countries_or_areas](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `wiki` | `string` | Link to project's GEM.wiki page Link to the project's GEM.wiki page. Source column: "Wiki". | [table:columns.wiki](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `pipeline_name` | `string` | Name of the pipeline (or pipeline system, when it has multiple pieces, phases, segments, or expansions) Source column: "PipelineName". | [table:columns.pipeline_name](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `segment_name` | `string` | Name of the pipeline segment (which can be a segment of a bigger pipeline system/network, or an expansion project) Source column: "SegmentName". | [table:columns.segment_name](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `status` | `string` | Operating, Proposed, Retired, Construction, Shelved, Cancelled, Idle, or Mothballed If there have been no development updates in the two years following the project's proposal, then the status is assumed to be "Shelved". If there have been no development updates in the 4 years following the project's proposal or longer, the status is assumed to be "Cancelled". If Shelved, Cancelled, or Retired, these are associated with ShelvedYear, CancelledYear, and StopYear Lower case in the data. Source column: "Status". | [table:columns.status](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `owner` | `string` | Auto-filled: direct owner name(s), percent ownership if available; here "owner" means lowest level of ownership that we're able to find in our research. Source column: "Owner". | [table:columns.owner](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `parent` | `string` | Parent company name(s) and percent ownership where available, based on owner list. Data from the GEM Ownership Tracker. Source column: "Parent". | [table:columns.parent](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `owner_entity_ids` | `string` | Specific owner entity ID from the GEM Ownership Tracker. Separated by semicolons; a few rows hold text such as unknown or a government ministry name instead of an ID. Source column: "OwnerEntityIDs". | [table:columns.owner_entity_ids](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `proposal_year` | `int` | Year the project was first proposed Source column: "ProposalYear". | [table:columns.proposal_year](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `construction_year` | `int` | Year construction began, or (if Status="Proposed") expected to begin Source column: "ConstructionYear". | [table:columns.construction_year](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `diameter` | `string` | Pipeline's diameter (without units); when multiple values are reported, they are separated by a comma Text, because it can hold several values separated by a comma; use diameter_max_mm for a single number. Source column: "Diameter". | [table:columns.diameter](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `diameter_units` | `string` | Pipeline's diameter units Source column: "DiameterUnits". | [table:columns.diameter_units](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `start_year1` | `int` | First year operations initiated, or expected to initiate Source column: "StartYear1". | [table:columns.start_year1](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `start_year2` | `int` | Year operations re-initiated, or are expected to re-initiate Source column: "StartYear2". | [table:columns.start_year2](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `start_year3` | `int` | Year operations re-initiated, or are expected to re-initiate Source column: "StartYear3". | [table:columns.start_year3](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `cancelled_year` | `int` | If Status=Cancelled, the year this became true Source column: "CancelledYear". | [table:columns.cancelled_year](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `delay_type` | `string` | Either Presumed or Confirmed. Presumed is when there's no concrete evidence or announcement of the delay; Confirmed is when there has been reporting or a statement by the pipeline owners Source column: "DelayType". | [table:columns.delay_type](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `stop_year` | `int` | Year operations ended (if Status="Mothballed", Status="Idle", or Status="Retired") or the year the project was cancelled (if Status="Cancelled"). If Status="Cancelled" due to 4-year rule* (as opposed to a formal cancellation), then StopYear="presumed" GEM's dictionary says this can hold the text presumed instead of a year for some 4-year-rule cancellations; this release has none. Source column: "StopYear". | [table:columns.stop_year](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `shelved_year` | `int` | If Status=Shelved, the year this became true Source column: "ShelvedYear". | [table:columns.shelved_year](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `capacity` | `double` | Maximum potential capacity Number as reported, in the unit given by capacity_units; GEM's thousands-separator commas are stripped before casting. Source column: "Capacity". | [table:columns.capacity](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `capacity_units` | `string` | Units that "Capacity" is reported in (e.g., bpd, mtpa, Mb/d, bph, Tn/d, m3/day, m3/month, m3/year, thousand m3/year) Units are mixed (for example bpd, mtpa, Mb/d, bph, Tn/d); compare capacity_boed, not capacity. Source column: "CapacityUnits". | [table:columns.capacity_units](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `capacity_boed` | `double` | Capacity converted to barrels of oil equivalent (BOE) per day GEM writes -- where no conversion is possible; stored here as NULL. Source column: "CapacityBOEd". | [table:columns.capacity_boed](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `length_known` | `double` | Publicly available length (without units) Source column: "LengthKnown". | [table:columns.length_known](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `length_known_units` | `string` | Publicly available length units (mi or km) Source column: "LengthKnownUnits". | [table:columns.length_known_units](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `length_known_km` | `double` | Publicly available length, converted to km GEM writes -- where no published length is known; stored here as NULL. Source column: "LengthKnownKm". | [table:columns.length_known_km](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `length_estimate_km` | `double` | Estimated length in km, calculated from route coordinates GEM writes -- where there is no route to measure; stored here as NULL. Source column: "LengthEstimateKm". | [table:columns.length_estimate_km](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `length_merged_km` | `double` | Merge between LengthKnownKm and LengthEstimateKm (LengthKnownKm is prioritized when available; otherwise LengthEstimateKm is used) GEM writes -- where neither length exists; stored here as NULL. Source column: "LengthMergedKm". | [table:columns.length_merged_km](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `fuel_source` | `string` | Name of oil or gas field, or pipeline, the fuel is sourced from Source column: "FuelSource". | [table:columns.fuel_source](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `start_location` | `string` | Town, city, or village the pipeline starts in Source column: "StartLocation". | [table:columns.start_location](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `start_country_or_area` | `string` | Country the pipeline starts in Source column: "StartCountryOrArea". | [table:columns.start_country_or_area](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `start_sub_region` | `string` | Pipeline's start subregion. Regions and subregions are as defined by the United Nations Statistics Division, in their M49 specification. Source column: "StartSubRegion". | [table:columns.start_sub_region](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `start_region` | `string` | Pipeline's start region. Regions and subregions are as defined by the United Nations Statistics Division, in their M49 specification. Source column: "StartRegion". | [table:columns.start_region](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `end_location` | `string` | Town, city, or village the pipeline ends in Source column: "EndLocation". | [table:columns.end_location](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `end_prefecture_district` | `string` | Prefecture or district the pipeline ends in Source column: "EndPrefecture/District". | [table:columns.end_prefecture_district](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `end_country_or_area` | `string` | Country the pipeline ends in Source column: "EndCountryOrArea". | [table:columns.end_country_or_area](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `cost_usd` | `double` | Cost of construction converted to USD GEM writes -- where no cost is known; stored here as NULL. Source column: "CostUSD". | [table:columns.cost_usd](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `end_region` | `string` | Pipeline's end region. Regions and subregions are as defined by the United Nations Statistics Division, in their M49 specification. Source column: "EndRegion". | [table:columns.end_region](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `cost_euro` | `double` | Cost of construction converted to Euro GEM writes -- where no cost is known; stored here as NULL. Source column: "CostEuro". | [table:columns.cost_euro](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `other_language_primary_pipeline_name` | `string` | Primary name in other relevant search language. Source column: "OtherLanguagePrimaryPipelineName". | [table:columns.other_language_primary_pipeline_name](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `end_sub_region` | `string` | Pipeline's end subregion. Regions and subregions are as defined by the United Nations Statistics Division, in their M49 specification. Source column: "EndSubRegion". | [table:columns.end_sub_region](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `route_type` | `string` | Identifies the type of route; choose from: Mapped route (at any accuracy); Not mapped (but could be — route or endpoints are known); Capacity expansion only; Bidirectionality upgrade only; Unavailable (cannot find route). Source column: "RouteType". | [table:columns.route_type](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `route_accuracy` | `string` | low: basic point A to point B connection medium: route is not a straight line, but hasn't been traced high: route has been digitally traced in GIS software or the shapefile has been obtained from a reliable source very high (within meters): route has been traced to within meters of the actual alignment no route: we don't have a route for it, either because it's unavailabe/unknown or is a capacity/directionality expansion Lower case in the data. Source column: "RouteAccuracy". | [table:columns.route_accuracy](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `cost` | `double` | Cost of the project (either estimated or actual) Number as reported, in the currency given by cost_units; GEM's thousands-separator commas are stripped before casting. Source column: "Cost". | [table:columns.cost](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `cost_units` | `string` | Cost units/currency 3-letter code name (USD, EUR, etc.) Source column: "CostUnits". | [table:columns.cost_units](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `last_updated` | `date` | Date this was last checked/updated (filled in by Researcher) Source column: "LastUpdated". | [table:columns.last_updated](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `diameter_max_mm` | `double` | Derived. The largest number found in diameter, converted to millimetres (inches times 25.4) when diameter_units is in or mm; NULL otherwise, including when units are blank. Source column: "Diameter" with "DiameterUnits". | [table:columns.diameter_max_mm](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `crosses_border` | `boolean` | Derived. True when countries_or_areas lists more than one country or area (it contains a comma), false when it lists one. GEM does not publish this flag. Source column: "CountriesOrAreas". | [table:columns.crosses_border](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `geometry` | `geometry(OGC:CRS84)` | Pipeline route as a MultiLineString in CRS84 (longitude, latitude). NULL where GEM supplies no route. Source: the geometry of the GEM GeoPackage; not a column of the workbook. | [table:columns.geometry](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |
| `bbox` | `struct` | Bounding box covering column (xmin, ymin, xmax, ymax) of geometry, for spatial filtering. Derived. NULL where geometry is NULL. | [table:columns.bbox](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json) |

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
