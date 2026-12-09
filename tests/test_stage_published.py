"""Tests for the staged published tree the validator runs against.

These read the committed tree and never the network, so they run wherever the
repository does, including on a fresh clone with no `build/`.
"""

from __future__ import annotations

import json

import pytest

import layout
import stage_published


def test_the_roots_two_documents_are_staged_at_the_bucket_root_not_under_catalog_root():
    pairs = dict(stage_published.published_files())
    for doc in layout.DOCUMENTS:
        assert pairs[layout.root_doc_source(doc)] == doc
        assert layout.root_doc_source(doc).startswith(layout.ROOT_DOC_DIR + "/")


def test_the_repositorys_own_readme_is_not_staged():
    # The repository root's README.md is written for someone reading the
    # repository. The catalog root's is a different document; staging the
    # wrong one would publish the wrong thing to every reader and grader.
    assert "README.md" not in [source for source, _ in stage_published.published_files()]


def test_the_root_catalog_and_the_logo_it_links_are_staged_where_the_link_resolves():
    pairs = dict(stage_published.published_files())
    assert pairs["catalog.json"] == "catalog.json"
    assert pairs[layout.logo_path()] == layout.logo_path()
    root = json.loads((layout.REPO / "catalog.json").read_text())
    icon = next(link for link in root["links"] if link["rel"] == "icon")
    assert icon["href"] == layout.logo_href()


def test_every_collection_and_its_two_documents_are_staged():
    published = {pub for _, pub in stage_published.published_files()}
    for name in layout.table_names():
        assert layout.collection_path(name) in published
        for doc in layout.DOCUMENTS:
            assert layout.collection_doc_path(name, doc) in published


def test_every_group_catalog_and_its_semantic_model_are_staged():
    published = {pub for _, pub in stage_published.published_files()}
    for group in layout.config()["groups"]:
        assert f"{group}/catalog.json" in published
        for doc in layout.DOCUMENTS:
            assert layout.group_doc_path(group, doc) in published
    assert layout.semantic_model_path("hydrography") in published


def test_a_style_beside_a_collection_is_staged_without_this_list_naming_it():
    published = {pub for _, pub in stage_published.published_files()}
    styles = [p for p in published if "/styles/" in p]
    assert styles, "the committed tree has styles and none were staged"
    assert all(p.endswith(".json") for p in styles)


def test_only_tracked_files_are_staged():
    # `git ls-files` is the whole of the group listing, so an untracked
    # scratch file beside a collection.json cannot reach the staged tree.
    seen = []

    def lister(path):
        seen.append(path)
        return [f"{path}catalog.json"]

    pairs = stage_published.published_files(lister=lister)
    assert seen == [f"{g}/" for g in layout.config()["groups"]]
    assert ("standalone/catalog.json", "standalone/catalog.json") in pairs


def test_staging_copies_the_bytes_and_reports_what_it_wrote(tmp_path):
    staged = stage_published.stage(tmp_path / "s")
    assert sorted(staged) == sorted(pub for _, pub in stage_published.published_files())
    root = tmp_path / "s" / "catalog.json"
    assert json.loads(root.read_text()) == json.loads((layout.REPO / "catalog.json").read_text())
    assert (tmp_path / "s" / "README.md").read_text() == (
        layout.REPO / layout.root_doc_source("README.md")
    ).read_text()


def test_staging_replaces_a_directory_that_is_already_there(tmp_path):
    dest = tmp_path / "s"
    dest.mkdir()
    (dest / "leftover.json").write_text("{}")
    stage_published.stage(dest)
    assert not (dest / "leftover.json").exists()
    assert (dest / "catalog.json").is_file()


def test_a_missing_published_file_fails_by_name_rather_than_staging_a_gap(tmp_path):
    with pytest.raises(SystemExit, match="standalone/nope.json"):
        stage_published.stage(tmp_path / "s", lister=lambda path: ["standalone/nope.json"])
