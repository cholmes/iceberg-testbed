#!/usr/bin/env python3
"""The one module that knows the hydrography keys, derived columns and joins.

Reads ``scripts/relations.json`` (via ``layout.read_relations``) and turns
its declarations into the SQL the join checks, the semantic model and the
collection prose all need. ``GroupRelations`` is a plain dict; there are no
classes here.

Pure stdlib: no DuckDB, no fastavro. ``schema_columns`` needs
``build_catalog.current_metadata``, which it imports inside its own body
(not at module scope) so this module stays importable without either.
"""

from __future__ import annotations

from typing import Callable

import layout


def group(group: str, doc: dict | None = None) -> dict:
    """The group's block of ``relations.json``; ``SystemExit`` naming the group if absent."""
    doc = doc if doc is not None else layout.read_relations()
    groups = doc.get("groups", {})
    if group not in groups:
        raise SystemExit(f"no such relations group: {group!r}")
    return groups[group]


def _table_group(name: str, doc: dict | None = None) -> dict:
    doc = doc if doc is not None else layout.read_relations()
    return group(layout.group_of(name), doc)


def primary_key(name: str, doc: dict | None = None) -> list[str] | None:
    """The declared key, or ``None`` for a table whose key did not measure unique."""
    g = _table_group(name, doc)
    return g["keys"].get(name)


def derived_columns(name: str, doc: dict | None = None) -> dict[str, dict]:
    """``{column: {"sql": str, "column": str, "description": str}}``, empty when there are none."""
    g = _table_group(name, doc)
    return g.get("derived_columns", {}).get(name, {})


def column_descriptions(name: str, doc: dict | None = None) -> dict[str, str]:
    """One sentence per column a reader has to understand to use the table."""
    g = _table_group(name, doc)
    return g.get("column_descriptions", {}).get(name, {})


def relations_of(name: str, doc: dict | None = None) -> list[dict]:
    """Every relation whose ``from`` or ``to`` is ``name``, in file order."""
    g = _table_group(name, doc)
    return [r for r in g.get("relations", []) if r["from"] == name or r["to"] == name]


def related_tables(name: str, doc: dict | None = None) -> list[str]:
    """The other endpoints of ``relations_of(name)``, de-duplicated, in first-seen order."""
    seen: list[str] = []
    for rel in relations_of(name, doc):
        other = rel["to"] if rel["from"] == name else rel["from"]
        if other not in seen:
            seen.append(other)
    return seen


def column_sql(table: str, column: str, alias: str | None = None, doc: dict | None = None) -> str:
    """The column as SQL, optionally qualified by a table alias.

    A caller must never prefix the result itself: a derived expression has
    no bare left edge to prefix, which is why the alias goes in here.
    """
    derived = derived_columns(table, doc)
    if column in derived:
        entry = derived[column]
        sql = entry["sql"]
        if alias is not None:
            sql = sql.replace(entry["column"], f'{alias}."{entry["column"]}"')
        return sql
    if alias is not None:
        return f'{alias}."{column}"'
    return f'"{column}"'


def exists_sql(relation: dict, *, table_ref: Callable[[str], str], doc: dict | None = None) -> str:
    """The one query shape every join check uses."""
    from_table, to_table = relation["from"], relation["to"]
    pairs = " AND ".join(
        f"{column_sql(from_table, fc, 'f', doc)} = {column_sql(to_table, tc, 't', doc)}"
        for fc, tc in zip(relation["from_columns"], relation["to_columns"])
    )
    from_where = relation.get("from_where", "TRUE")
    return (
        f"SELECT count(*) FROM {table_ref(from_table)} f\n"
        f" WHERE {from_where} AND EXISTS (\n"
        f"   SELECT 1 FROM {table_ref(to_table)} t WHERE {pairs})"
    )


def schema_columns(name: str) -> set[str]:
    """The top-level column names of the built Iceberg table at ``layout.build_dir(name)``."""
    from build_catalog import current_metadata

    table_dir = layout.build_dir(name)
    _, metadata = current_metadata(table_dir)
    schema = next(s for s in metadata["schemas"] if s["schema-id"] == metadata["current-schema-id"])
    return {f["name"] for f in schema["fields"]}
