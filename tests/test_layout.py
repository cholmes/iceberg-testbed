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
