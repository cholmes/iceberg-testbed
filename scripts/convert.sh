#!/bin/bash
# Convert each source GeoParquet (scripts/sources.tsv) into a static Iceberg v3
# table with `gpio convert iceberg` (geoparquet-io PR #1482).
# The third column of sources.tsv holds per-table layout options; the two
# tables with none keep the command's defaults, as controls.
# Usage: scripts/convert.sh [name ...]   (default: every row of sources.tsv)
set -uo pipefail
cd "$(dirname "$0")/.."
GPIO_DIR="${GPIO_DIR:-$HOME/repos/geoparquet-io-worktrees/iceberg-build}"
# The published-path shape (standalone/<name>/table) lives in scripts/layout.py;
# this is the one place it is duplicated outside it, because this script runs
# gpio from another checkout entirely and has no Python of its own to import
# layout.py from.
ROOT="${ROOT:-https://data.source.coop/portolan-mirrors/iceberg-testbed}"
gpio() { (cd "$GPIO_DIR" && uv run -q --with "duckdb==2.0.1" --with fastavro gpio "$@"); }
HERE="$PWD"
while IFS=$'\t' read -r name src opts; do
  if [ $# -gt 0 ] && [[ ! " $* " =~ " $name " ]]; then continue; fi
  in="$HERE/build/src/$name.parquet"; sorted="$HERE/build/sorted/$name.parquet"; out="$HERE/build/tables/$name"
  mkdir -p "$HERE/build/sorted" "$HERE/build/logs"
  echo "=== $name"
  if [ ! -f "$sorted" ]; then
    /usr/bin/time -l bash -c "cd '$GPIO_DIR' && uv run -q --with duckdb==2.0.1 --with fastavro gpio sort hilbert '$in' '$sorted'" > "$HERE/build/logs/$name.sort.log" 2>&1 \
      || { echo "SORT FAILED (see build/logs/$name.sort.log)"; tail -5 "$HERE/build/logs/$name.sort.log"; continue; }
  fi
  /usr/bin/time -l bash -c "cd '$GPIO_DIR' && uv run -q --with duckdb==2.0.1 --with fastavro gpio convert iceberg '$sorted' '$out' --overwrite --location '$ROOT/standalone/$name/table' $opts" > "$HERE/build/logs/$name.convert.log" 2>&1 \
    || { echo "CONVERT FAILED"; tail -8 "$HERE/build/logs/$name.convert.log"; continue; }
  grep -E "real|maximum resident" "$HERE/build/logs/$name.sort.log" "$HERE/build/logs/$name.convert.log" 2>/dev/null | awk '{printf "  %s\n",$0}'
  du -sh "$out" | awk '{print "  size",$1}'; ls "$out/data" | wc -l | awk '{print "  data files",$1}'
done < scripts/sources.tsv
