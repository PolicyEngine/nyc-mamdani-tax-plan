#!/bin/zsh -f
# Screen another dataset for NYC's top tail, from the repository root:
#   zsh -f analysis/screen_dataset.zsh <source.h5> <tag>
# Cuts NYC from the source, runs the 2024 benchmark and its gate, and runs the
# 2027 scenarios only if the gate passes. Writes to results/screen/<tag>/.
# The per-unit runs (.npz) and the cut stay local: some builds carry tax-model
# values that may be published only as aggregates.
set -euo pipefail
UV=${UV:-uv}
# /usr/bin/time -l logs each step's maximum resident set size.
py() { /usr/bin/time -l $UV run --frozen python "$@"; }
# STOP_BY (epoch seconds, optional): start no step after it, for a booked slot.
STOP_BY=${STOP_BY:-0}
step() {
  if (( STOP_BY && $(date +%s) > STOP_BY )); then
    print -r -- "$(date -u +%H:%M:%SZ) stop: past STOP_BY, before: $*"
    exit 3
  fi
  print -r -- "$(date -u +%H:%M:%SZ) $*"
}

SOURCE=$1
TAG=$2
OUT=results/screen/$TAG
RUNS=$OUT/runs
CUT=data/derived/${TAG}_nyc.h5
MANIFEST=$OUT/data/nyc_subset_manifest.json
mkdir -p $RUNS $OUT/data

step "cut New York City from $SOURCE"
py analysis/cut_subset.py $SOURCE $CUT $MANIFEST --nyc
step "run pinned 2024"
py analysis/run_scenario.py $CUT 2024 pinned $RUNS/pinned_2024.npz
step "benchmark gate"
if ! py analysis/benchmark_gate.py $RUNS $OUT $MANIFEST; then
  print -r -- "$(date -u +%H:%M:%SZ) done: the 2024 benchmark fails the gate, so no 2027 scenario runs"
  exit 0
fi
for scenario in pinned baseline dec2026_marginal dec2026_whole \
    campaign_marginal campaign_whole; do
  step "run $scenario 2027"
  py analysis/run_scenario.py $CUT 2027 $scenario $RUNS/${scenario}_2027.npz
done
step "summarize"
py analysis/summarize.py $RUNS $OUT $MANIFEST
print -r -- "$(date -u +%H:%M:%SZ) done"
