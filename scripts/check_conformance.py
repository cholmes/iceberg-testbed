#!/usr/bin/env python3
"""Run rashid on the staged published tree and compare it with the baseline.

A catalog that carries known, reviewed findings cannot use "rashid passed" as
its gate: the gate would be red from the first run and nobody would read it
again. So the gate is "nothing new". `scripts/conformance-baseline.json` lists
every finding this catalog knowingly carries with the reason it is accepted,
and this script fails only on a finding that file does not account for:

* a rule the baseline does not list at all,
* a listed rule whose count has risen,
* a listed rule whose severity has risen.

A count that has FALLEN is not a failure. It is reported as a baseline to
lower, so fixing a finding never requires editing the check in the same
change -- which matters for the two missing thumbnails, which are being fixed
separately.

The rashid version and the profile it applies are pinned in the baseline and
checked here. Without that, an upgraded validator could change what the
recorded counts mean and the comparison would quietly stop comparing.

    uv run --no-project --with pyyaml python scripts/check_conformance.py

Pass `--report PATH` to compare a rashid JSON report that already exists
instead of running the validator.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import stage_published  # noqa: E402

BASELINE_PATH = Path(__file__).resolve().parent / "conformance-baseline.json"

#: Severities in the order rashid escalates them.
SEVERITY_ORDER = ("info", "warning", "error")

VERSION_RE = re.compile(r"version\s+(\d+\.\d+\.\d+)")


def read_baseline(path: Path | None = None) -> dict:
    return json.loads((path or BASELINE_PATH).read_text())


def resolve_rashid(baseline: dict, exe: str | None = None) -> str:
    """The pinned validator's path, or an error naming what was found instead.

    Worth the extra process: more than one rashid can be installed on a
    machine, and the one PATH resolves first is not always the pinned one. An
    old rashid writes a report with no ``validator`` block at all, so without
    this check the comparison would fail with a confusing complaint about a
    version of ``None`` rather than naming the binary that ran.
    """
    pinned = baseline["rashid"]["version"]
    found = exe or shutil.which("rashid")
    if found is None:
        raise SystemExit(
            "rashid is not on PATH. Install the pinned version:\n"
            f"  uv tool install 'rashid=={pinned}'"
        )
    out = subprocess.run([found, "--version"], capture_output=True, text=True)
    match = VERSION_RE.search(out.stdout)
    if match is None:
        raise SystemExit(f"{found} --version said {out.stdout.strip()[:200]!r}")
    if match.group(1) != pinned:
        raise SystemExit(
            f"{found} is rashid {match.group(1)}, and this check is pinned to "
            f"{pinned}. Another rashid may be earlier on PATH; pass --rashid "
            f"PATH, or install the pinned one:\n"
            f"  uv tool install 'rashid=={pinned}'"
        )
    return found


def run_rashid(stage: Path, baseline: dict, exe: str | None = None) -> dict:
    """The validator's JSON report for the staged tree.

    rashid exits non-zero whenever it reports an error, which this catalog
    always does, so the exit status says nothing here and the report is what
    is read. A run that produced no parsable report is a different thing and
    does fail.
    """
    cmd = [resolve_rashid(baseline, exe), "check", str(stage), *baseline["rashid"]["arguments"]]
    out = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError as exc:
        raise SystemExit(
            f"rashid wrote no JSON report ({exc}).\n"
            f"  command: {' '.join(cmd)}\n"
            f"  stderr: {out.stderr.strip()[:800]}"
        ) from exc


def compare(report: dict, baseline: dict) -> tuple[list[str], list[str]]:
    """``(failures, notes)``: what is new, and what has improved."""
    failures: list[str] = []
    notes: list[str] = []

    pinned = baseline["rashid"]
    got = report.get("validator", {})
    for key in ("version", "applied_profile"):
        if got.get(key) != pinned[key]:
            failures.append(
                f"rashid {key} is {got.get(key)!r}, and the baseline was measured "
                f"with {pinned[key]!r}. Re-measure the baseline deliberately, or "
                f"pin the validator back; the recorded counts do not carry over "
                f"to a different validator on their own."
            )

    accepted = {entry["rule_id"]: entry for entry in baseline["accepted"]}
    findings: dict[str, list[dict]] = {}
    for finding in report.get("findings", []):
        findings.setdefault(finding["rule_id"], []).append(finding)

    seen = set()
    for rule in report.get("summary", {}).get("by_rule", []):
        rule_id, count, severity = rule["rule_id"], rule["count"], rule["severity"]
        seen.add(rule_id)
        known = accepted.get(rule_id)
        if known is None:
            failures.append(
                f"{rule_id} ({severity}) is new: {count} finding(s). "
                f"{rule.get('description', '')}".rstrip()
            )
            failures += [
                f"    {f.get('path', '?')}: {f.get('message', '')[:200]}"
                for f in findings.get(rule_id, [])[:5]
            ]
        elif count > known["count"]:
            failures.append(
                f"{rule_id} ({severity}) rose from {known['count']} to {count}. "
                f"The baseline accepts {known['count']}; the {count - known['count']} "
                f"beyond that are not accounted for."
            )
            failures += [
                f"    {f.get('path', '?')}: {f.get('message', '')[:200]}"
                for f in findings.get(rule_id, [])[:5]
            ]
        elif SEVERITY_ORDER.index(severity) > SEVERITY_ORDER.index(known["severity"]):
            failures.append(
                f"{rule_id} is now {severity}, and the baseline accepted it as "
                f"{known['severity']}."
            )
        elif count < known["count"]:
            notes.append(
                f"{rule_id} fell from {known['count']} to {count}. Lower the count "
                f"in {BASELINE_PATH.name} to keep the rest of this rule checked."
            )

    for rule_id in accepted:
        if rule_id not in seen:
            notes.append(
                f"{rule_id} no longer appears. Remove it from {BASELINE_PATH.name}."
            )
    return failures, notes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", metavar="DIR", help="stage here instead of a temporary directory")
    ap.add_argument("--report", metavar="PATH", help="compare this rashid JSON instead of running it")
    ap.add_argument("--json", metavar="PATH", help="also write the rashid report here")
    ap.add_argument("--rashid", metavar="PATH", help="the validator to run, when PATH finds another")
    args = ap.parse_args(argv)

    baseline = read_baseline()
    if args.report:
        report = json.loads(Path(args.report).read_text())
    else:
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(args.stage) if args.stage else Path(tmp) / "staged"
            staged = stage_published.stage(stage)
            print(f"staged {len(staged)} files from the committed tree")
            report = run_rashid(stage, baseline, args.rashid)
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n")

    severity = report.get("summary", {}).get("by_severity", {})
    print(
        f"rashid {report.get('validator', {}).get('version')} "
        f"profile {report.get('validator', {}).get('applied_profile')}: "
        f"{report.get('files_checked')} files, "
        f"{severity.get('error', 0)} error / {severity.get('warning', 0)} warning / "
        f"{severity.get('info', 0)} info"
    )
    for rule in report.get("summary", {}).get("by_rule", []):
        print(f"  {rule['rule_id']:14s} {rule['severity']:8s} {rule['count']:4d}")

    failures, notes = compare(report, baseline)
    for note in notes:
        print(f"note: {note}")
    if not failures:
        print("no finding this catalog has not already accounted for")
        return 0
    print(f"\n{len(failures)} line(s) of findings the baseline does not account for:")
    for line in failures:
        print(f"  {line}")
    print(
        f"\nFix the catalog, or -- only if the rule genuinely does not apply to it --"
        f" record the finding in scripts/{BASELINE_PATH.name} with the reason."
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
