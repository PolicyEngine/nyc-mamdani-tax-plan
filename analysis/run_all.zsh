#!/bin/zsh -f
# Reproduce every population-run number in the README, from the repository root
# (analysis/households.zsh makes the household examples):
#   zsh -f analysis/run_all.zsh
# Needs data/releases/.../populace_us_2024_acs_local.h5 (see README, "Data").
# Runs one simulation per process, one at a time. Every run reruns; only the New
# York State cut is reused, and only while its manifest's hashes still match.
set -euo pipefail
UV=${UV:-uv}
# /usr/bin/time -l logs each step's maximum resident set size.
py() { /usr/bin/time -l $UV run --frozen python "$@"; }
step() { print -r -- "$(date -u +%H:%M:%SZ) $*"; }

SOURCE=data/releases/microcosm-us-2024-local/populace-us-2024-buildo-acs-local-766b7c7-20261017T030317Z/populace_us_2024_acs_local.h5
NY=data/derived/populace_us_2024_acs_local_ny.h5
NYC=data/derived/populace_us_2024_acs_local_nyc.h5
RUNS=results/runs
mkdir -p $RUNS results/data results/probe

step "tests"
# A failing test doesn't stop the runs (one compute slot covers both), but it
# fails the script at the end, and no result ships while a test fails.
tests_ok=1
/usr/bin/time -l $UV run --frozen pytest -q tests || tests_ok=0

SOURCE_SHA256=3ce781c440a7f933b1d952ff4e9d9f65f4698c64b94d2fad165af0c662838d6c
NY_MANIFEST=results/data/ny_subset_manifest.json
manifest_field() { py -c "import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])" $1 $2; }
sha() { shasum -a 256 $1 | cut -d' ' -f1; }
if [[ -e $NY && -e $NY_MANIFEST ]] \
    && [[ $(manifest_field $NY_MANIFEST output_sha256) == $(sha $NY) ]] \
    && [[ $(manifest_field $NY_MANIFEST source_sha256) == $SOURCE_SHA256 ]]; then
  step "reuse the New York State cut: its hashes match its manifest"
else
  step "cut New York State from the local-area file"
  py analysis/cut_subset.py $SOURCE $NY $NY_MANIFEST
fi
step "cut New York City from the New York State cut"
py analysis/cut_subset.py $NY $NYC results/data/nyc_subset_manifest.json --nyc

for spec in pinned:2024 pinned:2027 baseline:2027 \
    dec2026_marginal:2027 dec2026_whole:2027 \
    campaign_marginal:2027 campaign_whole:2027; do
  scenario=${spec%%:*}; year=${spec##*:}
  step "run $scenario $year"
  py analysis/run_scenario.py $NYC $year $scenario $RUNS/${scenario}_$year.npz
done

step "benchmark gate (recorded in results/gate.json; this file fails it)"
py analysis/benchmark_gate.py $RUNS results results/data/nyc_subset_manifest.json || true

step "record-level diagnostics of the 2024 tail"
py analysis/diagnostics.py $RUNS results/data/nyc_subset_manifest.json results/diagnostics.json

step "summarize"
py analysis/summarize.py $RUNS results results/data/nyc_subset_manifest.json

step "probe the national certified dataset's NYC tail, for comparison"
py analysis/probe_data.py populace_us_2024 2024 results/probe/populace_us_2024_2024.json
if (( ! tests_ok )); then
  step "done, but tests failed"
  exit 1
fi
step "done"
