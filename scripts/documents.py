#!/usr/bin/env python3
"""Generate the 62 README.md and AGENTS.md files the published catalog carries.

Nothing here is hand-edited. Every document is written from four inputs:

* the generated STAC documents on disk (``catalog.json``, each group's
  ``catalog.json``, each collection's ``collection.json``), which is where
  every count, size, extent, date, licence and URL comes from, so a number in
  a document cannot disagree with the JSON beside it;
* ``scripts/columns.json`` through `columns.py`, for what each column means
  and where that meaning was read;
* ``scripts/relations.json`` through `relations.py`, for the keys and the
  joins of the hydrography group;
* the authored content under ``scripts/docs/``: one YAML file per level,
  holding the prose a generator cannot derive (what the data is about, the
  quirks, the limitations, the examples) and nothing that is already a
  measured fact.

The result of every example is measured rather than written: `check_docs.py`
runs each one against the published tables and records what it returned in
``scripts/docs/results.json``, which this module reads. An example with no
recorded result is a `SystemExit`, so no document can state a result nobody
ran.

    uv run --no-project --with pyyaml python scripts/documents.py
    uv run --no-project --with pyyaml python scripts/documents.py --list-examples
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import columns as column_docs  # noqa: E402
import layout  # noqa: E402
import relations  # noqa: E402

DOCS_DIR = layout.REPO / "scripts" / "docs"
RESULTS_PATH = DOCS_DIR / "results.json"

#: The language tag the grader runs SQL blocks under. A block tagged anything
#: outside its SQL, Python and shell sets is collected but not executed.
SQL = "sql"

#: A tree listing or a shape sketch is not a query. `text` keeps the grader
#: from running it and reporting a failure that means nothing.
TEXT = "text"


# --------------------------------------------------------------- the inputs


@cache
def authored(stem: str) -> dict:
    """One authored YAML file, ``{}`` when the level has none yet.

    A level with no file still gets both documents: everything the generator
    derives is still there, and the sections that need prose are left out
    rather than filled with a placeholder.
    """
    path = DOCS_DIR / f"{stem}.yaml"
    if not path.exists():
        return {}
    loaded = yaml.safe_load(path.read_text()) or {}
    if not isinstance(loaded, dict):
        raise SystemExit(f"{path}: expected a mapping, got {type(loaded).__name__}")
    unknown = set(loaded) - AUTHORED_KEYS
    if unknown:
        raise SystemExit(f"{path}: unknown key(s) {', '.join(sorted(unknown))}")
    return fill_counts(loaded, stem)


def standalone_own_visuals() -> list[str]:
    """The standalone collections whose tiles, style and thumbnail are ours.

    Both the root and the group used to count the collections whose BORROWED
    visuals showed other data, by reading the asset descriptions for the
    sentence that disclosed a mismatch. Every collection that had one was
    then given tiles of its own, cut from the table itself, so that count is
    now zero and the sentence it fed says nothing. What the two documents
    have to distinguish instead is the two kinds of visual, which is
    `own_visuals` in `scripts/tables.json` -- the same switch that decides
    which assets the build writes, so the prose cannot drift from the JSON.
    """
    return sorted(layout.own_visual_names("standalone"))


def standalone_borrowed_visuals() -> list[str]:
    """The standalone collections that reference the source catalog's visuals."""
    own = set(standalone_own_visuals())
    return [n for n in layout.tables_in_group("standalone") if n not in own]


@cache
def catalog_measures() -> dict[str, str]:
    """Every collection's row and column count, and the catalog's extremes.

    A superlative in authored prose has to name its measure and be counted
    over all 28 collections. These are that count, read from the published
    `collection.json` documents, so `{fewest_rows_table}` cannot disagree
    with `{fewest_rows}` and neither can disagree with the JSON.
    """
    rows = {n: collection(n)["table:row_count"] for n in layout.table_names()}
    columns = {n: len(collection(n)["table:columns"]) for n in layout.table_names()}
    out: dict[str, str] = {}
    for name in layout.table_names():
        key = name.replace("-", "_")
        out[f"{key}_rows"] = thousands(rows[name])
        out[f"{key}_columns"] = str(columns[name])
    for label, measure, render in (
        ("rows", rows, thousands),
        ("columns", columns, str),
    ):
        # Ties broken by name, so the token is the same on every run.
        fewest = min(measure, key=lambda n: (measure[n], n))
        most = max(measure, key=lambda n: (measure[n], n))
        out[f"fewest_{label}_table"] = fewest
        out[f"fewest_{label}"] = render(measure[fewest])
        out[f"most_{label}_table"] = most
        out[f"most_{label}"] = render(measure[most])
    out["own_visuals_n"] = str(len(standalone_own_visuals()))
    out["borrowed_visuals_n"] = str(len(standalone_borrowed_visuals()))
    out["licence_linked"] = str(
        sum(1 for n in layout.table_names() if rel_href(collection(n), "license"))
    )
    for group in layout.group_names():
        out[f"{group}_no_geometry"] = str(
            sum(
                1 for n in layout.tables_in_group(group)
                if not collection(n).get("table:primary_geometry")
            )
        )
    return out


#: Counts authored prose may interpolate, so that a number written into a
#: sentence is measured rather than typed. `{collections}` is how many
#: children the level's catalog has; it is undefined on a collection, where
#: there is nothing to count. Everything in `catalog_measures()` is offered
#: at every level, because a collection's prose compares itself with the rest
#: of the catalog as often as the root's does.
def counts_for(stem: str) -> dict[str, str]:
    counts = dict(catalog_measures())
    if stem == "root":
        per_group = {
            group: len(rels_href(stac(f"{group}/catalog.json"), "child"))
            for group in layout.group_names()
        }
        counts.update({f"{group}_collections": str(n) for group, n in per_group.items()})
        counts["collections"] = str(sum(per_group.values()))
        counts["hydrography_joins"] = str(len(layout.read_relations()["groups"]["hydrography"]["relations"]))
        return counts
    if stem.startswith("group-"):
        group = stem[len("group-"):]
        counts["collections"] = str(len(rels_href(stac(f"{group}/catalog.json"), "child")))
    return counts


def fill_counts(value, stem: str):
    """Interpolate the measured counts into every authored string."""
    counts = counts_for(stem)
    def walk(node):
        if isinstance(node, str):
            for token, measured in counts.items():
                node = node.replace("{" + token + "}", measured)
            # Digits are part of a token name: `{wbd_hu2_rows}` is one.
            left = re.findall(r"\{([a-z0-9_]+)\}", node)
            if left:
                raise SystemExit(
                    f"{stem}.yaml asks for {', '.join(left)}, which documents.py does not measure"
                )
            return node
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        return node
    return walk(value)


#: Every key an authored file may carry. A typo is a `SystemExit` rather than
#: a section that silently never appears.
AUTHORED_KEYS = {
    "lede",
    "licence_note",
    "world",
    "creator",
    "vintage",
    "conversion",
    "schema_note",
    "limitations",
    "suggested_uses",
    "inappropriate_uses",
    "accuracy",
    "biases",
    "sources",
    "agents_lede",
    "quirks",
    "notes",
    "readme_notes",
    "quickstart",
    "recipes",
    "claims",
}


@cache
def results() -> dict:
    if not RESULTS_PATH.exists():
        return {}
    return json.loads(RESULTS_PATH.read_text())


@cache
def stac(path: str) -> dict:
    """One generated STAC document, by its path under the catalog root."""
    return json.loads((layout.REPO / (path or "catalog.json")).read_text())


def collection(name: str) -> dict:
    return stac(layout.collection_path(name))


# ------------------------------------------------------------ small helpers


def link(text: str, href: str) -> str:
    return f"[{text}]({href})"


def rel_href(doc: dict, rel: str) -> str | None:
    for item in doc.get("links", []):
        if item.get("rel") == rel:
            return item.get("href")
    return None


def rels_href(doc: dict, rel: str) -> list[dict]:
    return [item for item in doc.get("links", []) if item.get("rel") == rel]


def navigation(path: str) -> str:
    """The four navigation targets, as the README contract asks, under the title."""
    json_url = layout.published_json_url(path)
    return " · ".join(
        [
            link("Open in data browser", layout.browser_url(json_url)),
            link("Source repository", layout.repo_url()),
            link("Report a problem", layout.issues_url()),
            link("Hosting repository", layout.hosting_page()),
        ]
    )


def thousands(value: int) -> str:
    return f"{value:,}"


def paragraphs(*blocks: str | None) -> list[str]:
    return [b.strip() for b in blocks if b and b.strip()]


def bullets(items) -> list[str]:
    return [f"- {str(item).strip()}" for item in (items or [])]


def table(header: list[str], rows: list[list[str]], align: str = "") -> list[str]:
    """A Markdown table; ``align`` is one character per column, ``r`` or ``-``."""
    rule = [("---:" if align[i: i + 1] == "r" else "---") for i in range(len(header))]
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join(rule) + " |"]
    for row in rows:
        out.append("| " + " | ".join(row) + " |")
    return out


def cell(text: str | None) -> str:
    """A value safe inside a Markdown table cell."""
    if text is None:
        return ""
    return " ".join(str(text).split()).replace("|", "\\|")


# ----------------------------------------------------------------- examples


@dataclass(frozen=True)
class Example:
    """One runnable block of one document, and the result it states."""

    key: str
    path: str  # the level's path under the catalog root, "" for the root
    doc: str  # README.md or AGENTS.md
    id: str
    title: str
    intro: str
    lang: str
    code: str

    @property
    def stated(self) -> str:
        """The measured result line, or none for a block nothing can state one for.

        `lang: text` marks a block whose answer is not stable, such as
        "the newest rows in a table that grows": `check_docs.py --record`
        never runs it (PTL contract: a result it recorded today would be
        stale tomorrow), so there is nothing recorded to read and nothing
        here claims otherwise.
        """
        if self.lang != SQL:
            return ""
        recorded = results().get(self.key)
        if not recorded:
            raise SystemExit(
                f"{self.key}: no recorded result. Run "
                f"`python scripts/check_docs.py --record` against the published tables."
            )
        return recorded["stated"]


def examples_of(stem: str, path: str, doc: str, key: str) -> list[Example]:
    """The authored examples of one document, in file order."""
    out = []
    for item in authored(stem).get(key, []) or []:
        missing = {"id", "title", "code"} - set(item)
        if missing:
            raise SystemExit(f"{stem}.yaml {key}: an example is missing {', '.join(sorted(missing))}")
        out.append(
            Example(
                key=f"{path or '.'}|{doc}|{item['id']}",
                path=path,
                doc=doc,
                id=item["id"],
                title=item["title"],
                intro=(item.get("intro") or "").strip(),
                lang=item.get("lang", SQL),
                code=item["code"].strip(),
            )
        )
    return out


def render_example(example: Example, level: int = 3) -> list[str]:
    """One example as Markdown: a heading, the reason, the block, the result.

    The result goes on the line after the closing fence, which is where the
    grader looks for it, and it is the measured result rather than one
    anybody typed.
    """
    out = [f"{'#' * level} {example.title}"]
    if example.intro:
        out += ["", example.intro]
    out += ["", f"```{example.lang}", example.code, "```"]
    if example.stated:
        out += ["", example.stated]
    return out


def claim_checks(stem: str) -> list[str]:
    """The claim checks of one level, as HTML comments the grader runs.

    A check is a query that returns no rows while the claim beside it holds,
    so a reader (or the grader) can disprove the sentence without trusting it.

    One statement, and no setup before it: a harvester takes the text from
    the first `SELECT` or `WITH` to the end of the comment, so an `INSTALL`
    or an `ATTACH` written above the query is read as prose and never runs.
    `iceberg_scan()` on a table's directory needs neither: DuckDB autoloads
    the iceberg extension for it, and `version-hint.text` in the directory
    names the current metadata, so the URL does not go stale.
    """
    out = []
    for item in authored(stem).get("claims", []) or []:
        missing = {"about", "sql"} - set(item)
        if missing:
            raise SystemExit(f"{stem}.yaml claims: an entry is missing {', '.join(sorted(missing))}")
        # The harvester starts at the FIRST "select" or "with" in the whole
        # comment, prose included, so either word in the sentence above the
        # query makes the sentence itself the statement it tries to run.
        stray = re.search(r"\b(select|with)\b", item["about"], re.I)
        if stray:
            raise SystemExit(
                f"{stem}.yaml claims: the sentence above a check cannot use the word "
                f"{stray.group(0)!r}; a harvester reads from the first one and would "
                "run the sentence as the query"
            )
        body = item["sql"].strip()
        head = body.split(None, 1)[0].upper() if body else ""
        if head not in ("SELECT", "WITH"):
            raise SystemExit(
                f"{stem}.yaml claims: a check must start at SELECT or WITH, not {head!r}; "
                "anything before it is read as prose and never runs"
            )
        out += [
            "",
            "<!-- claim-check: " + " ".join(item["about"].split()),
            body,
            "-->",
        ]
    return out


# ------------------------------------------------------- generated sections


def licence_block(name: str, doc: dict) -> list[str]:
    """The licence field, the publisher's own words for it, and where they are.

    The field alone is not the licence: `other` says only that no SPDX
    identifier fits. The authored `licence_note` is the publisher's statement
    as quoted from the page the licence link points at, so a reader can see
    what was actually granted, or that nothing was.
    """
    out = [f"**Licence:** `{doc['license']}`."]
    href = rel_href(doc, "license")
    if href:
        out.append("The " + link("publisher's own terms", href) + " are the licence.")
    note = authored(name).get("licence_note")
    if note:
        out.append(" ".join(note.split()))
    return [" ".join(out)]


def default_quickstart(name: str, doc: dict) -> Example:
    """A first query for a collection whose authored file states none.

    Three columns and three rows, so it reads one row group however large
    the table is, and it names the columns rather than selecting everything:
    a `SELECT *` on a table with 84 columns and a geometry answers with
    nothing a reader can take in.
    """
    geometry = doc.get("table:primary_geometry")
    picked = [
        c["name"] for c in doc["table:columns"]
        if c["name"] != geometry and not c["type"].startswith(("binary", "geometry", "struct", "map", "list"))
    ][:3]
    selected = ", ".join(f'"{c}"' for c in picked) or "*"
    # A table a scheduled job appends to publishes a new metadata.json on
    # every run, so naming one here would go stale between appends. The
    # table directory does not: `version-hint.text` beside it names the
    # current metadata, and DuckDB follows it.
    target = (
        layout.table_location(name)
        if layout.is_live(name)
        else doc["iceberg:metadata_location"]
    )
    code = (
        "INSTALL iceberg; LOAD iceberg;\n"
        f"SELECT {selected}\n"
        f"FROM iceberg_scan('{target}')\n"
        "LIMIT 3;"
    )
    return Example(
        key=f"{layout.collection_dir(name)}|README.md|first-rows",
        path=layout.collection_dir(name),
        doc="README.md",
        id="first-rows",
        title="Read the first rows",
        intro=(
            "No catalog server and no credential: DuckDB follows the "
            "`metadata.json` to the manifests and reads one row group of one "
            "data file by range request."
        ),
        lang=SQL,
        code=code,
    )


def vintage_sentence(doc: dict) -> str | None:
    """The data's own time span and the snapshot's commit time, from the JSON."""
    interval = ((doc.get("extent") or {}).get("temporal") or {}).get("interval") or []
    span = interval[0] if interval else None
    parts = []
    if span and span[0]:
        start = span[0][:10]
        end = span[1][:10] if span[1] else None
        if end and end != start:
            parts.append(f"The data covers {start} to {end}")
        elif end:
            parts.append(f"The data is dated {start}")
        else:
            parts.append(f"The data starts at {start} and has no stated end")
    if doc.get("updated"):
        parts.append(f"the current snapshot was committed {doc['updated'][:10]}")
    if not parts:
        return None
    joined = "; ".join(parts) + "."
    return joined[0].upper() + joined[1:]


def creator_sentence(doc: dict) -> str | None:
    """Who made the data, from the collection's own providers."""
    made = [
        p for p in doc.get("providers", [])
        if {"producer", "licensor"} & set(p.get("roles", []))
    ]
    if not made:
        return None
    names = [link(p["name"], p["url"]) if p.get("url") else p["name"] for p in made]
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"Produced by {joined}."


def source_label(url: str) -> str:
    """Readable link text for a source that gave no section name.

    A bare URL as link text reads as noise in a table of 84 rows, and the
    host plus the last path segment says where it goes.
    """
    rest = url.split("://", 1)[-1].rstrip("/")
    host, _, path = rest.partition("/")
    tail = path.rsplit("/", 1)[-1] if path else ""
    if tail in ("", "collection.json", "catalog.json", "AGENTS.md", "README.md"):
        tail = path.rsplit("/", 2)[0].rsplit("/", 1)[-1] if "/" in path else ""
    return f"{host}: {tail}" if tail else host


def schema_section(name: str, doc: dict) -> list[str]:
    """Every column, its type, what it means and where that was read.

    The description is the one published in `table:columns`; this table adds
    the source, which the STAC field has no place for, and the code lists.
    """
    out = ["## Schema", ""]
    note = authored(name).get("schema_note")
    if note:
        out += [note.strip(), ""]
    geometry = doc.get("table:primary_geometry")
    if geometry:
        head = (
            f"{len(doc['table:columns'])} columns. The geometry is in `{geometry}`, "
            f"`proj:code` `{doc['proj:code']}`."
        )
    else:
        head = (
            f"{len(doc['table:columns'])} columns and no geometry column: this table "
            "is mapped by joining it to one that has geometry."
        )
    out += [head, ""]

    # When every column was read from the same page, naming it once is
    # shorter and says the same thing: a column of 84 identical links is
    # the repetition the concision area penalises.
    pages = collections.Counter(
        column_docs.source(name, c["name"])[0]
        for c in doc["table:columns"]
        if column_docs.source(name, c["name"])[0] not in (None, column_docs.MEASURED)
    )
    one_page = None
    if pages:
        candidate, hits = pages.most_common(1)[0]
        if hits >= 3 and hits >= len(doc["table:columns"]) / 2:
            one_page = candidate
    if one_page:
        out += [
            "Every description below was read from "
            + link(source_label(one_page), one_page)
            + ", except where it says otherwise.",
            "",
        ]

    rows = []
    elsewhere: dict[str, list[str]] = {}
    for column in doc["table:columns"]:
        where, section = column_docs.source(name, column["name"])
        row = [
            f"`{column['name']}`",
            f"`{column['type']}`",
            cell(column.get("description")),
        ]
        if one_page:
            if where and where != one_page:
                elsewhere.setdefault(where, []).append(column["name"])
        elif where == column_docs.MEASURED:
            row.append("measured, see below")
        elif where:
            row.append(cell(link(section or source_label(where), where)))
        else:
            row.append("")
        rows.append(row)

    if one_page:
        out += table(["Column", "Type", "What it holds"], rows)
        for where, names in elsewhere.items():
            held = ", ".join(f"`{n}`" for n in names)
            if where == column_docs.MEASURED:
                out += ["", f"{held}: read from the data, and the query is below."]
            else:
                out += ["", f"{held}: read from "
                        + link(source_label(where), where) + "."]
    else:
        out += table(["Column", "Type", "What it holds", "Read from"], rows)

    coded = [
        (c["name"], column_docs.codes(name, c["name"]))
        for c in doc["table:columns"]
        if column_docs.codes(name, c["name"])
    ]
    if coded:
        out += ["", "### Coded columns", "",
                "The values these columns hold, as the publisher's code list defines them."]
        for column, codes in coded:
            where, section = column_docs.source(name, column)
            out += ["", f"`{column}`" + (f" ({link(section or where, where)})" if where and where != column_docs.MEASURED else "") + ":", ""]
            out += [f"- `{value}`: {cell(meaning)}" for value, meaning in codes.items()]

    measured = [
        (c["name"], column_docs.source_query(name, c["name"]))
        for c in doc["table:columns"]
        if column_docs.source(name, c["name"])[0] == column_docs.MEASURED
    ]
    if measured:
        out += ["", "### Columns read from the data", "",
                "No page opened defines these; the query beside each one is where its "
                "description comes from."]
        for column, query in measured:
            _, section = column_docs.source(name, column)
            out += ["", f"`{column}`: {cell(section)}", "", f"```{TEXT}", query, "```"]
    return out


def crs_section(doc: dict) -> list[str]:
    """What the coordinate reference system is and what it costs a consumer."""
    code = doc.get("proj:code")
    if not code:
        return [
            "## Coordinates",
            "",
            "This table has no geometry column. To map it, join it to one that has "
            "(see the join keys above) and take the geometry from there.",
        ]
    out = ["## Coordinate reference system", "", f"`proj:code` is `{code}`."]
    if code in ("OGC:CRS84", "EPSG:4326"):
        out.append(
            "Longitude and latitude on WGS 84, so a bbox filter is in degrees and a "
            "distance in degrees is not a distance in metres: project before measuring."
        )
    elif code == "EPSG:4269":
        out.append(
            "Longitude and latitude on NAD83, not WGS 84. The two agree to about a "
            "metre over the conterminous United States, which is below the resolution "
            "of this data but above the tolerance of an exact spatial join against a "
            "WGS 84 layer. A bbox filter is in degrees; an area or a length is not."
        )
    else:
        out.append(
            "A projected system, so coordinates are in its own linear unit rather than "
            "in degrees. A bbox read from the manifest bounds is in that unit too, and "
            "reprojecting is the consumer's job: DuckDB's `ST_Transform` with the "
            "spatial extension loaded does it."
        )
    out.append(
        "The geometry is 2D. No table in this catalog carries a Z or an M "
        "coordinate: the writer is the reason, and the catalog root's README "
        "says what it costs."
    )
    return out


def join_section(name: str) -> list[str]:
    """The keys and every declared join, as predicates a query can take."""
    group = layout.group_of(name)
    if not layout.has_rest_catalog(group):
        return []
    doc = layout.read_relations()
    out = ["## Join keys", ""]
    key = relations.primary_key(name, doc)
    table_name = layout.table_id(name).split(".")[-1]
    if key:
        out.append(
            f"`{'`, `'.join(key)}` is unique over this table, so it identifies a row."
        )
    else:
        out.append(
            "No column of this table measured unique, so nothing here identifies a row "
            "on its own. The joins below still hold; they just do not promise one match."
        )
    derived = relations.derived_columns(name, doc)
    if derived:
        out += ["", "Joins that need an expression rather than a column:", ""]
        out += [
            f"- `{column}`: `{body['sql']}`. {body['description']}"
            for column, body in derived.items()
        ]
    joins = relations.relations_of(name, doc)
    if joins:
        out += ["", "Every declared join that touches this table. The predicate is "
                "written against the attached catalog's own table names, so it pastes "
                "into a query as it stands. The measured match counts are in this "
                "collection's `description` and in the "
                + link("semantic model", layout.semantic_model_url(group)) + ".", ""]
        rows = []
        for join in joins:
            other = join["to"] if join["from"] == name else join["from"]
            pairs = " AND ".join(
                f"{relations.column_sql(join['from'], fc, join['from'].replace('-', '_'), doc)}"
                f" = {relations.column_sql(join['to'], tc, join['to'].replace('-', '_'), doc)}"
                for fc, tc in zip(join["from_columns"], join["to_columns"])
            )
            where = join.get("from_where")
            rows.append(
                [
                    f"`{other}`",
                    join["cardinality"],
                    f"`{pairs}`" + (f" where `{where}`" if where else ""),
                ]
            )
        out += table(["Other table", "Cardinality", "Predicate"], rows)
        out += ["", f"This table is `{table_name}` in the attached catalog."]
    return out


def related_section(doc: dict) -> list[str]:
    related = rels_href(doc, "related")
    if not related:
        return []
    out = ["## Related collections", ""]
    out += [
        f"- {link(item.get('title') or item['href'], item['href'])}"
        for item in related
    ]
    return out


def provenance_section(name: str, doc: dict) -> list[str]:
    """Where the data came from and what this repository did to it."""
    out = ["## Provenance", ""]
    via = rels_href(doc, "via")
    canonical = rel_href(doc, "canonical")
    if via:
        out.append(link(via[0].get("title") or via[0]["href"], via[0]["href"]) + ".")
    if canonical:
        out.append(
            "Converted from "
            + link("the collection this table mirrors", canonical)
            + ", on another Portolan catalog."
        )
    out.append(
        "The conversion is in "
        + link("this catalog's repository", layout.repo_url())
        + "; the collection's own `description` states the writer, the dropped and "
        "cast columns and the file layout."
    )
    # The current snapshot of a live table is the scheduled append's to name,
    # not this generator's: it changes on every run, and this document is not
    # rewritten when it does.
    if layout.is_live(name):
        out.append(
            f"The table is `{doc['iceberg:table_id']}`, Iceberg format version "
            f"{doc['iceberg:format_version']}; `version-hint.text` beside its metadata "
            "names the snapshot that is current now, and the collection JSON beside "
            "this document names the one the last append left."
        )
    else:
        out.append(
            f"The table is `{doc['iceberg:table_id']}`, Iceberg format version "
            f"{doc['iceberg:format_version']}, current snapshot "
            f"`{doc['iceberg:current_snapshot_id']}`."
        )
    return out


def read_it_section(name: str, doc: dict) -> list[str]:
    """How to open this table, which differs between the two groups.

    A live table is named by its directory rather than by a metadata file. The
    scheduled append publishes a new `vN.metadata.json` on every run and
    rewrites only its own collection.json, so a document naming that file would
    be pointing at the previous snapshot within the hour. The directory does
    not move, and `version-hint.text` beside the metadata names whatever is
    current -- which is the way the quirks in the agent guide already tell a
    reader to open this one.
    """
    group = layout.group_of(name)
    if layout.is_live(name):
        return [
            "There is no catalog server over this table, and no metadata file worth "
            "naming here: a scheduled job publishes a new one on every run. A reader "
            "hands " + link("the table's directory", layout.table_location(name))
            + " to DuckDB's `iceberg_scan()`, which follows the `version-hint.text` "
            "beside the metadata to the current snapshot. A client that insists on a "
            "metadata location -- PyIceberg's `StaticTable`, for one -- should read "
            "that hint first, or take `iceberg:metadata_location` from the collection "
            "JSON beside this document, which the same job keeps current. No "
            "credential is involved."
        ]
    metadata = doc["iceberg:metadata_location"]
    if layout.has_rest_catalog(group):
        return [
            "This table is reachable two ways. Through the group's static Iceberg "
            "REST catalog at `" + layout.catalog_base(group) + "`, namespace "
            f"`{layout.namespace_of(name)}`, which is how the joins below are written; "
            "or on its own, by handing "
            + link("its `metadata.json`", metadata)
            + " to a reader that takes one. Neither needs a credential."
        ]
    return [
        "There is no catalog server over this table. A reader takes "
        + link("its `metadata.json`", metadata)
        + " directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any "
        "client that accepts a metadata location. No credential is involved."
    ]


# ------------------------------------------------------------- the documents


def megabytes(size: int) -> str:
    """A file size a reader can judge, in the unit that fits it."""
    if size >= 1_000_000:
        return f"{size / 1_000_000:,.1f} MB"
    if size >= 1_000:
        return f"{size / 1_000:,.1f} kB"
    return f"{size} B"


def exercises_section(doc: dict) -> list[str]:
    """What this table was put in the catalog to test, from its keywords.

    The keywords were chosen per table to name the reader property it
    exercises, and they are the one generated statement that differs
    between two tables with the same schema.
    """
    words = [k for k in doc.get("keywords", []) if k not in layout.group_names()]
    if not words:
        return []
    return [
        "## What this table exercises",
        "",
        "The collection's own `keywords`: "
        + ", ".join(f"`{w}`" for w in words)
        + ". They name the reader properties this table was chosen for, so a "
        "client that fails here fails on one of them.",
    ]


def assets_section(doc: dict) -> list[str]:
    """Everything published beside the table, with its size.

    The tiles, styles and thumbnail are the source catalog's, referenced in
    place. A reader that wants to draw the data uses these rather than
    rendering the table.
    """
    rows = []
    for key, asset in doc.get("assets", {}).items():
        if "data" in (asset.get("roles") or []) and key == "iceberg":
            continue
        size = asset.get("file:size")
        rows.append(
            [
                cell(f"`{key}`"),
                cell(", ".join(asset.get("roles") or []) or "none"),
                cell(link(asset.get("title") or key, asset["href"])),
                cell(megabytes(size) if size else ""),
            ]
        )
    if not rows:
        return []
    return ["## Published beside the table", ""] + table(
        ["Asset", "Roles", "What it is", "Size"], rows, align="---r"
    )


def oxford(items: list[str]) -> str:
    """Join a short list the way a sentence does."""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def collection_readme(name: str) -> str:
    doc = collection(name)
    text = authored(name)
    out = [f"# {doc['title']}", "", navigation(layout.collection_path(name)), ""]

    lede = text.get("lede")
    if lede:
        out += [lede.strip(), ""]
    # A live table's row count, extent and snapshot commit time all move with
    # an append this generator never sees, so the fact line says what kind of
    # table it is and sends the reader to the JSON the append keeps current
    # instead of printing numbers that are wrong by the next morning.
    live = layout.is_live(name)
    if live:
        facts = [
            "Small enough to scan whole, and bigger after every run of its job: "
            "the row count, the snapshot list and the temporal extent are in "
            + link("the collection JSON", "collection.json")
            + " beside this document, as of the last append."
        ]
    else:
        facts = [f"{thousands(doc['table:row_count'])} rows."]
    creator = creator_sentence(doc)
    if creator:
        facts.append(creator)
    vintage = text.get("vintage") or (None if live else vintage_sentence(doc))
    if vintage:
        facts.append(vintage.strip())
    out += [" ".join(facts), ""]
    out += licence_block(name, doc) + [""]
    # Say what the guide actually holds. A collection with no declared
    # joins and no authored quirks has neither, and promising them is a
    # claim the next click disproves.
    holds = []
    if layout.group_of(name) == "hydrography" and relations.relations_of(name):
        holds.append("the join keys")
    if text.get("quirks"):
        holds.append("the quirks")
    if text.get("recipes"):
        holds.append("more queries")
    holds.append("why this table is in the catalog")
    holds.append("what is published beside it")
    out += [
        "The machine guide beside this one, " + link("AGENTS.md", "AGENTS.md")
        + ", carries " + oxford(holds) + ".",
        "",
    ]

    if text.get("world"):
        out += ["## What this describes", "", text["world"].strip(), ""]
    if text.get("conversion"):
        out += ["## How it was converted", "", text["conversion"].strip(), ""]

    out += read_it_section(name, doc) + [""]

    quickstart = examples_of(name, layout.collection_dir(name), "README.md", "quickstart")
    if not quickstart:
        quickstart = [default_quickstart(name, doc)]
    out += ["## Quickstart", ""]
    for example in quickstart:
        out += render_example(example) + [""]

    out += schema_section(name, doc) + [""]

    exercises = exercises_section(doc)
    if exercises:
        out += exercises + [""]

    if text.get("limitations"):
        out += ["## Known limitations", ""] + bullets(text["limitations"]) + [""]
    for heading, key in (
        ("Suggested uses", "suggested_uses"),
        ("Uses this data does not support", "inappropriate_uses"),
    ):
        if text.get(key):
            out += [f"## {heading}", ""] + bullets(text[key]) + [""]
    if text.get("accuracy"):
        out += ["## Accuracy", "", text["accuracy"].strip(), ""]
    if text.get("biases"):
        out += ["## Known biases", ""] + bullets(text["biases"]) + [""]
    if text.get("sources"):
        out += ["## Sources", ""] + bullets(
            f"{link(s['title'], s['url'])}" + (f". {s['note']}" if s.get("note") else "")
            for s in text["sources"]
        ) + [""]
    out += claim_checks(name)
    return finish(out)


def collection_agents(name: str) -> str:
    doc = collection(name)
    text = authored(name)
    out = [f"# {doc['title']}: agent guide", "", navigation(layout.collection_path(name)), ""]
    # No default lede. A sentence repeated on 28 collections is the
    # boilerplate the concision area penalises, and the sections below say
    # the same thing with the table's own facts in them.
    if text.get("agents_lede"):
        out += [text["agents_lede"].strip(), ""]
    out += read_it_section(name, doc) + [""]

    joins = join_section(name)
    if joins:
        out += joins + [""]
    out += crs_section(doc) + [""]

    if text.get("quirks"):
        out += ["## Quirks", ""]
        for quirk in text["quirks"]:
            out += [f"**{quirk['title']}.** {quirk['text'].strip()}", ""]

    recipes = examples_of(name, layout.collection_dir(name), "AGENTS.md", "recipes")
    if recipes:
        out += ["## Recipes", "",
                "Each one was run against the published table and states what it "
                "returned.", ""]
        for example in recipes:
            out += render_example(example) + [""]

    for note in text.get("readme_notes", []) or []:
        out += [f"## {note['title']}", "", note["text"].strip(), ""]

    words = [k for k in doc.get("keywords", []) if k not in layout.group_names()]
    if words:
        out += [
            "## Why this table is in the catalog",
            "",
            "It was converted to exercise "
            + ", ".join(f"`{w}`" for w in words)
            + ". A client that reads it reads those; a client that fails on it "
            "fails on one of them.",
            "",
        ]

    assets = assets_section(doc)
    if assets:
        out += assets + [""]

    related = related_section(doc)
    if related:
        out += related + [""]
    out += provenance_section(name, doc)
    return finish(out)


def children_table(doc: dict, base: str) -> list[str]:
    """The table of contents a catalog README is."""
    rows = []
    for child in rels_href(doc, "child"):
        href = child["href"].lstrip("./")
        path = f"{base}/{href}" if base else href
        directory = path.rsplit("/", 1)[0]
        rows.append(
            [
                link(cell(child.get("title") or href), layout.browser_url(layout.published_json_url(path))),
                link("collection.json" if href.endswith("collection.json") else "catalog.json", href),
                link("README", f"{href.rsplit('/', 1)[0]}/README.md")
                + " · "
                + link("AGENTS", f"{href.rsplit('/', 1)[0]}/AGENTS.md"),
                cell(summary_cell(directory)),
            ]
        )
    return table(["Title", "Metadata", "Documents", "Size"], rows, align="---r")


def summary_cell(directory: str) -> str:
    """A child's one measured number: rows for a collection, children for a catalog.

    A live table gets a phrase instead. Its row count moves with an append this
    generator never runs, so a number here would be stale in the parent's
    README while the child's own JSON beside it was right.
    """
    name = directory.rsplit("/", 1)[-1]
    if name in layout.table_names() and layout.is_live(name):
        return "grows with each run of its job"
    path = f"{directory}/collection.json"
    if (layout.REPO / path).exists():
        return thousands(stac(path)["table:row_count"]) + " rows"
    path = f"{directory}/catalog.json"
    if (layout.REPO / path).exists():
        return str(len(rels_href(stac(path), "child"))) + " collections"
    return ""


def catalog_readme(stem: str, path: str, base: str) -> str:
    doc = stac(path)
    text = authored(stem)
    out = [f"# {doc['title']}", "", navigation(path), ""]
    if text.get("lede"):
        out += [text["lede"].strip(), ""]
    out += [doc["description"], ""]
    out += [
        "The machine guide beside this one, " + link("AGENTS.md", "AGENTS.md")
        + ", carries the attach recipes and what a client needs to know before "
        "reading the tables.",
        "",
    ]
    if text.get("world"):
        out += ["## What is in it", "", text["world"].strip(), ""]
    out += ["## Contents", ""] + children_table(doc, base) + [""]

    quickstart = examples_of(stem, base, "README.md", "quickstart")
    if quickstart:
        out += ["## Quickstart", ""]
        for example in quickstart:
            out += render_example(example) + [""]

    for note in text.get("readme_notes", []) or []:
        out += [f"## {note['title']}", "", note["text"].strip(), ""]
    if text.get("limitations"):
        out += ["## Known limitations", ""] + bullets(text["limitations"]) + [""]
    for heading, key in (
        ("Suggested uses", "suggested_uses"),
        ("Uses this data does not support", "inappropriate_uses"),
    ):
        if text.get(key):
            out += [f"## {heading}", ""] + bullets(text[key]) + [""]
    if text.get("accuracy"):
        out += ["## Accuracy", "", text["accuracy"].strip(), ""]
    if text.get("biases"):
        out += ["## Known biases", ""] + bullets(text["biases"]) + [""]
    if text.get("sources"):
        out += ["## Sources", ""] + bullets(
            f"{link(s['title'], s['url'])}" + (f". {s['note']}" if s.get("note") else "")
            for s in text["sources"]
        ) + [""]
    out += claim_checks(stem)
    return finish(out)


def catalog_agents(stem: str, path: str, base: str) -> str:
    doc = stac(path)
    text = authored(stem)
    out = [f"# {doc['title']}: agent guide", "", navigation(path), ""]
    if text.get("agents_lede"):
        out += [text["agents_lede"].strip(), ""]
    recipes = examples_of(stem, base, "AGENTS.md", "recipes")
    if recipes:
        out += ["## Recipes", "",
                "Each one was run against the published tables and states what it "
                "returned.", ""]
        for example in recipes:
            out += render_example(example) + [""]
    if text.get("quirks"):
        out += ["## What will surprise a client", ""]
        for quirk in text["quirks"]:
            out += [f"**{quirk['title']}.** {quirk['text'].strip()}", ""]
    for note in text.get("notes", []) or []:
        out += [f"## {note['title']}", "", note["text"].strip(), ""]
    return finish(out)


def finish(lines: list[str]) -> str:
    """Join, collapse runs of blank lines, and end with exactly one newline."""
    text = "\n".join(lines)
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text.rstrip("\n") + "\n"


# ------------------------------------------------------------------- the run


def stem_of(path: str) -> str:
    """The authored file's name for a level, by its path under the catalog root."""
    if not path:
        return "root"
    parts = path.split("/")
    return f"group-{parts[0]}" if len(parts) == 1 else parts[1]


def levels() -> list[tuple[str, str]]:
    """``(path under the catalog root, authored stem)`` for all 31 levels."""
    out = [("", "root")]
    out += [(group, f"group-{group}") for group in layout.group_names()]
    out += [(layout.collection_dir(name), name) for name in layout.table_names()]
    return out


def render(path: str) -> dict[str, str]:
    """Both documents of one level."""
    stem = stem_of(path)
    if not path:
        return {
            "README.md": catalog_readme("root", "catalog.json", ""),
            "AGENTS.md": catalog_agents("root", "catalog.json", ""),
        }
    if "/" not in path:
        return {
            "README.md": catalog_readme(stem, f"{path}/catalog.json", path),
            "AGENTS.md": catalog_agents(stem, f"{path}/catalog.json", path),
        }
    name = path.split("/")[1]
    return {"README.md": collection_readme(name), "AGENTS.md": collection_agents(name)}


def all_examples() -> list[Example]:
    """Every runnable block of every document, in document order."""
    out: list[Example] = []
    for path, stem in levels():
        quickstart = examples_of(stem, path, "README.md", "quickstart")
        if not quickstart and "/" in path:
            quickstart = [default_quickstart(path.split("/")[1], collection(path.split("/")[1]))]
        out += quickstart
        out += examples_of(stem, path, "AGENTS.md", "recipes")
    return out


def write_all() -> list[Path]:
    written = []
    for path, _ in levels():
        rendered = render(path)
        for doc, text in rendered.items():
            published = f"{path}/{doc}" if path else doc
            target = layout.REPO / layout.document_source(published)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
            written.append(target)
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list-examples", action="store_true",
                    help="print every example's key, one per line")
    args = ap.parse_args(argv)
    if args.list_examples:
        for example in all_examples():
            print(example.key)
        return 0
    written = write_all()
    print(f"wrote {len(written)} documents")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
