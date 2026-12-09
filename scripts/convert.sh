#!/bin/bash
# Convert each source GeoParquet (scripts/sources.tsv, or $SOURCES) into a
# static Iceberg v3 table with `gpio convert iceberg` (geoparquet-io PR #1482).
# The third column of the sources file holds per-table layout options; the
# tables with none keep the command's defaults, as controls.
# Usage: scripts/convert.sh [name ...]   (default: every row of $SOURCES)
set -uo pipefail
cd "$(dirname "$0")/.."
GPIO_DIR="${GPIO_DIR:-$HOME/repos/geoparquet-io-worktrees/iceberg-build}"
SOURCES="${SOURCES:-scripts/sources.tsv}"
IN_DIR="${IN_DIR:-build/src}"
# When set, the input for each table is already Hilbert-sorted (by, e.g.,
# prepare_hydro.py over one frame shared across tables, which `gpio sort
# hilbert` cannot do -- it fits the frame to each file) and the sort step
# below is skipped: $IN_DIR/$name.parquet is converted directly.
PRESORTED="${PRESORTED:-}"
gpio() { (cd "$GPIO_DIR" && uv run -q --with "duckdb==2.0.1" --with fastavro gpio "$@"); }
HERE="$PWD"
while IFS=$'\t' read -r name src opts; do
  if [ $# -gt 0 ] && [[ ! " $* " =~ " $name " ]]; then continue; fi
  in="$HERE/$IN_DIR/$name.parquet"; out="$HERE/build/tables/$name"
  loc="$(python scripts/layout.py --location "$name")"
  mkdir -p "$HERE/build/sorted" "$HERE/build/logs"
  echo "=== $name"
  if [ -n "$PRESORTED" ]; then
    sorted="$in"
  else
    sorted="$HERE/build/sorted/$name.parquet"
    if [ ! -f "$sorted" ]; then
      /usr/bin/time -l bash -c "cd '$GPIO_DIR' && uv run -q --with duckdb==2.0.1 --with fastavro gpio sort hilbert '$in' '$sorted'" > "$HERE/build/logs/$name.sort.log" 2>&1 \
        || { echo "SORT FAILED (see build/logs/$name.sort.log)"; tail -5 "$HERE/build/logs/$name.sort.log"; continue; }
    fi
  fi
  /usr/bin/time -l bash -c "cd '$GPIO_DIR' && uv run -q --with duckdb==2.0.1 --with fastavro gpio convert iceberg '$sorted' '$out' --overwrite --location '$loc' $opts" > "$HERE/build/logs/$name.convert.log" 2>&1 \
    || { echo "CONVERT FAILED"; tail -8 "$HERE/build/logs/$name.convert.log"; continue; }
  grep -E "real|maximum resident" "$HERE/build/logs/$name.sort.log" "$HERE/build/logs/$name.convert.log" 2>/dev/null | awk '{printf "  %s\n",$0}'
  du -sh "$out" | awk '{print "  size",$1}'; ls "$out/data" | wc -l | awk '{print "  data files",$1}'
done < "$SOURCES"
