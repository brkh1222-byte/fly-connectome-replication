# How to run Amendment 4 on the iMac (step by step)

What this run does: it re-runs the 12 "input fraction" variants of the robustness sweep with the corrected calibration from Amendment 4 (`notes/calibration.md`). It also re-checks the 36 count calibrations, which takes about an hour and needs no new condition runs. Everything is done by one script, `scripts/imac_a4_run.sh`. It downloads the data, checks it, runs the simulations at low priority, and writes a report and a figure.

**Time:** about **14–33 hours** in total (estimates from earlier logged runs on this iMac):
- download and data preparation: about 1 h;
- count check: about 1–1.5 h;
- the 12 variants: about 1–2.5 h each.

The lower end is the speed of the first 8 sweep variants (7 Dec). The upper end is the 2.4× slower speed seen from 7 Dec 16:35 on, which the logs do not explain. Start it in the evening and expect it to finish the next day, or the day after.

**What it needs:** an internet connection for the first hour, about 12 GB of free disk space, and the iMac switched on. The script keeps the Mac awake and leaves 2 of the 8 cores free, so you can keep using the Mac for light work.

## 1. Get the code (once)

The changes are on the branch **`fixes`**. They have to be pushed to GitHub first; that is done by you, the student, or by whoever has push rights. Then, in Terminal:

```bash
cd ~/path/to/fly-connectome-replication     # your existing copy on the iMac
git status                                  # should say "nothing to commit"; if not, ask before continuing
git fetch
git checkout fixes
git pull
```

On a fresh clone instead: `git clone <repository URL>`, then `cd fly-connectome-replication`, then `git checkout fixes`.

**Before you start, if this is the old iMac checkout:** check whether the per-neuron rate files of the earlier runs are still there. They were never in git, and they are missing everywhere else:

```bash
ls results/sweep/*/rates_*.parquet results/screen/flywire/*.parquet 2>/dev/null | head
```

If anything is listed, copy those folders to an external drive (keep the folder structure) and tell the coordinator. They allow extra analyses without new simulations.

## 2. Quick checks (5 minutes, optional but recommended)

```bash
bash scripts/imac_a4_run.sh --check
```

This checks the Python environment (it creates `.venv` if needed), the frozen-plan fingerprints (sha256) of `notes/calibration.md`, and that Zenodo, the Janelia bucket and Harvard Dataverse answer. It downloads nothing. Every line should say OK or PASS.

```bash
bash scripts/imac_a4_run.sh --smoke
```

This runs the whole Amendment-4 code on tiny made-up networks in a temporary folder (about 2 minutes). It must end with `smoke test PASS`.

## 3. Start the run: the single command

```bash
bash scripts/imac_a4_run.sh --start
```

It returns at once and prints a process number. The job then runs in the background, at low priority (`nice -n 10`), with 6 threads, and with the Mac kept awake (`caffeinate`). You can close the Terminal window.

## 4. Check progress (any time)

```bash
bash scripts/imac_a4_run.sh --status
```

It shows:
- whether the job is running;
- the current stage (1/7 … 7/7);
- how many count checks (of 12) and A4 variants (of 12) are done;
- the average time per variant and the estimated time left;
- the last lines of the log.

The full log is `results_local/imac_a4_run.log`.

## 5. If it stops (restart, power cut, error)

Just run the start command again:

```bash
bash scripts/imac_a4_run.sh --start
```

Everything already finished is kept and skipped: downloads, the data check, each calibration, and each dataset of each variant. To stop it on purpose: `bash scripts/imac_a4_run.sh --stop`.

If `--status` says **STOPPED**, read the reason:
- *download failed*: usually the internet. Run `--start` again; the download resumes where it stopped.
- *rebuilt data differ from the committed results* or *type matching differs*: **do not change anything.** Send the coordinator `results/sweep_a4/data_check.json` and the last 50 lines of the log. It means the downloaded data are not the data used before.
- *does not reproduce the frozen FlyWire R1 response*: send `results/sweep_a4/count_thr1_noise0_seed0/verify_flywire.json` and `results/sweep_a4/environment.txt`.
- *src/, scripts/, config/ or notes/calibration.md differ from the committed version*: something was edited. Run `git status` and ask before going on.

## 6. When it is finished

`--status` shows `ALL DONE`. Then:

1. Look at the figure `results/figures/fig7_sweep_a4.png` and the report `results/sweep_a4/a4_report.json`.
2. Check that only the expected files changed:
   ```bash
   git status
   ```
   You should see new files under `results/sweep_a4/` and `results/figures/fig7_sweep_a4.png`, and nothing else. If `results/dataset_summary.csv` or `results/type_match_coverage.md` show up as changed, do not commit them; ask.
3. Commit and push the results (not the data, not `results_local/`; both are git-ignored anyway):
   ```bash
   git add results/sweep_a4 results/figures/fig7_sweep_a4.png
   git commit -m "Amendment 4 run results (iMac)"
   git push
   ```
4. **Back up `results_local/sweep_a4_rates/`** (a few hundred MB of per-neuron rates) to an external drive. Last time the rate files were lost because they existed only on one machine. The log (`results_local/imac_a4_run.log`) is useful too, but it contains local paths, so do not commit it.
5. Send the coordinator the output of `bash scripts/imac_a4_run.sh --status` and the file `results/sweep_a4/a4_report.json`. Then the paper text in `paper/a4_text_for_paper.md` can be completed: its `[A4: …]` placeholders.

## What the script does, in order (for your understanding)

1. Python environment: uses `.venv`, or creates it with numpy, scipy, pandas, pyarrow, matplotlib, PyTorch and a few helpers.
2. Frozen-plan checks: the sha256 of `notes/calibration.md` at every frozen state (freeze, Amendments 1–4) must match `notes/plan_changes.md`. The Brian2 validation must say PASS.
3. Download, only from the allowed sources:
   - Zenodo, FlyWire v783 (doi:10.5281/zenodo.10676866), plus Shiu's model files and the FlyWire annotations from GitHub at pinned versions;
   - the Janelia bucket `gs://flyem-male-cns/v1.0/` (male CNS);
   - Harvard Dataverse, doi:10.7910/DVN/7WTH1N (BANC).

   About 2.9 GB in total. Checksums are verified.
4. Standardise and match cell types. Then check that the result is identical to what the earlier runs used (`src/a4_verify_data.py`).
5. Count check: tests the 36 scales of the first sweep with the new validity rule (3 short reference runs each). It also checks that the frozen FlyWire network still gives about 5,024 responding neurons.
6. The 12 input-fraction variants with the Amendment-4 calibration, 7 conditions × 30 trials each.
7. The report (`src/a4_report.py`) and figure 7.

The methods are explained in `notes/methods_explained.md` §8.
