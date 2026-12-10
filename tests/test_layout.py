import json

import pytest

import layout


def test_table_location_is_the_table_subdirectory():
    assert layout.table_location("ch-aerodromes") == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table"
    )


def test_table_location_accepts_a_local_rehearsal_root():
    assert layout.table_location("ch-aerodromes", root="http://127.0.0.1:8123") == (
        "http://127.0.0.1:8123/standalone/ch-aerodromes/table"
    )


def test_table_prefix_is_the_s3_view_of_the_same_path():
    assert layout.table_prefix("airports-edits") == (
        "s3://portolan-mirrors/iceberg-testbed/standalone/airports-edits/table"
    )


def test_collection_path_sits_beside_the_table():
    assert layout.collection_path("airports-edits") == "standalone/airports-edits/collection.json"


def test_every_table_is_in_one_of_the_two_groups():
    assert {layout.group_of(n) for n in layout.table_names()} == {"standalone", "hydrography"}
    assert len(layout.table_names()) == 28


def test_is_versioned_comes_from_the_flag_not_the_group_name():
    assert layout.is_versioned("mangrove-extent-annual") is True
    assert layout.is_versioned("ch-aerodromes") is False
    assert layout.history_keyword("ch-aerodromes") == "single-snapshot"


def test_unknown_table_names_itself_in_the_error():
    with pytest.raises(SystemExit, match="no-such-table"):
        layout.entry("no-such-table")


def test_update_expected_merges_without_dropping_other_tables(tmp_path, monkeypatch):
    path = tmp_path / "expected.json"
    monkeypatch.setattr(layout, "expected_path", lambda: path)

    layout.update_expected(
        "ch-aerodromes",
        rows=87,
        snapshots=[{"snapshot_id": "111", "rows": 87}],
    )
    layout.update_expected(
        "airports-edits",
        rows=42,
        snapshots=[{"snapshot_id": "222", "rows": 40}, {"snapshot_id": "333", "rows": 42}],
    )

    data = layout.read_expected()
    assert set(data["tables"]) == {"ch-aerodromes", "airports-edits"}
    assert data["tables"]["ch-aerodromes"] == {
        "rows": 87,
        "snapshots": [{"snapshot_id": "111", "rows": 87}],
    }
    assert data["tables"]["airports-edits"] == {
        "rows": 42,
        "snapshots": [{"snapshot_id": "222", "rows": 40}, {"snapshot_id": "333", "rows": 42}],
    }

    # written with sorted keys, two-space indent, trailing newline
    raw = path.read_text()
    assert raw.endswith("\n") and not raw.endswith("\n\n")
    assert json.loads(raw) == data
    assert list(json.loads(raw)["tables"].keys()) == sorted(["ch-aerodromes", "airports-edits"])


def test_update_expected_keeps_a_recorded_null_count_when_the_caller_omits_it(tmp_path, monkeypatch):
    path = tmp_path / "expected.json"
    monkeypatch.setattr(layout, "expected_path", lambda: path)

    layout.update_expected(
        "gem-oil-ngl-pipelines",
        rows=1926,
        snapshots=[{"snapshot_id": "111", "rows": 1926, "null_geometries": 371}],
    )
    # a later call for the same snapshot that doesn't mention null_geometries
    # must not erase the recorded count
    layout.update_expected(
        "gem-oil-ngl-pipelines",
        rows=1926,
        snapshots=[{"snapshot_id": "111", "rows": 1926}],
    )

    data = layout.read_expected()
    assert data["tables"]["gem-oil-ngl-pipelines"]["snapshots"] == [
        {"snapshot_id": "111", "rows": 1926, "null_geometries": 371}
    ]


def test_update_expected_overwrites_a_recorded_null_count_when_the_caller_gives_one(tmp_path, monkeypatch):
    path = tmp_path / "expected.json"
    monkeypatch.setattr(layout, "expected_path", lambda: path)

    layout.update_expected(
        "gem-oil-ngl-pipelines",
        rows=1926,
        snapshots=[{"snapshot_id": "111", "rows": 1926, "null_geometries": 371}],
    )
    layout.update_expected(
        "gem-oil-ngl-pipelines",
        rows=1926,
        snapshots=[{"snapshot_id": "111", "rows": 1926, "null_geometries": 400}],
    )

    data = layout.read_expected()
    assert data["tables"]["gem-oil-ngl-pipelines"]["snapshots"] == [
        {"snapshot_id": "111", "rows": 1926, "null_geometries": 400}
    ]


def test_update_expected_stores_a_zero_null_count_as_absent(tmp_path, monkeypatch):
    path = tmp_path / "expected.json"
    monkeypatch.setattr(layout, "expected_path", lambda: path)

    layout.update_expected(
        "gem-oil-ngl-pipelines",
        rows=1926,
        snapshots=[{"snapshot_id": "111", "rows": 1926, "null_geometries": 371}],
    )
    layout.update_expected(
        "gem-oil-ngl-pipelines",
        rows=1926,
        snapshots=[{"snapshot_id": "111", "rows": 1926, "null_geometries": 0}],
    )

    data = layout.read_expected()
    assert data["tables"]["gem-oil-ngl-pipelines"]["snapshots"] == [
        {"snapshot_id": "111", "rows": 1926}
    ]


# ------------------------------------------------- documents, logo, REST entry
def test_a_document_is_linked_as_a_sibling_at_every_level():
    assert layout.doc_href("README.md") == "./README.md"
    assert layout.root_doc_path("AGENTS.md") == "AGENTS.md"
    assert layout.group_doc_path("hydrography", "README.md") == "hydrography/README.md"
    assert (
        layout.collection_doc_path("nhd-flowline", "AGENTS.md")
        == "hydrography/nhd-flowline/AGENTS.md"
    )


def test_every_level_has_both_documents_and_nothing_is_listed_twice():
    paths = layout.document_paths()
    assert len(paths) == len(set(paths))
    # 1 root + 2 groups + 28 tables, each with two documents
    assert len(paths) == 2 * (1 + len(layout.group_names()) + len(layout.table_names()))
    assert paths[:2] == ["README.md", "AGENTS.md"]
    assert "standalone/ch-aerodromes/README.md" in paths


def test_the_catalog_roots_pair_is_written_away_from_the_repository_root():
    """Published beside the root catalog.json, written under ROOT_DOC_DIR:
    the repository's own README.md stays the developer README, and no
    AGENTS.md at the repository root tells a coding agent how to work here.
    """
    assert layout.root_doc_source("README.md") == "catalog-root/README.md"
    assert layout.root_doc_source("AGENTS.md") == "catalog-root/AGENTS.md"
    assert layout.root_doc_path("README.md") == "README.md"
    assert layout.document_source("README.md") == "catalog-root/README.md"


def test_every_other_document_is_published_where_it_is_written():
    assert layout.document_source("hydrography/README.md") == "hydrography/README.md"
    assert (
        layout.document_source("standalone/ch-aerodromes/AGENTS.md")
        == "standalone/ch-aerodromes/AGENTS.md"
    )


def test_document_uploads_pairs_every_published_path_with_its_source():
    uploads = layout.document_uploads()
    assert [published for _, published in uploads] == layout.document_paths()
    assert uploads[:2] == [
        ("catalog-root/README.md", "README.md"),
        ("catalog-root/AGENTS.md", "AGENTS.md"),
    ]
    # Only the root pair is written somewhere other than where it publishes.
    assert [p for s, p in uploads if s != p] == ["README.md", "AGENTS.md"]


def test_each_document_path_sits_beside_the_object_that_links_it():
    for name in layout.table_names():
        directory = layout.collection_path(name).rsplit("/", 1)[0]
        for doc in layout.DOCUMENTS:
            assert layout.collection_doc_path(name, doc) == f"{directory}/{doc}"


def test_the_logo_is_a_relative_svg_beside_the_root_catalog():
    assert layout.logo_path() == "logo.svg"
    assert layout.logo_href() == "./logo.svg"
    assert layout.LOGO_MEDIA_TYPE == "image/svg+xml"


def test_the_rest_catalog_entry_point_is_the_config_endpoint():
    assert layout.catalog_config_url("hydrography") == (
        layout.catalog_base("hydrography") + "/v1/config"
    )


def test_a_group_with_no_rest_catalog_has_no_entry_point():
    with pytest.raises(SystemExit, match="standalone"):
        layout.catalog_config_url("standalone")


# ------------------------------------------------------- navigation targets
def test_the_project_urls_come_from_one_configuration():
    assert layout.repo_url() == "https://github.com/cholmes/iceberg-testbed"
    assert layout.issues_url() == layout.repo_url() + "/issues"
    assert layout.hosting_page() == "https://source.coop/portolan-mirrors/iceberg-testbed"


def test_the_browser_route_keeps_the_json_path_as_it_is():
    """The canonical Portolan browser route is #/external/<host>/<path>: the
    scheme comes off and the path is not encoded as one segment.
    """
    url = layout.browser_url(
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/catalog.json"
    )
    assert url == (
        "https://browser.portolan-sdi.org/#/external/"
        "data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/catalog.json"
    )


def test_a_browser_link_needs_an_absolute_url():
    with pytest.raises(SystemExit, match="not an absolute URL"):
        layout.browser_url("./collection.json")


def test_the_published_url_of_each_level():
    root = layout.published_root()
    assert layout.published_json_url("") == f"{root}/catalog.json"
    assert layout.published_json_url("hydrography/catalog.json") == f"{root}/hydrography/catalog.json"
    assert layout.published_json_url(layout.collection_path("wbd-hu2")) == (
        f"{root}/hydrography/wbd-hu2/collection.json"
    )
