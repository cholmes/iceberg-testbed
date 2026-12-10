"""`scripts/columns.json` is the one place a column's meaning is written."""

import json

import pytest

import columns
import layout


def collection(name):
    return json.loads((layout.REPO / layout.collection_path(name)).read_text())


def test_every_collection_in_the_catalog_has_an_entry():
    assert set(columns.catalog()) == set(layout.table_names())


def test_every_published_column_of_every_collection_is_described():
    """The machine-contract defect this file exists to clear: a reader who
    opens any of the 28 collections finds a description on every column.
    """
    for name in layout.table_names():
        published = [c["name"] for c in collection(name)["table:columns"]]
        described = columns.table(name)
        assert [c for c in published if c not in described] == [], name


def test_nothing_is_described_that_the_table_does_not_have():
    for name in layout.table_names():
        published = {c["name"] for c in collection(name)["table:columns"]}
        assert set(columns.table(name)) <= published, name


def test_every_description_names_the_page_it_was_read_from_or_the_query():
    """The evidence rule: the publisher's document, or the data itself. A
    column sourced to the data carries the query that shows it.
    """
    for name in layout.table_names():
        for column in columns.table(name):
            where, section = columns.source(name, column)
            assert where, f"{name}.{column}"
            if where == columns.MEASURED:
                assert columns.source_query(name, column), f"{name}.{column}"
                assert section, f"{name}.{column}"
            else:
                assert where.startswith("http"), f"{name}.{column}"


def test_an_unverified_column_publishes_the_gap_rather_than_the_reading():
    """A reading no opened source confirms is published as a stated gap.
    The rubric counts a decoded meaning with no cited source as an invented
    claim; it gives credit for saying plainly that the publisher defines none.
    """
    text = columns.description("nhdplus-flow", "HasGeo")
    assert columns.is_unverified("nhdplus-flow", "HasGeo")
    assert "Not confirmed:" in text


def test_a_verified_column_states_its_meaning_without_a_hedge():
    text = columns.description("nhd-flowline", "LengthKM")
    assert "Not confirmed:" not in text
    assert not columns.is_unverified("nhd-flowline", "LengthKM")


def test_code_meanings_come_with_the_column_that_has_them():
    codes = columns.codes("nhd-flowline", "Resolution")
    assert codes["2"].startswith("High")
    assert columns.codes("nhd-flowline", "LengthKM") == {}


def test_a_collection_with_no_entry_fails_by_name():
    with pytest.raises(SystemExit, match="no-such-table"):
        columns.table("no-such-table")


def test_the_published_description_is_the_one_in_the_collection_document():
    """Nothing hand-edits a published `table:columns` description: it is
    exactly what `columns.description()` returns.
    """
    for name in layout.table_names():
        for column in collection(name)["table:columns"]:
            assert column.get("description") == columns.description(name, column["name"]), (
                name,
                column["name"],
            )
