"""The rows a collection's tiles are cut from: which table, and which rows.

Nothing here runs DuckDB over a real table. What can go wrong silently is
the substitution -- a query pointed at the local build when the collection
describes the published table, or a half-written export treated as done --
and that is what these check.
"""

import pytest

import layout
import standalone_styles
import tile_source
import visuals


def test_the_default_source_is_the_local_build(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    table = layout.build_dir("census-blocks-ca")
    table.mkdir(parents=True)
    assert tile_source.table_reference("census-blocks-ca") == f"iceberg_scan('{table}')"
    assert str(table) in tile_source.query("census-blocks-ca")
    assert "pop_density" in tile_source.query("census-blocks-ca")


def test_a_missing_local_build_fails_by_name_and_says_why(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    with pytest.raises(SystemExit, match="no built table"):
        tile_source.table_reference("census-blocks-ca")


def test_the_live_table_is_read_from_the_published_copy():
    """A table a scheduled job appends to: the local build is whatever was
    last built here, the published table is what the collection describes."""
    assert visuals.tiling("firms-detections-live")["source"] == "published"
    reference = tile_source.table_reference("firms-detections-live")
    assert reference == f"iceberg_scan('{layout.table_location('firms-detections-live')}')"
    assert layout.published_root() in reference


def test_only_the_live_table_reads_the_published_copy():
    """Every other export reads the build, which needs no network."""
    published = [
        name for name in visuals.names()
        if visuals.tiling(name).get("source") == "published"
    ]
    assert published == ["firms-detections-live"]


def test_the_export_path_is_under_the_groups_own_build_directory():
    for name in visuals.names("standalone"):
        path = tile_source.source_path(name)
        assert path.is_relative_to(layout.REPO / "build")
        assert path.name == f"{name}.geojsonl"


def test_an_export_already_on_disk_is_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    out = tile_source.source_path("airports-edits")
    out.parent.mkdir(parents=True)
    out.write_text('{"type": "Feature"}\n')
    monkeypatch.setattr(
        tile_source, "connect", lambda: pytest.fail("no table may be read")
    )
    assert tile_source.export("airports-edits") == out


def test_an_empty_export_is_not_reused(tmp_path, monkeypatch):
    """An interrupted run leaves a zero-byte file; that is not an export."""
    monkeypatch.setattr(layout, "REPO", tmp_path)
    layout.build_dir("airports-edits").mkdir(parents=True)
    out = tile_source.source_path("airports-edits")
    out.parent.mkdir(parents=True)
    out.write_text("")
    calls = []

    class FakeConnection:
        def execute(self, sql):
            calls.append(sql)
            return self

        def fetchall(self):
            return [("class",), ("geom",)]

        def close(self):
            pass

    monkeypatch.setattr(tile_source, "connect", lambda: FakeConnection())
    with pytest.raises(SystemExit, match="wrote no features"):
        tile_source.export("airports-edits")
    assert any(sql.startswith("COPY") for sql in calls)


def test_the_export_is_written_to_a_partial_name_and_moved(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    layout.build_dir("airports-edits").mkdir(parents=True)
    out = tile_source.source_path("airports-edits")

    class FakeConnection:
        def execute(self, sql):
            if sql.startswith("DESCRIBE"):
                return self
            # The COPY target is the partial path, not the final one.
            partial = out.with_suffix(".geojsonl.partial")
            assert str(partial) in sql
            assert str(out) not in sql.replace(str(partial), "")
            partial.parent.mkdir(parents=True, exist_ok=True)
            partial.write_text('{"type": "Feature"}\n')
            return self

        def fetchall(self):
            return [("class",), ("geom",)]

        def close(self):
            pass

    monkeypatch.setattr(tile_source, "connect", lambda: FakeConnection())
    assert tile_source.export("airports-edits") == out
    assert out.read_text().startswith("{")
    assert not out.with_suffix(".geojsonl.partial").exists()


def test_the_features_are_written_by_duckdbs_own_json_writer(tmp_path, monkeypatch):
    """Not GDAL's `GeoJSONSeq` driver, which wrote these tables at about a
    hundred kilobytes a second -- hours for the larger ones."""
    monkeypatch.setattr(layout, "REPO", tmp_path)
    layout.build_dir("airports-edits").mkdir(parents=True)
    sql = tile_source.copy_statement(
        "airports-edits", ["class"], tmp_path / "x.geojsonl.partial"
    )
    assert "GDAL" not in sql and "GeoJSONSeq" not in sql
    assert sql.endswith("(FORMAT json)")       # one feature per line
    assert "'Feature' AS type" in sql
    assert "{'class': class} AS properties" in sql
    # A centimetre is finer than any tile here, and full precision triples
    # the bytes tippecanoe has to read.
    assert f"ST_ReducePrecision(geom, {tile_source.PRECISION})" in sql


def test_an_export_with_no_property_columns_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    layout.build_dir("airports-edits").mkdir(parents=True)

    class FakeConnection:
        def execute(self, sql):
            assert sql.startswith("DESCRIBE")
            return self

        def fetchall(self):
            return [("geom",)]

        def close(self):
            pass

    monkeypatch.setattr(tile_source, "connect", lambda: FakeConnection())
    with pytest.raises(SystemExit, match="no property columns"):
        tile_source.export("airports-edits")


def test_every_tiling_plan_names_the_table_and_the_geometry_column():
    """`{table}` is the only substitution, and the geometry must come out as
    `geom`: that is the column name the GDAL writer and tippecanoe see."""
    for name, plan in standalone_styles.TILING.items():
        assert "{table}" in plan["sql"], name
        assert "geom" in plan["sql"], name
        assert plan["tippecanoe"][0] == "-Z0", f"{name}: every archive starts at zoom 0"
        assert plan["holds"].endswith("."), name


def test_only_the_columns_the_style_reads_are_tiled():
    """An archive carrying a column no style uses is paid for on every request."""
    for name in visuals.names("standalone"):
        sql = visuals.tiling(name)["sql"]
        select = sql.split("FROM")[0]
        for field in visuals.fields_used(name):
            assert field in select, f"{name}: the style reads {field}, the export drops it"
