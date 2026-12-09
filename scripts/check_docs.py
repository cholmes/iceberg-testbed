#!/usr/bin/env python3
"""Run every example the generated documents carry, against the published data.

The catalog grader harvests the fenced code blocks out of each README.md and
AGENTS.md, runs them, and compares what they return with the result stated
beside them. This script is the same check, run here first: a stated result
that the query does not return is a published false claim.

It runs each block the way the grader does: a fresh DuckDB connection, every
statement of the block in order, the last statement's rows. So a block has to
carry its own `INSTALL`, `LOAD` and `ATTACH`.

    # measure every example and record what it returned
    uv run --no-project --with pyyaml --with "duckdb==2.0.1" \\
        python scripts/check_docs.py --record

    # check that every recorded result still holds
    uv run --no-project --with pyyaml --with "duckdb==2.0.1" \\
        python scripts/check_docs.py

`--record` writes `scripts/docs/results.json`, which `documents.py` reads to
write the stated result into each document. An entry whose result has not
changed keeps the date it was first measured.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import columns as column_docs  # noqa: E402
import documents  # noqa: E402
import layout  # noqa: E402

#: The grader fetches at most five rows of a result, so an example that
#: returns more cannot state how many it returned. Every example keeps
#: itself to five.
MAX_ROWS = 5


def show(value) -> str:
    """The grader's own rendering of one value."""
    if isinstance(value, (bytes, bytearray)):
        return f"<binary {len(value)} bytes>"
    text = str(value)
    return text if len(text) <= 200 else text[:200] + "..."


def run_sql(sql: str, max_rows: int = MAX_ROWS) -> dict:
    """One block, run as the grader runs it."""
    import duckdb

    out: dict = {"ok": False}
    started = time.time()
    try:
        con = duckdb.connect()
        result = None
        for statement in con.extract_statements(sql):
            result = con.execute(statement.query)
        if result is not None and result.description:
            out["columns"] = [d[0] for d in result.description]
            out["rows"] = [[show(v) for v in row] for row in result.fetchmany(max_rows + 1)]
        out["ok"] = True
    except Exception as exc:  # noqa: BLE001 - the grader reports the same way
        out["error"] = f"{type(exc).__name__}: {exc}"[:600]
    out["seconds"] = round(time.time() - started, 2)
    out["duckdb"] = duckdb.__version__
    return out


def stated_line(columns: list[str], rows: list[list[str]]) -> str:
    """The sentence a document puts after the fence, from what ran.

    Measured, never typed: this is the only place a result is turned into
    prose, and `documents.py` copies it verbatim.
    """
    if not rows:
        return "Returns no rows."
    if len(rows) == 1 and len(columns) == 1:
        return f"Returns {rows[0][0]}."
    first = ", ".join(f"{c} = {v}" for c, v in zip(columns, rows[0]))
    count = f"{len(rows)} row" + ("s" if len(rows) != 1 else "")
    return f"Returns {count}; the first is {first}."


def check(record: bool, only: str | None = None) -> int:
    results = json.loads(documents.RESULTS_PATH.read_text()) if documents.RESULTS_PATH.exists() else {}
    today = datetime.date.today().isoformat()
    failures = 0
    checked = 0
    for example in documents.all_examples():
        if only and only not in example.key:
            continue
        if example.lang != documents.SQL:
            continue
        checked += 1
        out = run_sql(example.code)
        if not out["ok"]:
            print(f"FAIL {example.key}: {out.get('error')}")
            failures += 1
            continue
        rows = out.get("rows", [])
        if len(rows) > MAX_ROWS:
            print(f"FAIL {example.key}: returns more than {MAX_ROWS} rows; add a LIMIT")
            failures += 1
            continue
        line = stated_line(out.get("columns", []), rows)
        previous = results.get(example.key)
        if record:
            results[example.key] = {
                "stated": line,
                "columns": out.get("columns", []),
                "rows": rows,
                "seconds": out["seconds"],
                "duckdb": out["duckdb"],
                "measured": previous["measured"] if previous and previous.get("stated") == line else today,
            }
            print(f"ok   {example.key} ({out['seconds']}s) {line}")
        elif previous is None:
            print(f"FAIL {example.key}: no recorded result")
            failures += 1
        elif previous["stated"] != line:
            print(f"FAIL {example.key}\n  stated:   {previous['stated']}\n  returned: {line}")
            failures += 1
        else:
            print(f"ok   {example.key} ({out['seconds']}s)")
    if record:
        documents.RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        documents.RESULTS_PATH.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
        print(f"recorded {len(results)} results in {documents.RESULTS_PATH.relative_to(layout.REPO)}")
    print(f"{checked} examples, {failures} failed")
    return 1 if failures else 0


CLAIM_RE = re.compile(r"<!--\s*claim-check:(.*?)-->", re.S)
SELECT_RE = re.compile(r"\b(SELECT|WITH)\b", re.IGNORECASE)


def check_claims(only: str | None = None) -> int:
    """Run the claim checks in the generated documents; rows disprove a claim."""
    failures = 0
    checked = 0
    for published in layout.document_paths():
        path = layout.REPO / layout.document_source(published)
        if not path.exists():
            continue
        if only and only not in published:
            continue
        for body in CLAIM_RE.findall(path.read_text()):
            match = SELECT_RE.search(body)
            if not match:
                continue
            checked += 1
            about = " ".join(body[: match.start()].split())
            out = run_sql(body[match.start():], max_rows=5)
            if not out["ok"]:
                print(f"FAIL {published}: {out.get('error')}")
                failures += 1
            elif out.get("rows"):
                print(f"FAIL {published}: {about}\n  disproved by {len(out['rows'])} row(s): {out['rows'][0]}")
                failures += 1
            else:
                print(f"ok   {published}: {about}")
    print(f"{checked} claim checks, {failures} failed")
    return 1 if failures else 0


# ------------------------------------------------------- the narrative lint
#
# The grader caps the grade at D on two claims the data contradicts, and
# reports even a correct hand-written count as drift-prone. Both come in
# through the same door: a figure or a comparison typed into authored prose.
# This lint closes it, offline, in the pull-request check.

#: Where the reviewed exceptions live.
ALLOW_PATH = documents.DOCS_DIR / "allow.json"

#: The authored keys whose value is prose a reader acts on. `claims` and the
#: example bodies are excluded: a claim is the binding, and an example's SQL
#: is measured by `check()` above. An example's `intro` and `title` are prose
#: and are linted.
PROSE_KEYS = {
    "lede", "licence_note", "world", "creator", "vintage", "conversion",
    "schema_note", "limitations", "suggested_uses", "inappropriate_uses",
    "accuracy", "biases", "agents_lede", "quirks", "notes", "readme_notes",
}

#: Comparisons and absolutes that only a count can support. `only`, `most`
#: and `least` are watched in their comparative form alone: "only one row"
#: and "the most common tag" are a claim and an adverb, and flagging every
#: adverb would make the lint noise rather than a gate.
SUPERLATIVE_RE = re.compile(
    r"\b(smallest|largest|biggest|narrowest|widest|fewest|cheapest|longest|shortest|"
    r"highest|lowest|densest|sparsest|exactly|always|never|uniquely|"
    r"all but|none of|no other|the only|the most|the least)\b",
    re.I,
)

#: Digit shapes that are not a measured fact about this data, so they need no
#: binding and no allow entry: a measured token, anything inside backticks (an
#: identifier, a code, a literal, a column or table name), a calendar year or
#: year range, a software or format version, a CRS code, a zoom level, a
#: watershed or admin level name, a datum, and a dimension count.
EXEMPT = (
    r"\{[a-z0-9_]+\}",
    r"`[^`]*`",
    r"\b(?:19|20)\d{2}\b",
    r"\bv?\d+\.\d+(?:\.\d+)*\b",
    r"\bEPSG:\d+\b",
    r"\bCRS\d+\b",
    r"\b(?:format version|version|v)\s*\d+\b",
    r"\bzoom\s*\d+(?:\s*(?:to|and|-)\s*\d+)?\b",
    r"\b(?:HU|hu|ADM|adm)-?\s?\d+\b",
    r"\b(?:NAD|WGS)\s?\d+\b",
    r"\bISO\s?\d+(?:-\d+)?\b",
    r"\b\dD\b",
)
EXEMPT_RE = re.compile("|".join(EXEMPT))

#: The digit shapes that are a measurement of this data rather than a fact
#: about its shape. A figure in the thousands, a percentage, a byte size or a
#: timing drifts the moment the data is rebuilt, and a grader reads every one
#: of them as a claim to check. Small bare integers are left alone on purpose:
#: "three regions", "six WBD levels", "eight columns" describe the catalog's
#: own structure, they are visible in the generated schema table beside the
#: prose, and gating them would make this check noise instead of a gate.
MEASURED = (
    r"\b\d{1,3}(?:,\d{3})+\b",
    r"\b\d{4,}\b",
    r"\b\d+(?:\.\d+)?\s*(?:%|percent)",
    r"\b\d+(?:\.\d+)?\s*(?:[kKMGT]B|bytes|kilobytes|megabytes|gigabytes)\b",
    # `31 second-level units` is a count of units, not a timing.
    r"\b\d+(?:\.\d+)?\s*(?:seconds?|minutes?|hours?|ms)\b(?!-)",
)
DIGIT_RE = re.compile("|".join(MEASURED))


def lint_sources() -> list[str]:
    """Every file the lint reads, as absolute paths."""
    paths = [str(p) for p in sorted(documents.DOCS_DIR.glob("*.yaml"))]
    paths.append(str(layout.REPO / "scripts" / "columns.json"))
    return paths


def blank(match: re.Match) -> str:
    """Replace with spaces, same length, so offsets survive the masking."""
    return " " * len(match.group(0))


def mask(text: str, allowed: list[dict], file: str) -> str:
    """The text with everything that needs no binding blanked out.

    Masking happens before the text is cut into sentences, because a version
    number and an abbreviation both end in a full stop and a sentence split
    would cut `2.0.1` and `17 U.S.C. 105` in half.
    """
    for entry in allowed:
        if entry.get("file") in (None, file):
            for phrase in entry_phrases(entry):
                if phrase in text:
                    text = text.replace(phrase, " " * len(phrase))
    return EXEMPT_RE.sub(blank, text)


def entry_phrases(entry: dict) -> list[str]:
    """The phrases one allow entry covers.

    One reason can cover several figures of one file: the audit that measured
    them measured them together, and a reason repeated 40 times is not a
    reason anybody reads. Every phrase is still listed, so a figure nobody
    audited is not cleared by the entry beside it.
    """
    if entry.get("phrases"):
        return list(entry["phrases"])
    return [entry["phrase"]] if entry.get("phrase") else []


def sentence_at(text: str, position: int) -> str:
    """The sentence of ``text`` that holds ``position``, for the message."""
    start = max(
        (m.end() for m in re.finditer(r"(?<=[.!?])\s+", text) if m.end() <= position),
        default=0,
    )
    end = next((m.start() for m in re.finditer(r"(?<=[.!?])\s+", text) if m.start() > position), len(text))
    return " ".join(text[start:end].split())


def lint_text(
    file: str,
    key: str,
    text: str,
    *,
    allowed: list[dict],
    claims: list[str],
    sources: list[str],
) -> list[dict]:
    """Every uncovered figure and comparison in one authored string.

    `claims` and `sources` are the level's own, and are what an allow entry
    cites; they are not themselves a licence, so a sentence is only cleared
    by an entry that names it.
    """
    one_line = " ".join(str(text).split())
    masked = mask(one_line, allowed, file)
    out = []
    seen = set()
    for kind, pattern in (("number", DIGIT_RE), ("superlative", SUPERLATIVE_RE)):
        for match in pattern.finditer(masked):
            sentence = sentence_at(one_line, match.start())
            if (kind, sentence) in seen:  # one report per sentence per kind
                continue
            seen.add((kind, sentence))
            out.append({
                "file": file, "key": key, "kind": kind,
                "found": match.group(0), "sentence": sentence,
            })
    return out


def lint_allow_entries(
    allowed: list[dict],
    claims: dict[str, list[str]],
    sources: dict[str, list[str]],
) -> list[dict]:
    """Each exception has to carry a reason and make good on what it cites.

    `covered_by` is one of `claim:<text>`, which has to match the `about` of
    a claim check in the same file; `source:<url>`, which has to be a source
    that file lists; or `reviewed:<why>`, the reviewed judgement that the
    figure is not a fact about this data that can drift.
    """
    out = []
    for entry in allowed:
        where = entry.get("file")
        phrases = entry_phrases(entry)
        phrase = phrases[0] if phrases else None
        problem = None
        if not phrases:
            problem = "no phrase"
        elif not (entry.get("why") or "").strip():
            problem = "no reason"
        elif not (entry.get("covered_by") or "").strip():
            problem = "no covered_by"
        else:
            kind, _, reference = entry["covered_by"].partition(":")
            reference = reference.strip()
            if kind == "claim":
                pool = claims.get(where, []) if where else [c for v in claims.values() for c in v]
                if not any(reference and reference in about for about in pool):
                    problem = f"covered_by names no claim check: {reference!r}"
            elif kind == "source":
                pool = sources.get(where, []) if where else [s for v in sources.values() for s in v]
                if reference not in pool:
                    problem = f"covered_by names no source of this file: {reference!r}"
            elif kind == "reviewed":
                if not reference:
                    problem = "reviewed: with no judgement after it"
            else:
                problem = f"covered_by kind {kind!r} is not claim, source or reviewed"
        if problem:
            out.append({
                "file": where or "*", "key": "allow.json", "kind": "bad-allow-entry",
                "found": phrase or "", "sentence": problem,
            })
    return out


def authored_strings(doc: dict) -> list[tuple[str, str]]:
    """``(key path, string)`` for the prose of one authored file."""
    out: list[tuple[str, str]] = []

    def walk(node, path: str):
        if isinstance(node, str):
            out.append((path, node))
        elif isinstance(node, list):
            for i, value in enumerate(node):
                walk(value, f"{path}[{i}]")
        elif isinstance(node, dict):
            for k, value in node.items():
                walk(value, f"{path}.{k}" if path else k)

    for key, value in doc.items():
        if key in PROSE_KEYS:
            walk(value, key)
        elif key in ("quickstart", "recipes"):
            for i, item in enumerate(value or []):
                for field in ("title", "intro"):
                    if item.get(field):
                        out.append((f"{key}[{i}].{field}", item[field]))
    return out


def lint_narrative() -> list[dict]:
    """Every uncovered figure and comparison in every authored input."""
    import yaml

    allowed = json.loads(ALLOW_PATH.read_text()) if ALLOW_PATH.exists() else []
    docs, claims, sources = {}, {}, {}
    for path in sorted(documents.DOCS_DIR.glob("*.yaml")):
        doc = yaml.safe_load(path.read_text()) or {}
        docs[path.name] = doc
        claims[path.name] = [" ".join(c["about"].split()) for c in doc.get("claims", []) or []]
        sources[path.name] = [s["url"] for s in doc.get("sources", []) or []]

    problems = lint_allow_entries(allowed, claims, sources)
    used: set[tuple[int, str]] = set()

    def scan(file: str, key: str, text: str) -> None:
        problems.extend(
            lint_text(
                file, key, text,
                allowed=allowed,
                claims=claims.get(file, []),
                sources=sources.get(file, []),
            )
        )
        one_line = " ".join(str(text).split())
        for i, entry in enumerate(allowed):
            if entry.get("file") in (None, file):
                for phrase in entry_phrases(entry):
                    if phrase in one_line:
                        used.add((i, phrase))

    for name, doc in docs.items():
        for key, text in authored_strings(doc):
            scan(name, key, text)

    # Column descriptions are narrative too: one of the seven contradicted
    # claims was in one, and the grader reads them as prose.
    for table in layout.table_names():
        for column in column_docs.table(table):
            text = column_docs.description(table, column)
            if text:
                scan("columns.json", f"{table}.{column}", text)

    for i, entry in enumerate(allowed):
        for phrase in entry_phrases(entry):
            if (i, phrase) not in used:
                problems.append({
                    "file": entry.get("file") or "*", "key": "allow.json",
                    "kind": "unused-allow-entry", "found": phrase,
                    "sentence": "no authored string holds this phrase any more",
                })
    return problems


def lint_report(problems: list[dict]) -> list[str]:
    return [
        f"{p['file']} {p['key']}: {p['kind']} {p['found']!r}\n    {p['sentence']}"
        for p in problems
    ]


def lint(argv_only: str | None = None) -> int:
    problems = lint_narrative()
    if argv_only:
        problems = [p for p in problems if argv_only in p["file"]]
    for line in lint_report(problems):
        print("FAIL " + line)
    print(f"{len(problems)} uncovered figures or comparisons in the authored narrative")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--record", action="store_true", help="write what each example returned")
    ap.add_argument("--claims", action="store_true", help="run the claim checks instead")
    ap.add_argument("--lint", action="store_true",
                    help="check the authored narrative for uncovered figures; no network")
    ap.add_argument("--only", metavar="TEXT", help="only examples whose key contains TEXT")
    args = ap.parse_args(argv)
    if args.lint:
        return lint(args.only)
    if args.claims:
        return check_claims(args.only)
    return check(args.record, args.only)


if __name__ == "__main__":
    raise SystemExit(main())
