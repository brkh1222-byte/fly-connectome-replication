#!/usr/bin/env bash
# *** NOT USED (2026-12-07): no H100 is available; all compute runs on CPU via scripts/cpu_fallback_run.sh and
# *** scripts/cpu_followup.sh (plan_changes item 33). Kept for reference only.
# Ready-to-run H100 job for the FROZEN analysis (notes/calibration.md, "Frozen 2026-12-05").
#
# What it does, in order:
#   0. checks that notes/calibration.md still has the frozen sha256;
#   1. re-runs the PyTorch-vs-Brian2 validation on the GPU (T2.2) and stops if it does not PASS;
#   2. runs T3.2 with the frozen settings (primary scales, 30 trials) on CUDA;
#   3. runs the sensitivity scales (rule C, raw) with 30 trials;
#   4. runs the T4.2 nulls: N_SHUF frozen F6 shuffles, and N_SHUF_B (=100) Amendment-1 null (b) shuffles
#      re-scaled to the R1 reference (each needs a rule-D search, ~10 short R1 runs, before stimulating);
#      null (a) (1000 type-label permutations) is computed in step 5 from the saved rates; it is cheap;
#   5. evaluates everything (replication table, agreement, null summary).
#
# TIME ESTIMATES. Measured on the 8-core CPU laptop: one 30-trial x 1 s condition takes ~2 min
# (FlyWire/BANC); one 10-trial condition takes ~40 s. The H100 estimates ASSUME a 5-10x speed-up and are
# UNTESTED; check them against the wall_s values the first block prints.
#   block                         CPU (measured/extrapolated)   H100 (assumed)
#   1  validation (Brian2 on CPU)  ~30-60 min                    ~30-60 min (Brian2 does not use the GPU)
#   2  T3.2 primary, 28 cond       ~1 h                          ~6-12 min
#   3  sensitivity, 28 cond x30    ~1 h                          ~6-12 min
#   3b Amendment 2 exploratory     ~1 h                          ~6-12 min
#   4  F6 null, 100 shuffles       ~15 h                         ~1.5-3 h
#   4b null (b), 100 shuffles      ~20 h (incl. rule-D search)   ~2-4 h
#   5  T4.1 sweep, 24 variants     ~19 h                         ~2-4 h
#   6  evaluation + figures        ~5 min                        ~5 min (CPU)
# Total on the H100: roughly 7-12 h.
#
# Before running:
#   * copy the repo plus data/std/ and data/raw/flywire/shiu/ to the machine
#     (data is git-ignored; nothing is downloaded here, and flywire.ai/Codex/CAVE are never used);
#   * conda env create -f environment.yml && conda activate fly-connectome
#   * run from the repo root:  bash scripts/h100_run.sh 2>&1 | tee results/h100_run.log
# Settings can be overridden: N_SHUF=200 bash scripts/h100_run.sh
set -euo pipefail
cd "$(dirname "$0")/.."
N_SHUF=${N_SHUF:-100}        # frozen F6 null (degree-preserving shuffle at the frozen scale)
N_SHUF_B=${N_SHUF_B:-100}    # Amendment 1 null (b): shuffles re-scaled to the R1 reference (rule D)
PY=${PY:-python}
FROZEN_SHA=4ad51776d4cc38d9a8c5bb915f83901309f4295ddba435c633fdce932edd4d20

echo "== 0. frozen plan check"
cmp -s notes/calibration.md data/calibration_frozen_2026-12-05.md 2>/dev/null \
  || echo "note: notes/calibration.md differs from the frozen copy (amendments are allowed; check they are dated)"
echo "$FROZEN_SHA  data/calibration_frozen_2026-12-05.md" | sha256sum -c -
echo "5ed9179924f0fa04c021a40a1b5790c1df674b8c44a89451b6926ebe8ea63eeb  data/calibration_amendment1_2026-12-05.md" | sha256sum -c -

echo "== 1. GPU validation (T2.2)"
$PY src/validate_lif.py --device cuda
grep -q "Overall: \*\*PASS\*\*" results/gpu_validation.md || { echo "validation did not pass; stopping"; exit 1; }

echo "== 2. T3.2 primary (30 trials)"
$PY src/t32_run.py --device cuda --scales primary --n_run 30

echo "== 3. sensitivity scales (30 trials)"
$PY src/t32_run.py --device cuda --scales ruleC --n_run 30 --datasets banc male_cns
$PY src/t32_run.py --device cuda --scales raw   --n_run 30 --datasets banc male_cns
# (t32_evaluate.py uses, per scale, the run with the most trials)

echo "== 3b. Amendment 2 (EXPLORATORY): male CNS x0.65 / x0.70, BANC right / both sides (30 trials)"
$PY src/t32_run.py --device cuda --scales explA2_065 --n_run 30 --datasets male_cns
$PY src/t32_run.py --device cuda --scales explA2_070 --n_run 30 --datasets male_cns
$PY src/t32_run.py --device cuda --scales primary --n_run 30 --datasets banc --side right
$PY src/t32_run.py --device cuda --scales primary --n_run 30 --datasets banc --side both

echo "== 4. T4.2 null, $N_SHUF shuffles"
for s in $(seq 1 "$N_SHUF"); do
  $PY src/t32_run.py --device cuda --scales primary --n_run 10 --datasets banc male_cns --shuffle_seed "$s"
done

echo "== 4b. Amendment 1 null (b), $N_SHUF_B re-scaled shuffles (seeds 1001..)"
for s in $(seq 1001 $((1000 + N_SHUF_B))); do
  $PY src/t32_run.py --device cuda --scales primary --n_run 10 --datasets banc male_cns --shuffle_seed "$s" --rescale_r1
done

echo "== 5. T4.1 robustness sweep: {count, input_fraction} x threshold {1,3,5} x Poisson edge noise {0,1,2,3}"
echo "   (every variant re-calibrated with rule D; 30 trials; null (a) p-values per variant)"
$PY src/sweep.py --device cuda --n_run 30

echo "== 6. evaluate (replication table, agreement, F6 null, null (a) with 1000 label permutations, null (b), A2) + figures"
$PY src/t32_evaluate.py
$PY src/make_figures.py
echo "done"
