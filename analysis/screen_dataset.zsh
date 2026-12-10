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
mkdir -p $RUNS $OUT/data data/derived

step "cut New York City from $SOURCE"
py analysis/cut_subset.py $SOURCE $CUT $MANIFEST --nyc
step "run baseline 2024"
py analysis/run_scenario.py $CUT 2024 baseline $RUNS/baseline_2024.npz
step "benchmark gate"
# Exit 3 means the build fails the gate; anything else nonzero is a crash.
gate_rc=0
py analysis/benchmark_gate.py $RUNS $OUT $MANIFEST || gate_rc=$?
if (( gate_rc == 3 )); then
  print -r -- "$(date -u +%H:%M:%SZ) done: the 2024 benchmark fails the gate, so no 2027 scenario runs"
  exit 0
elif (( gate_rc != 0 )); then
  print -r -- "$(date -u +%H:%M:%SZ) the benchmark gate crashed (exit $gate_rc)"
  exit $gate_rc
fi
for scenario in baseline dec2026_marginal dec2026_whole \
    campaign_marginal campaign_whole; do
  step "run $scenario 2027"
  py analysis/run_scenario.py $CUT 2027 $scenario $RUNS/${scenario}_2027.npz
done
step "summarize"
py analysis/summarize.py $RUNS $OUT $MANIFEST
print -r -- "$(date -u +%H:%M:%SZ) done"
