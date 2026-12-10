#!/usr/bin/env bash
# Follow-up CPU job (2026-12-07; no H100). It waits until scripts/cpu_fallback_run.sh (null (b) and the T4.1 sweep)
# has finished, then runs:
#   block C: frozen F6 null on CPU, 100 degree-preserving shuffles (seeds 1-100) at the frozen primary scales,
#            all seven conditions, 10 trials (Amendment 3, A3.1)
#   block D: T4.3 stimulation screen, reduced design (Amendment 3, A3.2): src/screen.py
#   then evaluation (t32_evaluate.py) and figures (make_figures.py).
# Resumable: each F6 shuffle writes results/xconn/t32/primary_n10_shuf<seed>/DONE; the screen writes one file per
# (dataset, type). Finished items are skipped on restart.
# Start:  nohup caffeinate -i nice -n 10 bash scripts/cpu_followup.sh >> results/cpu_followup_run.log 2>&1 &
# Stop:   kill the caffeinate PID and the bash PID; then pkill -f "src/t32_run.py|src/screen.py"
# Resume: run the start command again.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-.venv/bin/python}
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-6} MKL_NUM_THREADS=${OMP_NUM_THREADS:-6}
echo "== $(date) follow-up job start; pid $$; OMP_NUM_THREADS=$OMP_NUM_THREADS"
while pgrep -f "scripts/cpu_fallback_run.sh" > /dev/null; do sleep 300; done
echo "== $(date) fallback job finished; starting"
echo "4ad51776d4cc38d9a8c5bb915f83901309f4295ddba435c633fdce932edd4d20  data/calibration_frozen_2026-12-05.md" | shasum -a 256 -c -
echo "5ed9179924f0fa04c021a40a1b5790c1df674b8c44a89451b6926ebe8ea63eeb  data/calibration_amendment1_2026-12-05.md" | shasum -a 256 -c -
echo "ab86b96d80ed6cf027efed5d59f29af715dafc5a35d96baba23c39a612c76868  data/calibration_amendment3_2026-12-07.md" | shasum -a 256 -c -
grep -q "Overall: \*\*PASS\*\*" results/gpu_validation.md || { echo "validation has not passed; stopping"; exit 1; }

echo "== block C: F6 null, seeds 1..100"
for s in $(seq 1 100); do
  d=results/xconn/t32/primary_n10_shuf${s}
  if [ -f "$d/DONE" ]; then echo "skip F6 shuffle $s (done)"; continue; fi
  t0=$(date +%s)
  $PY src/t32_run.py --device cpu --scales primary --n_run 10 --datasets banc male_cns --shuffle_seed "$s"
  if [ -f "$d/rates_banc.parquet" ] && [ -f "$d/rates_male_cns.parquet" ]; then
    echo "finished $(date)" > "$d/DONE"; echo "== F6 shuffle $s done in $(( $(date +%s) - t0 )) s"
  else
    echo "== F6 shuffle $s incomplete"; exit 1
  fi
done

echo "== block D: T4.3 screen"
$PY src/screen.py --device cpu

echo "== evaluate + figures"
$PY src/t32_evaluate.py > results/xconn/evaluate_cpu_followup.log 2>&1 || true
$PY src/make_figures.py || true
echo "== $(date) ALL DONE"
