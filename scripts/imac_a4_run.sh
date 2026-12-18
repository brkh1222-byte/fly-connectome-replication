#!/usr/bin/env bash
# Amendment 4 (notes/calibration.md, 2026-12-15): end-to-end re-run on the student's iMac.
# Plain-language instructions: notes/imac_run_instructions.md
#
#   bash scripts/imac_a4_run.sh --check    quick checks only (Python env, frozen-plan hashes, data URLs reachable,
#                                          disk space). No download, no simulation. A few minutes.
#   bash scripts/imac_a4_run.sh --smoke    tiny SYNTHETIC networks in a temporary copy: tests the whole A4 code
#                                          path in a few minutes. Touches nothing in this folder.
#   bash scripts/imac_a4_run.sh --start    THE ONE COMMAND: starts the full run in the background (low priority,
#                                          6 of 8 cores, Mac kept awake) and returns at once.
#   bash scripts/imac_a4_run.sh --status   progress report (safe to run any time)
#   bash scripts/imac_a4_run.sh --stop     stop the run (finished parts are kept; --start resumes)
#   bash scripts/imac_a4_run.sh --run      the full run in the foreground (what --start runs; for debugging)
#
# The full run, in order (every step is resumable; finished steps are skipped on restart):
#   1  Python environment (.venv; created if missing)
#   2  frozen-plan checks: sha256 of every frozen/amended state of notes/calibration.md; validation PASS
#   3  download the three connectomes, ONLY from Zenodo (10.5281/zenodo.10676866; plus Shiu's MIT model files
#      and the FlyWire annotations from GitHub, pinned commits, as src/get_flywire.py always did), the Janelia
#      bucket gs://flyem-male-cns/v1.0/ (anonymous HTTPS) and Harvard Dataverse (doi:10.7910/DVN/7WTH1N)
#   4  standardise + type matching, then check the rebuilt data against the committed results
#   5  count variants: re-check the first sweep's 36 scales with the A4 rule-D checks (R1 only; also tests that
#      this machine reproduces the frozen FlyWire R1 response of 5,024)
#   6  Amendment-4 sweep: 12 input_fraction variants x 3 datasets x 7 conditions x 30 trials
#   7  report + figure (results/sweep_a4/a4_report.json, results/figures/fig7_sweep_a4.png)
set -euo pipefail
cd "$(dirname "$0")/.."
REPO="$(pwd)"
LOCAL=results_local
LOG=$LOCAL/imac_a4_run.log
PIDF=$LOCAL/imac_a4_run.pid
STAGE=$LOCAL/imac_a4_stage.txt
OUT=results/sweep_a4
mkdir -p "$LOCAL"
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 VECLIB_MAXIMUM_THREADS=6 OPENBLAS_NUM_THREADS=6 PYTHONUNBUFFERED=1
PY=.venv/bin/python
NICE=10

# sha256 of notes/calibration.md at each frozen state (notes/plan_changes.md items 9, 21, 30, 34, 41).
# A state is checked by hashing the file up to the line before the next "## Amendment" header, so every hash can be
# re-checked from the committed file alone.
H_FROZEN=4ad51776d4cc38d9a8c5bb915f83901309f4295ddba435c633fdce932edd4d20
H_A1=5ed9179924f0fa04c021a40a1b5790c1df674b8c44a89451b6926ebe8ea63eeb
H_A2=9003af9af7f5478806fb6ec45a22188331d29c1e40f1e7440cc49c17ceb8526e
H_A3=ab86b96d80ed6cf027efed5d59f29af715dafc5a35d96baba23c39a612c76868
H_A4=35907efd32a9934733b56cfda7d981ea77c585ec142ca9f076aafdc0f3388363

say() { echo "== $(date '+%Y-%m-%d %H:%M:%S') $*"; }
stage() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" > "$STAGE"; say "STAGE: $*"; }
die() { say "STOPPED: $*"; echo "$(date '+%Y-%m-%d %H:%M:%S') STOPPED: $*" > "$STAGE"; exit 1; }

prefix_hash() {  # $1 = header that starts the NEXT section; hash of the file before it (minus the blank line)
  local n; n=$(grep -n "^$1" notes/calibration.md | head -1 | cut -d: -f1)
  [ -n "$n" ] || { echo "missing-header"; return; }
  head -n $((n - 2)) notes/calibration.md | shasum -a 256 | cut -d' ' -f1
}

check_hashes() {
  local ok=1 h
  for pair in "## Amendment 1:$H_FROZEN:frozen plan (2026-12-05)" "## Amendment 2:$H_A1:after Amendment 1" \
              "## Amendment 3:$H_A2:after Amendment 2" "## Amendment 4:$H_A3:after Amendment 3"; do
    IFS=: read -r hdr want label <<< "$pair"
    h=$(prefix_hash "$hdr")
    if [ "$h" = "$want" ]; then say "hash OK   $label"; else say "hash FAIL $label ($h)"; ok=0; fi
  done
  h=$(shasum -a 256 notes/calibration.md | cut -d' ' -f1)
  if [ "$h" = "$H_A4" ]; then say "hash OK   whole file after Amendment 4"; else say "hash FAIL whole file ($h)"; ok=0; fi
  grep -q "Overall: \*\*PASS\*\*" results/gpu_validation.md && say "validation PASS (results/gpu_validation.md)" \
    || { say "validation has not passed"; ok=0; }
  [ $ok = 1 ]
}

pick_python() {
  for c in python3.14 python3.13 python3.12 python3.11 python3; do
    if command -v "$c" > /dev/null && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
      echo "$c"; return
    fi
  done
  echo ""
}

ensure_venv() {
  local mods="import numpy, scipy, pandas, pyarrow, matplotlib, yaml, requests, torch"
  if [ -x "$PY" ] && "$PY" -c "$mods" 2> /dev/null; then say "Python environment OK ($("$PY" --version))"; return; fi
  local base; base=$(pick_python)
  [ -n "$base" ] || die "no Python >= 3.10 found. Install Python 3.12 from python.org, then run again."
  say "creating .venv with $base"
  "$base" -m venv .venv
  "$PY" -m pip install --quiet --upgrade pip
  "$PY" -m pip install --quiet numpy scipy pandas pyarrow matplotlib pyyaml requests tqdm torch \
    || die "pip install failed (no internet, or no PyTorch wheel for this Python). Try Python 3.12 from python.org."
  "$PY" -c "$mods" || die "packages installed but cannot be imported"
  say "Python environment ready ($("$PY" --version))"
}

record_env() {
  mkdir -p "$OUT"
  {
    echo "git_commit: $(git rev-parse HEAD 2> /dev/null || echo unknown)"
    echo "git_branch: $(git rev-parse --abbrev-ref HEAD 2> /dev/null || echo unknown)"
    echo "machine: $(sysctl -n machdep.cpu.brand_string 2> /dev/null || uname -m); cores: $(sysctl -n hw.ncpu 2> /dev/null || echo ?)"
    echo "macOS: $(sw_vers -productVersion 2> /dev/null || uname -r)"
    echo "python: $("$PY" --version 2>&1)"
    echo "threads: OMP_NUM_THREADS=$OMP_NUM_THREADS; nice: $NICE"
    echo "packages:"
    "$PY" -m pip freeze 2> /dev/null | grep -iE "^(numpy|scipy|pandas|pyarrow|torch|matplotlib)=="
  } > "$OUT/environment.txt"
}

disk_free_gb() { df -g . | awk 'NR==2 {print $4}'; }

status() {
  echo "Amendment 4 run status ($(date '+%Y-%m-%d %H:%M'))"
  if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2> /dev/null; then echo "  running: YES (pid $(cat "$PIDF"))"
  else echo "  running: no"; fi
  if [ -f "$STAGE" ]; then echo "  stage:   $(cat "$STAGE")"; fi
  local nv nd
  nv=$( (ls "$OUT"/count_*/DONE_verify.json 2> /dev/null || true) | wc -l | tr -d ' ')
  nd=$( (ls "$OUT"/input_fraction_*/DONE.json 2> /dev/null || true) | wc -l | tr -d ' ')
  echo "  count-variant checks done: $nv / 12"
  echo "  A4 input_fraction variants done: $nd / 12"
  if [ "$nd" -gt 0 ]; then
    "$PY" - "$OUT" "$nd" << 'EOF' 2> /dev/null || true
import json, sys, glob
out, nd = sys.argv[1], int(sys.argv[2])
el = [json.load(open(f)).get("elapsed_s", 0) for f in glob.glob(f"{out}/input_fraction_*/DONE.json")]
m = sum(el) / len(el) / 3600
print(f"  mean time per variant so far: {m:.1f} h; about {m * (12 - nd):.0f} h left for the sweep")
EOF
  fi
  for d in "$OUT"/input_fraction_*; do
    if [ -d "$d" ] && [ ! -f "$d/DONE.json" ]; then echo "  in progress: $(basename "$d"): $(ls "$d" | tr '\n' ' ')"; fi
  done
  if [ -f "$OUT/ALL_DONE.json" ]; then echo "  ALL DONE: $(cat "$OUT/ALL_DONE.json")"; fi
  echo "  last log lines ($LOG):"
  (tail -n 5 "$LOG" 2> /dev/null || true) | cut -c1-160 | sed 's/^/    /'
}

full_run() {
  say "Amendment 4 run start; pid $$; $(git rev-parse --abbrev-ref HEAD 2> /dev/null) @ $(git rev-parse --short HEAD 2> /dev/null)"
  say "load: $(uptime | sed 's/.*load averages*: //'); free disk: $(disk_free_gb) GB"
  [ "$(disk_free_gb)" -ge 12 ] || die "less than 12 GB free disk space (need about 8 GB for data plus room)"

  stage "1/7 Python environment"; ensure_venv; record_env
  stage "2/7 frozen-plan checks"; check_hashes || die "frozen plan hash or validation check failed; do not run"
  if ! git diff --quiet HEAD -- src scripts config notes/calibration.md 2> /dev/null; then
    die "src/, scripts/, config/ or notes/calibration.md differ from the committed version; commit or discard first"
  fi

  stage "3/7 download (Zenodo, Janelia GCS, Harvard Dataverse)"
  if [ ! -f data/raw/.a4_downloaded ]; then
    "$PY" src/get_flywire.py || die "FlyWire download failed (run --start again to resume the download)"
    "$PY" src/get_male_cns.py || die "male CNS download failed (run --start again to resume)"
    "$PY" src/get_banc.py || die "BANC download failed (run --start again to resume)"
    date > data/raw/.a4_downloaded
  else
    say "downloads already complete (data/raw/.a4_downloaded)"
  fi

  stage "4/7 standardise, match types, verify against committed results"
  if [ ! -f data/std/.a4_standardised ]; then
    local committed=$LOCAL/committed_dataset_summary.csv
    git show HEAD:results/dataset_summary.csv > "$committed"
    "$PY" src/standardise.py || { git checkout -- results/dataset_summary.csv; die "standardise.py failed"; }
    "$PY" src/match_types.py || die "match_types.py failed"
    if ! git diff --quiet -- results/type_match_coverage.md; then
      git diff --stat -- results/type_match_coverage.md
      git checkout -- results/dataset_summary.csv results/type_match_coverage.md
      die "rebuilt type matching differs from the committed results/type_match_coverage.md"
    fi
    "$PY" src/a4_verify_data.py --committed_summary "$committed" \
      || { git checkout -- results/dataset_summary.csv; die "rebuilt data differ from the committed results (see $OUT/data_check.json)"; }
    git checkout -- results/dataset_summary.csv 2> /dev/null || true  # identical anyway; keep the committed file
    date > data/std/.a4_standardised
  else
    say "standardised data already verified (data/std/.a4_standardised)"
  fi

  stage "5/7 count variants: re-check first-sweep scales (R1 only)"
  "$PY" src/sweep.py --device cpu --calibration a4 --norms count --out "$OUT" --verify_scales_from results/sweep \
    || die "count-variant check failed"
  "$PY" - << 'EOF' || die "this machine does not reproduce the frozen FlyWire R1 response (see results/sweep_a4)"
import json, sys
v = json.load(open("results/sweep_a4/count_thr1_noise0_seed0/verify_flywire.json"))
dev = abs(v["r1_now"] - 5024) / 5024
print(f"frozen FlyWire R1 at s = 1: {v['r1_now']} (frozen 5,024; deviation {dev:.2%}; exact: {v['reproduced_exactly']})")
sys.exit(0 if dev <= 0.02 else 1)
EOF

  stage "6/7 Amendment-4 sweep (12 input_fraction variants)"
  "$PY" src/sweep.py --device cpu --calibration a4 --norms input_fraction --out "$OUT" --n_run 30 \
    || die "A4 sweep stopped with an error (run --start again to resume)"

  stage "7/7 report and figure"
  "$PY" src/a4_report.py || die "report failed"
  "$PY" - << EOF
import json, time, subprocess
c = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
json.dump({"finished": time.ctime(), "git_commit": c}, open("$OUT/ALL_DONE.json", "w"))
EOF
  stage "ALL DONE"
  say "ALL DONE. Next: see notes/imac_run_instructions.md, section 'When it is finished'."
}

smoke() {
  local tmp; tmp=$(mktemp -d "${TMPDIR:-/tmp}/a4smoke.XXXXXX")
  say "smoke test in $tmp (synthetic networks; nothing in this folder is changed)"
  ensure_venv
  local py="$REPO/$PY"
  rsync -a --exclude .venv --exclude data --exclude results_local --exclude .git --exclude results/sweep_a4 ./ "$tmp/"
  (
    cd "$tmp"
    "$py" src/calib_a4.py --selftest || exit 1
    "$py" src/a4_smoke_data.py --root "$tmp" --n 2000 || exit 1
    # rule-D path (small target) and rule-C path (target inside the synthetic network's jump), 2 variants each
    "$py" src/sweep.py --calibration a4 --norms input_fraction --thresholds 1 5 --noise 0 --n_run 2 --t_run 200 \
      --out results/sweep_a4 --smoke_r1_target 72 > smoke_D.log 2>&1 || exit 1
    "$py" src/sweep.py --calibration a4 --norms input_fraction --thresholds 1 --noise 0 --n_run 2 --t_run 200 \
      --out results/sweep_a4_C --rates_dir results_local/C --smoke_r1_target 400 > smoke_C.log 2>&1 || exit 1
    "$py" src/sweep.py --calibration a4 --norms count --thresholds 1 --noise 0 --out results/sweep_a4 \
      --verify_scales_from results/sweep --smoke_r1_target 72 > smoke_verify.log 2>&1 || exit 1
    "$py" src/a4_report.py > smoke_report.log || exit 1
    "$py" src/a4_dependence_check.py > /dev/null || exit 1
    "$py" src/a4_diagnose_calibration.py > /dev/null || exit 1
    "$py" - << 'EOF'
import json, pandas as pd
c = pd.read_csv("results/sweep_a4/summary_calibration.csv")
c2 = pd.read_csv("results/sweep_a4_C/summary_calibration.csv")
r = pd.read_csv("results/sweep_a4/summary_replication.csv")
v = pd.read_csv("results/sweep_a4/summary_count_verification.csv")
ok = len(c) == 6 and set(c[c.variant.str.contains("thr1_")].rule) == {"D"} and set(c2.rule) == {"C"} and len(r) == 2 * 3 * 7 and len(v) == 3
ok &= json.load(open("results/sweep_a4/a4_report.json"))["(1) n input_fraction variants finished"] == 2
print("rule-D path:", c[["variant", "dataset", "rule", "scale"]].to_string(index=False))
print("rule-C path:", c2[["variant", "dataset", "rule", "scale", "s_star"]].to_string(index=False))
print("SMOKE TEST", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
EOF
  ) || { say "SMOKE TEST FAILED (files kept in $tmp)"; exit 1; }
  rm -rf "$tmp"
  say "smoke test PASS"
}

check() {
  ensure_venv
  check_hashes && say "frozen-plan checks PASS" || say "frozen-plan checks FAIL"
  say "cores: $(sysctl -n hw.ncpu 2> /dev/null || echo ?); load: $(uptime | sed 's/.*load averages*: //'); free disk: $(disk_free_gb) GB (need >= 12)"
  say "data sources (sizes only, nothing is downloaded):"
  "$PY" src/get_flywire.py --list && "$PY" src/get_male_cns.py --list && "$PY" src/get_banc.py --list \
    && say "all three sources reachable" || say "a data source could not be reached"
}

case "${1:-}" in
  --start)
    if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2> /dev/null; then echo "Already running (pid $(cat "$PIDF")). Use --status."; exit 0; fi
    nohup caffeinate -i nice -n "$NICE" bash "$0" --run >> "$LOG" 2>&1 &
    echo $! > "$PIDF"
    echo "Started in the background (pid $!). Log: $LOG"
    echo "Check progress with:  bash scripts/imac_a4_run.sh --status"
    ;;
  --run) full_run ;;
  --status) status ;;
  --stop)
    [ -f "$PIDF" ] && kill "$(cat "$PIDF")" 2> /dev/null || true
    pkill -f "scripts/imac_a4_run.sh --run" 2> /dev/null || true
    pkill -f "src/(sweep|get_flywire|get_banc|get_male_cns|standardise|match_types).py" 2> /dev/null || true
    echo "Stopped. Finished parts are kept; run --start again to resume."
    ;;
  --check) check ;;
  --smoke) smoke ;;
  *) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
