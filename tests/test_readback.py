import json

import pytest

import layout
import readback
import relations


def test_a_table_missing_from_expected_json_fails_by_name():
    with pytest.raises(SystemExit, match="ch-aerodromes"):
        readback.expectation("ch-aerodromes", {"tables": {}})


def test_a_collection_without_a_primary_geometry_fails_by_id():
    with pytest.raises(SystemExit, match="sandy-parcels"):
        readback.geometry_column({"id": "sandy-parcels", "proj:code": "EPSG:3566"})


def test_every_committed_expectation_names_a_table_and_every_built_table_has_one():
    expected = layout.read_expected()
    assert set(expected["tables"]) <= set(layout.table_names())
    for name in layout.table_names():
        if (layout.build_dir(name) / "metadata").exists():
            assert name in expected["tables"], name


def test_every_expectation_has_at_least_one_snapshot_with_a_row_count():
    expected = layout.read_expected()
    for name, entry in expected["tables"].items():
        assert isinstance(entry["rows"], int) and entry["rows"] >= 0
        assert entry["snapshots"], f"{name} has no snapshots"
        for snapshot in entry["snapshots"]:
            assert isinstance(snapshot["snapshot_id"], str)
            assert isinstance(snapshot["rows"], int) and snapshot["rows"] >= 0


def test_the_versioned_tables_have_the_snapshot_counts_the_build_recorded():
    e = layout.read_expected()["tables"]
    assert len(e["airports-edits"]["snapshots"]) == 6
    assert len(e["mangrove-extent-annual"]["snapshots"]) == 3
    assert e["airports-edits"]["snapshots"][-1]["rows"] == 2290


# -- pure comparison logic (no network): readback.diff_snapshots --


def test_diff_snapshots_flags_a_row_count_that_differs_from_the_expectation():
    failures = readback.diff_snapshots(
        "ch-aerodromes",
        [{"snapshot_id": "1", "rows": 10}],
        [{"snapshot_id": "1", "rows": 9, "null_geometries": 0}],
    )
    assert len(failures) == 1
    assert "1" in failures[0] and "9" in failures[0] and "10" in failures[0]


def test_diff_snapshots_flags_a_snapshot_with_no_expectation():
    failures = readback.diff_snapshots(
        "ch-aerodromes",
        [],
        [{"snapshot_id": "99", "rows": 5, "null_geometries": 0}],
    )
    assert len(failures) == 1
    assert "99" in failures[0] and "no expectation" in failures[0]


def test_diff_snapshots_flags_an_expected_snapshot_the_table_does_not_have():
    failures = readback.diff_snapshots(
        "ch-aerodromes",
        [{"snapshot_id": "7", "rows": 3}],
        [],
    )
    assert len(failures) == 1
    assert "7" in failures[0] and "missing" in failures[0]


def test_a_table_that_raises_does_not_stop_the_run_and_the_run_fails(monkeypatch, capsys):
    calls = []

    def fake_check_table(con, name, *, expected):
        calls.append(name)
        if name == "bad-table":
            raise RuntimeError("socket closed")
        return []

    class FakeConnection:
        def execute(self, *args, **kwargs):
            return self

    monkeypatch.setattr(readback, "check_table", fake_check_table)
    monkeypatch.setattr(readback.duckdb, "connect", lambda: FakeConnection())

    exit_code = readback.main(["bad-table", "good-table"])
    out = capsys.readouterr().out

    # a table that raised does not stop the run: the next table is still checked
    assert calls == ["bad-table", "good-table"]
    # the failure is reported by table name and error, and the run fails overall
    assert "bad-table" in out
    assert "socket closed" in out
    assert exit_code == 1


def test_check_table_refuses_a_collection_that_points_outside_the_tables_location(
    tmp_path, monkeypatch
):
    """Pins the A1 finding: readback must not trust `iceberg:metadata_location`
    on faith. If a collection still points at the pre-migration location,
    `check_table` must refuse before it ever queries that URL -- querying it
    would read the old published table and report a false OK.
    """
    monkeypatch.setattr(readback, "REPO", tmp_path)
    monkeypatch.setattr(
        layout, "collection_path", lambda name, cfg=None: f"standalone/{name}/collection.json"
    )
    monkeypatch.setattr(
        layout,
        "table_location",
        lambda name, root=None, cfg=None: "https://new-root/standalone/t/table",
    )

    collection_dir = tmp_path / "standalone" / "t"
    collection_dir.mkdir(parents=True)
    old_url = "https://old-root/tables/t/metadata/v1.metadata.json"
    (collection_dir / "collection.json").write_text(
        json.dumps({"table:primary_geometry": "geometry", "iceberg:metadata_location": old_url})
    )

    class ExplodingConnection:
        def execute(self, *args, **kwargs):
            raise AssertionError("check_table must not query before validating the location")

    failures = readback.check_table(
        ExplodingConnection(), "t", expected={"tables": {"t": {"snapshots": []}}}
    )

    assert len(failures) == 1
    assert "t" in failures[0]
    assert old_url in failures[0]


def test_a_table_that_raises_systemexit_does_not_stop_the_run(monkeypatch, capsys):
    """B6: `expectation()` and `geometry_column()` raise `SystemExit`, which a
    bare `except Exception` does not catch. One bad table must not abort the
    whole run; it must be recorded as a failure line like any other.
    """
    calls = []

    def fake_check_table(con, name, *, expected):
        calls.append(name)
        if name == "bad-table":
            raise SystemExit("exploded")
        return []

    class FakeConnection:
        def execute(self, *args, **kwargs):
            return self

    monkeypatch.setattr(readback, "check_table", fake_check_table)
    monkeypatch.setattr(readback.duckdb, "connect", lambda: FakeConnection())

    exit_code = readback.main(["bad-table", "good-table"])
    out = capsys.readouterr().out

    assert calls == ["bad-table", "good-table"]
    assert "bad-table" in out
    assert "exploded" in out
    assert exit_code == 1


def test_diff_snapshots_flags_any_null_geometry():
    failures = readback.diff_snapshots(
        "ch-aerodromes",
        [{"snapshot_id": "1", "rows": 10}],
        [{"snapshot_id": "1", "rows": 10, "null_geometries": 2}],
    )
    assert len(failures) == 1
    assert "null geometr" in failures[0] and "2" in failures[0]


def test_diff_snapshots_passes_when_observed_nulls_equal_the_expected_count():
    failures = readback.diff_snapshots(
        "gem-oil-ngl-pipelines",
        [{"snapshot_id": "1", "rows": 1926, "null_geometries": 371}],
        [{"snapshot_id": "1", "rows": 1926, "null_geometries": 371}],
    )
    assert failures == []


def test_diff_snapshots_flags_observed_nulls_with_no_expectation_naming_both_numbers():
    failures = readback.diff_snapshots(
        "gem-oil-ngl-pipelines",
        [{"snapshot_id": "1", "rows": 1926}],
        [{"snapshot_id": "1", "rows": 1926, "null_geometries": 371}],
    )
    assert len(failures) == 1
    assert "371" in failures[0] and "expected 0" in failures[0]


def test_diff_snapshots_flags_observed_zero_nulls_when_expectation_is_nonzero():
    failures = readback.diff_snapshots(
        "gem-oil-ngl-pipelines",
        [{"snapshot_id": "1", "rows": 1926, "null_geometries": 371}],
        [{"snapshot_id": "1", "rows": 1926, "null_geometries": 0}],
    )
    assert len(failures) == 1
    assert "0" in failures[0] and "expected 371" in failures[0]


# -- tables with no geometry, and the join checks --


class FakeCon:
    """Records every SQL string passed to ``execute``, in order."""

    def __init__(self, seen):
        self.seen = seen

    def execute(self, sql, *args, **kwargs):
        self.seen.append(sql)
        return self


def test_a_collection_with_no_geometry_and_no_crs_has_no_geometry_column():
    assert readback.geometry_column({"id": "nhd-fcode"}) is None


def test_the_published_standalone_collections_still_resolve_a_geometry_column():
    for name in layout.tables_in_group("standalone"):
        doc = json.loads((layout.REPO / layout.collection_path(name)).read_text())
        assert readback.geometry_column(doc) is not None, name


def test_the_joins_default_to_the_groups_with_a_catalog_not_the_ones_with_a_namespace():
    assert [g for g in layout.group_names() if layout.has_rest_catalog(g)] == ["hydrography"]
    assert layout.namespace_of("ch-aerodromes") == "testbed"
    assert "standalone" not in layout.read_relations()["groups"]


def test_a_spatial_collection_missing_its_geometry_column_still_fails_by_id():
    with pytest.raises(SystemExit, match="nhd-flowline"):
        readback.geometry_column({"id": "nhd-flowline", "proj:code": "EPSG:4269"})


def test_the_attach_statement_is_the_credential_free_one(monkeypatch):
    seen = []
    readback.attach(FakeCon(seen), "hydrography")
    sql = " ".join(seen[0].split())
    assert "TYPE iceberg" in sql
    assert "URI 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest'" in sql
    assert "AUTHORIZATION_TYPE 'none'" in sql
    assert "ACCESS_DELEGATION_MODE 'none'" in sql
    assert "DISABLE_MULTI_TABLE_COMMIT true" in sql
    assert "SECRET" not in sql.upper() and "KEY" not in sql.upper()
    assert "NESTED_NAMESPACES" not in sql.upper()
    assert "ENDPOINT" not in sql.upper()


def test_a_failed_attach_is_a_failure_not_a_skip(monkeypatch):
    # Review Focus 3
    class Boom:
        def execute(self, sql):
            raise RuntimeError("HTTP 403")

    failures = readback.check_joins(Boom(), "hydrography", expected=layout.read_expected())
    assert len(failures) == 1
    assert "hydrography" in failures[0] and "iceberg-rest" in failures[0]
    assert "403" in failures[0]


def test_every_relation_has_a_committed_expected_count():
    joins = readback.read_joins(layout.read_expected())
    names = [r["name"] for r in relations.group("hydrography")["relations"]]
    assert sorted(joins) == sorted(names)
    assert joins["flowline_vaa_to_flowline"] == 1871527
    assert joins["flow_from_to_flowline"] == 1907220
    assert joins["flowline_to_hu8"] == 1943053
    assert joins["hu4_to_hu2"] == 13


def test_the_expected_counts_match_the_relations_file_exactly():
    joins = readback.read_joins(layout.read_expected())
    for rel in relations.group("hydrography")["relations"]:
        assert joins[rel["name"]] == rel["expected_matches"], rel["name"]


def test_a_count_that_differs_is_reported_by_relation_name():
    out = readback.diff_joins({"a": 10}, [("a", 9)])
    assert len(out) == 1 and "a" in out[0] and "9" in out[0] and "10" in out[0]


def test_an_unexpected_and_a_missing_relation_are_both_reported():
    assert len(readback.diff_joins({"a": 1}, [("b", 1)])) == 2


def test_the_join_query_names_the_attached_tables():
    rel = {"from": "nhd-flowline", "from_columns": ["FCode"],
           "to": "nhd-fcode", "to_columns": ["FCode"]}
    sql = relations.exists_sql(rel, table_ref=lambda n: f"hydro.{layout.table_id(n)}")
    assert "hydro.nhdplus_hr.nhd_flowline f" in sql and "hydro.nhdplus_hr.nhd_fcode t" in sql


def test_updating_one_tables_expectation_keeps_the_joins(tmp_path, monkeypatch):
    # expected.json monkeypatched to a copy; update_expected then read_joins
    copy = tmp_path / "expected.json"
    copy.write_text(layout.expected_path().read_text())
    monkeypatch.setattr(layout, "expected_path", lambda: copy)

    layout.update_expected("nhd-fcode", rows=122, snapshots=[{"snapshot_id": "1", "rows": 122}])
    assert readback.read_joins(layout.read_expected())["hu4_to_hu2"] == 13
