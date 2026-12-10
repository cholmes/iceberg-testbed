import pytest

import columns
import layout
import relations


def test_every_relation_names_tables_that_exist():
    doc = layout.read_relations()
    names = set(layout.tables_in_group("hydrography"))
    for rel in relations.group("hydrography", doc)["relations"]:
        assert rel["from"] in names, rel["name"]
        assert rel["to"] in names, rel["name"]


def test_every_relation_names_columns_the_built_tables_have():
    # the Review Focus guard against a rename: SHAPE/Shape -> geometry, and any
    # column dropped in the prepare step. Skipped until the tables are built.
    doc = layout.read_relations()
    for rel in relations.group("hydrography", doc)["relations"]:
        for table, columns in ((rel["from"], rel["from_columns"]), (rel["to"], rel["to_columns"])):
            if not (layout.build_dir(table) / "metadata").exists():
                pytest.skip(f"{table} not built")
            have = relations.schema_columns(table) | set(relations.derived_columns(table, doc))
            assert set(columns) <= have, (rel["name"], table, set(columns) - have)


def test_every_declared_key_names_columns_the_built_table_has():
    # same skip rule; a key on a column that does not exist is the same bug
    doc = layout.read_relations()
    for name in layout.tables_in_group("hydrography"):
        key = relations.primary_key(name, doc)
        if key is None:
            continue
        if not (layout.build_dir(name) / "metadata").exists():
            pytest.skip(f"{name} not built")
        have = relations.schema_columns(name)
        assert set(key) <= have, (name, set(key) - have)


def test_every_table_in_the_group_appears_in_keys():
    keys = relations.group("hydrography")["keys"]
    assert sorted(keys) == sorted(layout.tables_in_group("hydrography"))


def test_no_key_is_declared_where_the_key_did_not_measure_unique():
    keys = relations.group("hydrography")["keys"]
    assert keys["nhdplus-catchment"] is None
    assert keys["nhd-waterbody"] is None
    assert keys["nhd-area"] is None
    assert keys["nhdplus-sink"] is None
    assert keys["nhdplus-flow"] is None
    assert keys["nhd-flowline"] == ["NHDPlusID"]
    assert keys["wbd-hu12"] == ["HUC12"]


def test_every_derived_column_used_by_a_relation_is_declared():
    doc = layout.read_relations()
    for rel in relations.group("hydrography", doc)["relations"]:
        for table, columns in ((rel["from"], rel["from_columns"]), (rel["to"], rel["to_columns"])):
            for c in columns:
                if c.islower():           # the convention: derived columns are lower case
                    assert c in relations.derived_columns(table, doc), (rel["name"], c)


def test_a_derived_column_becomes_its_sql_and_a_plain_column_is_quoted():
    assert relations.column_sql("nhd-flowline", "huc8") == "SUBSTRING(ReachCode, 1, 8)"
    assert relations.column_sql("nhd-flowline", "NHDPlusID") == '"NHDPlusID"'


def test_an_alias_qualifies_the_column_inside_a_derived_expression():
    assert relations.column_sql("nhd-flowline", "huc8", "f") == 'SUBSTRING(f."ReachCode", 1, 8)'
    assert relations.column_sql("nhd-flowline", "NHDPlusID", "f") == 'f."NHDPlusID"'
    assert relations.column_sql("wbd-hu12", "huc10", "t") == 'SUBSTRING(t."HUC12", 1, 10)'
    assert relations.column_sql("wbd-hu8", "HUC8", "t") == 't."HUC8"'


def test_a_derived_join_parses_as_sql():
    # the 7 derived relations are the ones f.<expression> would have broken
    rel = {"from": "nhd-flowline", "from_columns": ["huc8"],
           "to": "wbd-hu8", "to_columns": ["HUC8"]}
    sql = relations.exists_sql(rel, table_ref=lambda n: f"t_{n.replace('-', '_')}")
    assert 'SUBSTRING(f."ReachCode", 1, 8) = t."HUC8"' in sql
    assert "f.SUBSTRING" not in sql and "t.SUBSTRING" not in sql


def test_the_flow_relations_exclude_the_zero_sentinel():
    rels = {r["name"]: r for r in relations.group("hydrography")["relations"]}
    assert rels["flow_from_to_flowline"]["from_where"] == "FromNHDPID <> 0"
    assert rels["flow_to_to_flowline"]["from_where"] == "ToNHDPID <> 0"


def test_exists_sql_builds_one_predicate_per_column_pair_and_honours_from_where():
    rel = {"from": "nhdplus-flow", "from_columns": ["FromNHDPID"],
           "to": "nhd-flowline", "to_columns": ["NHDPlusID"],
           "from_where": "FromNHDPID <> 0"}
    sql = relations.exists_sql(rel, table_ref=lambda n: f"t_{n.replace('-', '_')}")
    assert "t_nhdplus_flow f" in sql and "t_nhd_flowline t" in sql
    assert 'f."FromNHDPID" = t."NHDPlusID"' in sql
    assert "FromNHDPID <> 0" in sql
    assert sql.lstrip().upper().startswith("SELECT COUNT(*)")


def test_relations_of_finds_a_table_on_either_side():
    names = {r["name"] for r in relations.relations_of("nhd-fcode")}
    assert names == {"flowline_to_fcode", "waterbody_to_fcode", "area_to_fcode"}
    assert relations.related_tables("nhd-fcode") == ["nhd-flowline", "nhd-waterbody", "nhd-area"]


def test_relations_no_longer_carries_its_own_column_descriptions():
    """One file describes columns: `scripts/columns.json`, through
    `scripts/columns.py`. A second copy here would be a second answer to
    the same question, and the sourced research is the one that wins.
    """
    doc = layout.read_relations()
    assert "column_descriptions" not in relations.group("hydrography", doc)
    assert not hasattr(relations, "column_descriptions")


def test_every_key_and_join_column_has_a_description():
    doc = layout.read_relations()
    for name in layout.tables_in_group("hydrography"):
        described = set(columns.table(name))
        for c in (relations.primary_key(name, doc) or []):
            assert c in described, (name, c)
        for rel in relations.relations_of(name, doc):
            side = rel["from_columns"] if rel["from"] == name else rel["to_columns"]
            assert set(side) <= described | set(relations.derived_columns(name, doc)), (name, rel["name"])


def test_an_unknown_group_fails_by_name():
    with pytest.raises(SystemExit, match="no-such-group"):
        relations.group("no-such-group")
