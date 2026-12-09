import re

import pytest
import yaml

import layout
import semantic_model

#: `semantic_model.build()` reads each table's Iceberg metadata out of
#: `build/`, which is not in git. Every test that builds the document carries
#: this marker, so the suite is green on a fresh clone and in CI, where the
#: tables have not been built. Three tests below already guarded themselves
#: the same way inline; the rest had no guard and failed rather than skipping.
needs_tables = pytest.mark.skipif(
    not (layout.build_dir("nhd-flowline") / "metadata").exists(),
    reason="the hydrography tables are not built in this tree",
)


@needs_tables
def test_the_document_has_only_the_four_top_level_keys_ossie_requires():
    doc = semantic_model.build("hydrography")
    assert list(doc) == ["version", "name", "description", "datasets", "relationships"]
    assert doc["version"] == "0.3.0.dev0"
    assert doc["name"] == "nhdplus_hr"


@needs_tables
def test_every_table_in_the_group_is_a_dataset_named_with_underscores():
    doc = semantic_model.build("hydrography")
    assert {d["name"] for d in doc["datasets"]} == {
        n.replace("-", "_") for n in layout.tables_in_group("hydrography")}
    assert all(d["source"].startswith("nhdplus_hr.") for d in doc["datasets"])


@needs_tables
def test_a_primary_key_appears_only_where_one_is_declared():
    by_name = {d["name"]: d for d in semantic_model.build("hydrography")["datasets"]}
    assert by_name["nhd_flowline"]["primary_key"] == ["NHDPlusID"]
    assert "primary_key" not in by_name["nhd_waterbody"]


def test_a_derived_join_is_a_field_with_a_substring_expression():
    if not (layout.build_dir("nhd-flowline") / "metadata").exists():
        pytest.skip("nhd-flowline not built")
    by_name = {d["name"]: d for d in semantic_model.build("hydrography")["datasets"]}
    fields = {f["name"]: f for f in by_name["nhd_flowline"]["fields"]}
    assert fields["huc8"]["expression"]["sql"] == "SUBSTRING(ReachCode, 1, 8)"
    assert fields["NHDPlusID"]["expression"]["sql"] == '"NHDPlusID"'


def test_no_expression_uses_the_unportable_substr():
    if not (layout.build_dir("nhd-flowline") / "metadata").exists():
        pytest.skip("nhd-flowline not built")
    for d in semantic_model.build("hydrography")["datasets"]:
        for f in d["fields"]:
            assert not re.search(r"\bSUBSTR\s*\(", f["expression"]["sql"], re.I)


@needs_tables
def test_every_relation_becomes_one_relationship_on_field_names():
    doc = semantic_model.build("hydrography")
    assert len(doc["relationships"]) == 26
    r = next(r for r in doc["relationships"] if r["name"] == "flowline_to_hu8")
    assert r == {"name": "flowline_to_hu8", "from": "nhd_flowline", "to": "wbd_hu8",
                 "from_columns": ["huc8"], "to_columns": ["HUC8"],
                 "cardinality": "ManyToOne", "ai_context": r["ai_context"]}


@needs_tables
def test_every_relationship_cardinality_is_one_ossie_allows():
    for r in semantic_model.build("hydrography")["relationships"]:
        assert r["cardinality"] in ("ManyToOne", "OneToOne", "OneToMany")


def test_every_relationship_column_is_a_declared_field_of_its_dataset():
    if not (layout.build_dir("nhd-flowline") / "metadata").exists():
        pytest.skip("nhd-flowline not built")
    doc = semantic_model.build("hydrography")
    fields = {d["name"]: {f["name"] for f in d["fields"]} for d in doc["datasets"]}
    for r in doc["relationships"]:
        assert set(r["from_columns"]) <= fields[r["from"]], r["name"]
        assert set(r["to_columns"]) <= fields[r["to"]], r["name"]


def test_a_group_with_no_rest_catalog_is_refused_by_name():
    assert not layout.has_rest_catalog("standalone")
    with pytest.raises(SystemExit, match="standalone"):
        semantic_model.build("standalone")


@needs_tables
def test_the_written_file_lands_where_layout_says_and_names_the_schema(tmp_path, monkeypatch):
    # Redirect only the write destination to tmp_path; read_relations() and
    # build_dir() still need to resolve to the real repo's scripts/relations.json
    # and build/tables/<name>, both of which are also derived from layout.REPO.
    real_repo = layout.REPO
    monkeypatch.setattr(layout, "relations_path", lambda: real_repo / "scripts" / "relations.json")
    monkeypatch.setattr(layout, "build_dir", lambda name: real_repo / "build" / "tables" / name)
    monkeypatch.setattr(layout, "REPO", tmp_path)
    committed = real_repo / "hydrography" / "nhdplus-hr.osi.yaml"
    before = committed.read_bytes() if committed.exists() else None

    path = semantic_model.write("hydrography")

    assert path.relative_to(layout.REPO).as_posix() == "hydrography/nhdplus-hr.osi.yaml"
    assert "ossie-schema.json" in path.read_text()
    assert yaml.safe_load(path.read_text())["version"] == "0.3.0.dev0"
    # The write must not touch the repository's own copy, committed or absent.
    assert (committed.read_bytes() if committed.exists() else None) == before
