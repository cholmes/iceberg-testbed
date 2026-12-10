"""Tests for the scheduled check against the published catalog.

Every one of these answers the HTTP calls itself, so the suite never reaches
the network and the retry and classification rules can be checked exactly --
including the ones that only happen on a bad day.
"""

from __future__ import annotations

import json
import urllib.error

import pytest

import check_published
import layout

ROOT = layout.published_root()


class Answer:
    """One canned HTTP answer."""

    def __init__(self, status=200, body=b""):
        self.status, self._body = status, body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def serve(monkeypatch, answers, slept=None):
    """Answer urlopen from ``answers``: a dict of url to answer, or a callable.

    An answer may be an exception instance, which is raised, or a list, which
    is consumed one attempt at a time.
    """
    record = slept if slept is not None else []
    monkeypatch.setattr(check_published, "_sleep", record.append)

    def urlopen(request, timeout=None):
        url = request.full_url if hasattr(request, "full_url") else request
        answer = answers(url) if callable(answers) else answers.get(url)
        if isinstance(answer, list):
            answer = answer.pop(0)
        if answer is None:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    monkeypatch.setattr(check_published.urllib.request, "urlopen", urlopen)


def doc(**fields):
    return Answer(body=json.dumps(fields).encode())


# --- classifying an answer --------------------------------------------------


def test_a_404_is_a_wrong_answer_and_is_not_retried(monkeypatch):
    slept = []
    serve(monkeypatch, {f"{ROOT}/gone.json": None}, slept)
    got = check_published.fetch(f"{ROOT}/gone.json")
    assert got["outcome"] == "wrong"
    assert got["status"] == 404
    assert slept == [], "a 404 is settled; retrying it only wastes the run"


def test_a_timeout_is_retried_with_a_doubling_wait_and_ends_unreachable(monkeypatch):
    slept = []
    serve(monkeypatch, {f"{ROOT}/x.json": TimeoutError("timed out")}, slept)
    got = check_published.fetch(f"{ROOT}/x.json", attempts=4)
    assert got["outcome"] == "unreachable"
    assert "after 4 attempts" in got["detail"]
    assert slept == [2.0, 4.0, 8.0]


def test_a_500_is_retried_and_a_later_attempt_that_works_is_an_ok(monkeypatch):
    serve(monkeypatch, {
        f"{ROOT}/x.json": [
            urllib.error.HTTPError(f"{ROOT}/x.json", 503, "busy", {}, None),
            Answer(body=b"{}"),
        ]
    }, [])
    got = check_published.fetch(f"{ROOT}/x.json", attempts=3, body=True)
    assert got["outcome"] == "ok"
    assert got["body"] == b"{}"


# --- which hrefs the walk follows ------------------------------------------


def test_only_in_bucket_hrefs_are_asked_for():
    assert check_published.in_bucket(f"{ROOT}/standalone/catalog.json")
    assert not check_published.in_bucket("https://example.org/elsewhere.json")
    assert not check_published.in_bucket(f"{ROOT}-other/catalog.json")


def test_a_relative_href_resolves_against_the_document_that_carries_it():
    base = f"{ROOT}/standalone/sandy-parcels/collection.json"
    found = check_published.hrefs_of(
        {"links": [{"rel": "describedby", "href": "./README.md"}]}, base
    )
    assert found == [f"{ROOT}/standalone/sandy-parcels/README.md"]


def test_the_navigation_links_are_not_walked_as_files():
    # self/root/parent point at documents the walk reaches another way, and
    # vcs/issues point at GitHub, which is not this bucket's uptime.
    found = check_published.hrefs_of(
        {
            "links": [
                {"rel": "self", "href": f"{ROOT}/catalog.json"},
                {"rel": "root", "href": f"{ROOT}/catalog.json"},
                {"rel": "parent", "href": "../catalog.json"},
                {"rel": "vcs", "href": "https://github.com/cholmes/iceberg-testbed"},
                {"rel": "icon", "href": "./logo.svg"},
            ]
        },
        f"{ROOT}/catalog.json",
    )
    assert found == [f"{ROOT}/logo.svg"]


def test_an_asset_href_outside_the_bucket_is_left_to_its_own_host():
    found = check_published.hrefs_of(
        {"assets": {
            "a": {"href": f"{ROOT}/standalone/x/styles/default.json"},
            "b": {"href": "https://example.org/upstream.pmtiles"},
        }},
        f"{ROOT}/standalone/x/collection.json",
    )
    assert found == [f"{ROOT}/standalone/x/styles/default.json"]


def test_the_walk_follows_child_links_down_and_reports_a_dead_one(monkeypatch):
    serve(monkeypatch, {
        f"{ROOT}/catalog.json": doc(links=[
            {"rel": "child", "href": "./g/catalog.json"},
            {"rel": "icon", "href": "./logo.svg"},
        ]),
        f"{ROOT}/g/catalog.json": doc(links=[
            {"rel": "child", "href": "./c/collection.json"},
        ]),
        f"{ROOT}/c/collection.json": None,
        f"{ROOT}/logo.svg": Answer(),
    })
    wrong, unreachable, checked = check_published.walk()
    # The dead child is reported at the URL the parent named, not at its own.
    assert len(wrong) == 1 and f"{ROOT}/g/c/collection.json" in wrong[0]
    assert unreachable == []
    assert checked == 4


def test_a_document_that_is_not_json_is_a_wrong_answer(monkeypatch):
    serve(monkeypatch, {f"{ROOT}/catalog.json": Answer(body=b"<html>oops")})
    wrong, _, _ = check_published.walk()
    assert len(wrong) == 1 and "not JSON" in wrong[0]


def test_each_url_is_asked_for_once_however_many_documents_name_it(monkeypatch):
    asked = []

    def answers(url):
        asked.append(url)
        if url == f"{ROOT}/catalog.json":
            return doc(links=[
                {"rel": "child", "href": "./a/collection.json"},
                {"rel": "child", "href": "./b/collection.json"},
            ])
        if url.endswith("collection.json"):
            return doc(links=[{"rel": "icon", "href": "../shared.svg"}])
        return Answer()

    serve(monkeypatch, answers)
    wrong, unreachable, _ = check_published.walk()
    assert wrong == [] and unreachable == []
    assert asked.count(f"{ROOT}/shared.svg") == 1


# --- comparing the published JSON with git ---------------------------------


def test_the_live_collection_being_ahead_is_the_append_job_working():
    assert check_published.ahead({"updated": "2026-12-09T05:41:00Z"},
                                 {"updated": "2026-12-08T05:41:00Z"})
    assert check_published.ahead({"table:row_count": 11}, {"table:row_count": 10})
    assert not check_published.ahead({"updated": "2026-12-08T05:41:00Z"},
                                     {"updated": "2026-12-09T05:41:00Z"})
    assert not check_published.ahead({"table:row_count": 9}, {"table:row_count": 10})


def test_exactly_the_live_collection_is_the_one_allowed_to_differ():
    live = check_published.live_collection_paths()
    assert live == {layout.collection_path("firms-detections-live")}


def test_the_comparison_reads_every_json_the_bucket_serves():
    paths = check_published.committed_json_paths()
    assert "catalog.json" in paths
    assert len([p for p in paths if p.endswith("collection.json")]) == len(layout.table_names())
    assert all(p.endswith(".json") for p in paths)
    assert not any(p.endswith(".md") for p in paths)


def test_an_identical_document_passes_and_a_changed_one_fails(monkeypatch):
    rel = "catalog.json"
    mine = json.loads((layout.REPO / rel).read_text())
    monkeypatch.setattr(check_published, "committed_json_paths", lambda: [rel])

    serve(monkeypatch, {f"{ROOT}/{rel}": doc(**mine)})
    wrong, unreachable, checked = check_published.compare()
    assert wrong == [] and unreachable == [] and checked == 1

    serve(monkeypatch, {f"{ROOT}/{rel}": doc(**{**mine, "title": "something else"})})
    wrong, _, _ = check_published.compare()
    assert len(wrong) == 1 and "differs from this branch" in wrong[0]


def test_the_live_collection_published_behind_this_branch_fails(monkeypatch):
    rel = layout.collection_path("firms-detections-live")
    mine = json.loads((layout.REPO / rel).read_text())
    monkeypatch.setattr(check_published, "committed_json_paths", lambda: [rel])
    behind = {**mine, "updated": "2000-01-01T00:00:00Z", "table:row_count": 1}
    serve(monkeypatch, {f"{ROOT}/{rel}": doc(**behind)})
    wrong, _, _ = check_published.compare()
    assert len(wrong) == 1 and "BEHIND" in wrong[0]


def test_the_live_collection_published_ahead_of_this_branch_passes(monkeypatch):
    rel = layout.collection_path("firms-detections-live")
    mine = json.loads((layout.REPO / rel).read_text())
    monkeypatch.setattr(check_published, "committed_json_paths", lambda: [rel])
    ahead = {**mine, "updated": "2099-01-01T00:00:00Z",
             "table:row_count": (mine.get("table:row_count") or 0) + 1}
    serve(monkeypatch, {f"{ROOT}/{rel}": doc(**ahead)})
    wrong, unreachable, _ = check_published.compare()
    assert wrong == [] and unreachable == []


def test_a_collection_the_bucket_does_not_serve_at_all_fails(monkeypatch):
    monkeypatch.setattr(check_published, "committed_json_paths", lambda: ["catalog.json"])
    serve(monkeypatch, {f"{ROOT}/catalog.json": None})
    wrong, _, _ = check_published.compare()
    assert len(wrong) == 1 and "does not serve it" in wrong[0]


# --- what makes the run red ------------------------------------------------


def test_a_run_that_only_could_not_reach_the_host_is_not_a_failure(monkeypatch, capsys):
    monkeypatch.setattr(check_published, "committed_json_paths", lambda: ["catalog.json"])
    serve(monkeypatch, lambda url: TimeoutError("timed out"))
    assert check_published.main(["--compare", "--attempts", "1"]) == 0
    out = capsys.readouterr().out
    assert "::warning::could not reach" in out
    assert "that is the host, not the catalog" in out.lower()


def test_strict_turns_an_unreachable_host_into_a_failure(monkeypatch):
    monkeypatch.setattr(check_published, "committed_json_paths", lambda: ["catalog.json"])
    serve(monkeypatch, lambda url: TimeoutError("timed out"))
    assert check_published.main(["--compare", "--attempts", "1", "--strict"]) == 1


def test_a_wrong_answer_fails_the_run_and_is_printed_as_an_error(monkeypatch, capsys):
    monkeypatch.setattr(check_published, "committed_json_paths", lambda: ["catalog.json"])
    serve(monkeypatch, {f"{ROOT}/catalog.json": None})
    assert check_published.main(["--compare", "--attempts", "1"]) == 1
    assert "::error::" in capsys.readouterr().out


def test_nothing_in_this_script_can_write_to_the_bucket():
    # The scheduled job runs with contents:read and no credentials. Keep it
    # that way: an upload here would need both and would be a different job.
    source = (layout.REPO / "scripts" / "check_published.py").read_text()
    for forbidden in ("boto3", "s3://", "aws s3 ", 'method="PUT"', "method='PUT'"):
        assert forbidden not in source, forbidden


# ---------------------------------------------------------------------------
# A stated size that the href no longer serves. This is the defect that
# reached a published grade: both FIRMS collections declared a `file:size`
# for a borrowed PMTiles whose owner had rebuilt it, and nothing between
# builds noticed.
# ---------------------------------------------------------------------------


def test_declared_sizes_collects_every_asset_that_states_one():
    doc = {
        "assets": {
            "ours": {"href": "./x.pmtiles", "file:size": 10},
            "borrowed": {"href": "https://elsewhere.example/y.pmtiles", "file:size": 20},
            "nosize": {"href": "./z.json"},
            "notanint": {"href": "./w.json", "file:size": "20"},
            "boolean": {"href": "./v.json", "file:size": True},
        }
    }
    base = f"{layout.published_root()}/standalone/t/collection.json"
    assert check_published.declared_sizes(doc, base) == {
        f"{layout.published_root()}/standalone/t/x.pmtiles": 10,
        "https://elsewhere.example/y.pmtiles": 20,
    }


def test_a_size_that_no_longer_matches_is_a_wrong_answer(monkeypatch, capsys):
    monkeypatch.setattr(
        check_published, "served_size",
        lambda url, attempts=4: {"outcome": "ok", "size": 32486324},
    )
    wrong, unreachable = check_published.check_sizes(
        {"https://elsewhere.example/fire-latest.pmtiles": 34223001}
    )
    assert unreachable == []
    assert len(wrong) == 1
    assert "serves 32486324 bytes" in wrong[0]
    assert "declares file:size 34223001" in wrong[0]
    assert "another catalog hosts" in wrong[0]


def test_a_size_that_matches_says_so_and_is_not_a_failure(monkeypatch, capsys):
    monkeypatch.setattr(
        check_published, "served_size",
        lambda url, attempts=4: {"outcome": "ok", "size": 7},
    )
    wrong, unreachable = check_published.check_sizes(
        {f"{layout.published_root()}/standalone/t/x.pmtiles": 7}
    )
    assert (wrong, unreachable) == ([], [])
    assert "size            7 ok" in capsys.readouterr().out


def test_a_host_that_cannot_be_reached_is_not_a_failure(monkeypatch):
    monkeypatch.setattr(
        check_published, "served_size",
        lambda url, attempts=4: {"outcome": "unreachable", "detail": "timeout"},
    )
    wrong, unreachable = check_published.check_sizes({"https://elsewhere.example/a": 1})
    assert wrong == []
    assert unreachable == ["https://elsewhere.example/a: timeout"]


def test_a_head_with_no_content_length_is_a_wrong_answer(monkeypatch):
    monkeypatch.setattr(
        check_published, "served_size",
        lambda url, attempts=4: {"outcome": "wrong", "detail": "HEAD returned no Content-Length"},
    )
    wrong, _ = check_published.check_sizes({"https://elsewhere.example/a": 1})
    assert wrong == ["https://elsewhere.example/a: HEAD returned no Content-Length"]
