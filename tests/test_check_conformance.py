"""Tests for the baseline comparison that gates a pull request.

The comparison is a pure function of a rashid report and the baseline, so
these need neither the validator nor the network.
"""

from __future__ import annotations

import json

import pytest

import check_conformance


def report(by_rule, findings=(), version="0.4.0", profile="v0.3.0"):
    """A rashid report with just the fields the comparison reads."""
    by_severity: dict[str, int] = {}
    for rule in by_rule:
        by_severity[rule["severity"]] = by_severity.get(rule["severity"], 0) + rule["count"]
    return {
        "validator": {"version": version, "applied_profile": profile},
        "files_checked": 31,
        "summary": {"by_severity": by_severity, "by_rule": list(by_rule)},
        "findings": list(findings),
    }


def baseline(accepted, version="0.4.0", profile="v0.3.0"):
    return {
        "rashid": {"version": version, "applied_profile": profile, "arguments": ["--json"]},
        "accepted": list(accepted),
    }


ACCEPTED = [
    {"rule_id": "PTL-AST-009", "severity": "error", "count": 24, "reason": "Iceberg, not GeoParquet"},
    {"rule_id": "PTL-VIZ-001", "severity": "error", "count": 2, "reason": "two thumbnails pending"},
]


def test_the_committed_baseline_matches_the_catalog_as_it_stands():
    # The baseline is reviewed prose plus counts; if it drifts from the real
    # rashid run the gate stops meaning anything. The counts here are the
    # ones the staged tree produced when the baseline was measured.
    data = check_conformance.read_baseline()
    assert data["rashid"]["version"] == "0.4.0"
    assert data["rashid"]["applied_profile"] == "v0.3.0"
    counts = {e["rule_id"]: e["count"] for e in data["accepted"]}
    assert counts == {
        "PTL-AST-009": 24,
        "PTL-VIZ-001": 2,
        "PTL-AST-003": 8,
        "PTL-PRO-002": 15,
        "PTL-EXT-002": 1,
    }


def test_every_accepted_finding_carries_a_reason():
    # A waiver with no reason is a waiver nobody can review later.
    for entry in check_conformance.read_baseline()["accepted"]:
        assert entry["reason"].strip(), entry["rule_id"]
        assert len(entry["reason"]) > 40, entry["rule_id"]


def test_the_baseline_itself_is_the_arguments_the_check_runs():
    args = check_conformance.read_baseline()["rashid"]["arguments"]
    assert "--no-data" in args and "--no-live" in args


def test_the_known_waivers_alone_pass():
    failures, notes = check_conformance.compare(
        report([
            {"rule_id": "PTL-AST-009", "severity": "error", "count": 24},
            {"rule_id": "PTL-VIZ-001", "severity": "error", "count": 2},
        ]),
        baseline(ACCEPTED),
    )
    assert failures == []
    assert notes == []


def test_a_rule_the_baseline_does_not_list_fails_and_names_the_paths():
    failures, _ = check_conformance.compare(
        report(
            [{"rule_id": "PTL-FIL-001", "severity": "error", "count": 2, "description": "missing README"}],
            findings=[
                {"rule_id": "PTL-FIL-001", "path": "standalone/a", "message": "no README.md"},
                {"rule_id": "PTL-FIL-001", "path": "standalone/b", "message": "no README.md"},
            ],
        ),
        baseline(ACCEPTED),
    )
    assert any("PTL-FIL-001" in f and "new" in f for f in failures)
    assert any("standalone/a" in f for f in failures)
    assert any("standalone/b" in f for f in failures)


def test_a_known_rule_whose_count_rises_fails_and_says_by_how_much():
    failures, _ = check_conformance.compare(
        report([{"rule_id": "PTL-VIZ-001", "severity": "error", "count": 5}]),
        baseline(ACCEPTED),
    )
    assert len(failures) >= 1
    assert "rose from 2 to 5" in failures[0]


def test_a_known_rule_whose_count_falls_to_zero_passes_and_asks_for_a_lower_baseline():
    # The two missing thumbnails are being fixed in a separate change. That
    # change must not have to edit this check to stay green.
    failures, notes = check_conformance.compare(
        report([{"rule_id": "PTL-AST-009", "severity": "error", "count": 24}]),
        baseline(ACCEPTED),
    )
    assert failures == []
    assert any("PTL-VIZ-001" in n and "Remove it" in n for n in notes)


def test_a_known_rule_whose_count_merely_falls_passes_and_asks_for_a_lower_baseline():
    failures, notes = check_conformance.compare(
        report([
            {"rule_id": "PTL-AST-009", "severity": "error", "count": 24},
            {"rule_id": "PTL-VIZ-001", "severity": "error", "count": 1},
        ]),
        baseline(ACCEPTED),
    )
    assert failures == []
    assert any("fell from 2 to 1" in n for n in notes)


def test_a_waived_warning_promoted_to_an_error_fails():
    failures, _ = check_conformance.compare(
        report([{"rule_id": "PTL-AST-003", "severity": "error", "count": 8}]),
        baseline([{"rule_id": "PTL-AST-003", "severity": "warning", "count": 8, "reason": "x"}]),
    )
    assert any("now error" in f for f in failures)


def test_a_different_validator_version_fails_rather_than_comparing_anyway():
    failures, _ = check_conformance.compare(
        report([], version="0.5.0"), baseline(ACCEPTED)
    )
    assert any("version" in f and "0.5.0" in f for f in failures)


def test_a_different_applied_profile_fails():
    failures, _ = check_conformance.compare(
        report([], profile="v0.2.0"), baseline(ACCEPTED)
    )
    assert any("applied_profile" in f for f in failures)


def test_the_script_exits_zero_on_the_baseline_report_and_one_on_a_new_finding(tmp_path, capsys):
    path = tmp_path / "r.json"
    accepted = check_conformance.read_baseline()["accepted"]
    path.write_text(json.dumps(report(
        [{"rule_id": e["rule_id"], "severity": e["severity"], "count": e["count"]} for e in accepted]
    )))
    assert check_conformance.main(["--report", str(path)]) == 0
    assert "no finding this catalog has not already accounted for" in capsys.readouterr().out

    path.write_text(json.dumps(report([{"rule_id": "PTL-NEW-001", "severity": "error", "count": 1}])))
    assert check_conformance.main(["--report", str(path)]) == 1
    assert "PTL-NEW-001" in capsys.readouterr().out


def fake_run(monkeypatch, version_stdout, check_stdout="", check_stderr=""):
    """Answer `rashid --version` and then `rashid check` with fixed output."""

    class Out:
        def __init__(self, stdout, stderr=""):
            self.stdout, self.stderr = stdout, stderr

    def run(cmd, *a, **k):
        return Out(version_stdout) if "--version" in cmd else Out(check_stdout, check_stderr)

    monkeypatch.setattr(check_conformance.subprocess, "run", run)


def test_a_report_that_is_not_json_fails_with_the_command_and_the_stderr(monkeypatch, tmp_path):
    fake_run(monkeypatch, "rashid, version 0.4.0", "Traceback: boom", "rashid: no such option")
    with pytest.raises(SystemExit, match="no such option"):
        check_conformance.run_rashid(
            tmp_path, check_conformance.read_baseline(), "/usr/bin/rashid"
        )


def test_a_missing_validator_says_how_to_install_the_pinned_one(monkeypatch):
    monkeypatch.setattr(check_conformance.shutil, "which", lambda name: None)
    with pytest.raises(SystemExit, match="rashid==0.4.0"):
        check_conformance.resolve_rashid(check_conformance.read_baseline())


def test_a_rashid_of_the_wrong_version_fails_and_names_the_binary(monkeypatch):
    # More than one rashid can be installed, and the first on PATH is not
    # always the pinned one. An old rashid writes a report with no validator
    # block, so this has to be caught by name rather than by a null version.
    fake_run(monkeypatch, "rashid, version 0.1.6")
    with pytest.raises(SystemExit, match=r"/opt/old/rashid is rashid 0\.1\.6"):
        check_conformance.resolve_rashid(check_conformance.read_baseline(), "/opt/old/rashid")


def test_the_pinned_rashid_resolves_to_the_path_it_was_given(monkeypatch):
    fake_run(monkeypatch, "rashid, version 0.4.0\nPortolan profiles: v0.3.0")
    assert check_conformance.resolve_rashid(
        check_conformance.read_baseline(), "/opt/good/rashid"
    ) == "/opt/good/rashid"
