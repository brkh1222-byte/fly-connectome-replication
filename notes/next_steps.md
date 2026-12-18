# Next simulations: plan only (written 2026-12-15, nothing launched)

All planned compute finished on 2026-12-10 (plan_changes item 36). This file proposes what to run next, in order of value per CPU hour. **Nothing here has been started.** Any run that tests a hypothesis must first be written as a dated Amendment to `notes/calibration.md` (with its sha256 recorded in plan_changes), like Amendments 1–3. That is a decision for the student.

## Compute rules for any future run
- CPU only, on the student's iMac (8 cores).
- Low priority and at least 2 of 8 cores free: `OMP_NUM_THREADS=6 MKL_NUM_THREADS=6`, started as `nohup caffeinate -i nice -n 10 bash scripts/<job>.sh >> results/<job>.log 2>&1 &` (the same pattern as `scripts/cpu_fallback_run.sh`).
- Resumable: one `DONE` marker (or one output file) per finished unit, and the job skips finished units on restart.
- Check `uptime` before starting. Do not start a long job while the student needs the machine.

## What the logs say about speed (the basis of every estimate)
All numbers come from the committed `info.json`, `DONE`, `DONE.json` and `results/screen/sim_log.jsonl` files.

| unit | logged time | source |
|---|---|---|
| one dataset × condition, 30 trials × 1 s, "fast" period | 109–135 s | sweep, first 8 variants (2026-12-07) |
| the same, "slow" period | 186–339 s | sweep, last 16 variants (2026-12-07 16:35 to 2026-12-09) |
| one sweep variant (21 runs + loading + rule-D re-scaling), elapsed | about 44 min (fast); 1.8–2.0 h (slow) | gaps between `DONE.json` times |
| one dataset × type, 10 trials × 1 s (screen) | 58–112 s; mean BANC 71 s, FlyWire 78 s, male CNS 87 s | `sim_log.jsonl` |
| whole screen, 381 runs | 8.4 h of simulation; about 8.5 h elapsed with evaluation and figures | `sim_log.jsonl`; F6 end 04:51 → ALL DONE 13:18 on 2026-12-10 |
| one F6 shuffle (2 datasets × 7 conditions × 10 trials) | median 903 s elapsed | `DONE` times |
| one null-(b) shuffle (the same plus rule-D re-scaling) | mean 1,164 s elapsed | `DONE` times |

**The slow period is not explained by the logs.** From `count_thr5_noise0` onward, every run took about 2.4× longer, for all three datasets and also for low-activity variants. So it was not caused by more spikes. It looks like the whole machine was slower (other load, heat, or power settings). The estimates below therefore give a range: the fast rate as the lower end and 2.4× that as the upper end.

## Before any run: two problems to fix first
1. **The per-neuron rate files of all CPU runs are not on this machine.** The `rates_*.parquet` files of `results/xconn/t32/`, `results/sweep/` and `results/screen/<dataset>/` are git-ignored. A search under the home folder found none on 2026-12-15. Only the committed summaries (CSV/JSON) remain. The connectome files (`data/std/`) for this branch are also missing; the older Desktop copy has an incomplete FlyWire connections file (`proofread_connections_783.feather.part`). So:
   - before any new simulation, download again (Zenodo / Harvard Dataverse / Janelia GCS only), then run `standardise.py` and `match_types.py`. Then check that the rebuilt type counts match the committed `n_stim` columns (as `src/explore_posthoc.py` does for BANC: 127/127 matched);
   - `sweep.py` and `screen.py` decide "already done" from those missing rate files. Started as they are, they would **re-simulate everything**.
2. **`sweep.py` overwrites its summaries.** It writes `results/sweep/summary_*.csv` with only the variants of the current call. A call with `--sim_seeds 1 2` would replace the seed-0 tables. Add an `--out` folder (e.g. `results/sweep_seeds/`) before running. Do the same for `screen.py` (`--out`, `--seed_offset`), which also has no seed option yet.

## Proposed runs, most valuable first

### 1. Screen noise ceiling (split-half), FlyWire first: about 3.5–8 h
- **Question.** How much of the per-type ρ is limited by trial noise? The screen used 10 trials. If two independent 10-trial runs of the *same* connectome agree only at ρ ≈ 0.6, then cross-dataset values of 0.36–0.46 mean much more than if the ceiling is 0.95. It also tests whether the Δρ ≈ −0.10 of the 54 "generic-state" types (plan_changes item 39) is larger than seed noise.
- **Design.** Re-run the 127 screen types on FlyWire with 20 trials and a new seed. Keep the two halves (trials 1–10, 11–20) separate, and compute ρ between the halves per type with the same F5 rules. This is the noise ceiling for 10-trial type-mean rates.
- **Cost.** One 20-trial run lies between the logged 10-trial (about 78 s) and 30-trial (about 120 s) FlyWire runs, so about 100 s. 127 × 100 s ≈ 3.5 h (fast) to 8.5 h (slow). Doing the same for BANC and the male CNS adds about 7–17 h.
- Code change needed: `screen.py --n_run 20 --seed_offset 1 --out results/screen_ceiling/ --keep_halves`.

### 2. Multi-seed sweep for the grooming predictions only: about 15–48 h
- **Question.** Are the scattered sweep results seed noise or real effects of the variant? Examples: BANC P6 passes in 6/24 variants with aBN1 between 0.03 and 5.4 Hz around the 1 Hz criterion; FlyWire's own P7 fails in 16/24 variants, with ratios 0.16–0.69 around the 0.2 criterion; male CNS P5 fails only in the 3 `input_fraction … noise2` variants. Each sweep cell is a single seed now.
- **Design.** `sweep.py --sim_seeds 1 2 --conditions jo_all jo_ce jo_f --n_run 30 --out results/sweep_seeds/`, all 24 variants. Then report, per cell, how many of the 3 seeds (0, 1, 2) pass.
- **Cost.** 24 variants × 2 seeds × 3 conditions × 3 datasets = 432 runs × 109–135 s = 13–16 h (fast), or × 186–339 s = 22–41 h (slow). Add loading and rule-D re-scaling for 48 variant-seeds: about 2 min each (fast) to about 9 min (slow), so 1.6–7 h. **Total about 15–48 h.**
- Saving: the rule-D scale does not depend on the simulation seed, because R1 uses its own fixed seed 7. A `--reuse_scales` option that reads the scale from the seed-0 `info.json` would save most of the re-scaling time.
- The taste conditions are left out on purpose. P1/P2 are 0 Hz in BANC and the male CNS in all 24 variants, so a new seed is very unlikely to change them.

### 3. Full multi-seed sweep (all 7 conditions, seeds 1–2): about 33–102 h
- 1,008 runs × 109–135 s = 31–38 h (fast), or × 186–339 s = 52–95 h (slow), plus 1.6–7 h overhead.
- Do this only if run 2 shows that seeds matter, or if a reviewer asks for it. It is the most expensive item here.

### 4. Screen with 30 trials (all three datasets): about 12–36 h
- 381 runs × 109–135 s = 11.6–14.3 h (fast), up to about 36 h (slow).
- Only worth it if run 1 shows that the 10-trial noise ceiling is low.

### Not proposed
- More F6 or null-(b) shuffles. 100 each already give the p-value floor of 0.0099, and the F6 null is uninformative for BANC taste (most shuffles do not respond).
- New hypothesis-driven scales or side swaps. These belong to a new pre-registered amendment, not to "more of the same".

## Analyses that need no simulation (can be done any time)
- Report the screen RQ3 test both ways: as pre-specified (n = 117) and with the 54 generic-state types counted once (exploratory, plan_changes item 39).
- A bootstrap CI for the frozen 7-condition agreement is **not** possible from the committed files: it needs the per-neuron rate files, which are missing (problem 1 above).

## Update 2026-12-15 (plan_changes item 41)
- Problem 2 above is fixed for `sweep.py`: `--out` sets the output folder, and the summary tables are rebuilt from all finished variants in that folder, so they can no longer be overwritten by a later call with fewer variants. Per-neuron rates of new runs go to `results_local/` (git-ignored, clearly named; back it up). `screen.py` still has no `--out`/`--seed_offset`; add them before run 1 or run 4 below.
- Problem 1 (missing data) is handled by `scripts/imac_a4_run.sh` steps 3–4: download from the allowed sources, then a strict check against the committed summaries (`src/a4_verify_data.py`).
- **New, first in line:** the Amendment-4 re-run of the 12 input-fraction sweep variants (about 14–33 h on the iMac; `notes/imac_run_instructions.md`). Runs 2 and 3 below (multi-seed sweeps) should wait for it. Any multi-seed sweep must use `--calibration a4`.
- The analysis "screen RQ3 test with the 54 generic-state types counted once" (listed under "Analyses that need no simulation") is done: `results/screen/a4_dependence_check.json` (Amendment 4, A4.3, post-hoc).
