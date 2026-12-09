#!/usr/bin/env python3
"""Cut PMTiles, a style and a thumbnail for each spatial hydrography collection.

Runs `portolan add --pmtiles` over a copy of each table's prepared Parquet in
a scratch Portolan catalog under `build/hydro/tiles` -- this repository is
not itself a Portolan catalog, and `portolan add` rewrites its input in place
when the Parquet carries no bbox covering column, so the cut happens on
throwaway copies, never on `build/hydro/prepared` -- then copies the three
artifacts it produces beside the real collection.

    python scripts/hydro_tiles.py [NAME ...] [--force]
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import prepare_hydro  # noqa: E402

WORK = layout.REPO / "build" / "hydro" / "tiles"


def table_names() -> list[str]:
    """The spatial tables of ``hydrography``, in ``tables.json`` order."""
    return [n for n in layout.tables_in_group("hydrography") if layout.is_spatial(n)]


def init_catalog() -> Path:
    """Create the scratch Portolan catalog at ``WORK``, idempotently."""
    WORK.mkdir(parents=True, exist_ok=True)
    if not (WORK / ".portolan" / "config.yaml").exists():
        subprocess.run(
            [
                "portolan", "init", "--auto",
                "--license", "CC0-1.0",
                "--id", "iceberg-testbed-hydro-tiles",
            ],
            cwd=WORK, check=True, capture_output=True, text=True,
        )
    return WORK


def _scratch_artifacts(name: str) -> dict[str, Path]:
    """Where the three artifacts for ``name`` live in the scratch catalog."""
    item_dir = WORK / name
    return {
        "pmtiles": item_dir / f"{name}.pmtiles",
        "style": item_dir / "styles" / "default.json",
        "thumbnail": item_dir / f"{name}.thumb.jpg",
    }


def _all_present(artifacts: dict[str, Path]) -> bool:
    """``True`` if every artifact exists and is not zero bytes.

    An earlier run interrupted mid-write can leave an empty ``.pmtiles`` or
    thumbnail; that is not "up to date".
    """
    return all(p.exists() and p.stat().st_size > 0 for p in artifacts.values())


def _missing_or_empty(artifacts: dict[str, Path]) -> list[str]:
    return [
        kind for kind, path in artifacts.items()
        if not path.exists() or path.stat().st_size == 0
    ]


def cut(name: str, *, force: bool = False) -> dict[str, Path]:
    """Cut PMTiles, a style and a thumbnail for ``name`` in the scratch catalog.

    Copies ``PREPARED/<name>.parquet`` to ``WORK/<name>/<name>.parquet`` and
    runs `portolan add --pmtiles` over that copy. Returns the three
    artifacts it produced, keyed the same way `layout.tiles_path` names its
    `kind` argument.

    Unless ``force``, a table whose three artifacts already exist in the
    scratch catalog, each with some content, is returned as is, with no
    copy and no subprocess, so a re-run after one table failed costs
    nothing for the ones that worked. The copy of the Parquet is removed in
    a ``finally`` once `portolan add` returns, whether it succeeded or not,
    so the scratch directory never holds more than one copy at a time.
    """
    if shutil.which("tippecanoe") is None:
        raise SystemExit("tippecanoe not found on PATH: install it to cut PMTiles")

    artifacts = _scratch_artifacts(name)
    if not force and _all_present(artifacts):
        return artifacts

    init_catalog()
    item_dir = WORK / name
    item_dir.mkdir(parents=True, exist_ok=True)
    dest = item_dir / f"{name}.parquet"
    try:
        shutil.copyfile(prepare_hydro.PREPARED / f"{name}.parquet", dest)

        # No reprojection before cutting: the geometry is EPSG:4269 and
        # tippecanoe reads it as lon/lat, but the two differ by under a
        # metre over California, well inside a vector tile's own
        # quantisation.
        cmd = ["portolan", "add", str(dest), "--pmtiles", "--datetime", "2025-02-01"]
        if force:
            cmd += ["--force", "--force-pmtiles", "--force-thumbnails"]
        result = subprocess.run(cmd, cwd=WORK, capture_output=True, text=True)
        if result.returncode != 0:
            tail = (result.stderr or result.stdout)[-2000:]
            raise SystemExit(f"portolan add failed for {name!r}: {tail}")

        bad = _missing_or_empty(artifacts)
        if bad:
            raise SystemExit(
                f"portolan add reported success for {name!r} but left "
                f"{', '.join(bad)} missing or empty"
            )
    finally:
        dest.unlink(missing_ok=True)

    return artifacts


def install(name: str, artifacts: dict[str, Path]) -> list[str]:
    """Copy each artifact beside the real collection; return the repo-relative paths."""
    written = []
    for kind, src in artifacts.items():
        rel = layout.tiles_path(name, kind)
        dest = layout.REPO / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        written.append(rel)
    return written


def _human_size(n: int) -> str:
    return f"{n / 1e6:,.1f} MB" if n >= 1e5 else f"{n / 1e3:,.1f} kB"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "names", nargs="*", metavar="NAME",
        help="table names to cut tiles for (default: every spatial table of hydrography)",
    )
    ap.add_argument(
        "--force", action="store_true",
        help="regenerate the PMTiles and thumbnail even if already up to date",
    )
    args = ap.parse_args(argv)
    names = args.names or table_names()

    succeeded: list[str] = []
    failed: list[str] = []
    for name in names:
        start = time.monotonic()
        already = not args.force and _all_present(_scratch_artifacts(name))
        try:
            artifacts = cut(name, force=args.force)
            install(name, artifacts)
        except (SystemExit, Exception) as exc:
            print(f"FAILED {name}: {exc}")
            failed.append(name)
            continue
        elapsed = time.monotonic() - start
        size = artifacts["pmtiles"].stat().st_size
        if already:
            print(f"{name}: already cut ({_human_size(size)} pmtiles)")
        else:
            print(f"{name}: {_human_size(size)} pmtiles in {elapsed:.1f}s")
        succeeded.append(name)

    if failed:
        print(f"{len(succeeded)} succeeded, {len(failed)} failed: {', '.join(failed)}")
    else:
        print(f"{len(succeeded)} succeeded, 0 failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
