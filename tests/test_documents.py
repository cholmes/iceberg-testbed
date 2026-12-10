"""The 62 generated documents, their inputs and the contract the grader reads."""

import json
import re

import pytest

import documents
import layout

FENCE = re.compile(r"^([ \t]*)(```+|~~~+)[ \t]*([A-Za-z0-9_+-]*)[ \t]*$", re.M)
#: The fenced-block languages the catalog grader executes.
RUN_LANGS = {"sql", "duckdb", "python", "py", "python3", "ipython", "pycon"}
MD_LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(\s*<?([^)\s>]+)>?\s*\)")
BARE_URL = re.compile(r"(?<![(<\[\"'=])\bhttps?://[^\s)<>\]\"'`]+")


@pytest.fixture(scope="module")
def rendered():
    """Every document, rendered once: {published path: text}."""
    out = {}
    for path, _ in documents.levels():
        for doc, text in documents.render(path).items():
            out[f"{path}/{doc}" if path else doc] = text
    return out


# ------------------------------------------------------------ every level
def test_every_level_gets_both_documents(rendered):
    assert sorted(rendered) == sorted(layout.document_paths())
    assert len(rendered) == 62


def test_every_document_is_written_where_the_publisher_looks_for_it():
    for source, published in layout.document_uploads():
        assert (layout.REPO / source).is_file(), published


def test_the_catalog_root_pair_is_not_at_the_repository_root():
    """The repository's own README must survive a regeneration."""
    assert (layout.REPO / "catalog-root" / "README.md").is_file()
    assert "## Attaching to the catalog" in (layout.REPO / "README.md").read_text()
    assert not (layout.REPO / "AGENTS.md").exists()


def test_regenerating_changes_nothing(rendered):
    """Twice in a row, byte for byte: nothing in a document comes from the
    clock or from anything but the inputs.
    """
    for path, _ in documents.levels():
        for doc, text in documents.render(path).items():
            assert text == rendered[f"{path}/{doc}" if path else doc]


# ------------------------------------------------- what each document holds
def test_every_document_starts_with_a_title_and_the_navigation_links(rendered):
    for path, text in rendered.items():
        lines = text.splitlines()
        assert lines[0].startswith("# "), path
        assert "Open in data browser" in lines[2], path
        for target in ("Source repository", "Report a problem", "Hosting repository"):
            assert target in lines[2], (path, target)


def test_each_readme_links_its_own_agent_guide(rendered):
    for path, text in rendered.items():
        if path.endswith("README.md"):
            assert "[AGENTS.md](AGENTS.md)" in text, path


def test_a_browser_link_opens_the_object_it_sits_on(rendered):
    for path, text in rendered.items():
        directory = path.rsplit("/", 1)[0] if "/" in path else ""
        document = "collection.json" if "/" in directory else "catalog.json"
        expected = layout.published_json_url(f"{directory}/{document}" if directory else "")
        assert layout.browser_url(expected) in text, path


def test_every_url_in_a_document_is_a_markdown_link(rendered):
    """A bare URL renders as plain text. The grader counts them."""
    for path, text in rendered.items():
        prose = re.sub(r"```.*?```", " ", text, flags=re.S)
        prose = MD_LINK.sub(r"\1", prose)
        prose = re.sub(r"`[^`]*`", " ", prose)
        assert BARE_URL.findall(prose) == [], path


def test_a_collection_readme_carries_the_schema_and_a_source_per_column(rendered):
    for name in layout.table_names():
        text = rendered[f"{layout.collection_dir(name)}/README.md"]
        assert "## Schema" in text, name
        collection = documents.collection(name)
        for column in collection["table:columns"]:
            assert f"`{column['name']}`" in text, (name, column["name"])


def test_a_collection_readme_states_its_row_count_once(rendered):
    """The count is generated from `table:row_count` and stated once in the
    prose: the concision area penalises a document that repeats the JSON's
    own numbers. A sourced column description may cite it again, because
    there it is the denominator of a measurement.

    A live table is the exception and states no count at all: the daily append
    moves it, and the document is not rewritten when it does. It says where the
    current count is instead.
    """
    for name in layout.table_names():
        text = rendered[f"{layout.collection_dir(name)}/README.md"]
        prose = "\n".join(
            line for line in text.split("## Schema")[0].splitlines()
            if not line.startswith("Returns ")
        )
        count = f"{documents.collection(name)['table:row_count']:,}"
        if layout.is_live(name):
            assert count not in text, name
            assert "the row count" in prose and "collection JSON" in prose, name
        else:
            assert prose.count(f"{count} rows") == 1, name


def test_an_agents_guide_does_not_repeat_the_row_count_or_the_licence(rendered):
    for name in layout.table_names():
        collection = documents.collection(name)
        text = rendered[f"{layout.collection_dir(name)}/AGENTS.md"]
        # A measured result may land on the row count honestly. The prose
        # must not restate it, and nothing must restate the licence or the
        # bounding box, which the collection document already carries.
        prose = "\n".join(
            line for line in text.splitlines() if not line.startswith("Returns ")
        )
        count = f"{collection['table:row_count']:,}"
        if len(count) > 4:  # a one-digit count matches any number
            assert count not in prose, name
        assert "Licence:" not in text, name
        assert "**Licence" not in text, name
        for value in collection["extent"]["spatial"]["bbox"][0]:
            if len(str(value)) > 4:  # a one-digit bound matches any number
                assert str(value) not in prose, (name, value)


def test_a_catalog_readme_is_a_table_of_contents(rendered):
    for path in ("README.md", "standalone/README.md", "hydrography/README.md"):
        text = rendered[path]
        assert "## Contents" in text
        base = path.rsplit("/", 1)[0] if "/" in path else ""
        doc = documents.stac(f"{base}/catalog.json" if base else "catalog.json")
        for child in documents.rels_href(doc, "child"):
            assert child["title"] in text, (path, child["title"])


def test_the_hydrography_documents_lead_with_the_attach(rendered):
    """The one thing a reader of this group needs first."""
    uri = layout.catalog_base("hydrography")
    for path in ("README.md", "hydrography/README.md", "hydrography/AGENTS.md"):
        assert uri in rendered[path], path
    assert "nhdplus_hr" in rendered["hydrography/AGENTS.md"]
    assert "AUTHORIZATION_TYPE 'none'" in rendered["hydrography/AGENTS.md"]


def test_every_hydrography_collection_guide_carries_its_joins(rendered):
    import relations

    doc = layout.read_relations()
    for name in layout.tables_in_group("hydrography"):
        text = rendered[f"hydrography/{name}/AGENTS.md"]
        assert "## Join keys" in text, name
        for join in relations.relations_of(name, doc):
            other = join["to"] if join["from"] == name else join["from"]
            assert f"`{other}`" in text, (name, join["name"])


# ------------------------------------------------------- the grader contract
def test_every_runnable_block_is_followed_by_its_result(rendered):
    """The grader reads the result from the first non-empty line within
    three lines of the closing fence, and compares it with what the block
    returns. A block with nothing there states nothing it can check.
    """
    for path, text in rendered.items():
        lines = text.splitlines()
        i = 0
        while i < len(lines):
            match = FENCE.match(lines[i])
            if not match:
                i += 1
                continue
            lang, fence = match.group(3).lower(), match.group(2)
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence[:3]):
                i += 1
            if lang in RUN_LANGS:
                after = next((l.strip() for l in lines[i + 1: i + 4] if l.strip()), "")
                assert after.startswith("Returns "), (path, lang, after[:60])
            i += 1


def test_no_block_the_grader_would_run_is_a_sketch(rendered):
    """A tree listing or a bare query fragment is tagged `text`, so the
    grader collects it without running it and reporting a failure that
    means nothing.
    """
    for path, text in rendered.items():
        for _, _, lang in FENCE.findall(text):
            assert lang.lower() in RUN_LANGS | {documents.TEXT, ""}, (path, lang)


def test_every_example_reads_a_published_url():
    root = layout.published_root()
    for example in documents.all_examples():
        assert root in example.code, example.key


def test_every_example_states_a_measured_result():
    """Every SQL example states the result `check_docs.py --record` measured.

    A `lang: text` example is the one kind this does not hold for: its
    answer is not stable, so nothing is recorded for it and `example.stated`
    is empty rather than invented.
    """
    for example in documents.all_examples():
        if example.lang != documents.SQL:
            assert example.stated == ""
            continue
        recorded = documents.results()[example.key]
        assert recorded["stated"] == example.stated
        assert recorded["measured"], example.key


def test_an_example_with_no_recorded_result_fails_rather_than_inventing_one(monkeypatch):
    monkeypatch.setattr(documents, "results", lambda: {})
    example = documents.all_examples()[0]
    with pytest.raises(SystemExit, match="no recorded result"):
        _ = example.stated


def test_a_claim_check_is_one_statement_with_no_setup_before_it(rendered):
    """A harvester takes the comment text from the first SELECT or WITH, so
    an INSTALL or an ATTACH above the query never runs.
    """
    found = 0
    for path, text in rendered.items():
        for body in re.findall(r"<!--\s*claim-check:(.*?)-->", text, re.S):
            found += 1
            sql = body[re.search(r"\b(SELECT|WITH)\b", body, re.I).start():]
            assert "ATTACH" not in sql, path
            assert "INSTALL" not in sql, path
            assert layout.published_root() in sql, path
    assert found >= 5


def test_the_claim_checks_live_in_the_readme_only(rendered):
    for path, text in rendered.items():
        if path.endswith("AGENTS.md"):
            assert "claim-check" not in text, path


# --------------------------------------------------------- the authored input
def test_an_unknown_key_in_an_authored_file_fails_by_name(tmp_path, monkeypatch):
    monkeypatch.setattr(documents, "DOCS_DIR", tmp_path)
    documents.authored.cache_clear()
    (tmp_path / "x.yaml").write_text("lede: hello\nwrold: typo\n")
    with pytest.raises(SystemExit, match="wrold"):
        documents.authored("x")
    documents.authored.cache_clear()


def test_a_level_with_no_authored_file_still_gets_both_documents(rendered):
    """Nothing is a placeholder: a level with no prose yet carries the
    generated schema, facts, provenance and a query that was run.
    """
    text = rendered["standalone/osm-airfield-features/README.md"]
    assert "## Schema" in text
    assert "## Quickstart" in text
    assert "TODO" not in text and "TBD" not in text


def test_no_document_carries_template_text(rendered):
    for path, text in rendered.items():
        lowered = text.lower()
        for marker in ("todo", "tbd", "lorem ipsum", "<placeholder>", "xxx"):
            assert marker not in lowered, (path, marker)


def test_no_generated_document_carries_a_private_individuals_name(rendered):
    """The root's `related` link points at a personal GitHub project. The
    catalog names it by its public `owner/repo` slug, never by the author's
    own name, in every document this build writes.
    """
    name = "Colton Loftus"
    for path, text in rendered.items():
        assert name not in text, path
    for path in sorted(layout.REPO.glob("catalog.json")) + sorted(
        layout.REPO.glob("*/catalog.json")
    ) + sorted(layout.REPO.glob("*/*/collection.json")):
        assert name not in path.read_text(), path


def test_no_document_uses_an_em_dash():
    """In what this wave writes. A title quoted from a source catalog is
    that publisher's wording, and is not rewritten here.
    """
    written = sorted(documents.DOCS_DIR.glob("*.yaml"))
    written.append(layout.REPO / "scripts" / "documents.py")
    written.append(layout.REPO / "scripts" / "columns.json")
    for path in written:
        assert "—" not in path.read_text(), path


def test_every_standalone_collection_carries_a_narrative(rendered):
    """The wave-2b boundary: narrative, quirks and uses on all 13."""
    for name in layout.tables_in_group("standalone"):
        text = documents.authored(name)
        assert text.get("world"), name
        assert text.get("quirks"), name
        assert text.get("limitations"), name
        assert text.get("suggested_uses"), name
        assert text.get("inappropriate_uses"), name
        assert text.get("recipes"), name
        assert "still to be written" not in rendered[f"standalone/{name}/README.md"]


def test_every_standalone_collection_carries_its_licence_finding(rendered):
    """What the publisher actually says, not just the SPDX field."""
    for name in layout.tables_in_group("standalone"):
        assert documents.authored(name).get("licence_note"), name
        assert "**Licence:**" in rendered[f"standalone/{name}/README.md"], name


def test_the_logo_attribution_is_in_the_root_readme(rendered):
    text = rendered["README.md"]
    assert "Apache Iceberg mark" in text
    assert "trademarks of the Apache Software Foundation" in text
    assert "not an ASF project" in text


def test_the_results_file_records_what_ran(rendered):
    recorded = documents.results()
    assert recorded
    for key, body in recorded.items():
        assert body["duckdb"], key
        assert set(body) >= {"stated", "columns", "rows", "measured", "duckdb", "seconds"}


def test_results_hold_no_more_rows_than_a_reader_is_shown():
    """The grader fetches five rows. An example that returns more cannot
    state how many it returned.
    """
    for body in documents.results().values():
        assert len(body["rows"]) <= 5


def test_the_generated_documents_on_disk_are_the_rendered_ones(rendered):
    for published, text in rendered.items():
        on_disk = (layout.REPO / layout.document_source(published)).read_text()
        assert on_disk == text, published


def test_a_count_an_authored_file_asks_for_is_measured():
    assert documents.counts_for("group-hydrography")["collections"] == str(
        len(layout.tables_in_group("hydrography"))
    )


def test_an_unmeasured_count_token_fails_by_name():
    with pytest.raises(SystemExit, match="made_up"):
        documents.fill_counts({"lede": "{made_up}"}, "root")


def test_an_unmeasured_token_with_a_digit_in_it_fails_too():
    """`{wbd_hu2_rows}` is a measured token, so the check for a token nothing
    measures has to read digits as part of a name. It did not, and an
    unmeasured one passed through into a document as literal braces.
    """
    with pytest.raises(SystemExit, match="wbd_hu2_made_up"):
        documents.fill_counts({"lede": "{wbd_hu2_made_up}"}, "root")


def test_every_collection_offers_its_row_and_column_count_as_a_token():
    """So a sentence that needs a count interpolates the measured one rather
    than carrying a typed figure that the next conversion makes wrong.
    """
    for stem in ("root", "group-standalone", "nhd-flowline"):
        counts = documents.counts_for(stem)
        for name in layout.table_names():
            key = name.replace("-", "_")
            doc = documents.collection(name)
            assert counts[f"{key}_rows"] == f"{doc['table:row_count']:,}", (stem, name)
            assert counts[f"{key}_columns"] == str(len(doc["table:columns"])), (stem, name)


def test_the_catalogs_extremes_are_measured_over_every_collection():
    """A superlative has to name its measure and be counted over all 28,
    which is what the four unqualified "smallest table" claims did not do.
    """
    counts = documents.counts_for("root")
    by_rows = {n: documents.collection(n)["table:row_count"] for n in layout.table_names()}
    by_columns = {n: len(documents.collection(n)["table:columns"]) for n in layout.table_names()}
    assert counts["fewest_rows_table"] == min(by_rows, key=lambda n: (by_rows[n], n))
    assert counts["fewest_rows"] == f"{min(by_rows.values()):,}"
    assert counts["most_rows_table"] == max(by_rows, key=lambda n: (by_rows[n], n))
    assert counts["most_rows"] == f"{max(by_rows.values()):,}"
    assert counts["fewest_columns_table"] == min(by_columns, key=lambda n: (by_columns[n], n))
    assert counts["fewest_columns"] == str(min(by_columns.values()))
    assert counts["most_columns_table"] == max(by_columns, key=lambda n: (by_columns[n], n))
    assert counts["most_columns"] == str(max(by_columns.values()))


def test_the_tables_with_no_geometry_are_counted_per_group():
    counts = documents.counts_for("root")
    for group in layout.group_names():
        expected = [
            n for n in layout.tables_in_group(group)
            if not documents.collection(n).get("table:primary_geometry")
        ]
        assert counts[f"{group}_no_geometry"] == str(len(expected)), group


def test_the_two_kinds_of_standalone_visual_are_counted_not_typed():
    """The root and the group both said "four of them", and then "five", of
    the collections whose borrowed tiles showed other data. Every one of
    those was given tiles of its own, so what the two documents now
    distinguish is the two kinds, counted from `own_visuals`.
    """
    own = documents.standalone_own_visuals()
    borrowed = documents.standalone_borrowed_visuals()
    assert own == [
        "airports-edits",
        "census-blocks-ca",
        "firms-detections-2025",
        "firms-detections-live",
        "mangrove-extent-annual",
        "osm-airfield-features",
    ]
    assert set(own).isdisjoint(borrowed)
    assert len(own) + len(borrowed) == len(layout.tables_in_group("standalone"))
    counts = documents.counts_for("root")
    assert counts["own_visuals_n"] == str(len(own))
    assert counts["borrowed_visuals_n"] == str(len(borrowed))


def test_a_collection_with_its_own_tiles_borrows_none():
    """The count only means something while the two kinds do not overlap."""
    for name in documents.standalone_own_visuals():
        for key, asset in documents.collection(name).get("assets", {}).items():
            if key == "iceberg" or key.startswith(("style", "styles/")):
                continue
            assert "referenced in place" not in (asset.get("description") or ""), (name, key)


def test_the_root_states_how_many_collections_link_their_terms():
    counts = documents.counts_for("root")
    assert counts["licence_linked"] == counts["collections"]


def test_the_column_sources_reach_the_documents(rendered):
    """The evidence rule: every column description names where it came from."""
    text = rendered["hydrography/wbd-hu10/README.md"]
    assert "tm11-a3_1ed.pdf" in text
    assert "Coded columns" in rendered["hydrography/nhd-flowline/README.md"]


def test_a_column_read_from_the_data_publishes_the_query(rendered):
    text = rendered["hydrography/wbd-hu12/README.md"]
    assert "Columns read from the data" in text
    assert "PurpCode" in text


def test_the_summary_json_is_not_what_the_documents_measure():
    """Every number in a document comes from the published STAC documents,
    so a document cannot disagree with the JSON beside it.
    """
    for name in layout.table_names():
        doc = documents.collection(name)
        assert doc["table:row_count"] == json.loads(
            (layout.REPO / layout.collection_path(name)).read_text()
        )["table:row_count"]


# ------------------------------- the daily append and the generated documents

#: Facts a later append would carry, all different from the committed ones and
#: none of them real: the point is that no document may notice.
LATER_APPEND = {
    "current_snapshot_id": "4071200978577329711",
    "total_rows": 1_234_567,
    "rows_appended": 202_417,
    "snapshots": 4,
    "newest_row_time": "2026-12-10T18:12:00Z",
    "snapshot_updated": "2026-12-10T19:31:04Z",
    "appended_at": "2026-12-10T19:31:05Z",
    "metadata_file_meta": {"file:size": 7913, "file:checksum": "1220deadbeef"},
}


def test_an_append_restates_the_live_collection_and_no_document(tmp_path, monkeypatch):
    """The defect this guards against: `scripts/append_live.py` rewrites and
    uploads one document a day, the live table's own collection.json, and
    nothing else. Any generated document or TABLES.md row that stated a fact
    that append moves -- the snapshot id, the metadata version, the row count,
    the extent -- was therefore wrong from the append until the next human
    rebuild, and turned the "Documents regenerate identically" check red on the
    very push the job makes.

    So: take the committed tree, run the job's own `update_collection()` with
    the facts of a later snapshot, and regenerate. The live collection.json
    must change; nothing else may.
    """
    import shutil

    import append_live
    import build_catalog

    live = [n for n in layout.table_names() if layout.is_live(n)]
    assert live, "no live table in this catalog; this test is pointless"
    name = live[0]
    path = layout.collection_path(name)
    committed = json.loads((layout.REPO / path).read_text())

    def every_document():
        return {
            f"{p}/{doc}" if p else doc: text
            for p, _ in documents.levels()
            for doc, text in documents.render(p).items()
        }

    before = every_document()
    before_row = build_catalog.tables_row(
        build_catalog.live_summary(layout.entry(name), committed)
    )
    assert before_row in (layout.REPO / "TABLES.md").read_text(), (
        "the committed TABLES.md is not the row this generator writes"
    )

    # The append, by the function the workflow calls, in a tree of its own.
    (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(layout.REPO / path, tmp_path / path)
    monkeypatch.setattr(append_live, "REPO", tmp_path)
    written = append_live.update_collection(
        name,
        f"{layout.table_location(name)}/metadata/v4.metadata.json",
        LATER_APPEND,
    )
    appended = json.loads(written.read_text())
    assert appended != committed, "the simulated append changed nothing"
    assert appended["iceberg:current_snapshot_id"] == LATER_APPEND["current_snapshot_id"]
    assert appended["table:row_count"] == LATER_APPEND["total_rows"]

    # Regenerate with that document in place of the committed one.
    real_stac = documents.stac.__wrapped__
    monkeypatch.setattr(
        documents,
        "stac",
        lambda p: appended if p == path else real_stac(p),
    )
    documents.catalog_measures.cache_clear()
    try:
        after = every_document()
        after_row = build_catalog.tables_row(
            build_catalog.live_summary(layout.entry(name), appended)
        )
    finally:
        documents.catalog_measures.cache_clear()

    changed = sorted(p for p in before if before[p] != after[p])
    assert changed == [], f"an append staled these documents: {changed}"
    assert after_row == before_row, "an append staled the TABLES.md row"


def test_no_document_states_a_fact_only_the_daily_append_moves(rendered):
    """The step-3 grep, as a test: the live table's current snapshot id, its
    metadata file, its row count and the end of its extent appear in its own
    collection.json and in `scripts/expected.json`, and in no document.
    """
    for name in layout.table_names():
        if not layout.is_live(name):
            continue
        doc = documents.collection(name)
        interval = doc["extent"]["temporal"]["interval"][0]
        moving = [
            str(doc["iceberg:current_snapshot_id"]),
            doc["iceberg:metadata_location"],
            f"{doc['table:row_count']:,}",
            str(doc["table:row_count"]),
            interval[1],
            doc["assets"]["iceberg"]["href"],
        ]
        for path, text in rendered.items():
            for value in moving:
                assert value not in text, (path, value)
