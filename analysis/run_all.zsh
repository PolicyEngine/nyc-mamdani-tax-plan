#!/bin/zsh -f
# Reproduce every number in the README, from the repository root:
#   zsh -f analysis/run_all.zsh
# Needs data/releases/.../populace_us_2024_acs_local.h5 (see README, "Data").
# Runs one simulation per process, one at a time. Finished runs are skipped.
set -euo pipefail
UV=${UV:-uv}
py() { $UV run --frozen python "$@"; }
step() { print -r -- "$(date -u +%H:%M:%SZ) $*"; }

SOURCE=data/releases/microcosm-us-2024-local/populace-us-2024-buildo-acs-local-766b7c7-20261017T030317Z/populace_us_2024_acs_local.h5
NY=data/derived/populace_us_2024_acs_local_ny.h5
NYC=data/derived/populace_us_2024_acs_local_nyc.h5
RUNS=results/runs
mkdir -p $RUNS results/data results/probe

step "tests"
$UV run --frozen pytest -x -q tests

if [[ ! -e $NY ]]; then
  step "cut New York State from the local-area file"
  py analysis/cut_subset.py $SOURCE $NY results/data/ny_subset_manifest.json
fi
if [[ ! -e $NYC ]]; then
  step "cut New York City from the New York State cut"
  py analysis/cut_subset.py $NY $NYC results/data/nyc_subset_manifest.json --nyc
fi

for spec in pinned:2024 pinned:2027 baseline:2027 \
    dec2026_marginal:2027 dec2026_whole:2027 \
    campaign_marginal:2027 campaign_whole:2027; do
  scenario=${spec%%:*}; year=${spec##*:}
  out=$RUNS/${scenario}_$year.npz
  if [[ ! -e $out ]]; then
    step "run $scenario $year"
    py analysis/run_scenario.py $NYC $year $scenario $out
  fi
done

step "summarize"
py analysis/summarize.py $RUNS results

if [[ ! -e results/probe/populace_us_2024_2024.json ]]; then
  step "probe the national certified dataset's NYC tail, for comparison"
  py analysis/probe_data.py populace_us_2024 2024 results/probe/populace_us_2024_2024.json
fi
step "done"
