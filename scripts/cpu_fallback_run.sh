#!/usr/bin/env bash
# CPU fallback for the heavy blocks while no H100 is available (round 6, 2026-12-06).
#   block A: Amendment-1 null (b), 100 degree-preserving shuffles re-scaled with rule D (seeds 1001-1100,
#            all seven frozen conditions, 10 trials) -- the same as block 4b of scripts/h100_run.sh
#   block B: T4.1 robustness sweep (src/sweep.py, 24 variants, 30 trials) -- block 5 of h100_run.sh
# The F6 null is NOT run here.
#
# Resumable: each shuffle writes results/xconn/t32/primary_n10_shuf<seed>_r1/ and then a DONE marker;
# each sweep variant writes results/sweep/<variant>/DONE.json. Anything already done is skipped.
# Start (detached, low priority, keeps the Mac awake, leaves >= 2 of 8 cores free):
#   nohup caffeinate -i nice -n 10 bash scripts/cpu_fallback_run.sh >> results/cpu_fallback_run.log 2>&1 &
# Stop:   kill <PID of caffeinate>   (or: pkill -f cpu_fallback_run.sh; pkill -f "t32_run.py|sweep.py")
# Resume: run the start command again.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-.venv/bin/python}
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-6} MKL_NUM_THREADS=${OMP_NUM_THREADS:-6}
FIRST=${FIRST:-1001}; LAST=${LAST:-1100}

echo "== $(date) start; pid $$; OMP_NUM_THREADS=$OMP_NUM_THREADS"
echo "== frozen plan / amendment hash checks (same as h100_run.sh)"
echo "4ad51776d4cc38d9a8c5bb915f83901309f4295ddba435c633fdce932edd4d20  data/calibration_frozen_2026-12-05.md" | shasum -a 256 -c -
echo "5ed9179924f0fa04c021a40a1b5790c1df674b8c44a89451b6926ebe8ea63eeb  data/calibration_amendment1_2026-12-05.md" | shasum -a 256 -c -
grep -q "Overall: \*\*PASS\*\*" results/gpu_validation.md || { echo "validation has not passed; stopping"; exit 1; }

echo "== block A: null (b), seeds $FIRST..$LAST"
for s in $(seq "$FIRST" "$LAST"); do
  d=results/xconn/t32/primary_n10_shuf${s}_r1
  if [ -f "$d/DONE" ]; then echo "skip shuffle $s (done)"; continue; fi
  t0=$(date +%s)
  $PY src/t32_run.py --device cpu --scales primary --n_run 10 --datasets banc male_cns --shuffle_seed "$s" --rescale_r1
  if [ -f "$d/rates_banc.parquet" ] && [ -f "$d/rates_male_cns.parquet" ]; then
    echo "finished $(date)" > "$d/DONE"; echo "== shuffle $s done in $(( $(date +%s) - t0 )) s"
  else
    echo "== shuffle $s incomplete"; exit 1
  fi
done

echo "== block B: T4.1 sweep"
$PY src/sweep.py --device cpu --n_run 30

echo "== evaluate"
$PY src/t32_evaluate.py > results/xconn/evaluate_cpu_fallback.log 2>&1 || true
echo "== $(date) ALL DONE"
