# FEMA Flood Zones, 2009

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

FEMA flood hazard zones for Suffolk County, New York, from the Flood Insurance Rate Map that took effect on 25 September 2009, served by the Town of East Hampton. The geometry is in New York Long Island State Plane, in US survey feet.

4,796 rows. Produced by [Federal Emergency Management Agency](https://www.fema.gov/flood-maps/national-flood-hazard-layer). The Suffolk County Flood Insurance Rate Map effective 25 September 2009. The collection declares no temporal extent because the service states no publication date for the layer itself.

**Licence:** `other`. The [publisher's own terms](https://source.coop/portolan-mirrors/east-hampton-catalog/LICENSE.md) are the licence. The catalog field is `other` because no licence is granted anywhere in the chain. The Town of East Hampton's service carries only a disclaimer: "WHILE EVERY EFFORT HAS BEEN MADE TO PROVIDE CURRENT AND ACCURATE INFORMATION, THE TOWN OF EAST HAMPTON MAKES NO REPRESENTATIONS AS TO ACCURACY, COMPLETENESS, CURRENTNESS, SUITABILITY, OR VALIDITY OF ANY INFORMATION ON THIS SITE... ALL INFORMATION IS PROVIDED ON AN AS-IS BASIS."

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

One row is one flood hazard polygon with one zone designation. `FLD_ZONE` is FEMA's letter: `AE` and `A` for the 1%-annual-chance floodplain inland, `VE` and `V` where wave action is expected, `AO` for shallow sheet flow, and the long string `0.2 PCT ANNUAL CHANCE FLOOD HAZARD` for the 500-year band that paper maps shade. `SFHA_TF` is the single flag that matters for insurance: T where the polygon is inside the Special Flood Hazard Area.

The layer covers all of Suffolk County, not just the Town of East Hampton that serves it. It is a 2009 map. FEMA's current flood zones are in the National Flood Hazard Layer, and any insurance, permit or purchase question belongs there instead.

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

Every description below was read from [data.source.coop: fema-dfirm-2009](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `OBJECTID` | `long` | ArcGIS object ID in the source layer. Not confirmed: Standard Esri ArcGIS internal row identifier; not confirmed as stable across republications of this specific layer. |
| `FLD_ZONE` | `string` | Flood zone. A, AE, AO, V, and VE are Special Flood Hazard Areas, the 1-percent-annual-chance flood. V and VE also carry wave action. "0.2 PCT ANNUAL CHANCE FLOOD HAZARD" lies between the 1-percent and 0.2-percent-annual-chance floods. See the FEMA flood zone glossary. |
| `SFHA_TF` | `string` | T when the zone is a Special Flood Hazard Area, F otherwise. |
| `STATIC_BFE` | `double` | Base flood elevation. -9999 means no value. |
| `V_DATUM` | `string` | Vertical datum of STATIC_BFE, NAVD88 or a single space. |
| `LEN_UNIT` | `string` | Unit of STATIC_BFE, FEET or a single space. |
| `bbox` | `struct` | Bounding box of the geometry, for spatial filters. |
| `geometry` | `geometry(EPSG:2263)` | Feature geometry in EPSG:2263 (US survey feet). |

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

## Known limitations

- `STATIC_BFE` uses `-9999` where no base flood elevation was determined, not NULL. 2,172 of the 4,796 polygons carry the sentinel, and every `0.2 PCT ANNUAL CHANCE FLOOD HAZARD`, `A`, `AO` and `OPEN WATER` polygon is one of them. Averaging or minimising the column without filtering returns nonsense.
- `V_DATUM` is a single space character, not NULL, on exactly those 2,172 rows. `LEN_UNIT` is a space on 2,148 of them: the 24 `AO` polygons carry the elevation sentinel and a length unit both. A reader testing `IS NULL` finds nothing in either column, and a reader comparing to `''` finds nothing either.
- A 2009 map is not the current flood hazard. Zones have been remapped since, and this table is here as a CRS test rather than as a flood reference.
- `OBJECTID` is assumed to be the usual Esri row identifier. Nothing in the service documents it, and the schema marks it unconfirmed.

## Suggested uses

- Testing a reader against a projected CRS in US survey feet: the `proj:code`, the manifest bounds, `ST_Area` units and a transformed predicate.
- Studying how a 2009 FIRM drew the zones, for comparison against the current National Flood Hazard Layer.
- Exercising sentinel handling. A reader or a pipeline that does not filter `-9999` produces a visibly wrong answer here.

## Uses this data does not support

- Any flood insurance, permit, purchase or safety decision. This is a superseded 2009 map republished with no licence and an explicit disclaimer. Use FEMA's National Flood Hazard Layer.
- Reading the manifest or bbox bounds as longitude and latitude.
- Arithmetic on `STATIC_BFE` without excluding the sentinel.

## Sources

- [FEMA National Flood Hazard Layer](https://www.fema.gov/flood-maps/national-flood-hazard-layer). The current flood zones, which this 2009 table is not.
- [The ArcGIS layer this was mirrored from](https://eh-gis.ehamptonny.gov/arcgis/rest/services/MapServiceForOpenGov/MapServer/36)
- [The licence statement in the source catalog](https://source.coop/portolan-mirrors/east-hampton-catalog/LICENSE.md). Holds the Town's disclaimer, which is the only statement of terms found.
- [FEMA glossary: flood zones](https://www.fema.gov/about/glossary/flood-zones). Defines the Special Flood Hazard Area and the 0.2%-annual-chance band. It groups A, AE, AO, V and VE together rather than defining each letter, so the AE-against-A distinction here follows the source mirror's guide rather than a letter-by-letter FEMA definition.

<!-- claim-check: The -9999 elevation sentinel falls on exactly the rows whose V_DATUM is a single space character.
SELECT count(*) AS rows_breaking_the_pattern
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/table')
WHERE ("STATIC_BFE" = -9999) <> ("V_DATUM" = ' ')
HAVING count(*) > 0;
-->
