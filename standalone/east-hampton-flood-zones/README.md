# FEMA Flood Zones, 2009

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

4,796 rows. Produced by [Federal Emergency Management Agency](https://www.fema.gov/flood-maps/national-flood-hazard-layer). The current snapshot was committed 2026-12-03.

**Licence:** `other`. The [publisher's own terms](https://source.coop/portolan-mirrors/east-hampton-catalog/LICENSE.md) are the licence. The catalog field is `other` because no licence is granted anywhere in the chain. The Town of East Hampton's service carries only a disclaimer: "WHILE EVERY EFFORT HAS BEEN MADE TO PROVIDE CURRENT AND ACCURATE INFORMATION, THE TOWN OF EAST HAMPTON MAKES NO REPRESENTATIONS AS TO ACCURACY, COMPLETENESS, CURRENTNESS, SUITABILITY, OR VALIDITY OF ANY INFORMATION ON THIS SITE... ALL INFORMATION IS PROVIDED ON AN AS-IS BASIS."

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/table/metadata/cb53f4b7-634b-4247-8180-63a48e49f158.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "OBJECTID", "FLD_ZONE", "SFHA_TF"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/table/metadata/cb53f4b7-634b-4247-8180-63a48e49f158.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is OBJECTID = 1729, FLD_ZONE = VE, SFHA_TF = T.

## Schema

8 columns. The geometry is in `geometry`, `proj:code` `EPSG:2263`.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `OBJECTID` | `long` | ArcGIS object ID in the source layer. Not confirmed: Standard Esri ArcGIS internal row identifier; not confirmed as stable across republications of this specific layer. | [table:columns.OBJECTID](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json) |
| `FLD_ZONE` | `string` | Flood zone. A, AE, AO, V, and VE are Special Flood Hazard Areas, the 1-percent-annual-chance flood. V and VE also carry wave action. "0.2 PCT ANNUAL CHANCE FLOOD HAZARD" lies between the 1-percent and 0.2-percent-annual-chance floods. See the FEMA flood zone glossary. | [data.source.coop: fema-dfirm-2009](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json) |
| `SFHA_TF` | `string` | T when the zone is a Special Flood Hazard Area, F otherwise. | [table:columns.SFHA_TF](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json) |
| `STATIC_BFE` | `double` | Base flood elevation. -9999 means no value. | [table:columns.STATIC_BFE](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json) |
| `V_DATUM` | `string` | Vertical datum of STATIC_BFE, NAVD88 or a single space. | [table:columns.V_DATUM](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json) |
| `LEN_UNIT` | `string` | Unit of STATIC_BFE, FEET or a single space. | [table:columns.LEN_UNIT](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json) |
| `bbox` | `struct` | Bounding box of the geometry, for spatial filters. | [table:columns.bbox](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json) |
| `geometry` | `geometry(EPSG:2263)` | Feature geometry in EPSG:2263 (US survey feet). | [table:columns.geometry](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json) |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`FLD_ZONE` ([https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json)):

- `0.2 PCT ANNUAL CHANCE FLOOD HAZARD`: 2082
- `A`: 30
- `AE`: 1913
- `AO`: 24
- `OPEN WATER`: 9
- `V`: 1
- `VE`: 737

`SFHA_TF` ([table:columns.SFHA_TF](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json)):

- `F`: 2091
- `T`: 2705

`V_DATUM` ([table:columns.V_DATUM](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json)):

- `(blank space)`: 2172
- `NAVD88`: 2624

`LEN_UNIT` ([table:columns.LEN_UNIT](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json)):

- `(blank space)`: 2148
- `FEET`: 2648

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `projected-crs`, `epsg-2263`, `us-survey-foot`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.
