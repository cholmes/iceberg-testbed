# Parcels

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

106,087 rows. Produced by [Salt Lake County Recorder](https://slco.org/recorder/). The current snapshot was committed 2026-12-03.

**Licence:** `other`. The [publisher's own terms](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/LICENSE.md) are the licence. The catalog field is `other` because there is nothing to point at: the source catalog states plainly that "Sandy City publishes no licence for this data."

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/table/metadata/a3faca47-3d53-4cca-8288-b77975166bc8.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "OBJECTID", "RECORDER_DATA_AS_OF", "parcel_id"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/table/metadata/a3faca47-3d53-4cca-8288-b77975166bc8.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is OBJECTID = 94260, RECORDER_DATA_AS_OF = > > > > September 28, 2026 < < < <, parcel_id = 28212270360000.

## Schema

84 columns. The geometry is in `geometry`, `proj:code` `EPSG:3566`.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `OBJECTID` | `long` | Esri object identifier. A row number assigned by the source geodatabase and reassigned when the layer is republished. It is not a stable key and must not be used to join across collections or across refreshes. | [Schema.OBJECTID](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `RECORDER_DATA_AS_OF` | `string` | Date the recorder's ownership data in this row was current. | [Schema.RECORDER_DATA_AS_OF](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `parcel_id` | `string` | County parcel identification number. Unique across the 106,087 rows here, and the key that joins to address-points.Parcel_Id. Note the capitalisation differs between the two collections. | [Schema.parcel_id](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `parent_parcel` | `string` | Parcel this one was split from, where it is a subdivision of an earlier parcel. | [Schema.parent_parcel](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `num_old_prcls` | `int` | Number of earlier parcels merged into this one. | [Schema.num_old_prcls](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `source_doc` | `string` | Recorded document the current ownership derives from. | [Schema.source_doc](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `date_created` | `string` | Date the parcel was created in the recorder's system. | [Schema.date_created](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `last_vesting` | `int` | Reference to the document that last vested title. | [Schema.last_vesting](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `parcel_acres` | `double` | Parcel area in acres as carried on the assessment roll. | [Schema.parcel_acres](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `own_name` | `string` | Owner of record. Property ownership is public record under the county recorder. This column is in the GeoParquet and deliberately not in the vector tiles. | [Schema.own_name](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `multi_names` | `int` | Count of owners of record, where title is held jointly. | [Schema.multi_names](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `tax_dist` | `string` | Tax district code. A district is the unique overlap of taxing entities that applies to the parcel. Not confirmed: Salt Lake County / Sandy City publish no field dictionary for this layer (stated in the AGENTS.md guide); description is read from the assessment-roll context and the column's own values, not from an upstream definition. | [Schema.tax_dist](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `care_of` | `string` | Care-of line on the owner's mailing address. | [Schema.care_of](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `own_addr` | `string` | Owner's mailing address, which is often not the property address. Public record, GeoParquet only. | [Schema.own_addr](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `own_apt_num` | `string` | Apartment or unit number in the owner's mailing address. | [Schema.own_apt_num](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `own_citystate` | `string` | City and state of the owner's mailing address. | [Schema.own_citystate](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `own_country_code` | `string` | Country of the owner's mailing address. Blank for most rows; USA where set explicitly. Measured in the published file: 6,080 USA, 7 HKG/CAN/BMU/DEU/JPN/THA/GBR combined, 98,854 blank, 1,135 null. | [Schema.own_country_code](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `own_zip` | `string` | ZIP code of the owner's mailing address. | [Schema.own_zip](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `own_zip_four` | `string` | ZIP+4 extension of the owner's mailing address. | [Schema.own_zip_four](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `prop_location` | `string` | Situs address of the parcel itself. | [Schema.prop_location](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `HouseNum` | `string` | House number of the property address. | [Schema.HouseNum](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `PreDir` | `string` | Directional prefix of the street name, such as S or E. Measured in the published file: populated on 99% of 106,087 rows, 3 distinct values. | [Schema.PreDir](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `StreetName` | `string` | Street name component of the address. Measured in the published file: populated on 99% of 106,087 rows, 4,941 distinct values. | [Schema.StreetName](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `StreetType` | `string` | Street type component of the address, such as ST or AVE. Measured in the published file: populated on 73% of 106,087 rows, 19 distinct values. | [Schema.StreetType](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `StreetDir` | `string` | Directional component of the property street name. | [Schema.StreetDir](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `exempt_type` | `string` | Exemption class, where the parcel is exempt from property tax. Not confirmed: Single-letter code, no published dictionary; measured values are ' '(blank, no exemption) 99,944; 'T' 4,993; 'N' 7; 'L' 4; 'I' 4; null 1,135. Letters are not individually defined by the county. | [Schema.exempt_type](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `property_type` | `string` | Assessment property-type code. Not confirmed: Opaque numeric-string code; no published dictionary. Property_Type_Desc carries the matching text for each code, e.g. 111='SNGL FAM RES', 119='PUD', 116='CONDO' (measured from the data). | [Schema.property_type](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Property_Type_Desc` | `string` | Full assessment property-type description. Property_Type_Simple_Desc is the grouped form. | [Schema.Property_Type_Desc](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Property_Type_Simple_Desc` | `string` | Grouped property type. The AGENTS.md guide documents: Residential, Commercial, Condos, Land or Other; measured in the published file there is also a sixth value, Multi-Housing (1,457 rows). Not confirmed: AGENTS.md documents 5 grouped categories (Residential, Commercial, Condos, Land, Other); the published file also contains a 6th, 'Multi-Housing' (1,457 rows), not mentioned in the guide. No upstream dictionary exists. | [Schema.Property_Type_Simple_Desc](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Community` | `string` | Sandy community area number, joining to the communities collection. Populated on 35% of rows. Not confirmed: Salt Lake County / Sandy City publish no field dictionary for this layer (stated in the AGENTS.md guide); description is read from the assessment-roll context and the column's own values, not from an upstream definition. | [Schema.Community](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Quadrant` | `string` | Sandy addressing and policing quadrant. Measured in the published file: populated on 31% of 106,087 rows, 4 distinct values (Sandy, Alta Canyon, Crescent, Bell Canyon). Not confirmed: Salt Lake County / Sandy City publish no field dictionary for this layer (stated in the AGENTS.md guide); description is read from the assessment-roll context and the column's own values, not from an upstream definition. | [Schema.Quadrant](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `CityCouncil` | `string` | Sandy city council district the feature falls in. Measured in the published file: populated on 31% of 106,087 rows, 4 distinct values (01-04). Not confirmed: Salt Lake County / Sandy City publish no field dictionary for this layer (stated in the AGENTS.md guide); description is read from the assessment-roll context and the column's own values, not from an upstream definition. | [Schema.CityCouncil](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Abnormal` | `string` | Marker the assessor sets on a parcel that does not fit normal valuation, such as an odd shape or a split use. | [Schema.Abnormal](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Mun_Tax_Agency` | `string` | Municipality that levies property tax on the parcel. The layer covers parcels around Sandy as well as in it, so this is how to select Sandy's own. | [Schema.Mun_Tax_Agency](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Township` | `string` | Township of the Public Land Survey System description. | [Schema.Township](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Range` | `string` | Range of the Public Land Survey System description. | [Schema.Range](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Section` | `int` | Section of the Public Land Survey System description. | [Schema.Section](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Annexation` | `string` | Annexation that brought the parcel into the city. | [Schema.Annexation](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Lot` | `string` | Lot number within the recorded subdivision. | [Schema.Lot](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Subdivision` | `string` | Recorded subdivision the parcel lies in. | [Schema.Subdivision](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `ASSESSOR_DATA_VALID_FOR` | `string` | Tax year the assessor's valuation columns apply to. | [Schema.ASSESSOR_DATA_VALID_FOR](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `neighborhood_code` | `int` | Assessor's neighbourhood code. Comparable sales are drawn from within a neighbourhood when valuing a parcel. | [Schema.neighborhood_code](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `nbhrd_low_sale` | `int` | Lowest comparable sale price in the assessor's neighbourhood, in dollars. | [Schema.nbhrd_low_sale](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `nbhrd_high_sale` | `int` | Highest comparable sale price in the neighbourhood. | [Schema.nbhrd_high_sale](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `nbhrd_av_sale` | `int` | Average comparable sale price in the neighbourhood. | [Schema.nbhrd_av_sale](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `new_growth_value` | `int` | Value attributed to new construction in the assessment year, which a taxing entity may levy on outside its certified rate. | [Schema.new_growth_value](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `nbrhd_av_home_sf` | `int` | Average home floor area in the neighbourhood, in square feet. | [Schema.nbrhd_av_home_sf](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `abv_grnd_sf` | `int` | Above-ground floor area in square feet, excluding basements. | [Schema.abv_grnd_sf](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `multi_structure` | `string` | Marker for a parcel carrying more than one structure. Measured: blank for 104,789 rows, 'M' for 163. Not confirmed: Salt Lake County / Sandy City publish no field dictionary for this layer (stated in the AGENTS.md guide); description is read from the assessment-roll context and the column's own values, not from an upstream definition. | [Schema.multi_structure](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `tax_year` | `string` | Tax year the valuation columns apply to. | [Schema.tax_year](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `greenbelt_acres` | `double` | Acres assessed under Utah's Farmland Assessment Act, which values qualifying agricultural land on its productive value rather than its market value. | [Schema.greenbelt_acres](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `full_mkt_prcl_total` | `double` | Full market value of the parcel, land and buildings, in dollars. | [Schema.full_mkt_prcl_total](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `full_mkt_total_land` | `double` | Full market value of the land alone. | [Schema.full_mkt_total_land](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `adjusted_prcl_total` | `double` | Parcel value after adjustments such as the residential exemption. | [Schema.adjusted_prcl_total](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `adjusted_total_land` | `double` | Land value after adjustments. | [Schema.adjusted_total_land](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `full_mkt_total_bldg` | `double` | Full market value of the buildings alone. | [Schema.full_mkt_total_bldg](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `adjusted_total_bldg` | `double` | Building value after adjustments. | [Schema.adjusted_total_bldg](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `total_full_mkt` | `double` | Total full market value carried on the roll. | [Schema.total_full_mkt](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `total_adjusted` | `double` | Total adjusted value carried on the roll. | [Schema.total_adjusted](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `total_assessed` | `double` | Assessed value in dollars before exemptions. | [Schema.total_assessed](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `taxable_value` | `double` | Taxable value in dollars for the stated tax year, after exemptions. | [Schema.taxable_value](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `year_built` | `double` | Year the principal building was constructed. Zero or null where the parcel carries no building. | [Schema.year_built](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `total_sq_ft` | `double` | Building floor area in square feet, where a building is assessed on the parcel. | [Schema.total_sq_ft](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `num_housing_units` | `double` | Number of dwelling units on the parcel. | [Schema.num_housing_units](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `lot_use` | `string` | Assessor's land-use code for the lot. Measured values: R (90,206), C (7,319), MH (6,697), I (780), RE (93), A (34), blank (3), null (955). Not confirmed: Measured values R (90,206, presumably Residential), C (7,319, presumably Commercial), MH (6,697, presumably Manufactured Housing), I (780, presumably Industrial), RE (93), A (34); these expansions are plausible readings, not confirmed by a county dictionary, so treated as unverified. | [Schema.lot_use](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `zip_two` | `string` | Secondary ZIP code, where the parcel spans two. | [Schema.zip_two](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `tax_class1` | `string` | Primary tax class code. Not confirmed: Opaque code; Tax_Class1_Desc carries matching text where populated, e.g. OE='OWNER EXEMPT', HE='HOMEOWNER ASSC EXMPT', ER='EXEMPT RELIGIOUS' (measured from the data). Blank for 99,728 of 106,087 rows. | [Schema.tax_class1](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Tax_Class1_Desc` | `string` | Description of the primary tax class. | [Schema.Tax_Class1_Desc](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `tax_class2` | `string` | Second tax class code, where a parcel carries more than one. Not confirmed: Second tax-class code, same pattern as tax_class1; populated on a small minority of rows. | [Schema.tax_class2](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Tax_Class2_Desc` | `string` | Description of the second tax class. | [Schema.Tax_Class2_Desc](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `tax_class3` | `string` | Third tax class code. Not confirmed: Third tax-class code, same pattern as tax_class1; populated on very few rows. | [Schema.tax_class3](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Tax_Class3_Desc` | `string` | Description of the third tax class. | [Schema.Tax_Class3_Desc](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `tax_rate` | `double` | Combined tax rate applied to the parcel. | [Schema.tax_rate](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Garbage` | `string` | Whether the parcel receives Sandy City garbage collection. Measured: No (79,614), Yes (26,466), null (7). | [Schema.Garbage](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Legal_Description` | `string` | Recorded legal description of the parcel. | [Schema.Legal_Description](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Shape__Area` | `double` | Polygon area computed by the geodatabase, in the square units of the source coordinate system (US survey feet, EPSG:3566). Recompute it from the geometry rather than trusting it, because it is not updated when a shape is edited. | [Schema.Shape__Area](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Shape__Length` | `double` | Line length or polygon perimeter computed by the geodatabase, in the units of the source coordinate system. Recompute it from the geometry rather than trusting it. | [Schema.Shape__Length](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Tax_District_2022` | `string` | Tax district as of the 2022 roll. | [Schema.Tax_District_2022](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Sensitive_Overlay` | `string` | Whether the parcel falls in the Sensitive Area Overlay zone, which constrains development on the mountain front. Measured: 'Yes' for 5,574 rows, null (not flagged) for the rest. | [Schema.Sensitive_Overlay](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Historic_Tiers` | `string` | Historic designation tier applying to the parcel. Measured: 'Yes' for 1,438 rows, null for the rest. Not confirmed: Salt Lake County / Sandy City publish no field dictionary for this layer (stated in the AGENTS.md guide); description is read from the assessment-roll context and the column's own values, not from an upstream definition. | [Schema.Historic_Tiers](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Wildland_Interface` | `string` | Whether the parcel falls in the wildland urban interface, where wildfire risk governs building standards. Measured: 'Yes' for 3,284 rows, null for the rest. | [Schema.Wildland_Interface](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `Floodplain` | `string` | Whether the parcel intersects the mapped floodplain. Measured: 'Yes' for 482 rows, null for the rest. | [Schema.Floodplain](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `geometry` | `geometry(EPSG:3566)` | Feature geometry, WKB encoded, in EPSG:3566 (NAD83(HARN) / Utah Central, US survey feet). | [Schema.geometry](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |
| `bbox` | `struct` | Per-row bounding box written by gpio, as a struct of xmin, ymin, xmax, ymax, in the same coordinate system as the geometry (EPSG:3566). Rows are in Hilbert order, so filtering on this column prunes row groups efficiently. | [Schema.bbox](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md) |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`exempt_type` ([Schema.exempt_type](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `(blank)`: 1135
- `I`: 4
- `L`: 4
- `N`: 7
- `T`: 4993

`Property_Type_Simple_Desc` ([Schema.Property_Type_Simple_Desc](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `Commercial`: 8552
- `Condos`: 5747
- `Land`: 3311
- `Multi-Housing`: 1457
- `Other`: 3070
- `Residential`: 82046
- `null`: 1904

`Quadrant` ([Schema.Quadrant](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `Alta Canyon`: 10550
- `Bell Canyon`: 4989
- `Crescent`: 5488
- `Sandy`: 12361
- `null`: 72699

`CityCouncil` ([Schema.CityCouncil](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `01`: 7794
- `02`: 9121
- `03`: 8367
- `04`: 8107
- `null`: 72698

`Abnormal` ([Schema.Abnormal](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `No`: 104568
- `Yes`: 1512
- `null`: 7

`multi_structure` ([Schema.multi_structure](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `(blank)`: 1135
- `M`: 163

`lot_use` ([Schema.lot_use](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `(blank)`: 3
- `A`: 34
- `C`: 7319
- `I`: 780
- `MH`: 6697
- `R`: 90206
- `RE`: 93

`Garbage` ([Schema.Garbage](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `No`: 79614
- `Yes`: 26466
- `null`: 7

`Sensitive_Overlay` ([Schema.Sensitive_Overlay](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `Yes`: 5574
- `null (not flagged)`: 100513

`Historic_Tiers` ([Schema.Historic_Tiers](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `Yes`: 1438
- `null (not flagged)`: 104649

`Wildland_Interface` ([Schema.Wildland_Interface](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `Yes`: 3284
- `null (not flagged)`: 102803

`Floodplain` ([Schema.Floodplain](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/AGENTS.md)):

- `Yes`: 482
- `null (not flagged)`: 105605

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `projected-crs`, `epsg-3566`, `wide-schema`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.
