#!/usr/bin/env python3
"""The one module that knows what each column of each table means.

Reads ``scripts/columns.json``: one entry per collection, one entry per
column, each carrying the description, the publisher's page it was read
from, the section of that page, the code meanings where the publisher
publishes a code list, and an ``unverified`` flag for a column no source
opened actually defines.

``scripts/columns.json`` is the generator input. It was merged from the two
column-research passes (the hydrography pass read the NHDPlus HR User's
Guide, the NHD and WBD data dictionaries and USGS TM 11-A3; the standalone
pass read each source catalog's own ``table:columns`` and ``AGENTS.md``) and
every entry carries the URL it came from, so nothing here is a meaning from
memory.

Pure stdlib: ``build_catalog.py`` and ``documents.py`` both import it.

    python scripts/columns.py --undescribed
    python scripts/columns.py --unverified
"""

from __future__ import annotations

import argparse
import json
from functools import cache
from pathlib import Path

import layout

_PATH = layout.REPO / "scripts" / "columns.json"


@cache
def _load(path: Path) -> dict:
    return json.loads(path.read_text())


def catalog(path: Path | None = None) -> dict:
    """Parsed ``scripts/columns.json``, cached by path."""
    return _load(path or _PATH)


def table(name: str, doc: dict | None = None) -> dict[str, dict]:
    """``{column: entry}`` for one collection; ``SystemExit`` if it has none."""
    doc = doc if doc is not None else catalog()
    if name not in doc:
        raise SystemExit(f"no column descriptions for {name!r}: add them to scripts/columns.json")
    return doc[name]["columns"]


def entry(name: str, column: str, doc: dict | None = None) -> dict | None:
    return table(name, doc).get(column)


def description(name: str, column: str, doc: dict | None = None) -> str | None:
    """The description to publish, with the gap stated where there is one.

    An entry marked ``unverified`` is a reading nobody's documentation
    confirms, so the published description says that in plain words rather
    than presenting the reading as a definition.
    """
    found = entry(name, column, doc)
    if found is None:
        return None
    text = found["description"].strip()
    if found.get("unverified"):
        note = (found.get("note") or "").strip()
        gap = note or "No source opened for this column defines it."
        text = f"{text} Not confirmed: {gap}"
    return text


def codes(name: str, column: str, doc: dict | None = None) -> dict:
    """``{value: meaning}`` where the publisher publishes a code list."""
    found = entry(name, column, doc)
    return (found or {}).get("codes") or {}


#: ``source`` for a column whose meaning comes from the data rather than from
#: a page: the entry then carries ``source_query``, the query that shows it.
MEASURED = "measured"


def source(name: str, column: str, doc: dict | None = None) -> tuple[str | None, str | None]:
    """``(source, section)``: the publisher's page, or ``MEASURED``."""
    found = entry(name, column, doc) or {}
    return found.get("source"), found.get("source_section")


def source_query(name: str, column: str, doc: dict | None = None) -> str | None:
    """The query behind a ``MEASURED`` description, where there is one."""
    return (entry(name, column, doc) or {}).get("source_query")


def units(name: str, column: str, doc: dict | None = None) -> str | None:
    return (entry(name, column, doc) or {}).get("units")


def is_unverified(name: str, column: str, doc: dict | None = None) -> bool:
    return bool((entry(name, column, doc) or {}).get("unverified"))


def sources_of(name: str, doc: dict | None = None) -> list[str]:
    """Every distinct source URL the collection's columns cite, in first-seen order."""
    seen: list[str] = []
    for found in table(name, doc).values():
        url = found.get("source")
        if url and url not in seen:
            seen.append(url)
    return seen


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--undescribed", action="store_true",
                    help="print every collection column with no entry here")
    ap.add_argument("--unverified", action="store_true",
                    help="print every column published as a stated gap")
    args = ap.parse_args()
    doc = catalog()
    if args.undescribed:
        for name in layout.table_names():
            described = table(name, doc)
            collection = json.loads((layout.REPO / layout.collection_path(name)).read_text())
            for column in collection["table:columns"]:
                if column["name"] not in described:
                    print(f"{name}.{column['name']}")
    elif args.unverified:
        for name, body in doc.items():
            for column, found in body["columns"].items():
                if found.get("unverified"):
                    print(f"{name}.{column}")
    else:
        ap.error("pass --undescribed or --unverified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
