# TASKS: fly-connectome-replication

Work top to bottom. Tick boxes as tasks complete. Read PROPOSAL.md and CLAUDE.md first.

> **Where things run (updated 2026-12-07):** **no H100; all compute runs on CPU on this Mac** (plan_changes item 33). Long jobs run detached at low priority (`scripts/cpu_fallback_run.sh`, `scripts/cpu_followup.sh`). Scripts keep `--device cuda|cpu`, but only `cpu` is used. ~~Big sweeps run on the H100 machine.~~

## Phase 0: Setup
- [x] **T0.1** Create `environment.yml`: python 3.11, brian2, torch (CUDA), numpy, scipy, pandas, pyarrow, matplotlib, seaborn and tqdm. Also create `config/default.yaml`.
  *Done 2026-12-05:* local CPU venv tested (Python 3.14, brian2 2.11, torch 2.11 CPU). The H100 conda env is not yet tested. (2026-12-07: no H100, so it will not be needed.) See `notes/environment.md`.
- [x] **T0.2 Licence decision.** Choose a repo licence. If code is reused from eonsystemspbc/fly-brain (GPL-2.0+), the repo must be GPL. Otherwise use MIT and reimplement. Shiu's repo is MIT. Record the decision in `notes/licence.md`.
  *Done 2026-12-05:* MIT, decided by the AI assistant on delegation from the student. The student should confirm. `LICENSE` has been added.

## Phase 1: Data
- [x] **T1.1** Write `src/get_flywire.py` to download FlyWire v783 from Zenodo (10.5281/zenodo.10676866) plus Shiu's repo input files. **Do not use flywire.ai.**
- [x] **T1.2** Write `src/get_male_cns.py` to download male CNS v1.0 weights, annotations and neurotransmitters from `gs://flyem-male-cns/v1.0/`. Use anonymous gsutil or HTTPS.
- [x] **T1.3** Write `src/get_banc.py` to download BANC v888 from Harvard Dataverse (doi:10.7910/DVN/7WTH1N). Record the file list, sizes and any login requirement in `notes/data_access.md`.
- [x] **T1.4** Write `src/standardise.py` to convert all three datasets to a common format: `neurons.parquet` (id, type, side, superclass, neurotransmitter, sign) and `edges.parquet` (pre, post, n_syn). Record summary statistics per dataset (neuron count, edge count, synapse density) in `results/dataset_summary.csv`.
  *Done 2026-12-05:* all three datasets are standardised. Extra columns: `superclass_raw`, `region`, `flywire_type`, and for FlyWire `sign_shiu`.

## Phase 2: Reproduce
- [x] **T2.1** Run Shiu's Brian2 model on FlyWire v783: sugar GRN stimulation → MN9.
  *Done when:* MN9 activates as in the paper; the figure is in `results/repro_sugar_mn9.png`.
  *Done 2026-12-05:* MN9 (CB0701) activates in a dose-dependent way: 12.9 Hz at 50 Hz, 80.1 Hz at 150 Hz, 90.2 Hz at 200 Hz (30 trials). The match with the paper is qualitative. See `results/repro_sugar_mn9.md`. The student should check it against paper Fig. 1.
- [x] **T2.2** Write `src/lif_torch.py`, a batched sparse LIF in PyTorch with the same equations and parameters as Shiu.
  *Done when:* firing rates match Brian2 within seed noise on 3 experiments (`results/gpu_validation.md`).
  *Done 2026-12-05:* overall PASS on sugar 150 Hz, sugar 50 Hz and bitter 150 Hz, 30 trials each. There is also a spike-for-spike exact match on random networks (`src/validate_exact.py`). Tested on CPU only. *2026-12-07:* CUDA re-validation dropped, because there is no GPU and the CPU PyTorch-vs-Brian2 validation already passed (plan_changes item 33). Re-run `validate_lif.py --device cuda` on the H100.

## Phase 3: Cross-connectome
- [x] **T3.1** Write `src/match_types.py` to build `data/type_matches.csv` linking cell types across FlyWire, BANC and the male CNS. Include the sugar, water and bitter GRNs, MN9 and the grooming neurons. Report coverage.
  *Done 2026-12-05:* `results/type_match_coverage.md`. The canonical type is the FlyWire type. Matched fraction of brain+optic neurons: BANC 0.92, male CNS 0.95. Gaps: BANC has few JO-C/E neurons (19) and no JO-F neurons, so the grooming pathway cannot be tested in BANC as typed. *Update 2026-12-05 (round 2):* typing JO neurons at group level (label prefix JO-C/JO-E, JO-F) brings BANC to 407 JO-C/E and 149 JO-F neurons, so grooming stays in scope at group level (plan_changes item 17).
- [x] **T3.0** *(added 2026-12-05, see notes/plan_changes.md item 15)* Per-dataset weight calibration. Pick each dataset's weight scale by a rule fixed in advance in `notes/calibration.md`, using only network properties and non-tested reference stimuli (`src/calibrate.py`). Report alternative rules as sensitivity analyses.
  *Run 2026-12-05 (CPU):* primary rule D gives BANC ×0.751 and male CNS ×0.478 (`notes/calibration.md`). Approved 2026-12-05 by the coordinator under authority delegated by the student. Frozen in `notes/calibration.md` (sha256 in plan_changes item 20).
  *Done when:* the student has reviewed the rule, and `results/calibration/scales.csv` gives one primary scale per dataset that is not in runaway.
- [x] **T3.2** Write `src/experiments.py` to run Shiu's experiments on all three connectomes.
  *Done when:* there is a replication table for each prediction.
  *Partial (2026-12-05):* the script runs, and there are replication tables for the taste predictions (sugar, water, bitter, Ir94e → MN9), raw and density weights, CPU, 10 trials (`results/xconn/`). Not done: grooming, because BANC lacks typed JO neurons, and per-dataset weight calibration (see notes/plan_changes.md item 13). *Update (round 2):* grooming is possible at JO group level (item 17), calibration is T3.0 (item 15), and Shiu's exact lists are now the primary stimulus sets (item 18). The tables have not been re-run with these changes yet. *Done 2026-12-05 (round 3):* frozen run via `src/t32_run.py` and `src/t32_evaluate.py`, giving `results/xconn/replication_table.csv` for P1–P7 on all three connectomes (CPU, 30 trials). See plan_changes item 21.
- [x] **T3.3** Write `src/agreement.py`: rank correlation of firing rates over matched types and top-k overlap, for FlyWire–BANC vs FlyWire–male CNS.
  *Done 2026-12-05 (script and first run):* `results/xconn/agreement_*.csv`. Descriptive only; results depend strongly on weight scaling, so no RQ3 conclusion yet.

## Phase 4: Robustness (CPU; originally planned for the H100, see plan_changes item 33)
- [x] **T4.1** Write `src/sweep.py` covering normalisation (raw / density / input fraction) × synapse threshold × edge-noise bootstrap × seeds.
  *Partial 2026-12-06:* script written and smoke-tested on CPU. "density" is subsumed by rule-D re-calibration (plan_changes item 31). ~~The full grid runs on the H100.~~ The full grid is running on CPU (`scripts/cpu_fallback_run.sh`, 30 trials; 8/24 variants done on 2026-12-07).
  *Done 2026-12-15 (closed out; the run finished 2026-12-09 02:32):* 24/24 variants, 30 trials, one simulation seed per variant (`results/sweep/summary_{replication,agreement}.csv`, fig6). Pass counts are in `paper/notes.md` §2c. Not done: more than one simulation seed (planned, not launched: `notes/next_steps.md`).
- [x] **T4.2** Write `src/nulls.py` to build degree-preserving shuffled connectomes and compute the null agreement.
  *Partial 2026-12-05:* implemented in `experiments.load_dataset(shuffle_seed)`, `t32_run.py` and `t32_evaluate.py`. Tested on CPU with 3 shuffles; the frozen null is degenerate (plan_changes item 23). Waiting for an amendment decision and the H100 run (`scripts/h100_run.sh`). *Update (round 4):* Amendment 1 adds null (a), type-label permutation (1000 permutations, run in full on CPU), and null (b), shuffles re-scaled with rule D (CPU test with 2 shuffles; 100 on the H100). See plan_changes items 26–28. ~~Still open until the H100 null (b) run.~~ *2026-12-07:* null (b) finished on CPU (100 shuffles). The F6 null (100 shuffles) is queued on CPU after the sweep (`scripts/cpu_followup.sh`).
  *Done 2026-12-15 (closed out):* null (a) 1000 permutations, null (b) 100 re-scaled shuffles (finished 2026-12-07) and the F6 null 100 shuffles (finished 2026-12-10), all on CPU. Code lives in `t32_run.py` / `t32_evaluate.py` (no separate `nulls.py`; plan_changes item 23). Results: `results/xconn/null_*`, `paper/notes.md` §1–2.
- [x] **T4.3** Run a stimulation screen over all matched sensory types.
  *Planned 2026-12-07:* reduced CPU design, pre-specified in `notes/calibration.md` Amendment 3. Queued after the F6 null (`src/screen.py`, `scripts/cpu_followup.sh`).
  *Done 2026-12-15 (closed out; the run finished 2026-12-10):* 127 types × 3 datasets, 10 trials, reduced design of Amendment 3 A3.2 (`results/screen/`, fig5). Summaries (i)–(iii) are in `results/screen/screen_summary.json`. Post-hoc exploratory follow-ups: `src/explore_posthoc.py`, `results/exploratory/` (plan_changes item 39).
- [x] **T4.4** Make the figures.
  *Done 2026-12-06 (CPU data):* `results/figures/fig1`–`fig4` via `src/make_figures.py`. Re-make them after the CPU heavy runs finish.
  *2026-12-15:* re-made from the final data. fig1–fig4 came out byte-identical to the committed versions (the follow-up job had already re-made them on 2026-12-10). Added fig5_screen_rq3.png (T4.3 screen, RQ3) and fig6_sweep.png (T4.1 pass counts). fig2 and fig4 are now redrawn from their saved CSVs when the git-ignored rate/connectome files are absent.
- [ ] **T4.5** Amendment 4 (`notes/calibration.md`, 2026-12-15): re-run the 12 input-fraction sweep variants with validity-checked calibration, and check the 36 count calibrations.
  *Prepared 2026-12-15:* code, smoke test and iMac script are ready (`scripts/imac_a4_run.sh`, `notes/imac_run_instructions.md`). The post-hoc parts A4.3 (screen dependence check) and A4.4 (null (b) sensitivity) are done. **To do: the student runs it on the iMac (about 14–33 h).**

## Phase 5: Write-up
- [x] **T5.1** Write `paper/notes.md` with bullet results.
  *Done 2026-12-06:* bullets only, in three groups: frozen, amendments, exploratory. Update after the CPU heavy runs finish. **The student writes the paper text personally.**
