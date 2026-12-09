#!/usr/bin/env python3
"""Render ``scripts/relations.json`` into one Apache Ossie semantic-model document.

Apache Ossie (the Open Semantic Interchange spec) is incubating at the ASF
with no release yet; its schema lives at ``core-spec/ossie-schema.json`` on
the repository's ``main`` branch, and its ``version`` field is a ``const``
that only ``0.3.0.dev0`` satisfies.

One dataset per table in the group, one field per column of the built table
plus one per declared derived column, and one relationship per declared
relation. ``build`` returns the plain dict; ``write`` dumps it as YAML to the
group's published location, with a leading comment block.

Pure stdlib plus PyYAML: ``relations.schema_columns`` imports DuckDB and
fastavro inside its own body, so this module stays importable without them.

    uv run --no-project --with pyyaml --with "duckdb==2.0.1" --with fastavro \\
        python scripts/semantic_model.py [GROUP]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import relations  # noqa: E402

OSSIE_VERSION = "0.3.0.dev0"
SCHEMA_URL = "https://raw.githubusercontent.com/apache/ossie/main/core-spec/ossie-schema.json"


def dataset(name: str, *, doc: dict | None = None) -> dict:
    """One Ossie ``Dataset`` for the table ``name`` (hyphenated, as in ``tables.json``)."""
    out: dict = {
        "name": name.replace("-", "_"),
        "source": layout.table_id(name),
        "description": layout.entry(name)["tests"],
    }

    primary_key = relations.primary_key(name, doc)
    if primary_key is not None:
        out["primary_key"] = primary_key

    derived = relations.derived_columns(name, doc)
    columns = sorted(relations.schema_columns(name) | set(derived))
    fields = []
    for column in columns:
        field = {"name": column, "expression": {"sql": relations.column_sql(name, column, doc=doc)}}
        if column in derived:
            field["description"] = derived[column]["description"]
        fields.append(field)
    out["fields"] = fields

    return out


def relationship(rel: dict) -> dict:
    """One Ossie ``Relationship`` for a declared relation, on field names."""
    return {
        "name": rel["name"],
        "from": rel["from"].replace("-", "_"),
        "to": rel["to"].replace("-", "_"),
        "from_columns": list(rel["from_columns"]),
        "to_columns": list(rel["to_columns"]),
        "cardinality": rel["cardinality"],
        "ai_context": rel["description"],
    }


def build(group: str) -> dict:
    """The whole Ossie document for ``group``: ``version``, ``name``, ``description``,
    ``datasets`` and ``relationships`` -- nothing else, since ``additionalProperties``
    is false and this group has no metrics or nonportable extensions to carry.
    """
    if not layout.has_rest_catalog(group):
        raise SystemExit(f"group {group!r} has no REST catalog")
    doc = layout.read_relations()
    g = relations.group(group, doc)
    return {
        "version": OSSIE_VERSION,
        "name": g["model_name"],
        "description": g["description"],
        "datasets": [dataset(name, doc=doc) for name in layout.tables_in_group(group)],
        "relationships": [relationship(r) for r in g.get("relations", [])],
    }


def write(group: str) -> Path:
    """``build(group)`` dumped as YAML to the group's published semantic-model path."""
    header = (
        f"# Apache Ossie semantic model, schema {SCHEMA_URL}, version {OSSIE_VERSION}.\n"
        "# Apache Ossie (Open Semantic Interchange) is incubating at the ASF with no\n"
        "# release yet; its schema may change.\n"
        "# Generated from scripts/relations.json by scripts/semantic_model.py --\n"
        "# edit that file and regenerate, not this one.\n"
    )
    path = layout.REPO / layout.semantic_model_path(group)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + yaml.safe_dump(build(group), sort_keys=False))
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("group", nargs="?", metavar="GROUP",
                     help="group to render (default: every group with a semantic model)")
    args = ap.parse_args(argv)

    if args.group:
        groups = [args.group]
    else:
        cfg = layout.config()
        groups = [
            g for g in layout.group_names(cfg)
            if cfg["groups"][g].get("semantic_model") and layout.has_rest_catalog(g, cfg)
        ]

    for group in groups:
        path = write(group)
        print(f"wrote {path.relative_to(layout.REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
