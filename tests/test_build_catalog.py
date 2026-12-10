import hashlib
import json
import sys

import pytest

import build_catalog
import layout
import thumbs
import visuals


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


def _relocated_live_doc():
    """`_live_doc()`, but with the asset already at its relocated href.

    That is the committed state after the first append under this layout: the
    daily job measured the file it uploaded and wrote both fields.
    """
    doc = _live_doc()
    moved = (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/"
        "standalone/firms-detections-live/table/metadata/v4.metadata.json"
    )
    doc["iceberg:metadata_location"] = moved
    doc["assets"]["iceberg"]["href"] = moved
    doc["assets"]["iceberg"]["file:size"] = 418_703
    doc["assets"]["iceberg"]["file:checksum"] = "1220" + "ab" * 32
    return doc


def test_the_append_jobs_own_measurement_survives_a_build_with_no_network(monkeypatch):
    """A rebuild that cannot reach the server must not publish a catalog with
    less file metadata than the one it replaces. The committed values were
    measured by the daily job against this very href, so an unmeasurable
    rebuild keeps them instead of dropping them.
    """
    doc = _relocated_live_doc()
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {})
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    iceberg = out["assets"]["iceberg"]
    assert iceberg["href"] == doc["iceberg:metadata_location"]
    assert iceberg["file:size"] == 418_703
    assert iceberg["file:checksum"] == "1220" + "ab" * 32
    assert build_catalog.FILE_EXT in out["stac_extensions"]


def test_the_referenced_source_files_keep_their_committed_sizes_too(monkeypatch):
    """The same rule for the source collection's referenced files, whose only
    record of an earlier measurement is the committed document itself.

    No live collection borrows its visuals today -- the one that did was
    given its own -- so the borrowed assets are generated here rather than
    read from the committed document.
    """
    monkeypatch.setattr(layout, "has_own_visuals", lambda name, cfg=None: False)
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {})
    doc = _relocated_live_doc()
    borrowed = build_catalog.relocate_live_collection(doc, "firms-detections-live")["assets"]
    keys = [k for k, a in borrowed.items() if build_catalog._is_visual_asset(a)]
    assert keys, "the source collection has visuals to borrow"

    # What the last append job would have committed: the same assets, with
    # the sizes it measured.
    checksum = "1220" + "cd" * 32
    doc["assets"] = {
        **doc["assets"],
        **{
            key: {**borrowed[key], "file:size": 100 + index, "file:checksum": checksum}
            for index, key in enumerate(keys)
        },
    }
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    for index, key in enumerate(keys):
        assert out["assets"][key]["file:size"] == 100 + index, key
        assert out["assets"][key]["file:checksum"] == checksum, key


def test_a_fresh_measurement_still_replaces_the_committed_one(monkeypatch):
    doc = _relocated_live_doc()
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {"file:size": 9})
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    assert out["assets"]["iceberg"]["file:size"] == 9
    assert "file:checksum" not in out["assets"]["iceberg"]


def test_a_committed_measurement_of_a_different_file_is_dropped(monkeypatch):
    """The one case where the committed values must go: they describe the href
    the asset no longer points at, so keeping them would publish a size that
    does not match the file.
    """
    doc = _live_doc()  # the asset still names the pre-move href
    doc["assets"]["iceberg"]["file:size"] = 418_703
    doc["assets"]["iceberg"]["file:checksum"] = "1220" + "ab" * 32
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {})
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    assert "file:size" not in out["assets"]["iceberg"]
    assert "file:checksum" not in out["assets"]["iceberg"]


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
    # "other", not "public-domain": the latter is neither an SPDX identifier
    # nor the profile's escape hatch, and USGS applied no SPDX licence.
    assert doc["license"] == "other"
    assert any(p["name"].startswith("U.S. Geological Survey") for p in doc["providers"])


@needs_tables
def test_other_license_links_the_publishers_own_statement():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    link = next(link for link in doc["links"] if link["rel"] == "license")
    assert link["href"] == layout.config()["groups"]["hydrography"]["license_page"]
    assert link["type"] == "text/html"


def test_a_license_of_other_with_nothing_to_link_is_an_error():
    collection = {"id": "t", "license": "other"}
    with pytest.raises(SystemExit, match="links the licence text"):
        build_catalog.license_links(collection, {}, None, None)


def test_a_relative_license_link_is_resolved_against_the_source_collection():
    source = {"links": [{"rel": "license", "href": "../../LICENSE.md", "type": "text/markdown"}]}
    url = "https://example.org/catalog/a/b/collection.json"
    links = build_catalog.license_links({"id": "t", "license": "other"}, {}, source, url)
    assert links[0]["href"] == "https://example.org/catalog/LICENSE.md"


def test_the_host_provider_is_single_and_last():
    upstream = [
        {"name": "Producer", "roles": ["producer", "licensor"]},
        {"name": "Somebody else's mirror", "roles": ["host"]},
        {"name": "A processor that also hosts its own copy", "roles": ["processor", "host"]},
    ]
    providers = build_catalog.provider_list(upstream)
    hosts = [p for p in providers if "host" in p["roles"]]
    assert len(hosts) == 1
    assert providers[-1] is hosts[0]
    assert providers[-1]["name"] == "Iceberg testbed"
    # the upstream host-only provider drops out; the processor keeps its other role
    assert [p["name"] for p in providers[:-1]] == [
        "Producer",
        "A processor that also hosts its own copy",
    ]
    assert providers[1]["roles"] == ["processor"]


def test_no_provider_carries_a_personal_name_or_an_email():
    """Two source collections name a person as their host. This catalog is the
    host of what it publishes, so no upstream host reaches a collection here,
    and no provider anywhere carries an email address.
    """
    for path in sorted(layout.REPO.glob("*/*/collection.json")):
        doc = json.loads(path.read_text())
        for provider in doc["providers"]:
            assert "email" not in provider, path
            assert "host" not in provider["roles"] or provider["name"] == "Iceberg testbed", path


@needs_tables
def test_every_collection_declares_the_portolan_profile():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert build_catalog.PORTOLAN_EXT in doc["stac_extensions"]
    assert doc["stac_extensions"].count(build_catalog.PORTOLAN_EXT) == 1


def test_the_profile_uri_is_the_version_rashid_applies():
    assert build_catalog.PORTOLAN_EXT == (
        "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
    )


@needs_tables
def test_every_collection_links_both_documents_beside_it():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    by_rel = {link["rel"]: link for link in doc["links"]}
    assert by_rel["describedby"]["href"] == "./README.md"
    assert by_rel["describedby"]["type"] == "text/markdown"
    assert by_rel["agents"]["href"] == "./AGENTS.md"
    assert by_rel["agents"]["type"] == "text/markdown"


@needs_tables
def test_updated_is_the_tables_own_snapshot_time_not_the_clock():
    facts = build_catalog.table_facts("nhd-flowline", layout.entry("nhd-flowline"))
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert doc["updated"] == build_catalog.rfc3339(facts["snapshot"]["timestamp-ms"])
    # twice over, the same answer: nothing here reads the wall clock
    again, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert again["updated"] == doc["updated"]


def test_the_newest_updated_wins_and_a_table_without_one_is_ignored():
    summaries = [
        {"updated": "2026-01-02T00:00:00Z"},
        {"updated": None},
        {"updated": "2026-03-04T05:06:07Z"},
    ]
    assert build_catalog.newest_updated(summaries) == "2026-03-04T05:06:07Z"
    assert build_catalog.newest_updated([{"updated": None}]) is None


def test_the_root_links_a_rest_catalog_for_every_group_that_has_one():
    """The root must not hard-code which group has an Iceberg REST catalog:
    a second group with one would be linked from its own catalog and not from
    the root, which is the only document a crawler starts at.
    """
    root = json.loads((build_catalog.HERE / "catalog.json").read_text())
    linked = {
        link["href"] for link in root["links"] if link["rel"] == "iceberg-rest-catalog"
    }
    assert linked == {
        layout.catalog_config_url(group)
        for group in layout.group_names()
        if layout.has_rest_catalog(group)
    }


def test_a_second_group_with_a_rest_catalog_is_linked_from_the_root_too(monkeypatch):
    fake = {
        "root": "https://example.org/cat",
        "groups": {
            "plain": {"title": "Plain", "namespace": "a"},
            "hydrography": {"title": "Hydro", "namespace": "b", "iceberg_rest": True},
            "later": {"title": "Later", "namespace": "c", "iceberg_rest": True},
        },
        "tables": [
            {"name": "t-plain", "group": "plain"},
            {"name": "t-hydro", "group": "hydrography"},
            {"name": "t-later", "group": "later"},
        ],
    }
    monkeypatch.setattr(layout, "config", lambda path=None: fake)
    links = build_catalog.rest_catalog_links(layout.group_names())
    assert [link["href"] for link in links] == [
        layout.catalog_config_url("hydrography"),
        layout.catalog_config_url("later"),
    ]


def test_a_parents_updated_ignores_the_table_the_daily_job_owns():
    """A catalog's `updated` must not derive from the live table's.

    The scheduled append rewrites and uploads only the live collection, so a
    parent that took its `updated` from that table would claim, every day
    between the append and the next human rebuild, to be older than its own
    child. `newest_updated` is only called for the two catalogs, so the
    exclusion belongs here.
    """
    summaries = [
        {"updated": "2026-01-02T00:00:00Z"},
        {"updated": "2026-12-09T00:08:42Z", "live": True},
    ]
    assert build_catalog.newest_updated(summaries) == "2026-01-02T00:00:00Z"
    assert build_catalog.newest_updated([{"updated": "2026-12-09T00:08:42Z", "live": True}]) is None


def _published_collections(group: str) -> list[dict]:
    return [
        json.loads((build_catalog.HERE / layout.collection_path(name)).read_text())
        for name in layout.tables_in_group(group)
        if (build_catalog.HERE / layout.collection_path(name)).is_file()
    ]


def test_no_committed_catalog_takes_its_updated_from_a_live_collection():
    """The same rule, checked on the documents this repository publishes."""
    live_updated = {
        json.loads((build_catalog.HERE / layout.collection_path(name)).read_text())["updated"]
        for name in layout.table_names()
        if layout.entry(name).get("live")
    }
    assert live_updated, "the catalog has no live table; this test is pointless"

    every = []
    for group in layout.group_names():
        catalog = json.loads((build_catalog.HERE / group / "catalog.json").read_text())
        static = [
            doc["updated"]
            for name, doc in zip(layout.tables_in_group(group), _published_collections(group))
            if not layout.entry(name).get("live")
        ]
        every += static
        assert catalog["updated"] == max(static)
    root = json.loads((build_catalog.HERE / "catalog.json").read_text())
    assert root["updated"] == max(every)


@needs_tables
def test_the_machine_document_moves_to_canonical_and_the_via_is_a_page():
    doc, _ = build_catalog.build_collection(layout.entry("ch-aerodromes"))
    via = [link for link in doc["links"] if link["rel"] == "via"]
    assert via and all(link["type"] == "text/html" for link in via)
    canonical = next(link for link in doc["links"] if link["rel"] == "canonical")
    assert canonical["href"].endswith("/ch-foca-aerodromes/collection.json")
    assert canonical["type"] == "application/json"


def test_a_table_with_no_page_to_point_at_fails_by_name():
    entry = {"name": "t"}
    with pytest.raises(SystemExit, match="source_page"):
        build_catalog.provenance_links(entry, {}, None, None)


def test_the_hydrography_group_states_its_own_source_page():
    entry = layout.entry("nhd-flowline")
    group_config = layout.config()["groups"]["hydrography"]
    links = build_catalog.provenance_links(entry, group_config, None, None)
    assert links == [
        {
            "rel": "via",
            "href": group_config["source_page"],
            "type": "text/html",
            "title": "The publisher's page for this data",
        }
    ]


def test_a_copied_asset_loses_the_projection_field_v2_dropped():
    entry = {"name": "t"}
    source = {
        "title": "S",
        "assets": {
            "tiles": {
                "href": "./t.pmtiles",
                "type": "application/vnd.pmtiles",
                "roles": ["visual"],
                "proj:epsg": 3566,
                "pmtiles:layers": ["t"],
                "file:size": 1,
                "file:checksum": "1220ff",
            }
        },
    }
    url = "https://example.org/c/collection.json"
    assets = build_catalog.source_visual_assets(entry, source, url)
    assert "proj:epsg" not in assets["tiles"]
    assert assets["tiles"]["proj:code"] == "EPSG:3566"


class _FakeResponse:
    def __init__(self, headers: dict, body: bytes):
        self.headers = headers
        self._body = body
        self._at = 0

    def read(self, size: int | None = None):
        chunk = self._body[self._at:] if size is None else self._body[self._at:self._at + size]
        self._at += len(chunk)
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeServer:
    """One file served over a stubbed `urlopen`, counting every request."""

    def __init__(self, body: bytes, etag: str | None = '"v1"'):
        self.body, self.etag = body, etag
        self.heads, self.gets, self.timeouts = 0, 0, []
        self.fail: Exception | None = None

    def urlopen(self, request, timeout=None):
        self.timeouts.append(timeout)
        if self.fail is not None:
            raise self.fail
        method = "GET" if isinstance(request, str) else request.get_method()
        headers = {"Content-Length": str(len(self.body))}
        if self.etag is not None:
            headers["ETag"] = self.etag
        if method == "HEAD":
            self.heads += 1
            return _FakeResponse(headers, b"")
        self.gets += 1
        return _FakeResponse(headers, self.body)


def _serve(monkeypatch, tmp_path, server: _FakeServer, *, ttl: int = 0) -> None:
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    monkeypatch.setattr(build_catalog, "REMOTE_CACHE_TTL", ttl)
    monkeypatch.setattr(build_catalog.urllib.request, "urlopen", server.urlopen)


REMOTE_URL = "https://example.org/data/fire-latest.pmtiles"


def test_a_republished_source_file_is_remeasured_rather_than_served_from_the_cache(
    tmp_path, monkeypatch
):
    """PTL-LIV-002 again, one build later: the cache is keyed on the href, and
    an href whose bytes changed keeps the same string. Without revalidation the
    first measurement is republished forever.
    """
    server = _FakeServer(b"x" * 10, etag='"first"')
    _serve(monkeypatch, tmp_path, server)
    assert build_catalog.remote_file_meta(REMOTE_URL)["file:size"] == 10

    server.body, server.etag = b"y" * 25, '"second"'
    meta = build_catalog.remote_file_meta(REMOTE_URL)
    assert meta["file:size"] == 25
    assert meta["file:checksum"] == build_catalog.multihash(hashlib.sha256(b"y" * 25).digest())


def test_an_unchanged_source_file_is_revalidated_but_not_downloaded_again(tmp_path, monkeypatch):
    server = _FakeServer(b"x" * 10, etag='"first"')
    _serve(monkeypatch, tmp_path, server)
    first = build_catalog.remote_file_meta(REMOTE_URL)
    assert build_catalog.remote_file_meta(REMOTE_URL) == first
    assert server.heads == 2, "the second build revalidates"
    assert server.gets == 1, "but does not fetch the bytes again"


def test_a_source_file_with_no_validator_is_revalidated_by_its_length(tmp_path, monkeypatch):
    server = _FakeServer(b"x" * 10, etag=None)
    _serve(monkeypatch, tmp_path, server)
    first = build_catalog.remote_file_meta(REMOTE_URL)
    assert build_catalog.remote_file_meta(REMOTE_URL) == first
    assert server.gets == 1
    server.body = b"y" * 11
    assert build_catalog.remote_file_meta(REMOTE_URL)["file:size"] == 11


def test_a_measurement_younger_than_the_cache_age_costs_no_request_at_all(
    tmp_path, monkeypatch
):
    """Revalidation is bounded, not free: within `REMOTE_CACHE_TTL` a rebuild
    reuses the measurement without asking, so a build run twice in an hour
    does not re-HEAD every referenced file (and still works offline).
    """
    server = _FakeServer(b"x" * 10)
    _serve(monkeypatch, tmp_path, server, ttl=6 * 3600)
    first = build_catalog.remote_file_meta(REMOTE_URL)
    before = (server.heads, server.gets)
    assert build_catalog.remote_file_meta(REMOTE_URL) == first
    assert (server.heads, server.gets) == before


def test_a_cached_measurement_survives_a_build_that_cannot_reach_the_server(
    tmp_path, monkeypatch
):
    """Revalidation must not make the build's output depend on reachability:
    an unreachable server means the measurement cannot be rechecked, not that
    the file has no size.
    """
    server = _FakeServer(b"x" * 10)
    _serve(monkeypatch, tmp_path, server)
    first = build_catalog.remote_file_meta(REMOTE_URL)
    server.fail = OSError("no route to host")
    assert build_catalog.remote_file_meta(REMOTE_URL) == first


def test_an_unmeasurable_file_with_nothing_cached_states_no_size(tmp_path, monkeypatch):
    server = _FakeServer(b"x" * 10)
    server.fail = OSError("no route to host")
    _serve(monkeypatch, tmp_path, server)
    assert build_catalog.remote_file_meta(REMOTE_URL) == {}


def test_every_request_this_build_makes_carries_a_timeout(tmp_path, monkeypatch):
    """One hanging server must not hang the whole build with no way out."""
    server = _FakeServer(b'{"a": 1}')
    _serve(monkeypatch, tmp_path, server)
    build_catalog.remote_file_meta(REMOTE_URL)
    build_catalog.fetch_json("https://example.org/data/collection.json")
    assert server.timeouts and all(t for t in server.timeouts)


def test_a_copied_asset_never_keeps_the_sources_size_or_checksum(monkeypatch):
    """PTL-LIV-002: a copied file:size is whatever the source claimed when it
    was written. Only a measurement of the href this catalog publishes goes in.
    """
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {"file:size": 42})
    source = {
        "title": "S",
        "assets": {
            "thumb": {
                "href": "./t.png",
                "type": "image/png",
                "roles": ["thumbnail"],
                "file:size": 24714,
                "file:checksum": "1220deadbeef",
            }
        },
    }
    assets = build_catalog.source_visual_assets(
        {"name": "t"}, source, "https://example.org/c/collection.json"
    )
    assert assets["thumb"]["file:size"] == 42
    assert "file:checksum" not in assets["thumb"]


def test_a_copied_pmtiles_asset_gains_the_visual_role_and_its_layers(monkeypatch):
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {})
    source = {
        "title": "S",
        "assets": {"tiles": {"href": "./t.pmtiles", "type": "application/vnd.pmtiles", "roles": ["data"]}},
        "links": [
            {"rel": "pmtiles", "href": "./t.pmtiles", "pmtiles:layers": ["only-here"]},
        ],
    }
    assets = build_catalog.source_visual_assets(
        {"name": "t"}, source, "https://example.org/c/collection.json"
    )
    assert assets["tiles"]["roles"] == ["visual", "data"]
    assert assets["tiles"]["pmtiles:layers"] == ["only-here"]


def test_a_rebuild_that_would_drop_a_committed_asset_says_so(tmp_path, capsys):
    """A clone without the gitignored PMTiles and thumbnails rebuilds the
    hydrography collections without their tiles, style and thumbnail assets.
    The rebuild cannot invent the files, but it must not lose them in silence.
    """
    previous = tmp_path / "collection.json"
    previous.write_text(json.dumps({"assets": {"iceberg": {}, "thumbnail": {}, "t-tiles": {}}}))
    assert build_catalog.lost_asset_keys(previous, {"assets": {"iceberg": {}}}) == [
        "t-tiles",
        "thumbnail",
    ]
    assert build_catalog.lost_asset_keys(tmp_path / "nothing.json", {"assets": {}}) == []
    build_catalog.warn_about_lost_assets("t", previous, {"assets": {"iceberg": {}}})
    out = capsys.readouterr().out
    assert "::warning::" in out and "thumbnail" in out


def test_a_copied_asset_keeps_what_the_source_said_about_it(monkeypatch):
    """The source wrote a description of its own file; this build adds what
    the file is doing in this collection. Overwriting the first with the
    second throws away the only sentence that says what the picture shows.
    """
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {})
    source = {
        "title": "S",
        "assets": {
            "thumbnail": {
                "href": "./t.jpg",
                "type": "image/jpeg",
                "roles": ["thumbnail"],
                "description": "A rendered card of the collection's own data.",
            },
            "tiles": {
                "href": "./t.pmtiles",
                "type": "application/vnd.pmtiles",
                "roles": ["visual"],
                "description": "Tiles of every block in the country.",
            },
        },
    }
    entry = {"name": "t", "tiles_note": "They cover every state; this table holds one."}
    assets = build_catalog.source_visual_assets(
        entry, source, "https://example.org/c/collection.json"
    )
    for key in ("thumbnail", "tiles"):
        assert source["assets"][key]["description"] in assets[key]["description"]
        assert "referenced in place" in assets[key]["description"]
        assert entry["tiles_note"] in assets[key]["description"]


def test_a_thumbnails_description_never_calls_one_picture_they(monkeypatch):
    """`tiles_note` is written about the tiles, so its subject is plural. On a
    thumbnail it needs a sentence to be plural about.
    """
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {})
    source = {
        "title": "S",
        "assets": {"thumbnail": {"href": "./t.jpg", "type": "image/jpeg", "roles": ["thumbnail"]}},
    }
    note = "They cover every state; this table holds California only."
    assets = build_catalog.source_visual_assets(
        {"name": "t", "tiles_note": note}, source, "https://example.org/c/collection.json"
    )
    text = assets["thumbnail"]["description"]
    assert note in text
    before = text.split(note)[0].rstrip()
    assert before.endswith("tiles."), text
    assert "place. They" not in text


def test_every_pmtiles_asset_is_registered_through_a_link():
    collection = {
        "id": "t",
        "assets": {
            "a-tiles": {
                "href": "./a.pmtiles",
                "type": "application/vnd.pmtiles",
                "pmtiles:layers": ["a"],
                "title": "A",
            },
            "b-tiles": {
                "href": "https://example.org/b.pmtiles",
                "type": "application/vnd.pmtiles",
                "pmtiles:layers": ["b"],
                "title": "B",
            },
            "not-tiles": {"href": "./x.json", "type": "application/json"},
        },
    }
    links = build_catalog.pmtiles_links(collection)
    assert [link["href"] for link in links] == ["./a.pmtiles", "https://example.org/b.pmtiles"]
    assert all(link["type"] == "application/vnd.pmtiles" for link in links)
    assert links[0]["pmtiles:layers"] == ["a"]


def test_a_pmtiles_asset_with_no_layers_fails_rather_than_publishing_a_useless_link():
    collection = {
        "id": "t",
        "assets": {"t": {"href": "./t.pmtiles", "type": "application/vnd.pmtiles"}},
    }
    with pytest.raises(SystemExit, match="pmtiles:layers"):
        build_catalog.pmtiles_links(collection)


@needs_tables
def test_a_collection_with_pmtiles_declares_web_map_links():
    doc, _ = build_catalog.build_collection(layout.entry("ch-aerodromes"))
    assert any(link["rel"] == "pmtiles" for link in doc["links"])
    assert build_catalog.WEB_MAP_LINKS_EXT in doc["stac_extensions"]


@needs_tables
def test_a_collection_with_no_pmtiles_does_not_declare_web_map_links():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-fcode"))
    assert not any(link["rel"] == "pmtiles" for link in doc["links"])
    assert build_catalog.WEB_MAP_LINKS_EXT not in doc["stac_extensions"]


@needs_tables
def test_the_iceberg_asset_is_measured_from_the_file_the_build_publishes():
    name = "nhd-fcode"
    facts = build_catalog.table_facts(name, layout.entry(name))
    path = layout.build_dir(name) / "metadata" / facts["metadata_name"]
    doc, _ = build_catalog.build_collection(layout.entry(name))
    asset = doc["assets"]["iceberg"]
    assert asset["file:size"] == path.stat().st_size
    assert asset["file:checksum"].startswith("1220")
    assert asset["description"]


def test_a_file_that_is_not_on_disk_is_not_measured(tmp_path):
    assert build_catalog.local_file_meta(tmp_path / "nope") == {}


def test_a_measured_file_states_a_multihash_sha256(tmp_path):
    path = tmp_path / "f"
    path.write_bytes(b"iceberg")
    meta = build_catalog.local_file_meta(path)
    assert meta["file:size"] == 7
    assert meta["file:checksum"] == "1220" + hashlib.sha256(b"iceberg").hexdigest()


def test_no_asset_anywhere_is_published_without_a_title_and_a_description():
    # Ungated, like the sibling provider test: this reads the committed
    # documents and never touches `build/`, so a marker about whether the
    # tables are built would only make it skip silently on a fresh clone.
    paths = sorted(layout.REPO.glob("*/*/collection.json"))
    assert len(paths) == len(layout.table_names())
    for path in paths:
        doc = json.loads(path.read_text())
        for key, asset in doc["assets"].items():
            assert asset.get("title"), (path, key)
            assert asset.get("description"), (path, key)


def test_the_external_catalog_is_related_rather_than_a_child():
    doc = json.loads((layout.REPO / "catalog.json").read_text())
    children = [link["href"] for link in doc["links"] if link["rel"] == "child"]
    assert children == ["./standalone/catalog.json", "./hydrography/catalog.json"]
    wild = layout.config()["wild"][0]["href"]
    assert any(
        link["rel"] == "related" and link["href"] == wild for link in doc["links"]
    )


def test_the_root_description_says_the_counts_exclude_the_external_catalog():
    sentence = build_catalog.external_sentence()
    assert "does not maintain" in sentence or "neither maintains nor counts" in sentence
    assert layout.config()["wild"][0]["title"] in sentence


def test_no_external_catalog_no_sentence(monkeypatch):
    monkeypatch.setattr(layout, "config", lambda path=None: {"wild": []})
    assert build_catalog.external_sentence() == ""


def test_the_root_links_its_logo_relatively_with_a_browser_media_type():
    doc = json.loads((layout.REPO / "catalog.json").read_text())
    icon = next(link for link in doc["links"] if link["rel"] == "icon")
    assert icon["href"] == "./logo.svg"
    assert icon["type"] == "image/svg+xml"
    assert icon["title"]


def test_the_root_links_the_repository_and_its_issues():
    doc = json.loads((layout.REPO / "catalog.json").read_text())
    by_rel = {link["rel"]: link["href"] for link in doc["links"]}
    assert by_rel["vcs"] == "https://github.com/cholmes/iceberg-testbed"
    assert by_rel["issues"] == "https://github.com/cholmes/iceberg-testbed/issues"


def test_the_rest_catalog_link_points_at_the_one_document_that_resolves():
    link = build_catalog.rest_catalog_link("hydrography")
    assert link["href"] == layout.catalog_config_url("hydrography")
    assert link["href"].endswith("/iceberg-rest/v1/config")
    assert layout.catalog_base("hydrography") in link["title"]
    assert "no credentials" in link["title"]
    assert "nhdplus_hr" in link["title"]


def test_the_rest_catalog_is_linked_from_the_group_catalog_and_the_root():
    for path in ("catalog.json", "hydrography/catalog.json"):
        doc = json.loads((layout.REPO / path).read_text())
        link = next(link for link in doc["links"] if link["rel"] == "iceberg-rest-catalog")
        assert link["href"] == layout.catalog_config_url("hydrography"), path


def test_the_group_without_a_rest_catalog_links_none():
    doc = json.loads((layout.REPO / "standalone" / "catalog.json").read_text())
    assert not any(link["rel"] == "iceberg-rest-catalog" for link in doc["links"])


def test_every_catalog_declares_the_profile_and_links_its_documents():
    for path in ("catalog.json", "standalone/catalog.json", "hydrography/catalog.json"):
        doc = json.loads((layout.REPO / path).read_text())
        assert doc["stac_extensions"] == [build_catalog.PORTOLAN_EXT], path
        by_rel = {link["rel"]: link for link in doc["links"]}
        assert by_rel["describedby"]["href"] == "./README.md", path
        assert by_rel["agents"]["href"] == "./AGENTS.md", path
        assert doc["updated"], path
        assert [p["name"] for p in doc["providers"]][-1] == "Iceberg testbed", path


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
    # Regeneration is deterministic: a build on this machine writes the
    # committed bytes. `standalone` has a namespace but no iceberg_rest
    # flag, so none of the catalog or OSI fields reach it.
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


def test_the_roots_row_total_excludes_the_table_the_daily_job_grows():
    """`firms-detections-live` gains rows every day without a rebuild, so a
    total that included it would be wrong by the next morning. The stated
    total counts only the tables this build itself measures; the live
    table's growth is named separately rather than folded into a number
    that would go stale.
    """
    summaries = [
        {"name": "wbd-hu2", "rows": 3, "crs": "EPSG:4269"},
        {"name": "airports-edits", "rows": 2290, "crs": "OGC:CRS84"},
        {"name": "firms-detections-live", "rows": 900_000, "crs": "OGC:CRS84"},
    ]
    children = {
        "standalone": [("airports-edits", "a"), ("firms-detections-live", "f")],
        "hydrography": [("wbd-hu2", "w")],
    }
    text = build_catalog.root_description(summaries, children)
    assert "2,293 rows in all" in text
    assert "902,293" not in text
    assert "left out of the total" in text


def test_the_roots_row_total_is_unchanged_with_no_live_table():
    """The exclusion costs nothing when there is nothing to exclude."""
    summaries = [
        {"name": "ch-aerodromes", "rows": 87, "crs": "OGC:CRS84"},
        {"name": "nhd-fcode", "rows": 122, "crs": None},
    ]
    children = {"standalone": [("ch-aerodromes", "c")], "hydrography": [("nhd-fcode", "f")]}
    text = build_catalog.root_description(summaries, children)
    assert "209 rows" in text


def _tables_summary(name, **over):
    base = {
        "name": name,
        "group": layout.group_of(name),
        "rows": 87,
        "data_files": 1,
        "row_groups": 1,
        "table_bytes": 1_000_000,
        "crs": "OGC:CRS84",
        "geometry_types": ["point"],
        "snapshots": 1,
        "keywords": ["points"],
    }
    return {**base, **over}


def test_the_tables_row_of_a_live_table_states_no_count():
    """TABLES.md is written by this generator alone and has no check to catch
    it going stale, so the one table a scheduled job appends to must not state
    a row or snapshot count there -- the same rule as `newest_updated` and
    `root_description`, applied to the row.
    """
    live = next(n for n in layout.table_names() if layout.is_live(n))
    row = build_catalog.tables_row(_tables_summary(live, rows=1_032_150, snapshots=3))
    assert "1,032,150" not in row
    assert "| 3 |" not in row
    assert row.count(f"| {build_catalog.GROWS} |") == 2

    static = build_catalog.tables_row(_tables_summary("ch-aerodromes"))
    assert "| 87 |" in static
    assert build_catalog.GROWS not in static


def test_tables_markdown_says_where_a_growing_table_s_numbers_are():
    live = next(n for n in layout.table_names() if layout.is_live(n))
    text = build_catalog.tables_markdown(
        [_tables_summary("ch-aerodromes"), _tables_summary(live)], "2026-12-10"
    )
    assert f"A `{build_catalog.GROWS}` cell" in text
    assert f"`{live}`" in text
    assert "collection.json`, which that job rewrites" in text

    only_static = build_catalog.tables_markdown([_tables_summary("ch-aerodromes")], "2026-12-10")
    assert build_catalog.GROWS not in only_static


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


# ------------------------------------------- the live collection keeps up (1.6)
@needs_tables
def test_the_relocated_live_collection_carries_the_same_generated_metadata():
    """The one collection `build_catalog.py` does not rebuild must not lag the
    other 27: everything that is generated the same way everywhere is rewritten
    on the way through, from the same helpers.
    """
    committed = json.loads(
        (layout.REPO / layout.collection_path("firms-detections-live")).read_text()
    )
    other, _ = build_catalog.build_collection(layout.entry("firms-detections-2025"))
    assert build_catalog.PORTOLAN_EXT in committed["stac_extensions"]
    by_rel = {link["rel"]: link for link in committed["links"]}
    assert by_rel["describedby"] == {
        link["rel"]: link for link in other["links"]
    }["describedby"]
    assert by_rel["agents"]["type"] == "text/markdown"
    assert by_rel["via"]["type"] == "text/html"
    assert committed["providers"] == other["providers"]
    assert any(link["rel"] == "pmtiles" for link in committed["links"])
    assert build_catalog.WEB_MAP_LINKS_EXT in committed["stac_extensions"]
    assert committed["updated"]


def test_the_relocation_still_keeps_every_field_the_append_job_owns(monkeypatch):
    doc = _live_doc()
    doc["assets"]["pmtiles"] = {
        "href": "https://example.org/x.pmtiles",
        "type": "application/vnd.pmtiles",
        "roles": ["visual"],
        "pmtiles:layers": ["x"],
        "title": "X",
        "description": "X",
    }
    doc["updated"] = "2026-12-07T05:00:00Z"
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {})
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    assert out["description"] == doc["description"]
    assert out["table:row_count"] == doc["table:row_count"]
    assert out["extent"] == doc["extent"]
    assert out["iceberg:current_snapshot_id"] == doc["iceberg:current_snapshot_id"]
    # the append job owns `updated`; a relocation does not move it
    assert out["updated"] == "2026-12-07T05:00:00Z"
    assert out["iceberg:metadata_location"].endswith(
        "standalone/firms-detections-live/table/metadata/v4.metadata.json"
    )


def test_a_live_collection_with_no_updated_yet_takes_it_from_its_own_metadata(monkeypatch):
    """Until the next append writes one, `updated` comes from the published
    metadata.json the document itself names: the same snapshot, no clock.
    """
    doc = _live_doc()
    doc["assets"]["pmtiles"] = {
        "href": "https://example.org/x.pmtiles",
        "type": "application/vnd.pmtiles",
        "roles": ["visual"],
        "pmtiles:layers": ["x"],
        "title": "X",
        "description": "X",
    }
    monkeypatch.setattr(build_catalog, "remote_file_meta", lambda url: {})
    real_fetch_json = build_catalog.fetch_json
    monkeypatch.setattr(
        build_catalog,
        "fetch_json",
        lambda url: {
            "current-snapshot-id": 4242424242424242,
            "snapshots": [{"snapshot-id": 4242424242424242, "timestamp-ms": 1_765_244_168_123}],
        }
        if url.endswith(".metadata.json")
        else real_fetch_json(url),  # the source collection, from the build cache
    )
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    assert out["updated"] == "2025-12-09T01:36:08Z"


def test_an_unreadable_metadata_document_leaves_updated_absent(monkeypatch, capsys):
    def boom(url):
        raise OSError("no network")

    monkeypatch.setattr(build_catalog, "fetch_json", boom)
    assert build_catalog.published_snapshot_time("https://example.org/v1.metadata.json") is None
    assert "could not read" in capsys.readouterr().out


# ------------------------------------------- a group's description is measured
def test_a_groups_description_counts_its_own_proj_codes():
    summaries = [
        {"group": "standalone", "crs": "OGC:CRS84", "name": "ch-aerodromes"},
        {"group": "standalone", "crs": "EPSG:4326", "name": "geoboundaries-adm0"},
        {"group": "standalone", "crs": "EPSG:2263", "name": "east-hampton-flood-zones"},
        {"group": "standalone", "crs": "OGC:CRS84", "name": "airports-edits"},
        {"group": "hydrography", "crs": "EPSG:4269", "name": "nhd-flowline"},
    ]
    text = build_catalog.group_description(
        "standalone", {"description": "Covers {proj_codes} distinct `proj:code` values."}, summaries
    )
    assert text == "Covers 3 distinct `proj:code` values."


def test_a_table_with_no_geometry_is_not_counted_as_a_proj_code():
    summaries = [
        {"group": "g", "crs": "EPSG:4269", "name": "nhd-flowline"},
        {"group": "g", "crs": None, "name": "nhd-fcode"},
    ]
    assert build_catalog.group_description("g", {"description": "{proj_codes}"}, summaries) == "1"


def test_a_group_description_counts_the_tables_that_carry_geometry():
    summaries = [
        {"group": "g", "crs": "EPSG:4269", "name": "nhd-flowline"},
        {"group": "g", "crs": "EPSG:4269", "name": "wbd-hu8"},
        {"group": "g", "crs": None, "name": "nhd-fcode"},
    ]
    text = build_catalog.group_description(
        "g", {"description": "{tables} tables, {spatial} with geometry, {aspatial} without."}, summaries
    )
    assert text == "3 tables, 2 with geometry, 1 without."


def test_a_count_the_generator_does_not_measure_fails_by_name():
    with pytest.raises(SystemExit, match="made_up"):
        build_catalog.group_description("g", {"description": "{made_up} things"}, [])


def test_no_group_description_states_a_count_by_hand():
    """Item 3.6: `standalone` said "three coordinate reference systems" while
    its collections declared four distinct `proj:code` values. Every such
    number is now interpolated from the tables.
    """
    for group, info in layout.config()["groups"].items():
        assert "coordinate reference system" not in info["description"], group
    assert "{proj_codes}" in layout.config()["groups"]["standalone"]["description"]


# --------------------------------------------------------- navigation links
def test_every_level_links_its_own_browser_page_and_the_hosting_page():
    """The navigation contract: four targets on every catalog and collection.
    `vcs` and `issues` sit on the root; these two complete the set, and each
    browser link opens that object, not the root.
    """
    links = build_catalog.navigation_links("hydrography/wbd-hu2/collection.json")
    assert [l["rel"] for l in links] == ["alternate", "about"]
    assert links[0]["href"].endswith("/hydrography/wbd-hu2/collection.json")
    assert links[0]["type"] == "text/html"
    assert links[1]["href"] == layout.hosting_page()


def test_the_root_links_its_own_browser_page():
    assert build_catalog.navigation_links("")[0]["href"].endswith("/catalog.json")


def test_all_31_published_documents_carry_the_four_navigation_targets():
    import json

    paths = ["catalog.json"] + [f"{g}/catalog.json" for g in layout.group_names()]
    paths += [layout.collection_path(n) for n in layout.table_names()]
    for path in paths:
        doc = json.loads((layout.REPO / path).read_text())
        rels = {l["rel"]: l for l in doc["links"]}
        assert rels["alternate"]["href"].endswith("/" + path), path
        assert rels["about"]["href"] == layout.hosting_page(), path
    root = json.loads((layout.REPO / "catalog.json").read_text())
    root_rels = {l["rel"] for l in root["links"]}
    assert {"vcs", "issues", "alternate", "about"} <= root_rels


# ---------------------------------------------------------------------------
# Borrowed visuals, and the six collections that stopped borrowing them.
#
# A borrowed asset is a file on somebody else's catalog, and every size or
# checksum this catalog states about one is a number that goes stale when
# that somebody republishes -- which is what the two PTL-LIV-002 errors on
# the FIRMS collections were. The collections whose borrowed visuals did not
# show this table's rows now carry their own, measured from the files this
# repository publishes.
# ---------------------------------------------------------------------------


def _local_visual_files(tmp_path, name):
    """The three files `local_visual_assets` looks for, beside the collection."""
    collection_dir = tmp_path / layout.collection_dir(name)
    (collection_dir / "styles").mkdir(parents=True)
    (collection_dir / f"{name}.pmtiles").write_bytes(b"pm")
    (collection_dir / "styles" / "default.json").write_text("{}")
    (collection_dir / f"{name}.thumb.jpg").write_bytes(b"jpg")
    return collection_dir


def test_a_standalone_collection_with_its_own_visuals_registers_them(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    _local_visual_files(tmp_path, "census-blocks-ca")

    assets = build_catalog.local_visual_assets(layout.entry("census-blocks-ca"))
    assert set(assets) == {"census-blocks-ca-tiles", "styles/default", "thumbnail"}
    assert assets["census-blocks-ca-tiles"]["href"] == "./census-blocks-ca.pmtiles"
    assert assets["census-blocks-ca-tiles"]["pmtiles:layers"] == ["census-blocks-ca"]
    # Measured from the file this repository publishes, which is the point.
    assert assets["thumbnail"]["file:size"] == 3
    assert assets["thumbnail"]["file:checksum"].startswith("1220")


def test_the_tiles_description_says_what_the_archive_holds_and_at_which_zooms(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    _local_visual_files(tmp_path, "firms-detections-2025")

    said = build_catalog.local_visual_assets(layout.entry("firms-detections-2025"))
    tiles = said["firms-detections-2025-tiles"]["description"]
    assert "zoom 0 to 6" in tiles
    assert "1-in-20 sample" in tiles, "a sampled archive must say so"
    assert "58,352,900" in tiles
    assert "tippecanoe" in tiles


def test_the_thumbnail_description_credits_the_basemap_and_says_where_it_is_framed(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    _local_visual_files(tmp_path, "mangrove-extent-annual")

    thumbnail = build_catalog.local_visual_assets(
        layout.entry("mangrove-extent-annual")
    )["thumbnail"]["description"]
    assert "Esri World Light Gray" in thumbnail
    assert "Sundarbans" in thumbnail


def test_the_style_asset_is_titled_and_described_by_the_module_that_wrote_it(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    _local_visual_files(tmp_path, "airports-edits")

    style = build_catalog.local_visual_assets(layout.entry("airports-edits"))["styles/default"]
    assert style["title"].startswith("Edited aerodromes by class")
    assert style["description"] == visuals.legend("airports-edits")


def test_a_collection_that_still_borrows_gets_no_local_assets(tmp_path, monkeypatch):
    """Every one of the seven borrowing collections, not just one of them."""
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    borrowing = [
        n for n in layout.tables_in_group("standalone") if not layout.has_own_visuals(n)
    ]
    assert len(borrowing) == 7
    for name in borrowing:
        _local_visual_files(tmp_path, name)
        assert build_catalog.local_visual_assets(layout.entry(name)) == {}


@needs_tables
def test_a_collection_with_its_own_visuals_references_no_borrowed_file(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    _local_visual_files(tmp_path, "census-blocks-ca")

    doc, _ = build_catalog.build_collection(layout.entry("census-blocks-ca"))
    remote = [
        (key, asset["href"]) for key, asset in doc["assets"].items()
        if not asset["href"].startswith("./")
    ]
    # The iceberg asset is the table's own metadata.json, in this bucket.
    assert [key for key, _ in remote] == ["iceberg"]
    assert remote[0][1].startswith(layout.published_root())
    # And nothing left behind from when it borrowed: no second tileset, no
    # five borrowed styles.
    assert [k for k in doc["assets"] if "style" in k] == ["styles/default"]


@needs_tables
def test_a_borrowing_collection_still_references_the_sources_visuals(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    doc, _ = build_catalog.build_collection(layout.entry("ch-aerodromes"))
    borrowed = [a["href"] for a in doc["assets"].values() if not a["href"].startswith("./")]
    assert any("ch-foca-aerodromes" in href for href in borrowed)


def test_the_tables_own_title_wins_over_the_sources():
    """Two collections converted from one source collection cannot share a title."""
    source = {"title": "Active Fire Detections (MODIS and VIIRS)"}
    assert build_catalog.table_title("firms-detections-2025", source) == (
        "Active Fire Detections, 2025 (MODIS and VIIRS)"
    )
    # Not "appended daily": the published table gained two snapshots in six
    # days, so the title says what the job does rather than how often.
    assert build_catalog.table_title("firms-detections-live", source) == (
        "Active Fire Detections, a growing table of appended snapshots (MODIS and VIIRS)"
    )
    # A collection that is the whole of its source keeps the source's title.
    assert build_catalog.table_title("ch-aerodromes", {"title": "Aerodromes"}) == "Aerodromes"
    # And with no source and no title of its own, the name.
    assert build_catalog.table_title("ch-aerodromes") == "ch-aerodromes"


def test_no_two_collections_in_the_catalog_share_a_title():
    titles = {}
    for name in layout.table_names():
        committed = json.loads((layout.REPO / layout.collection_path(name)).read_text())
        titles.setdefault(committed["title"], []).append(name)
    shared = {t: n for t, n in titles.items() if len(n) > 1}
    assert shared == {}, f"collections that cannot be told apart in a listing: {shared}"


def test_every_thumbnail_description_credits_the_basemap_it_was_drawn_over(
    tmp_path, monkeypatch
):
    """The terms allow the image to be published with attribution, so the
    attribution travels with the image, in the asset that carries it."""
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    for name in layout.own_visual_names():
        _local_visual_files(tmp_path, name)
        said = build_catalog.local_visual_assets(layout.entry(name))["thumbnail"]
        assert thumbs.BASEMAP_CREDIT in said["description"], name
        assert "Esri World Light Gray" in said["description"], name


def test_the_live_collection_keeps_what_the_append_job_wrote_and_nothing_it_borrowed():
    """The live table's collection is relocated, never rebuilt: a local build
    has only the seed rows and would roll the last append back. But the
    visuals are this build's -- the collection was given its own tiles, and
    the borrowed assets the last append wrote must not survive that."""
    committed = json.loads(
        (layout.REPO / layout.collection_path("firms-detections-live")).read_text()
    )
    moved = build_catalog.relocate_live_collection(committed, "firms-detections-live")

    # The append job's facts, untouched.
    for field in ("table:row_count", "extent", "iceberg:current_snapshot_id", "updated"):
        assert moved[field] == committed[field], field

    # This build's title and visuals.
    assert moved["title"] == layout.entry("firms-detections-live")["title"]
    hrefs = {key: a["href"] for key, a in moved["assets"].items()}
    assert all(
        href.startswith("./") or key == "iceberg" for key, href in hrefs.items()
    ), f"a borrowed asset survived: {hrefs}"
    assert "styles/default" in moved["assets"]


def test_a_build_that_does_not_hold_the_tiles_keeps_what_the_last_one_said(
    tmp_path, monkeypatch
):
    """The PMTiles and the thumbnail are git-ignored, so the checkout the
    append job runs on does not have them. Registering only what is on disk
    there would publish this collection with its tiles taken away."""
    committed = json.loads(
        (layout.REPO / layout.collection_path("firms-detections-live")).read_text()
    )
    assert "firms-detections-live-tiles" in committed["assets"]
    # A tree with none of the three files beside the collection.
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    assert build_catalog.local_visual_assets(layout.entry("firms-detections-live")) == {}

    moved = build_catalog.relocate_live_collection(committed, "firms-detections-live")
    for key in ("firms-detections-live-tiles", "styles/default", "thumbnail"):
        assert moved["assets"][key] == committed["assets"][key], key


def test_a_live_collection_that_borrowed_would_keep_borrowing():
    """The branch above is `has_own_visuals`, not "live": a live collection
    with no visuals of its own still references its source's."""
    committed = json.loads(
        (layout.REPO / layout.collection_path("firms-detections-live")).read_text()
    )
    assert layout.has_own_visuals("firms-detections-live")
    assert build_catalog._is_visual_asset(
        {"type": "application/vnd.pmtiles"}
    )
    assert build_catalog._is_visual_asset({"roles": ["thumbnail"]})
    assert not build_catalog._is_visual_asset(committed["assets"]["iceberg"])


# --- the licence link, and the temporal extent measured from the table ------


def test_a_table_may_link_its_own_licence_page_when_the_source_links_none():
    """Both FIRMS collections had no `rel: license` link at all.

    Their source collection links no licence text and `standalone` has no
    group page, so the terms are named on the table in tables.json.
    """
    entry = {"license_page": "https://example.org/terms"}
    links = build_catalog.license_links(
        {"id": "t", "license": "CC0-1.0"}, {}, {"links": []}, None, entry
    )
    assert [(link["rel"], link["href"]) for link in links] == [
        ("license", "https://example.org/terms")
    ]


def test_the_sources_own_licence_link_wins_over_a_configured_page():
    source = {"links": [{"rel": "license", "href": "LICENSE.md", "type": "text/markdown"}]}
    links = build_catalog.license_links(
        {"id": "t", "license": "other"},
        {"license_page": "https://example.org/group"},
        source,
        "https://example.org/a/collection.json",
        {"license_page": "https://example.org/table"},
    )
    assert [link["href"] for link in links] == ["https://example.org/a/LICENSE.md"]


def test_a_collection_with_no_licence_text_anywhere_is_an_error():
    """Not only a licence of `other`: a mapped SPDX identifier states a
    mapping somebody made, so the publisher's own words are required too."""
    with pytest.raises(SystemExit, match="licence text"):
        build_catalog.license_links({"id": "t", "license": "CC0-1.0"}, {}, None, None, {})


def test_every_committed_collection_links_the_publishers_terms():
    """What the root document says, checked over the committed JSON."""
    for name in layout.table_names():
        doc = json.loads((layout.REPO / layout.collection_path(name)).read_text())
        assert [l for l in doc["links"] if l["rel"] == "license"], name


def test_a_date_bound_is_days_and_a_timestamp_bound_is_microseconds():
    """Reading one width as the other is 50,000 years out, so the type picks it."""
    import struct

    day = struct.pack("<i", 20_000)  # 2024-10-04
    assert build_catalog.micros_rfc3339(build_catalog.time_micros(day, "date")) == (
        "2024-10-04T00:00:00Z"
    )
    stamp = struct.pack("<q", 1_700_000_000_000_000)
    assert build_catalog.micros_rfc3339(build_catalog.time_micros(stamp, "timestamp")) == (
        "2023-11-14T22:13:20Z"
    )


def test_a_declared_extent_the_tables_own_dates_escape_fails_the_build():
    doc = {"extent": {"temporal": {"interval": [["2025-07-03T00:00:00Z", "2025-08-01T23:59:59Z"]]}}}
    facts = {"time_columns": {"Sensor_Date": ["2025-06-01T00:00:00Z", "2025-08-31T00:00:00Z"]}}
    with pytest.raises(SystemExit, match="does not contain column 'Sensor_Date'"):
        build_catalog.temporal_extent_holds("t", doc, facts)


def test_a_record_maintenance_column_may_fall_outside_the_extent():
    """`FDate` is 2001 to 2019 under a 2025 release, with the reason in tables.json."""
    doc = {"extent": {"temporal": {"interval": [["2025-02-01T00:00:00Z", None]]}}}
    facts = {"time_columns": {"FDate": ["2001-10-02T00:00:00Z", "2019-06-03T00:00:00Z"]}}
    build_catalog.temporal_extent_holds("nhd-flowline", doc, facts)
    assert set(layout.config()["record_time_columns"]) >= {"FDate", "LoadDate"}


def test_an_open_ended_extent_contains_everything_after_its_start():
    doc = {"extent": {"temporal": {"interval": [["2025-02-01T00:00:00Z", None]]}}}
    facts = {"time_columns": {"x": ["2025-02-01T00:00:00Z", "2099-01-01T00:00:00Z"]}}
    build_catalog.temporal_extent_holds("t", doc, facts)


@needs_tables
def test_the_firms_year_table_states_its_own_year_not_the_whole_archive():
    doc, _ = build_catalog.build_collection(layout.entry("firms-detections-2025"))
    first, last = doc["extent"]["temporal"]["interval"][0]
    assert first.startswith("2025-01-01"), first
    assert last.startswith("2025-12-31"), last


@needs_tables
def test_a_time_column_that_is_not_a_date_column_is_an_error():
    entry = {**layout.entry("firms-detections-2025"), "time_column": "satellite"}
    with pytest.raises(SystemExit, match="not a date or timestamp column"):
        build_catalog.table_facts("firms-detections-2025", entry)


@needs_tables
def test_every_date_column_of_every_table_sits_inside_its_declared_extent():
    """The check of follow-up (b), run over all 28 rather than one."""
    for name in layout.table_names():
        entry = layout.entry(name)
        facts = build_catalog.table_facts(name, entry)
        doc = json.loads((layout.REPO / layout.collection_path(name)).read_text())
        build_catalog.temporal_extent_holds(name, doc, facts)
