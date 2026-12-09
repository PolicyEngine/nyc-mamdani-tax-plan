#!/bin/zsh -f
# Make the household examples twice and check that the two runs match, from the
# repository root:
#   zsh -f analysis/households.zsh
# Run 1 writes results/households.{json,md,svg}; run 2 writes to a temporary
# folder. results/runs/households.log records each run's time, peak memory and
# output hashes. The script fails if any output differs between the runs.
set -euo pipefail
cd ${0:A:h}/..
LOG=results/runs/households.log
tmp=$(mktemp -d ${TMPDIR:-/tmp}/households.XXXXXX)
outs=(households.json households.md households.svg)
{
  print -r -- "analysis/households.py sha256 $(shasum -a 256 analysis/households.py | cut -c1-64)"
  print -r -- "analysis/households.py.lock sha256 $(shasum -a 256 analysis/households.py.lock | cut -c1-64)"
  for f in analysis/reform.py analysis/situations.py; do
    print -r -- "$f sha256 $(shasum -a 256 $f | cut -c1-64)"
  done
  for i dir in 1 results 2 $tmp; do
    print -r -- "$(date -u +%FT%TZ) run $i"
    /usr/bin/time -l uv run --frozen --script analysis/households.py $dir 2> $tmp/stderr.$i \
      | grep -v '^$'
    grep -E ' real | maximum resident set size' $tmp/stderr.$i
    for f in $outs; do print -r -- "  $f $(shasum -a 256 $dir/$f | cut -c1-64)"; done
  done
} > $LOG
for f in $outs; do
  cmp -s results/$f $tmp/$f || { print -r -- "MISMATCH $f" | tee -a $LOG; exit 1; }
done
print -r -- "outputs of runs 1 and 2 are byte-identical" | tee -a $LOG
rm -r $tmp
