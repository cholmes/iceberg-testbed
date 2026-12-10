#!/usr/bin/env python3
"""Lay out the published metadata tree, from the committed files alone.

The validator wants the tree a reader fetches: a root ``catalog.json`` with its
two documents and the logo beside it, a ``catalog.json`` per group, and a
``collection.json`` per collection with its documents and styles. That tree is
not the repository's layout. Two things differ, and both are deliberate:

* The root's own ``README.md`` and ``AGENTS.md`` live under
  ``catalog-root/`` in the repository, because the repository root already has
  a ``README.md`` written for a different reader and an ``AGENTS.md`` there
  would be read as instructions for working on this repository. See
  ``layout.ROOT_DOC_DIR``.
* The tables, the tiles and the thumbnails are not in git at all. They are
  referenced by absolute https URL, so a tree staged from the committed files
  is complete for a validator run that does not read asset bytes.

Only tracked files are staged. A scratch file in the working tree is not
something the bucket serves, so it is not something the validator should see.

    uv run --no-project python scripts/stage_published.py /tmp/staged
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402


def tracked(*paths: str) -> list[str]:
    """Repo-relative paths of the tracked files under ``paths``."""
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", *paths],
        cwd=layout.REPO,
        capture_output=True,
        text=True,
        check=True,
    )
    return [p for p in out.stdout.split("\0") if p]


def published_files(
    cfg: dict | None = None, lister=tracked
) -> list[tuple[str, str]]:
    """``(path in the repository, path in the published tree)`` for every file.

    The group directories are taken whole, so a style added beside a
    ``collection.json`` is staged without this list naming it. The root's
    three files are named, because only the root's paths differ between the
    repository and the bucket.
    """
    cfg = cfg or layout.config()
    pairs = [
        (layout.root_doc_source(doc), layout.root_doc_path(doc))
        for doc in layout.DOCUMENTS
    ]
    pairs.append((layout.logo_path(),) * 2)
    pairs.append(("catalog.json",) * 2)
    for group in cfg["groups"]:
        pairs += [(rel,) * 2 for rel in lister(f"{group}/")]
    return pairs


def stage(dest: Path, cfg: dict | None = None, lister=tracked) -> list[str]:
    """Copy the published tree into ``dest``; return the staged paths.

    A file this tree is expected to hold and does not is an error rather than
    a gap in the staged tree: the validator would otherwise report the
    missing document as a catalog defect, which is a much harder thing to
    read than the copy failing here by name.
    """
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    staged = []
    for source, published in published_files(cfg, lister):
        src = layout.REPO / source
        if not src.is_file():
            raise SystemExit(f"{source}: the published tree needs this file and it is not here")
        out = dest / published
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, out)
        staged.append(published)
    return staged


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dest", help="directory to stage into; replaced if it exists")
    ap.add_argument("--quiet", action="store_true", help="print only the count")
    args = ap.parse_args(argv)
    staged = stage(Path(args.dest))
    if not args.quiet:
        for path in staged:
            print(path)
    print(f"staged {len(staged)} files in {args.dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
