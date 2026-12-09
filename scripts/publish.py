#!/usr/bin/env python3
"""Upload a table or STAC document to Source Cooperative, and compare it.

This is the one module that knows upload order, content types and how to
tell local and published bytes apart. ``append_live.py`` and the one-shot
migration both go through it rather than shelling out to ``aws`` on their
own, so there is exactly one place that decides the order files go up in
(load-bearing: ``version-hint.text`` must never be visible before the
``metadata.json`` it points at) and exactly one place that picks a
``--content-type``.

One ``aws s3 cp`` per file, never ``aws s3 sync``: sync does not promise an
upload order. Nothing here ever deletes a remote object.

The AWS profile is whatever the caller's environment already selects
(``AWS_PROFILE`` locally, role credentials in CI); this module never passes
``--profile`` or ``--endpoint-url`` of its own.

    python scripts/publish.py --table ch-aerodromes
    python scripts/publish.py --all --stac
    python scripts/publish.py --table ch-aerodromes --compare
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import static_catalog  # noqa: E402

CONTENT_TYPES: dict[str, str] = {
    ".json": "application/json",
    ".avro": "application/octet-stream",
    ".parquet": "application/octet-stream",
    ".puffin": "application/octet-stream",
    ".yaml": "application/yaml",
    ".pmtiles": "application/vnd.pmtiles",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".md": "text/markdown",
}

# The Source Cooperative S3 proxy refuses a request carrying an unsigned
# content-md5 header ("headers present in the request which were not
# signed"), which newer AWS CLIs add by default.
AWS_ENV: dict[str, str] = {
    "AWS_REQUEST_CHECKSUM_CALCULATION": "when_required",
    "AWS_RESPONSE_CHECKSUM_VALIDATION": "when_required",
}

_CHUNK = 1024 * 1024  # 1 MiB, so a 67 MB Parquet file never loads whole.

# Measured during the colocated-layout migration (2026-12-09): the Source
# Cooperative gateway answered "An error occurred (520) when calling the
# UploadPart operation" on large files often enough that one table needed
# five attempts. `_cp` is the one place every upload goes through, so it is
# the one place that retries.
UPLOAD_ATTEMPTS = 6
UPLOAD_BACKOFF_SECONDS = 5


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def content_type(path: Path | str) -> str:
    path = Path(path)
    if path.name == "version-hint.text":
        return "text/plain"
    if path.suffix == "":
        # The only extensionless objects this repository publishes are the
        # static Iceberg REST catalog's responses, every one a JSON body.
        return "application/json"
    return CONTENT_TYPES.get(path.suffix, "application/octet-stream")


def _cp(
    path: Path, dest: str, content_type: str, *, dry_run: bool = False, note: str | None = None
) -> None:
    """Upload one file, retrying a failed attempt up to ``UPLOAD_ATTEMPTS`` times.

    A re-upload of the same key is safe: every object here is written
    whole, never appended to. Each caller composes its own destination and
    content type and calls this; none shells out to ``aws`` itself, so the
    retry covers every upload in this module.

    ``note``, when given, is appended to the printed line -- the reason an
    extras upload decided a skip did not apply, so that line and a skipped
    file's own cover the same file with the same shape of explanation.
    """
    suffix = f" ({note})" if note else ""
    print(f"upload {dest}{suffix}{' (dry run)' if dry_run else ''}")
    if dry_run:
        return
    argv = ["aws", "s3", "cp", str(path), dest, "--content-type", content_type]
    env = _env()
    for attempt in range(1, UPLOAD_ATTEMPTS + 1):
        try:
            subprocess.run(argv, check=True, env=env)
            return
        except subprocess.CalledProcessError:
            if attempt == UPLOAD_ATTEMPTS:
                raise
            print(f"retry {attempt}/{UPLOAD_ATTEMPTS} {dest}")
            _sleep(UPLOAD_BACKOFF_SECONDS * attempt)


def _tier(path: Path, table_dir: Path) -> int:
    """0 data/**, 1 metadata/*.avro, 2 metadata/*.metadata.json, 3 the hint."""
    rel = path.relative_to(table_dir)
    if len(rel.parts) == 2 and rel.parts[0] == "metadata":
        name = rel.parts[1]
        if name == "version-hint.text":
            return 3
        if name.endswith(".metadata.json"):
            return 2
        if name.endswith(".avro"):
            return 1
    return 0


def upload_order(paths: Iterable[Path], table_dir: Path) -> list[Path]:
    return sorted(
        paths,
        key=lambda p: (_tier(p, table_dir), p.relative_to(table_dir).as_posix()),
    )


def _env() -> dict[str, str]:
    return {**os.environ, **AWS_ENV}


def upload_files(
    paths: list[Path], *, table_dir: Path, prefix: str, dry_run: bool = False
) -> list[str]:
    ordered = upload_order(paths, table_dir)
    keys: list[str] = []
    for path in ordered:
        rel = path.relative_to(table_dir).as_posix()
        dest = f"{prefix}/{rel}"
        keys.append(dest)
        _cp(path, dest, content_type(path), dry_run=dry_run)
    return keys


def table_files(table_dir: Path) -> list[Path]:
    """The local files that belong to a table's published `location`.

    Only files under ``data/`` and ``metadata/`` qualify. A file sitting
    directly in the table directory (a stray editor temp file, say) or any
    dotfile anywhere under it (a ``.DS_Store`` inside ``metadata/``, for
    example) is excluded: the design forbids any non-Iceberg file inside a
    table's `location`, so such a file is neither uploaded nor compared.
    """
    files = []
    for p in table_dir.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(table_dir)
        if rel.parts[0] not in ("data", "metadata"):
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        files.append(p)
    return files


def upload_table(name: str, *, dry_run: bool = False) -> list[str]:
    table_dir = layout.build_dir(name)
    paths = table_files(table_dir)
    return upload_files(
        paths, table_dir=table_dir, prefix=layout.table_prefix(name), dry_run=dry_run
    )


def _upload_local(rel: str, *, root: str, dry_run: bool, source: str | None = None) -> str | None:
    """Upload one STAC document under `layout.REPO`, by its path relative to it.

    ``source`` is the path it is *written* at when that differs from the path
    it is *published* at: the catalog root's own README.md and AGENTS.md are
    written under `layout.ROOT_DOC_DIR` and published beside the root
    catalog.json. Everything else publishes where it is written.

    Returns ``None`` (and prints a ``skip`` line) rather than failing when
    the file is not on disk: a group with no children has no catalog.json,
    and (in the group-scoped form) a table whose collection has not yet
    been built has no collection.json, either -- `build_catalog.py` already
    agrees, by never writing one.
    """
    local = layout.REPO / (source or rel)
    if not local.is_file():
        print(f"skip {source or rel} (not built)")
        return None
    dest = f"{root}/{rel}"
    _cp(local, dest, content_type(local), dry_run=dry_run)
    return dest


HTTP_TIMEOUT = 30


def published_document(rel: str) -> dict | None:
    """The document published at ``rel`` today, or ``None`` if there is none.

    A plain https GET of the public href, not an ``s3api`` call: this is the
    same bytes a reader gets, and it needs no credentials, so the check below
    works for anyone who can run a dry run. Anything other than a clean 404
    is raised, because "I could not look" must not read as "nothing there".
    """
    url = layout.published_json_url(rel)
    try:
        with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT) as response:  # noqa: S310 - https URL from our own config
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def live_rollback_problems(
    table_list: list[str], *, unknown_is_a_problem: bool = True
) -> list[str]:
    """Why publishing these collections would undo a published append, if it would.

    `scripts/append_live.py` runs daily on `main`, uploads the live table's
    collection.json and commits it back. Any other branch's copy of that one
    document is therefore older than what is published as soon as a run has
    happened, and uploading it would revert `updated`, the metadata location,
    the snapshot id, the row count and the asset's `file:size` and
    `file:checksum` -- publishing a size that does not match the file its href
    names. Only a live table can be behind in this way; the other 27
    collections have no writer but the generator.

    `updated` is the field compared because it is exactly what the append job
    writes and it is an RFC 3339 instant in a fixed format, so string order is
    time order. Equal instants pass: the same snapshot, so there is nothing to
    undo.

    With ``unknown_is_a_problem`` false, a comparison that could not be made
    is warned about instead of refused. That is for a dry run, which uploads
    nothing and so cannot roll anything back; a real upload treats
    "I could not look" as a refusal, because a publisher who cannot see what
    is published cannot know what this upload would undo.
    """
    problems: list[str] = []
    for name in table_list:
        if not layout.entry(name).get("live"):
            continue
        rel = layout.collection_path(name)
        local_path = layout.REPO / rel
        if not local_path.is_file():
            continue
        try:
            published = published_document(rel)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            line = (
                f"{rel}: could not read the published copy ({exc}), so this upload "
                f"cannot be shown not to roll back a published append"
            )
            if unknown_is_a_problem:
                problems.append(line)
            else:
                print(f"::warning::{line}")
            continue
        if published is None:
            print(f"live {rel}: nothing published at that key yet")
            continue
        try:
            mine = json.loads(local_path.read_text())
        except ValueError:
            mine = {}

        behind: list[str] = []
        theirs_updated, mine_updated = published.get("updated"), mine.get("updated")
        if theirs_updated and (not mine_updated or mine_updated < theirs_updated):
            behind.append(
                f"updated {theirs_updated} is published and this branch has "
                f"{mine_updated or 'no updated at all'}"
            )
        theirs_rows, mine_rows = published.get("table:row_count"), mine.get("table:row_count")
        if isinstance(theirs_rows, int) and isinstance(mine_rows, int) and theirs_rows > mine_rows:
            # An append-only table never loses rows, so this direction can
            # only mean the published copy saw a snapshot this one did not --
            # the check that still works for a copy published before `updated`
            # existed.
            behind.append(f"{theirs_rows:,} rows are published and this branch has {mine_rows:,}")
        if not behind:
            print(
                f"live {rel}: published copy updated {theirs_updated or 'unstated'} "
                f"({theirs_rows if theirs_rows is not None else 'unstated'} rows); "
                f"publishing {mine_updated or 'unstated'} "
                f"({mine_rows if mine_rows is not None else 'unstated'} rows)"
            )
            continue
        problems.append(
            f"{rel}: the published copy is ahead of this one -- "
            + "; ".join(behind)
            + ". The daily append job owns that document and commits it to main: "
            f"`git fetch origin && git checkout origin/main -- {rel}` (or rebase on main) "
            "before publishing."
        )
    return problems


def _levels(table_list: list[str], groups: list[str]) -> list[tuple[str, list[tuple[str, str]]]]:
    """``(JSON document, its own files)`` per published level, innermost first.

    A level's own files are its ``README.md`` and ``AGENTS.md`` -- which every
    catalog and collection links with `rel:"describedby"` and `rel:"agents"` --
    and, at the root, the logo it links with `rel:"icon"`. Each pair is
    ``(path in the repository, path in the bucket)``; the two differ only for
    the catalog root's own documents, which are written under
    `layout.ROOT_DOC_DIR` because the repository root's own README.md is a
    different document for a different reader.
    """
    levels: list[tuple[str, list[tuple[str, str]]]] = [
        (
            layout.collection_path(name),
            [(layout.collection_doc_path(name, doc),) * 2 for doc in layout.DOCUMENTS],
        )
        for name in table_list
    ]
    levels += [
        (f"{g}/catalog.json", [(layout.group_doc_path(g, doc),) * 2 for doc in layout.DOCUMENTS])
        for g in groups
    ]
    levels.append(
        (
            "catalog.json",
            [
                *(
                    (layout.root_doc_source(doc), layout.root_doc_path(doc))
                    for doc in layout.DOCUMENTS
                ),
                (layout.logo_path(),) * 2,
            ],
        )
    )
    return levels


def document_gaps(levels: list[tuple[str, list[tuple[str, str]]]]) -> list[str]:
    """Documents a level about to be published links and this tree does not hold.

    The STAC documents and the files they link have to go up together or not
    at all: a published collection naming a README that 404s is worse for
    every reader, crawler and grader than one that names none. A level whose
    own JSON is not on disk is not being published, so it is not asked for its
    documents either.
    """
    gaps: list[str] = []
    for json_rel, docs in levels:
        if not (layout.REPO / json_rel).is_file():
            continue
        gaps += [
            f"{json_rel} links {source}, which is not in this working tree"
            for source, _ in docs
            if not (layout.REPO / source).is_file()
        ]
    return gaps


def upload_stac(*, group: str | None = None, dry_run: bool = False) -> list[str]:
    # Collections first, then each group's catalog.json, then the root
    # catalog.json last: for a moment after a group catalog goes up but
    # before the root does, the root must never already be pointing at it.
    # The same order holds when `group` scopes this to one group's own
    # collections and catalog, for the same reason.
    table_list = layout.tables_in_group(group) if group is not None else layout.table_names()
    groups = [group] if group is not None else list(layout.config()["groups"])

    # Before the first upload, not per document: a refusal after half the
    # collections are up is a half-published catalog.
    problems = live_rollback_problems(table_list, unknown_is_a_problem=not dry_run)
    if problems:
        raise SystemExit(
            "refusing to publish: this would roll back a live collection the daily "
            "append job has already published.\n" + "\n".join(f"  {p}" for p in problems)
        )

    levels = _levels(table_list, groups)

    # The documents and the JSON that links them go up together or not at
    # all, and that is settled before the first upload: a collection
    # published with a README that 404s is worse for every reader than one
    # published without the link, and this is the one wave that added 63 such
    # links. `--dry-run` refuses too, so the plan it prints is a plan that
    # would run.
    gaps = document_gaps(levels)
    if gaps:
        raise SystemExit(
            "refusing to publish: these documents are linked by a document about to be "
            "published and are not on disk; write them (python scripts/build_catalog.py) "
            "first.\n" + "\n".join(f"  {gap}" for gap in gaps)
        )

    # Each level's own files go up before the JSON whose links name them, for
    # the same reason the root catalog goes up last: a link that resolves to
    # nothing is worse than a document that arrives early.
    rels: list[tuple[str, str]] = []
    for json_rel, docs in levels:
        rels += docs
        rels.append((json_rel,) * 2)

    root = layout.s3_root()
    keys: list[str] = []
    for source, rel in rels:
        dest = _upload_local(rel, root=root, dry_run=dry_run, source=source)
        if dest is not None:
            keys.append(dest)
    return keys


def remote_objects(prefix: str) -> dict[str, tuple[int, str | None]]:
    """``{key_relative_to_prefix: (size, md5_or_None)}`` under an ``s3://`` prefix.

    A multipart upload's ETag is not an MD5 of the object; AWS marks it with
    a ``-<part-count>`` suffix, which is the only reliable signal available
    without re-uploading. Such an object compares by size only.

    ``list-objects-v2`` returns at most 1,000 keys per call: a prefix with
    more needs every page, chased by ``NextContinuationToken``, or the keys
    past the first page would compare as missing remotely.
    """
    if not prefix.startswith("s3://"):
        raise ValueError(f"not an s3:// prefix: {prefix!r}")
    bucket, _, key_prefix = prefix[len("s3://"):].partition("/")
    # list-objects-v2's --prefix is a plain string match, not a directory
    # match: "table" also matches a sibling key under "table-old/" or
    # "tableau/". The trailing slash makes the match (and the slice below
    # that turns a key into a path relative to it) a directory boundary.
    list_prefix = key_prefix.rstrip("/") + "/"
    env = _env()
    objects: dict[str, tuple[int, str | None]] = {}
    continuation: str | None = None
    while True:
        argv = ["aws", "s3api", "list-objects-v2", "--bucket", bucket, "--prefix", list_prefix]
        if continuation:
            argv += ["--starting-token", continuation]
        result = subprocess.run(argv, check=True, env=env, capture_output=True, text=True)
        data = json.loads(result.stdout or "{}")
        for obj in data.get("Contents", []):
            rel = obj["Key"][len(list_prefix):]
            etag = obj.get("ETag", "").strip('"')
            md5 = None if "-" in etag else etag
            objects[rel] = (obj["Size"], md5)
        continuation = data.get("NextContinuationToken")
        if not continuation:
            return objects


def _md5(path: Path) -> str:
    digest = hashlib.md5()  # noqa: S324 - comparison only, not a security use
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


# `upload_group_extras` can skip a file whose published copy is already the
# same one, so a 2 GB PMTiles archive this catalog already hosts is not sent
# through the gateway's flaky large-multipart path a second time. Above this
# size (the PMTiles' own territory -- the smallest hydrography archive is
# still tens of MB) a size match is treated as a match: downloading the
# published copy to hash it would cost exactly what skipping the upload is
# for. At or under it (styles, thumbnails, a semantic model) a size match is
# not enough -- a changed file can land on the same byte count by
# coincidence -- so the published copy is downloaded and hashed too.
EXTRAS_HASH_LIMIT = 16_000_000


def published_file_size(url: str) -> int | None:
    """The ``Content-Length`` already published at ``url``, or ``None``.

    A plain, anonymous HTTPS HEAD, like ``published_document``'s GET: this is
    what any reader already sees, no credentials needed. ``None`` covers
    every way the probe could fail to answer -- a non-2xx status, a missing
    header, a timeout, a connection error -- because "could not tell" must
    never read as "matches" and skip an upload that needs to happen.
    """
    try:
        request = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:  # noqa: S310 - https URL from our own config
            length = response.headers.get("Content-Length")
            return int(length) if length is not None else None
    except (urllib.error.URLError, OSError, ValueError):
        return None


def published_md5(url: str) -> str | None:
    """MD5 of the bytes already published at ``url``, or ``None`` if they could not be read.

    Only called at or under ``EXTRAS_HASH_LIMIT``, so downloading it to hash
    is cheap. Any failure -- network, non-2xx -- answers ``None``, which
    ``_extras_should_skip`` treats the same way: not a match, upload it.
    """
    try:
        with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT) as response:  # noqa: S310 - https URL from our own config
            digest = hashlib.md5()  # noqa: S324 - comparison only, not a security use
            while True:
                chunk = response.read(_CHUNK)
                if not chunk:
                    break
                digest.update(chunk)
            return digest.hexdigest()
    except (urllib.error.URLError, OSError):
        return None


def _extras_should_skip(local: Path, url: str) -> tuple[bool, str]:
    """Whether ``upload_group_extras`` can skip this file, and why (or why not).

    A failed or inconclusive size probe never skips. A size match above
    ``EXTRAS_HASH_LIMIT`` skips on size alone; at or under it, the published
    copy is also downloaded and hashed before the skip is agreed to.
    """
    local_size = local.stat().st_size
    remote_size = published_file_size(url)
    if remote_size is None:
        return False, "no published copy could be measured"
    if remote_size != local_size:
        return False, f"size differs (local {local_size}, published {remote_size})"
    if local_size > EXTRAS_HASH_LIMIT:
        return True, f"published copy is the same size ({local_size} bytes)"
    remote_md5 = published_md5(url)
    if remote_md5 is None:
        return False, "same size, but the published copy could not be read to checksum"
    if remote_md5 != _md5(local):
        return False, "same size, but the checksum differs"
    return True, f"published copy is the same size and checksum ({local_size} bytes)"


def _upload_local_extra(rel: str, *, root: str, dry_run: bool) -> str | None:
    """Upload one extras file under ``layout.REPO``, unless the published copy already matches.

    Mirrors ``_upload_local``'s handling of a file that is not on disk yet
    (one ``skip`` line, ``None``, no failure): a group's semantic model or
    one spatial table's tiles may not be built. For a file that is on disk,
    ``_extras_should_skip`` decides, and either way exactly one line is
    printed naming the file and the reason.
    """
    local = layout.REPO / rel
    if not local.is_file():
        print(f"skip {rel} (not built)")
        return None
    url = layout.published_json_url(rel)
    skip, reason = _extras_should_skip(local, url)
    if skip:
        print(f"skip {rel} ({reason})")
        return None
    dest = f"{root}/{rel}"
    _cp(local, dest, content_type(local), dry_run=dry_run, note=reason)
    return dest


def compare_table(name: str) -> list[str]:
    """One line per difference between the build and what is published.

    A ``None`` MD5 (a multipart object) compares by size only. Extra remote
    objects are printed but are not differences: they do not belong to this
    build, so they cannot be confirmed missing or wrong, only unexpected.
    """
    table_dir = layout.build_dir(name)
    prefix = layout.table_prefix(name)
    remote = remote_objects(prefix)
    local = {p.relative_to(table_dir).as_posix(): p for p in table_files(table_dir)}

    if not local:
        return [f"{name}: no local files under {table_dir}"]

    diffs: list[str] = []
    for rel in sorted(local):
        path = local[rel]
        if rel not in remote:
            diffs.append(f"{rel}: missing remotely")
            continue
        size, md5 = remote[rel]
        local_size = path.stat().st_size
        if local_size != size:
            diffs.append(f"{rel}: size differs (local {local_size}, remote {size})")
            continue
        if md5 is not None and _md5(path) != md5:
            diffs.append(f"{rel}: md5 differs")

    for rel in sorted(set(remote) - set(local)):
        print(f"{name}: extra remote object (not compared): {rel}")

    return diffs


def _catalog_key_map(group: str) -> dict[str, str]:
    keys_path = layout.catalog_build_dir(group) / static_catalog.KEYS_FILE
    if not keys_path.is_file():
        raise SystemExit(
            f"missing {keys_path}; render it first: "
            f"python scripts/static_catalog.py --render {group}"
        )
    return json.loads(keys_path.read_text())


def upload_catalog_tree(group: str, *, dry_run: bool = False) -> list[str]:
    """Upload the group's rendered Iceberg REST catalog tree.

    The tree is verified first -- in a dry run too -- with
    `static_catalog.verify_tree(group)` against the published root, and a
    `SystemExit` listing every problem refuses the upload. That is what
    turns a stale `keys.json` (a key with no file rendered for it, or a
    load-table key for a table no longer in the group) and a body rendered
    before its table was rebuilt into named errors rather than a `KeyError`
    or a silently published old snapshot.

    Order: each table's load-table response first, one per table in
    `layout.tables_in_group(group)` order, then the list-tables response,
    then the namespace, then the namespaces listing, then `v1/config` last
    -- the reverse of the order a client reads them. A missing `v1/config`
    fails an ATTACH loudly; a missing `v1/namespaces` is silently an empty
    listing, so `v1/config` goes up last on purpose: a client that arrives
    mid-upload fails instead of seeing a catalog with no tables in it.
    """
    build_dir = layout.catalog_build_dir(group)
    key_map = _catalog_key_map(group)

    problems = static_catalog.verify_tree(group)
    if problems:
        raise SystemExit(
            f"{group}: the rendered catalog tree under {build_dir} does not verify; "
            f"re-render it before uploading:\n"
            + "\n".join(f"  {p}" for p in problems)
        )

    all_keys = static_catalog.keys(group, layout.tables_in_group(group))
    listing_keys, table_keys = all_keys[:4], all_keys[4:]
    order = table_keys + list(reversed(listing_keys))

    prefix = layout.catalog_prefix(group)
    keys: list[str] = []
    for key in order:
        local = build_dir / key_map[key]
        dest = f"{prefix}/{key}"
        _cp(local, dest, "application/json", dry_run=dry_run)
        keys.append(dest)
    return keys


def upload_group_extras(group: str, *, dry_run: bool = False) -> list[str]:
    """Upload the group's semantic model and, for each collection, its own tiles.

    Only the collections `layout.has_own_visuals()` names have tiles to
    upload: one that borrows its visuals from the collection it was
    converted from has nothing here, because nothing of it is ours to
    publish. Only a group with a semantic model has one of those.

    Any of these not present on disk is skipped (one `skip` line each)
    rather than failing: tiles are generated separately from the tables
    themselves and may not exist yet.

    A file that is on disk is still skipped when the published copy already
    matches it (`_upload_local_extra`, by way of `_extras_should_skip`), so a
    re-run with nothing changed does not re-send PMTiles archives this
    catalog already hosts -- the gateway's large-multipart path is the one
    that has needed retries.
    """
    root = layout.s3_root()
    keys: list[str] = []

    if layout.config()["groups"][group].get("semantic_model"):
        rel = layout.semantic_model_path(group)
        dest = _upload_local_extra(rel, root=root, dry_run=dry_run)
        if dest is not None:
            keys.append(dest)

    for name in layout.own_visual_names(group):
        for kind in ("pmtiles", "style", "thumbnail"):
            rel = layout.tiles_path(name, kind)
            dest = _upload_local_extra(rel, root=root, dry_run=dry_run)
            if dest is not None:
                keys.append(dest)

    return keys


def compare_catalog_tree(group: str) -> list[str]:
    """One line per difference between the rendered tree and what is published.

    Unlike `compare_table`, an extra remote key under this prefix IS a
    difference: a stale load-table response for a table that no longer
    exists in the group would still be served to a client.
    """
    build_dir = layout.catalog_build_dir(group)
    key_map = _catalog_key_map(group)
    prefix = layout.catalog_prefix(group)
    remote = remote_objects(prefix)

    diffs: list[str] = []
    for key in sorted(key_map):
        local = build_dir / key_map[key]
        if key not in remote:
            diffs.append(f"{key}: missing remotely")
            continue
        size, _ = remote[key]
        local_size = local.stat().st_size
        if local_size != size:
            diffs.append(f"{key}: size differs (local {local_size}, remote {size})")

    for key in sorted(set(remote) - set(key_map)):
        diffs.append(f"{key}: extra remote object (not part of this group's rendered tree)")

    return diffs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--table", metavar="NAME", help="one table, by name")
    ap.add_argument("--all", action="store_true", help="every table in tables.json")
    ap.add_argument(
        "--stac",
        nargs="?",
        const="",
        default=None,
        metavar="GROUP",
        help="catalog.json and every collection.json (optionally scoped to one group)",
    )
    ap.add_argument("--catalog", metavar="GROUP", help="the group's rendered Iceberg REST catalog tree")
    ap.add_argument("--extras", metavar="GROUP", help="the group's semantic model and tiles")
    ap.add_argument("--compare", action="store_true", help="compare instead of uploading")
    ap.add_argument("--dry-run", action="store_true", help="print what would upload")
    args = ap.parse_args(argv)

    if not (args.table or args.all or args.stac is not None or args.catalog or args.extras):
        ap.error("pass one of --table, --all, --stac, --catalog or --extras")

    names = [args.table] if args.table else (layout.table_names() if args.all else [])

    if args.compare:
        if args.catalog:
            diffs = compare_catalog_tree(args.catalog)
            if diffs:
                print(f"{args.catalog}: {len(diffs)} difference(s)")
                for line in diffs:
                    print(f"  {line}")
                return 1
            print(f"{args.catalog}: matches")
            return 0
        if not names:
            ap.error("--compare needs --table, --all or --catalog")
        failed = False
        total_files = 0
        for name in names:
            diffs = compare_table(name)
            count = len(table_files(layout.build_dir(name)))
            total_files += count
            if diffs:
                failed = True
                print(f"{name}: {len(diffs)} difference(s)")
                for line in diffs:
                    print(f"  {line}")
            else:
                print(f"{name}: matches ({count} files)")
        print(f"total: {total_files} files compared across {len(names)} table(s)")
        return 1 if failed else 0

    for name in names:
        keys = upload_table(name, dry_run=args.dry_run)
        print(f"{name}: {len(keys)} file(s)")
    if args.catalog:
        keys = upload_catalog_tree(args.catalog, dry_run=args.dry_run)
        print(f"catalog: {len(keys)} file(s)")
    if args.extras:
        keys = upload_group_extras(args.extras, dry_run=args.dry_run)
        print(f"extras: {len(keys)} file(s)")
    if args.stac is not None:
        keys = upload_stac(group=(args.stac or None), dry_run=args.dry_run)
        print(f"stac: {len(keys)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
