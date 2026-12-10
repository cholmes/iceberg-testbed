"""The narrative lint: no hand-typed figure and no loose superlative.

The grader caps the grade at D on two contradicted claims, and reports even
a correct hand-written count as drift-prone. This lint is the gate that
keeps one out of an authored file: a superlative or a digit-bearing figure
in narrative prose has to be a measured token, a bound claim, or an entry in
`scripts/docs/allow.json` that says why it is neither.
"""

import json

import pytest

import check_docs
import layout


def test_the_authored_inputs_pass_the_lint():
    """The one assertion that runs in the pull-request check. No network."""
    problems = check_docs.lint_narrative()
    assert problems == [], "\n".join(check_docs.lint_report(problems))


def test_a_typed_figure_in_narrative_is_a_problem():
    found = check_docs.lint_text(
        "x.yaml", "world", "The table holds 4,796 flood zones.", allowed=[], claims=[], sources=[]
    )
    assert len(found) == 1
    assert found[0]["kind"] == "number"
    assert "4,796" in found[0]["found"]


def test_a_measured_token_is_not_a_problem():
    assert (
        check_docs.lint_text(
            "x.yaml",
            "world",
            "The table holds {east_hampton_flood_zones_rows} flood zones.",
            allowed=[],
            claims=[],
            sources=[],
        )
        == []
    )


def test_a_superlative_is_a_problem_even_with_its_measure_named():
    """Naming the measure is necessary but not sufficient: the comparison
    still has to be counted somewhere, so the sentence needs a binding.
    """
    found = check_docs.lint_text(
        "x.yaml", "world", "It is the narrowest table by column count.",
        allowed=[], claims=[], sources=[],
    )
    assert [f["kind"] for f in found] == ["superlative"]
    assert found[0]["found"] == "narrowest"


def test_a_year_a_version_an_epsg_code_and_a_backticked_literal_pass():
    text = (
        "Converted with DuckDB 2.0.1 to Iceberg v3, `EPSG:2263`, covering 1985 to "
        "2025 at zoom 0 to 13, geometry 2D, `FCode 46006`, `17 U.S.C. 105`."
    )
    assert check_docs.lint_text("x.yaml", "world", text, allowed=[], claims=[], sources=[]) == []


def test_an_allow_entry_clears_the_phrase_it_names():
    allowed = [
        {
            "phrase": "4,796 flood zones",
            "why": "the source's own published count",
            "covered_by": "reviewed: checked against the publisher's page",
        }
    ]
    assert (
        check_docs.lint_text(
            "x.yaml", "world", "The table holds 4,796 flood zones.",
            allowed=allowed, claims=[], sources=[],
        )
        == []
    )


def test_an_allow_entry_scoped_to_another_file_does_not_clear_this_one():
    allowed = [
        {
            "file": "other.yaml",
            "phrase": "4,796 flood zones",
            "why": "elsewhere",
            "covered_by": "reviewed: elsewhere",
        }
    ]
    found = check_docs.lint_text(
        "x.yaml", "world", "The table holds 4,796 flood zones.",
        allowed=allowed, claims=[], sources=[],
    )
    assert len(found) == 1


def test_an_entry_that_claims_a_binding_has_to_name_a_real_claim():
    allowed = [
        {
            "phrase": "90 of these 122 codes",
            "why": "counted by the claim check beside it",
            "covered_by": "claim: no code used by a spatial table is missing",
        }
    ]
    claims = ["no code used by a spatial table is missing from this lookup"]
    assert check_docs.lint_allow_entries(allowed, {"x.yaml": claims}, {"x.yaml": []}) == []
    assert check_docs.lint_allow_entries(allowed, {"x.yaml": []}, {"x.yaml": []}) != []


def test_an_entry_that_cites_a_source_has_to_name_one_the_file_lists():
    allowed = [
        {
            "file": "x.yaml",
            "phrase": "52,487 aerodromes",
            "why": "the source collection's count, not this table's",
            "covered_by": "source: https://example.org/airports",
        }
    ]
    sources = {"x.yaml": ["https://example.org/airports"]}
    assert check_docs.lint_allow_entries(allowed, {"x.yaml": []}, sources) == []
    assert check_docs.lint_allow_entries(allowed, {"x.yaml": []}, {"x.yaml": []}) != []


def test_an_entry_missing_a_reason_is_rejected():
    allowed = [{"phrase": "123 rows", "covered_by": "reviewed: because"}]
    assert check_docs.lint_allow_entries(allowed, {}, {}) != []
    allowed = [{"phrase": "123 rows", "why": "because"}]
    assert check_docs.lint_allow_entries(allowed, {}, {}) != []


def test_every_allow_entry_is_still_used():
    """An entry left behind after its sentence was rewritten is a licence to
    type a figure nobody reviewed.
    """
    problems = check_docs.lint_narrative()
    unused = [p for p in problems if p["kind"] == "unused-allow-entry"]
    assert unused == [], unused


def test_the_allow_file_is_sorted_and_parses():
    allowed = json.loads((check_docs.ALLOW_PATH).read_text())
    assert isinstance(allowed, list)
    keys = [(e.get("file", ""), check_docs.entry_phrases(e)[0]) for e in allowed]
    assert keys == sorted(keys)
    for entry in allowed:
        phrases = check_docs.entry_phrases(entry)
        assert phrases == sorted(phrases), entry.get("file")


def test_the_lint_reads_the_column_descriptions_too():
    """A column description is narrative the grader reads as prose, and one
    of the seven contradicted claims lived in one.
    """
    assert any(
        path.endswith("columns.json") for path in check_docs.lint_sources()
    )
    assert str(layout.REPO / "scripts" / "columns.json") in check_docs.lint_sources()


@pytest.mark.parametrize(
    "word",
    ["smallest", "largest", "narrowest", "widest", "fewest", "the only", "exactly",
     "always", "never", "all but", "no other"],
)
def test_each_watched_superlative_is_caught(word):
    found = check_docs.lint_text(
        "x.yaml", "world", f"It is {word} the one.", allowed=[], claims=[], sources=[]
    )
    assert [f["found"] for f in found] == [word]


@pytest.mark.parametrize("word", ["only", "most", "least"])
def test_a_bare_adverb_is_not_a_superlative(word):
    """"only metadata-driven pruning" and "the most common key" are an adverb
    and a query's own ORDER BY. Flagging them would make the lint noise.
    """
    found = check_docs.lint_text(
        "x.yaml", "world", f"It is {word} a word here.", allowed=[], claims=[], sources=[]
    )
    assert found == []
