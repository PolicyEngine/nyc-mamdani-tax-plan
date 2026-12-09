#!/bin/zsh -f
# Reproduce every population-run number in the README, from the repository root,
# except the household examples (analysis/households.zsh) and the version
# comparison (analysis/compare_versions.py, which needs a 2.2.2 run; see README):
#   zsh -f analysis/run_all.zsh
# Needs data/releases/.../populace_us_2024_acs_local.h5 and populace_us_2024.h5
# (see README, "Reproduce").
# Runs one simulation per process, one at a time. Every run reruns; the New York
# State and New York City cuts are reused only while their manifests' hashes
# still match.
set -euo pipefail
UV=${UV:-uv}
# /usr/bin/time -l logs each step's maximum resident set size.
py() { /usr/bin/time -l $UV run --frozen python "$@"; }
step() { print -r -- "$(date -u +%H:%M:%SZ) $*"; }

SOURCE=data/releases/microcosm-us-2024-local/populace-us-2024-buildo-acs-local-766b7c7-20261017T030317Z/populace_us_2024_acs_local.h5
NY=data/derived/populace_us_2024_acs_local_ny.h5
NYC=data/derived/populace_us_2024_acs_local_nyc.h5
NATIONAL=data/releases/microcosm-us-2024-national/populace-us-2024-spm-20260915/populace_us_2024.h5
NATIONAL_SHA256=6496cc4393d4d3c6574f76eca231de5898c803b9067645591fd5c4d3e65aee84
NATIONAL_NY=data/derived/populace_us_2024_ny.h5
RUNS=results/runs
mkdir -p $RUNS results/data results/probe data/derived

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
NYC_MANIFEST=results/data/nyc_subset_manifest.json
# Reuse the NYC cut while its manifest's hashes match, so runs on different
# policyengine-us versions read the same file (analysis/compare_versions.py
# checks this).
if [[ -e $NYC && -e $NYC_MANIFEST ]] \
    && [[ $(manifest_field $NYC_MANIFEST output_sha256) == $(sha $NYC) ]] \
    && [[ $(manifest_field $NYC_MANIFEST source_sha256) == $(sha $NY) ]]; then
  step "reuse the New York City cut: its hashes match its manifest"
else
  step "cut New York City from the New York State cut"
  py analysis/cut_subset.py $NY $NYC $NYC_MANIFEST --nyc
fi

for spec in baseline:2024 baseline:2027 \
    dec2026_marginal:2027 dec2026_whole:2027 \
    campaign_marginal:2027 campaign_whole:2027; do
  scenario=${spec%%:*}; year=${spec##*:}
  step "run $scenario $year"
  py analysis/run_scenario.py $NYC $year $scenario $RUNS/${scenario}_$year.npz
done

step "benchmark gate (recorded in results/gate.json; this file fails it)"
# Exit 3 means the dataset fails the gate, which this file does; anything else
# nonzero is a crash.
gate_rc=0
py analysis/benchmark_gate.py $RUNS results $NYC_MANIFEST || gate_rc=$?
(( gate_rc == 0 || gate_rc == 3 )) || { step "the benchmark gate crashed (exit $gate_rc)"; exit $gate_rc; }

step "record-level diagnostics of the 2024 tail"
py analysis/diagnostics.py $RUNS $NYC_MANIFEST results/diagnostics.json

step "summarize"
py analysis/summarize.py $RUNS results $NYC_MANIFEST

step "probe the national certified dataset's NYC tail, for comparison"
[[ $(sha $NATIONAL) == $NATIONAL_SHA256 ]] || { step "the national file's hash differs"; exit 1; }
py analysis/cut_subset.py $NATIONAL $NATIONAL_NY results/probe/populace_us_2024_ny_manifest.json
py analysis/probe_data.py $NATIONAL_NY results/probe/populace_us_2024_ny_manifest.json \
    2024 results/probe/populace_us_2024_2024.json
if (( ! tests_ok )); then
  step "done, but tests failed"
  exit 1
fi
step "done"
