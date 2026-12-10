#!/usr/bin/env python3
"""Cut the PMTiles, style and thumbnail of every collection whose visuals are ours.

Group-agnostic. Which collections these are is `layout.has_own_visuals()`;
each one's zoom range, style and framing are in its group's spec module,
reached through `visuals.py`; every path is composed by `layout.py`.

Two cutters, because the two groups start from different files:

* **portolan** -- the hydrography group. `portolan add --pmtiles` runs over a
  copy of the table's prepared Parquet in a scratch Portolan catalog under
  `build/hydro/tiles`: this repository is not itself a Portolan catalog, and
  `portolan add` rewrites its input in place when the Parquet carries no bbox
  covering column, so the cut happens on throwaway copies, never on
  `build/hydro/prepared`. It needs Portolan 0.8.0, and which Portolan runs is
  not left to PATH order: set `PORTOLAN=/path/to/portolan` to name one. On
  the machine this was built on, `uv run` put a conda environment's own
  Portolan (1.0.0a0, broken) ahead of the working 0.8.0 install and ten of
  eleven tables failed inside it, so `main` prints the executable it resolved
  and its `--version` before cutting anything.
* **tippecanoe** -- the standalone group, whose tables are nothing like the
  hydrography ones in size: 58 million points in one, half a million dense
  polygons in another. `portolan add` chooses its own zoom range and
  thinning, and no archive under 300 MB comes out of either of those tables
  without choosing both per table. `tile_source.py` writes the rows to tile,
  and the zoom range and thinning flags are in the collection's `TILING`
  entry, beside the style that has to draw the result.

Both end at `install()`, which is where the published bytes are decided.

    python scripts/tiles.py [NAME ...] [--group GROUP] [--force]
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import prepare_hydro  # noqa: E402
import thumbs  # noqa: E402
import tile_source  # noqa: E402
import visuals  # noqa: E402

def work_dir(name: str) -> Path:
    """The scratch directory this collection's tiles are cut in.

    A function rather than a module constant: the two groups cut in two
    directories, and `layout.py` composes both.
    """
    return layout.tiles_work_dir(layout.group_of(name))


def cutter(name: str) -> str:
    """Which cutter produces this collection's archive: `portolan` or `tippecanoe`."""
    return getattr(visuals.module_of(name), "CUTTER", "tippecanoe")


def portolan_command() -> str:
    """The Portolan command to run: ``$PORTOLAN`` when set, else ``portolan``."""
    return os.environ.get("PORTOLAN") or "portolan"


def resolve_portolan() -> tuple[str, str]:
    """``(resolved path, --version output)`` of the Portolan that will run.

    ``SystemExit`` naming the problem if the command is not on PATH or
    cannot be run: better than cutting ten tables against the wrong
    Portolan and reading its import error eleven times.
    """
    command = portolan_command()
    path = shutil.which(command)
    if path is None:
        raise SystemExit(
            f"portolan not found: {command!r} is not on PATH "
            f"(set PORTOLAN=/path/to/portolan to name one)"
        )
    try:
        result = subprocess.run([path, "--version"], capture_output=True, text=True)
    except OSError as exc:
        raise SystemExit(f"cannot run {path}: {exc}")
    output = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0:
        raise SystemExit(
            f"{path} --version failed (exit {result.returncode}): {output.strip()[-2000:]}"
        )
    return path, output.strip()


def table_names(group: str | None = None) -> list[str]:
    """Every collection whose visuals are cut here, in ``tables.json`` order."""
    return visuals.names(group)


def init_catalog(name: str) -> Path:
    """Create the scratch Portolan catalog this collection is cut in, idempotently."""
    work = work_dir(name)
    work.mkdir(parents=True, exist_ok=True)
    if not (work / ".portolan" / "config.yaml").exists():
        subprocess.run(
            [
                portolan_command(), "init", "--auto",
                "--license", "CC0-1.0",
                "--id", f"iceberg-testbed-{layout.group_of(name)}-tiles",
            ],
            cwd=work, check=True, capture_output=True, text=True,
        )
    return work


def _scratch_artifacts(name: str) -> dict[str, Path]:
    """Where the artifacts ``name``'s cutter produces live in its scratch directory.

    `portolan add` writes all three -- and `install()` republishes only the
    first, for the reasons written there. tippecanoe writes the archive and
    nothing else, so that is all this promises for it.
    """
    item_dir = work_dir(name) / name
    archive = {"pmtiles": item_dir / f"{name}.pmtiles"}
    if cutter(name) != "portolan":
        return archive
    return {
        **archive,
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
    """Cut ``name``'s archive with whichever cutter its group uses.

    Returns what the cutter produced, keyed the way `layout.tiles_path`
    names its ``kind`` argument. Unless ``force``, a collection whose
    artifacts are already in the scratch directory, each with some content,
    is returned as is, with no subprocess, so a re-run after one table
    failed costs nothing for the ones that worked.
    """
    artifacts = _scratch_artifacts(name)
    if not force and _all_present(artifacts):
        return artifacts
    if cutter(name) == "portolan":
        return _cut_with_portolan(name, force=force)
    return _cut_with_tippecanoe(name, force=force)


def _cut_with_tippecanoe(name: str, *, force: bool = False) -> dict[str, Path]:
    """Cut one archive with tippecanoe, over the rows `tile_source.py` writes.

    The zoom range and the thinning flags come from the collection's
    ``TILING`` entry: every one of these tables needed its own, and the
    reason each was chosen is written there. ``-l <name>`` names the one
    vector layer, which is what the style's ``source-layer`` and the asset's
    ``pmtiles:layers`` say.

    The archive is written to a temporary name and moved into place, so an
    interrupted run cannot leave a half-written archive that `_all_present`
    would call up to date.
    """
    if shutil.which("tippecanoe") is None:
        raise SystemExit("tippecanoe not found on PATH: install it to cut PMTiles")

    plan = visuals.tiling(name)
    source = tile_source.export(name, force=force)
    artifacts = _scratch_artifacts(name)
    out = artifacts["pmtiles"]
    out.parent.mkdir(parents=True, exist_ok=True)
    # The temporary name still ends in `.pmtiles`: tippecanoe picks its
    # output format from the extension, and anything else gets an MBTiles
    # file under a PMTiles name.
    partial = out.with_suffix(".partial.pmtiles")
    partial.unlink(missing_ok=True)
    cmd = [
        "tippecanoe", "-o", str(partial), "-l", name, "--force",
        *plan["tippecanoe"], str(source),
    ]
    print("  " + " ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        partial.unlink(missing_ok=True)
        tail = (result.stderr or result.stdout)[-2000:]
        raise SystemExit(f"tippecanoe failed for {name!r}: {tail}")
    if not partial.is_file() or partial.stat().st_size == 0:
        partial.unlink(missing_ok=True)
        raise SystemExit(f"tippecanoe reported success for {name!r} but wrote no archive")
    partial.replace(out)

    found = visuals.pmtiles_zoom(out)
    if found != visuals.tile_zoom(name):
        raise SystemExit(
            f"{name}: the archive tippecanoe cut is zoom {found}, but the style "
            f"declares {visuals.tile_zoom(name)}; the two must agree or MapLibre "
            f"asks for tiles the archive does not hold"
        )
    return artifacts


def _cut_with_portolan(name: str, *, force: bool = False) -> dict[str, Path]:
    """Cut one hydrography archive with `portolan add --pmtiles`.

    Copies ``PREPARED/<name>.parquet`` to ``<work>/<name>/<name>.parquet`` and
    runs `portolan add --pmtiles` over that copy. Returns the three
    artifacts it produced, keyed the same way `layout.tiles_path` names its
    `kind` argument.

    The copy of the Parquet is removed in a ``finally`` once `portolan add`
    returns, whether it succeeded or not, so the scratch directory never
    holds more than one copy at a time.
    """
    if shutil.which("tippecanoe") is None:
        raise SystemExit("tippecanoe not found on PATH: install it to cut PMTiles")

    artifacts = _scratch_artifacts(name)
    work = init_catalog(name)
    item_dir = work / name
    item_dir.mkdir(parents=True, exist_ok=True)
    dest = item_dir / f"{name}.parquet"
    try:
        shutil.copyfile(prepare_hydro.PREPARED / f"{name}.parquet", dest)

        # No reprojection before cutting: the geometry is EPSG:4269 and
        # tippecanoe reads it as lon/lat, but the two differ by under a
        # metre over California, well inside a vector tile's own
        # quantisation.
        cmd = [portolan_command(), "add", str(dest), "--pmtiles", "--datetime", "2025-02-01"]
        if force:
            cmd += ["--force", "--force-pmtiles", "--force-thumbnails"]
        result = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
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
    """Put each artifact beside the real collection; return the repo-relative paths.

    Only the archive comes from the cutter. The style is written by
    `visuals.write()` and the thumbnail is the one `thumbs.py` rendered,
    whichever cutter ran, because neither of the other two artifacts
    `portolan add` writes says anything true about the table:

    * its **style** is a placeholder painting every feature a flat
      `#3388ff`, identical on all eleven hydrography siblings, so the
      collection's own data-driven style is written instead;
    * its **thumbnail** draws a leading subset of a large table's rows, and
      these tables are Hilbert-sorted, so for `nhd-flowline` and
      `nhdplus-catchment` it drew three disconnected patches of California.
      Those two were withheld by hand and the collections went out with no
      thumbnail at all. `thumbs.py` renders from the finished archive, where
      no subset is possible, and `install` publishes that -- so the
      withholding is no longer something a person has to remember to do.
    """
    written = []
    for kind in ("pmtiles", "style", "thumbnail"):
        rel = layout.tiles_path(name, kind)
        dest = layout.REPO / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if kind == "style":
            visuals.write(name)
        elif kind == "thumbnail":
            rendered = thumbs.rendered_path(name)
            if not rendered.is_file() or rendered.stat().st_size == 0:
                raise SystemExit(
                    f"{name}: no rendered thumbnail at {rendered}. Start a chiitiler "
                    f"server and run `python scripts/thumbs.py {name}`; the thumbnail "
                    f"the cutter drew is not published."
                )
            shutil.copyfile(rendered, dest)
        else:
            shutil.copyfile(artifacts["pmtiles"], dest)
        written.append(rel)
    return written


def _human_size(n: int) -> str:
    return f"{n / 1e6:,.1f} MB" if n >= 1e5 else f"{n / 1e3:,.1f} kB"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "names", nargs="*", metavar="NAME",
        help="collections to cut tiles for (default: every one whose visuals are ours)",
    )
    ap.add_argument("--group", help="restrict the default list to one group")
    ap.add_argument(
        "--force", action="store_true",
        help="regenerate the PMTiles and thumbnail even if already up to date",
    )
    args = ap.parse_args(argv)
    names = args.names or table_names(args.group)

    # Once, before anything is cut: which Portolan this run will drive. Only
    # the cutter that needs it is checked, so a standalone-only run does not
    # fail on a machine with no Portolan at all.
    if any(cutter(name) == "portolan" for name in names):
        path, version = resolve_portolan()
        print(f"portolan: {path}\nportolan --version: {version}")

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
