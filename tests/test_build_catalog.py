import json
import sys

import pytest

import build_catalog
import layout


def _live_doc():
    """A trimmed stand-in for the committed firms-detections-live collection.

    Not the real file (which has 1 snapshot today); adjusted per the brief so
    the assertions below have something distinctive to check.
    """
    return {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://schemas.portolan-sdi.org/incubating/iceberg/v1.1.0/schema.json",
            "https://stac-extensions.github.io/table/v1.2.0/schema.json",
            "https://stac-extensions.github.io/projection/v2.0.0/schema.json",
        ],
        "id": "firms-detections-live",
        "title": "Active Fire Detections (MODIS and VIIRS)",
        "description": (
            "A table that keeps growing.\n\n"
            "**Source.** Active Fire Detections (MODIS and VIIRS).\n\n"
            "**The table, as written.** 1,234,567 rows in 4 data files.\n\n"
            "**Live.** 4 snapshots, 1,234,567 rows, newest detection 2026-12-07T05:00:00Z, "
            "last appended 2026-12-07T05:00:00Z (+70,000 rows)."
        ),
        "keywords": [
            "versioned",
            "snapshots",
            "time-travel",
            "append-only",
            "points",
            "growing",
            "scheduled",
        ],
        "license": "CC0-1.0",
        "providers": [],
        "extent": {
            "spatial": {"bbox": [[-178.94673, -52.60635, 179.94733, 71.25701]]},
            "temporal": {"interval": [["2026-11-01T00:00:00Z", "2026-12-07T05:00:00Z"]]},
        },
        "proj:code": "OGC:CRS84",
        "iceberg:catalog_type": "static",
        "iceberg:authorization_type": "none",
        "iceberg:table_id": "testbed.firms_detections_live",
        "iceberg:metadata_location": (
            "https://data.source.coop/portolan-mirrors/iceberg-testbed/"
            "tables/firms-detections-live/metadata/v4.metadata.json"
        ),
        "iceberg:format_version": 3,
        "iceberg:current_snapshot_id": "4242424242424242",
        "table:primary_geometry": "geometry",
        "table:row_count": 1234567,
        "table:columns": [{"name": "geometry", "type": "geometry(OGC:CRS84)"}],
        "assets": {
            "iceberg": {
                "href": (
                    "https://data.source.coop/portolan-mirrors/iceberg-testbed/"
                    "tables/firms-detections-live/metadata/v4.metadata.json"
                ),
                "type": "application/vnd.apache.iceberg+json",
                "title": "Iceberg v3 table metadata",
                "roles": ["data", "metadata"],
            }
        },
        "links": [
            {"rel": "root", "href": "../../catalog.json", "type": "application/json", "title": "Iceberg testbed"},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": "Versioned"},
            {
                "rel": "via",
                "href": "https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json",
                "type": "application/json",
                "title": "The source collection this table was converted from",
            },
        ],
    }


def test_relocating_a_live_collection_keeps_what_the_append_job_wrote():
    doc = _live_doc()
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    assert out["iceberg:metadata_location"] == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/"
        "standalone/firms-detections-live/table/metadata/v4.metadata.json"
    )
    assert out["assets"]["iceberg"]["href"] == out["iceberg:metadata_location"]
    assert out["keywords"][:2] == ["standalone", "versioned"]
    assert out["description"] == doc["description"]
    assert out["table:row_count"] == 1234567
    assert out["extent"] == doc["extent"]
    assert out["iceberg:current_snapshot_id"] == doc["iceberg:current_snapshot_id"]
    parent = next(link for link in out["links"] if link["rel"] == "parent")
    assert parent["title"] == "Standalone tables"
    # the input document is untouched
    assert doc["iceberg:metadata_location"].startswith(
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/tables/"
    )


def test_the_live_collection_is_not_reseeded():
    doc = _live_doc()
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    assert out["description"].count("**Live.**") == 1
    assert "seeded (no append yet)" not in out["description"]


def test_a_uuid_named_metadata_file_survives_the_move():
    doc = _live_doc()
    uuid_name = "70be7d33-0f5b-4e9a-9c1a-a1b2c3d4e5f6.metadata.json"
    doc["iceberg:metadata_location"] = (
        f"https://data.source.coop/portolan-mirrors/iceberg-testbed/tables/ch-aerodromes/metadata/{uuid_name}"
    )
    doc["assets"]["iceberg"]["href"] = doc["iceberg:metadata_location"]
    out = build_catalog.relocate_live_collection(doc, "ch-aerodromes")
    assert out["iceberg:metadata_location"] == (
        f"https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table/metadata/{uuid_name}"
    )
    assert out["assets"]["iceberg"]["href"] == out["iceberg:metadata_location"]


def test_a_live_collection_still_in_its_old_group_folder_is_found(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    old_dir = tmp_path / "versioned" / "firms-detections-live"
    old_dir.mkdir(parents=True)
    (old_dir / "collection.json").write_text("{}")

    assert build_catalog.committed_collection("firms-detections-live") == (
        tmp_path / "versioned" / "firms-detections-live" / "collection.json"
    )


def test_a_collection_present_in_two_folders_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    for group in ("versioned", "single-snapshot"):
        d = tmp_path / group / "firms-detections-live"
        d.mkdir(parents=True)
        (d / "collection.json").write_text("{}")

    with pytest.raises(SystemExit, match="firms-detections-live"):
        build_catalog.committed_collection("firms-detections-live")


def test_local_path_maps_a_uri_back_using_the_tables_own_location(tmp_path):
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    (meta_dir / "v1.metadata.json").write_text(
        json.dumps({"location": "http://127.0.0.1:9/standalone/t/table"})
    )

    result = build_catalog.local_path(
        tmp_path, "t", "http://127.0.0.1:9/standalone/t/table/data/x.parquet"
    )
    assert result == tmp_path / "data" / "x.parquet"


def test_a_live_table_with_no_committed_collection_is_not_silently_reseeded(tmp_path, monkeypatch):
    """A5: if `committed_collection` finds nothing and `--seed-live` was not
    passed, `main` must refuse rather than fall through to `build_collection`,
    which would reseed a freshly measured row count over whatever the append
    job had recorded.
    """
    fake_cfg = {
        "groups": {"standalone": {"title": "Standalone tables", "description": "d"}},
        "tables": [{"name": "t", "group": "standalone", "live": True, "keywords": [], "source": "x"}],
        "wild": [],
    }
    monkeypatch.setattr(layout, "config", lambda path=None: fake_cfg)
    monkeypatch.setattr(build_catalog, "committed_collection", lambda name: None)
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    (tmp_path / "metadata").mkdir()

    def fail_build_collection(entry):
        raise AssertionError(
            "build_collection must not be called for a live table with no committed collection"
        )

    monkeypatch.setattr(build_catalog, "build_collection", fail_build_collection)
    monkeypatch.setattr(sys, "argv", ["build_catalog.py"])

    with pytest.raises(SystemExit, match="t: live table has no committed collection"):
        build_catalog.main()


def test_snapshot_lines_omits_the_colon_for_an_undescribed_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path / name)
    (tmp_path / "t.snapshots.json").write_text(
        json.dumps(
            {"snapshots": [{"snapshot_id": "7026158470797148354", "operation": "append", "rows": 87, "description": ""}]}
        )
    )

    _, text = build_catalog.snapshot_lines("t")

    line = text.splitlines()[0]
    assert line == "1. `7026158470797148354` (append, 87 rows)"
    assert not line.endswith(":")
    assert not line.endswith(" ")


def test_snapshot_lines_keeps_the_colon_form_when_a_description_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path / name)
    (tmp_path / "t.snapshots.json").write_text(
        json.dumps(
            {"snapshots": [{"snapshot_id": "456", "operation": "overwrite", "rows": 10, "description": "backfilled bounds"}]}
        )
    )

    _, text = build_catalog.snapshot_lines("t")

    assert text.splitlines()[0] == "1. `456` (overwrite, 10 rows): backfilled bounds"


def test_the_snapshots_section_is_skipped_for_a_table_that_is_not_versioned():
    assert build_catalog.include_snapshot_section(False, "1. `x` (append, 1 rows)") is False


def test_the_snapshots_section_is_shown_for_a_versioned_table():
    assert build_catalog.include_snapshot_section(True, "1. `x` (append, 1 rows)") is True


def test_local_path_rejects_a_uri_outside_the_tables_location(tmp_path):
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    (meta_dir / "v1.metadata.json").write_text(
        json.dumps({"location": "http://127.0.0.1:9/standalone/t/table"})
    )

    with pytest.raises(SystemExit):
        build_catalog.local_path(
            tmp_path, "t", "http://127.0.0.1:9/standalone/other/table/data/x.parquet"
        )


# --- hydrography: no geometry, keys, relations and the catalog fields --------

needs_tables = pytest.mark.skipif(
    not (layout.build_dir("nhd-flowline") / "metadata").exists(),
    reason="the hydrography tables are not built until Task 14/15",
)


@needs_tables
def test_a_collection_with_no_geometry_states_the_groups_extent():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-fcode"))
    assert "table:primary_geometry" not in doc
    assert "proj:code" not in doc
    # nothing projection-shaped is left to validate against
    assert build_catalog.PROJ_EXT not in doc["stac_extensions"]
    assert doc["extent"]["spatial"]["bbox"] == [build_catalog.group_bbox("hydrography")]
    assert "no geometry" in doc["description"]


@needs_tables
def test_a_spatial_hydrography_collection_keeps_epsg_4269():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert doc["proj:code"] == "EPSG:4269"
    assert doc["table:primary_geometry"] == "geometry"


@needs_tables
def test_the_catalog_fields_name_the_static_rest_surface():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert doc["iceberg:catalog_type"] == "static"
    assert doc["iceberg:authorization_type"] == "none"
    assert doc["iceberg:table_id"] == "nhdplus_hr.nhd_flowline"
    assert doc["iceberg:catalog_uri"] == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest"
    )
    assert "iceberg:rest_prefix" not in doc
    assert doc["iceberg:metadata_location"].startswith(
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table/metadata/"
    )


@needs_tables
def test_the_primary_key_is_declared_only_where_it_measured_unique():
    flowline, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    waterbody, _ = build_catalog.build_collection(layout.entry("nhd-waterbody"))
    assert flowline["table:primary_key"] == ["NHDPlusID"]
    assert "table:primary_key" not in waterbody


@needs_tables
def test_the_table_extension_stays_at_v1_2_0_which_accepts_primary_key():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert "https://stac-extensions.github.io/table/v1.2.0/schema.json" in doc["stac_extensions"]
    assert not any("table/v1.3.0" in e for e in doc["stac_extensions"])


@needs_tables
def test_the_semantic_model_is_an_asset_and_a_link():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-fcode"))
    assert doc["osi:version"] == "0.3.0.dev0"
    assert doc["osi:semantic_model_href"].endswith("/hydrography/nhdplus-hr.osi.yaml")
    assert doc["assets"]["semantic-model"]["roles"] == ["osi", "semantic-model"]
    assert doc["assets"]["semantic-model"]["type"] == "application/yaml"
    assert any(l["rel"] == "osi-semantic-model" for l in doc["links"])
    assert build_catalog.OSI_EXT in doc["stac_extensions"]


@needs_tables
def test_a_related_link_per_related_collection_and_nothing_else():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-fcode"))
    related = [l["href"] for l in doc["links"] if l["rel"] == "related"]
    assert related == [
        "../nhd-flowline/collection.json",
        "../nhd-waterbody/collection.json",
        "../nhd-area/collection.json",
    ]


@needs_tables
def test_the_relation_prose_states_the_join_and_the_measured_counts():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    relations_para = next(
        p for p in doc["description"].split("\n\n") if p.startswith("**Relations.**")
    )
    # qualified with the catalog's table names, so a bullet can be pasted into
    # a query against the attached catalog
    assert 'SUBSTRING(nhd_flowline."ReachCode", 1, 8) = wbd_hu8."HUC8"' in relations_para
    assert 'nhdplus_flowline_vaa."NHDPlusID" = nhd_flowline."NHDPlusID"' in relations_para
    assert "71,538" in doc["description"]
    # the preamble says what a cardinality does and does not claim
    assert "coverage" in relations_para


@needs_tables
def test_the_key_and_join_columns_carry_descriptions():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    by_name = {c["name"]: c for c in doc["table:columns"]}
    assert "description" in by_name["NHDPlusID"]
    assert "description" in by_name["ReachCode"]
    assert "description" in by_name["VPUID"]
    assert len(by_name) == 19          # every column is listed, described or not


@needs_tables
def test_the_preparation_paragraph_states_the_source_and_what_was_changed():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    prep = next(
        p for p in doc["description"].split("\n\n") if p.startswith("**Source and preparation.**")
    )
    assert "10.3133/sir20255031" in prep and "10.5066/P9WF0BQI" in prep
    assert "EPSG:4269" in prep and "2D" in prep
    assert "OBJECTID" in prep and "BIGINT" in prep
    assert "renamed" in prep
    # the M was dropped because DuckDB 2.0.1's Parquet writer degrades an
    # M-bearing geometry to an untyped BLOB, not because a format forbids M
    assert "BLOB" in prep
    assert "no home in GeoParquet" not in prep
    # what the drop costs the reader
    assert "linear referencing" in prep
    # the Z check sampled rows, so the sentence says so
    assert "sampled" in prep and "every value 0" not in prep
    # the DuckDB printing note belongs with the column, not with the provenance
    assert "PROJJSON" not in prep
    written = next(
        p for p in doc["description"].split("\n\n") if p.startswith("**The table, as written.**")
    )
    assert "PROJJSON" in written and "GEOMETRY('EPSG:4269')" in written


@needs_tables
def test_a_watershed_collection_says_one_row_per_huc_code_was_kept():
    doc, _ = build_catalog.build_collection(layout.entry("wbd-hu8"))
    assert "LoadDate" in doc["description"]


@needs_tables
def test_the_hu12_collection_says_its_nhdplusid_is_not_a_usable_key():
    doc, _ = build_catalog.build_collection(layout.entry("wbd-hu12"))
    assert "not a usable key" in doc["description"]
    assert doc["table:primary_key"] == ["HUC12"]


@needs_tables
def test_a_table_whose_source_carried_no_m_does_not_claim_a_dropped_measure():
    doc, _ = build_catalog.build_collection(layout.entry("wbd-hu2"))
    assert "measure along the reach" not in doc["description"]


@needs_tables
def test_no_invented_relationship_field():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert not any(k.startswith("osi:relation") for k in doc)


@needs_tables
def test_a_hydrography_collection_fetches_no_source_collection(monkeypatch):
    monkeypatch.setattr(
        build_catalog, "fetch_json", lambda url: pytest.fail(f"fetched {url}")
    )
    build_catalog.build_collection(layout.entry("nhd-flowline"))


@needs_tables
def test_the_license_and_providers_come_from_the_group():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert doc["license"] == "public-domain"
    assert any(p["name"].startswith("U.S. Geological Survey") for p in doc["providers"])


def test_a_group_with_no_license_anywhere_fails_by_name(monkeypatch):
    monkeypatch.setattr(build_catalog, "GROUP_LICENSE", {})
    monkeypatch.setattr(
        layout, "config", lambda path=None: {"groups": {"g": {"title": "G"}}, "tables": []}
    )
    with pytest.raises(SystemExit, match="'g'"):
        build_catalog.group_license("g")


def test_the_local_tiles_are_registered_when_they_exist(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    collection_dir = tmp_path / "hydrography" / "nhd-flowline"
    (collection_dir / "styles").mkdir(parents=True)
    (collection_dir / "nhd-flowline.pmtiles").write_bytes(b"pm")
    (collection_dir / "styles" / "default.json").write_text("{}")
    (collection_dir / "nhd-flowline.thumb.jpg").write_bytes(b"jpg")

    assets = build_catalog.local_visual_assets(layout.entry("nhd-flowline"))
    assert assets["nhd-flowline-tiles"]["href"] == "./nhd-flowline.pmtiles"
    assert assets["nhd-flowline-tiles"]["type"] == "application/vnd.pmtiles"
    assert assets["nhd-flowline-tiles"]["roles"] == ["visual"]
    assert assets["styles/default"]["href"] == "./styles/default.json"
    assert assets["styles/default"]["roles"] == ["style", "default"]
    assert assets["thumbnail"]["href"] == "./nhd-flowline.thumb.jpg"
    assert assets["thumbnail"]["type"] == "image/jpeg"


def test_a_missing_tile_is_simply_absent(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    assert build_catalog.local_visual_assets(layout.entry("nhd-flowline")) == {}


@needs_tables
def test_the_standalone_collections_table_id_does_not_change():
    doc, _ = build_catalog.build_collection(layout.entry("ch-aerodromes"))
    assert doc["iceberg:table_id"] == "testbed.ch_aerodromes"


def test_regenerating_leaves_the_standalone_collections_byte_identical():
    # the spec's non-goal: no change to the 13 standalone tables' collections.
    # `standalone` has a namespace but no iceberg_rest flag, so none of the
    # catalog or OSI fields reach it.
    assert layout.has_rest_catalog("standalone") is False
    for name in layout.tables_in_group("standalone"):
        if layout.is_versioned(name) or not (layout.build_dir(name) / "metadata").exists():
            continue                     # the live table's collection is left alone anyway
        committed = (layout.REPO / layout.collection_path(name)).read_text()
        doc, _ = build_catalog.build_collection(layout.entry(name))
        assert json.dumps(doc, indent=2, ensure_ascii=False) + "\n" == committed, name


@needs_tables
def test_every_hydrography_collection_is_titled_rather_than_named():
    for name in layout.tables_in_group("hydrography"):
        doc, _ = build_catalog.build_collection(layout.entry(name))
        assert doc["title"] != doc["id"], name
        assert doc["title"] == layout.entry(name)["title"], name


@needs_tables
def test_a_related_link_carries_the_other_collections_title():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-fcode"))
    link = next(l for l in doc["links"] if l.get("href") == "../nhd-flowline/collection.json")
    assert link["title"] == layout.entry("nhd-flowline")["title"]


@needs_tables
def test_the_relation_wording_says_which_side_joins_to_which():
    # nhd-fcode is the `to` side of every relation it takes part in
    doc, _ = build_catalog.build_collection(layout.entry("nhd-fcode"))
    relations_para = next(
        p for p in doc["description"].split("\n\n") if p.startswith("**Relations.**")
    )
    assert "`nhd-flowline` joins to this table" in relations_para
    assert "This table joins to `nhd-flowline`" not in relations_para
    assert 'nhd_flowline."FCode" = nhd_fcode."FCode"' in relations_para


@needs_tables
def test_the_no_geometry_paragraph_names_the_table_each_column_joins_to():
    doc, _ = build_catalog.build_collection(layout.entry("nhdplus-flowline-vaa"))
    para = next(p for p in doc["description"].split("\n\n") if p.startswith("**No geometry.**"))
    assert "`NHDPlusID` to `nhd-flowline`" in para
    assert "`VPUID` to `wbd-hu4`" in para
    # and why the stated extent reaches past region 18
    assert "wbd-hu2" in para


@needs_tables
def test_the_pmtiles_link_appears_with_the_tiles_asset(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    collection_dir = tmp_path / "hydrography" / "nhd-flowline"
    collection_dir.mkdir(parents=True)
    (collection_dir / "nhd-flowline.pmtiles").write_bytes(b"pm")

    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    link = next(l for l in doc["links"] if l["rel"] == "pmtiles")
    assert link["href"] == "./nhd-flowline.pmtiles"
    assert link["type"] == "application/vnd.pmtiles"
    assert link["pmtiles:layers"] == doc["assets"]["nhd-flowline-tiles"]["pmtiles:layers"]


def test_a_stray_local_file_under_standalone_cannot_reach_its_collection(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    collection_dir = tmp_path / "standalone" / "ch-aerodromes"
    collection_dir.mkdir(parents=True)
    (collection_dir / "ch-aerodromes.pmtiles").write_bytes(b"pm")

    assert build_catalog.local_visual_assets(layout.entry("ch-aerodromes")) == {}


def test_a_geographic_table_with_no_manifest_bounds_names_the_real_cause():
    facts = {"crs": "EPSG:4269", "native_bounds": None}
    with pytest.raises(SystemExit, match="geometry bounds"):
        build_catalog.lonlat_bbox("nhd-flowline", facts, None)


@needs_tables
def test_the_group_bbox_is_a_fresh_list_each_time():
    first = build_catalog.group_bbox("hydrography")
    first[0] = 999.0
    assert build_catalog.group_bbox("hydrography")[0] != 999.0


def test_an_epsg_4269_table_states_its_own_manifest_bounds():
    facts = {"crs": "EPSG:4269",
             "native_bounds": [-124.4820034, 32.5288315, -114.1312108, 43.3251756]}
    assert build_catalog.lonlat_bbox("nhd-flowline", facts, None) == [
        -124.482003, 32.528832, -114.131211, 43.325176]


def test_a_projected_table_with_no_source_collection_fails_by_name():
    facts = {"crs": "EPSG:3857", "native_bounds": [0.0, 0.0, 1.0, 1.0]}
    with pytest.raises(SystemExit, match="nhd-flowline"):
        build_catalog.lonlat_bbox("nhd-flowline", facts, None)


def test_the_root_description_names_both_groups_and_the_static_catalog():
    text = build_catalog.root_description(
        [{"name": "ch-aerodromes", "rows": 87}, {"name": "nhd-fcode", "rows": 122}],
        {"standalone": [("ch-aerodromes", "CH aerodromes")], "hydrography": [("nhd-fcode", "FCode")]},
    )
    assert "`standalone`" in text and "`hydrography`" in text
    assert layout.catalog_base("hydrography") in text
    assert "a client needs only the metadata.json URL" not in text
    assert "209 rows in all" in text


def test_the_root_description_measures_its_own_range_and_history_count():
    summaries = [
        {"name": "wbd-hu2", "rows": 3, "crs": "EPSG:4269"},
        {"name": "airports-edits", "rows": 2290, "crs": "OGC:CRS84"},
        {"name": "firms-detections-2025", "rows": 58352900, "crs": "OGC:CRS84"},
        {"name": "nhd-fcode", "rows": 122, "crs": None},
    ]
    children = {"standalone": [("airports-edits", "a")], "hydrography": [("wbd-hu2", "w")]}
    text = build_catalog.root_description(summaries, children)
    # the smallest table in the set is 3 rows, not the 87 this used to claim
    assert "3 rows to 58,352,900" in text
    assert "87 rows to 58 million" not in text
    # airports-edits is the only versioned table in this set
    assert "1 table with a snapshot history" in text


# --- Final review item 6: the invalid geometries the source has ------------

def _sidecar(tmp_path, name, snapshots, current="1"):
    """A fixture `<name>.snapshots.json` under `tmp_path`, never under `build/`."""
    (tmp_path / f"{name}.snapshots.json").write_text(
        json.dumps({"current_snapshot_id": current, "snapshots": snapshots})
    )


def test_the_invalid_geometry_count_comes_from_the_current_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda n: tmp_path / n)
    _sidecar(tmp_path, "t", [
        {"snapshot_id": "0", "rows": 10, "invalid_geometries": 9},
        {"snapshot_id": "1", "rows": 1829200, "invalid_geometries": 3746},
    ])

    assert build_catalog.invalid_geometry_count("t") == (3746, 1829200)


def test_no_invalid_geometry_count_without_a_sidecar(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda n: tmp_path / n)
    assert build_catalog.invalid_geometry_count("t") is None


def test_no_invalid_geometry_count_when_the_key_is_absent_zero_or_null(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda n: tmp_path / n)

    _sidecar(tmp_path, "absent", [{"snapshot_id": "1", "rows": 5}])
    _sidecar(tmp_path, "zero", [{"snapshot_id": "1", "rows": 5, "invalid_geometries": 0}])
    _sidecar(tmp_path, "null", [{"snapshot_id": "1", "rows": 5, "invalid_geometries": None}])
    _sidecar(tmp_path, "other", [{"snapshot_id": "9", "rows": 5, "invalid_geometries": 3}])

    for name in ("absent", "zero", "null", "other"):
        assert build_catalog.invalid_geometry_count(name) is None, name


def test_the_preparation_paragraph_states_the_invalid_geometries(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda n: tmp_path / n)
    _sidecar(tmp_path, "nhdplus-catchment", [
        {"snapshot_id": "1", "rows": 1829200, "invalid_geometries": 3746},
    ])

    prep = build_catalog.preparation_paragraph("nhdplus-catchment")

    assert "3,746 of this table's 1,829,200 geometries" in prep
    assert "ST_IsValid" in prep and "DuckDB 2.0.1" in prep
    assert "nothing was repaired" in prep
    assert "ST_MakeValid" in prep


def test_the_preparation_paragraph_says_nothing_when_no_geometry_is_invalid(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda n: tmp_path / n)
    _sidecar(tmp_path, "nhdplus-catchment", [
        {"snapshot_id": "1", "rows": 1829200, "invalid_geometries": 0},
    ])

    prep = build_catalog.preparation_paragraph("nhdplus-catchment")

    assert "ST_IsValid" not in prep and "ST_MakeValid" not in prep


def test_the_m_sentence_names_the_two_formats_that_allow_m(tmp_path, monkeypatch):
    """Final review item 7: "Both formats allow M" named neither."""
    monkeypatch.setattr(layout, "build_dir", lambda n: tmp_path / n)

    prep = build_catalog.preparation_paragraph("nhd-flowline")

    assert "GeoParquet" in prep and "Iceberg" in prep
    assert "Both formats" not in prep
