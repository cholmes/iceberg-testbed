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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--record", action="store_true", help="write what each example returned")
    ap.add_argument("--claims", action="store_true", help="run the claim checks instead")
    ap.add_argument("--only", metavar="TEXT", help="only examples whose key contains TEXT")
    args = ap.parse_args(argv)
    if args.claims:
        return check_claims(args.only)
    return check(args.record, args.only)


if __name__ == "__main__":
    raise SystemExit(main())
