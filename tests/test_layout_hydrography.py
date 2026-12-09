import pytest

import layout


def test_the_two_groups_are_standalone_and_hydrography():
    assert layout.group_names() == ["standalone", "hydrography"]
    assert len(layout.tables_in_group("standalone")) == 13
    assert len(layout.tables_in_group("hydrography")) == 15


def test_a_hydrography_table_lives_beside_its_collection():
    assert layout.table_location("nhd-flowline") == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table")
    assert layout.collection_path("nhd-flowline") == "hydrography/nhd-flowline/collection.json"


def test_the_table_id_is_the_namespace_and_the_underscored_name():
    assert layout.namespace_of("nhd-flowline") == "nhdplus_hr"
    assert layout.table_id("nhdplus-flowline-vaa") == "nhdplus_hr.nhdplus_flowline_vaa"


def test_the_catalog_base_sits_inside_the_group():
    assert layout.catalog_base("hydrography") == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest")
    assert layout.catalog_base("hydrography", root="http://127.0.0.1:8123") == (
        "http://127.0.0.1:8123/hydrography/iceberg-rest")
    assert layout.catalog_prefix("hydrography") == (
        "s3://portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest")


def test_only_the_flagged_group_has_a_catalog():
    assert layout.has_rest_catalog("hydrography") is True
    assert layout.has_rest_catalog("standalone") is False
    assert layout.namespace_of("ch-aerodromes") == "testbed"   # a namespace is not a catalog
    with pytest.raises(SystemExit, match="standalone"):
        layout.catalog_base("standalone")
    with pytest.raises(SystemExit, match="standalone"):
        layout.catalog_prefix("standalone")


def test_the_semantic_model_path_and_url():
    assert layout.semantic_model_path("hydrography") == "hydrography/nhdplus-hr.osi.yaml"
    assert layout.semantic_model_url("hydrography").endswith(
        "/hydrography/nhdplus-hr.osi.yaml")


def test_the_four_attribute_tables_declare_no_geometry():
    no_geom = {n for n in layout.tables_in_group("hydrography") if not layout.is_spatial(n)}
    assert no_geom == {"nhdplus-flowline-vaa", "nhdplus-flow", "nhdplus-eromma", "nhd-fcode"}
    assert layout.geometry_column("nhd-flowline") == "geometry"
    assert layout.geometry_column("nhd-fcode") is None


def test_tiles_paths_sit_beside_the_collection_not_in_the_table():
    assert layout.tiles_path("nhd-flowline", "pmtiles") == "hydrography/nhd-flowline/nhd-flowline.pmtiles"
    assert layout.tiles_path("nhd-flowline", "style") == "hydrography/nhd-flowline/styles/default.json"
    assert layout.tiles_path("nhd-flowline", "thumbnail") == "hydrography/nhd-flowline/nhd-flowline.thumb.jpg"
    with pytest.raises(SystemExit, match="banner"):
        layout.tiles_path("nhd-flowline", "banner")


def test_the_standalone_group_is_untouched():
    assert layout.table_location("ch-aerodromes") == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table")
    assert layout.is_spatial("ch-aerodromes") is True
    assert layout.table_id("ch-aerodromes") == "testbed.ch_aerodromes"
