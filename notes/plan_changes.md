# Plan changes log

Every change to TASKS.md or PROPOSAL.md (or to the plan they describe) is listed here with its date and reason.

## 2026-12-05

1. **T0.2 licence decided: MIT.** The student delegated the decision (relayed via the coordinating agent). See `notes/licence.md`. The student should confirm. TASKS.md T0.2 was ticked.
2. **Citations checked, no change needed.** Every DOI and arXiv ID in PROPOSAL.md §3 and §10 resolves to the stated paper. Checked via Crossref, doi.org and the arXiv API: Shiu 2024 (10.1038/s41586-024-07763-9, Nature 634:210–219), Dorkenwald 2024 (10.1038/s41586-024-07558-y), Schlegel 2024, Lin 2024, Bates 2026 (Nature 656:957–970), Berg 2026 (Cell 189:5504), An 2026, Chen & Xi 2025, Asis 2026 (arXiv:2611.09930), Yad & Nabila 2026 (arXiv:2610.29205). The Dorkenwald and Shiu DOIs were added to PROPOSAL §10 because they were missing.
3. **Data sources made explicit.** FlyWire cell-type annotations come from github.com/flyconnectome/flywire_annotations (Schlegel et al. 2024, pinned commit). This is GitHub, not flywire.ai, Codex or CAVE. Shiu's v630 stimulus IDs were translated to v783 **without CAVE**: we keep the IDs that are unchanged in v783 and fill gaps from the v783 cell-type annotations. See `notes/data_access.md`.
4. **PROPOSAL §5 data table updated** with the verified male CNS bucket path and file sizes, and the BANC access facts. The table previously said "unverified (T1.3)". Reason: T1.2/T1.3 checked these.
5. **PROPOSAL §6 step 3: brain-only comparison added.** FlyWire is brain-only, while BANC and the male CNS include the VNC. Reason: whole-CNS weights and neuron counts are not comparable to a brain-only connectome. `standardise.py` adds a `region` column so the brain can be selected.
6. **New fact affecting T2.1/T3: Shiu's MN9 is FlyWire type CB0701.** The v630 MN9 ID is unchanged in v783, and its type is CB0701. The male CNS annotations confirm this independently: type `MN9` has `flywireType` `CB0701`. BANC calls it `MN9`, also in its `fafb_cell_type` column. `match_types.py` translates such names.
7. **New fact: Shiu's v783 signs cannot be exactly reproduced from allowed sources.** Their per-neuron sign agrees with the GABA/Glu rule on our NT data for about 95.6% of neurons. Both are kept (`sign` and `sign_shiu`). This fits PROPOSAL §9's "NT predictions differ" risk.
8. **Brian2 runs: one fresh process per trial** (`src/run_brian2.py`). Shiu's `run_exp` reuses joblib worker processes. Brian2's automatic object names then change every trial, which forces about 20 C++ recompilations per trial; on this laptop a 30-trial run took more than 10 minutes. The same per-trial function (`run_trial`) and output format are used, so the model is unchanged.
9. **T2.2 timing / "GPU port" checked on CPU only.** The validation (`results/gpu_validation.md`) passed on CPU. It has not been run on the H100 yet (`--device cuda`).
10. **T3.1 finding: grooming pathway not testable in BANC as typed.** There are no JO-F neurons and only 19 JO-C/E neurons with FlyWire types. T3.2 therefore runs the taste experiments (sugar, water, bitter, Ir94e) by default. Grooming needs a decision: improve the JO typing, or drop grooming from RQ1 for BANC.
11. **T3.2 default stimulation is bilateral.** FlyWire's v783 side labels for Shiu's "right" sugar GRNs read "left", so per-side labels may not mean the same thing across datasets. Per-side runs are available (`--sides left right`).
12. **TASKS T3.1 output names.** The task named `data/type_matches.csv`; this file exists. Per-neuron types are also written to `data/std/<dataset>/canonical_types.parquet`, and a coverage report to `results/type_match_coverage.md`.
13. **T3.2 left partly open; new prerequisite found.** BANC (with weights ×1.7) and the male CNS (raw weights) go into runaway whole-brain activity, with about 10^4 neurons active. Shiu's single weight parameter was tuned on FlyWire. **Proposal:** add a calibration step before T3.2/T4: pick a per-dataset rule fixed in advance (e.g. match FlyWire's mean input synapses per neuron, or match the number of active neurons in a reference experiment). Then report results under several rules (RQ4). This was not added to TASKS.md yet. **Student decision needed.**
14. **Water → MN9 not reproduced in FlyWire with the LB3a type at 150 Hz.** Shiu's water GRN list was not in the notebook cells we parsed. Check Shiu's water neuron set and rates before interpreting the water rows.

## 2026-12-05 (round 2)

15. **New task T3.0 (weight calibration) added before T3.2.** This follows item 13. The rule was pre-specified in `notes/calibration.md` before running it. It uses only reference stimuli that are not tested predictions: ORNs DM6+VA1v, and a random 1% of neurons.
    - Primary rule: D (match FlyWire's R1 response).
    - Result: BANC × 0.751, male CNS × 0.478. Rules C and A are reported as sensitivity analyses.
    - `experiments.py` gained `--weight_scale ds=x`, but it was **not** run with calibrated weights. The student should review the rule first.
16. **Water → MN9 resolved (supersedes item 14): the neuron list and the rate, not a bug.** The water list is in `figures.ipynb` (cell 32): 18 IDs, all unchanged in v783, rates 20–260 Hz. With that exact list our v783 MN9 rates match the paper's Supplementary Table 6A (e.g. 160 Hz: 12.6/3.9 vs 10.0/2.9 Hz; 200 Hz: 32.0/13.6 vs 30.7/13.0 Hz). See `results/repro_vs_paper.md`. Our earlier zero had two causes:
    - (a) **rate.** MN9 starts firing only at about 140 Hz water, so 150 Hz is right at threshold;
    - (b) **list.** The v783 annotations type 7 of Shiu's 18 "water" GRNs as **LB3c (sugar)**, and only 11 as LB3a. On their own at 160 Hz, neither the 11 LB3a (0/0 Hz) nor the 7 LB3c (0.2/0 Hz) drives MN9. At 260 Hz, LB3a alone gives 0.4/0 Hz and LB3c alone 14.1/3.9 Hz. The water → MN9 effect in v783 therefore depends on neurons that v783 annotates as sugar GRNs. This matters for interpreting the water prediction.
17. **Grooming kept; BANC JO neurons typed at group level.**
    - BANC's own labels plus its FlyWire-match column, matched by prefix, give JO-C/E 407 (203 left / 204 right) and JO-F 149 (37 / 112). The male CNS gives 335 and 78; FlyWire gives 433 and 202 (`results/type_match_coverage.md`, `data/std/*/jo_groups.parquet`).
    - Fine FlyWire subtypes (JO-EV1, JO-FV, ...) are not reachable in BANC from the allowed files. `banc_fafb_reviewed_matches` uses older FAFB names (JO-E, JO-EVM, ...), and its IDs are not v783 or v888 roots. Linking them would need CAVE, which is forbidden.
    - Shiu's JON lists: JO-C/E 70 (69 unchanged in v783), JO-F 60 (all unchanged), JO-D_m 16, all labelled left in v783. Readouts aDN1 = DNg62 and aDN2 = DNge078 are present on both sides in all three datasets.
    - So the grooming experiment can run at group level.
18. **Stimulus sets: Shiu's exact ID lists are primary, whole types secondary.**
    - `experiments.py --stimset exact` is now the default. On FlyWire it uses the exact IDs. On BANC and the male CNS it uses every neuron with the same (canonical type, side) pairs that Shiu's list has in v783.
    - Pairs: sugar = LB3b/LB3c/LB3d/LB4b left; water = LB3a+LB3c left; bitter = LB1a–d left; Ir94e = LB1e+LB2a–c left.
    - `--stimset type` keeps the earlier whole-type sets (sugar = LB3b+LB3c).
    - Note: Shiu's "R" lists are all side = left in the v783 annotations.
19. **Paper comparison added** (`src/compare_paper.py`, `results/repro_vs_paper.md`). The supplementary tables come from the Nature article's CC BY supplementary file (static-content.springer.com), stored in `data/raw/shiu_paper/`.
    - Sugar: partially matched. Pattern Spearman ≥ 0.98, but MN9 is lower by 3–4 Hz at 100–200 Hz and about one third lower at 50 Hz.
    - Water: matched.

## 2026-12-05 (round 3)

20. **Calibration and analysis plan frozen.** The coordinator approved rule D (FlyWire 1, BANC 0.751, male CNS 0.478; rules C and A as sensitivity), with authority delegated by the student. Before any T3.2 run, the section "Frozen 2026-12-05" was appended to `notes/calibration.md`. It fixes the scales, stimulus sets, conditions and rates, trial counts, success criteria P1–P7, agreement metrics (Spearman, top-20) and the null.
    - **sha256 of notes/calibration.md at freeze: `4ad51776d4cc38d9a8c5bb915f83901309f4295ddba435c633fdce932edd4d20`**
    - A byte-identical copy is kept at `data/calibration_frozen_2026-12-05.md`.
    - Later changes go in dated Amendment sections only.
21. **T3.2 run with the frozen settings (CPU).** Primary scales use 30 trials; rule C and raw use 10 trials, BANC and male CNS only, so FlyWire comes from the primary run. Results: `results/xconn/replication_table.{csv,md}`, `results/xconn/t32/`.
    - FlyWire passes P1–P7 with both stimulus sets.
    - **BANC fails P1, P2 and P5. P3 and P4 are not testable** (no sugar-evoked MN9). P6 passes only marginally (aBN1 1.23 Hz). P7 passes.
    - **The male CNS fails the taste predictions (P1, P2; P3/P4 not testable) but passes grooming P5–P7** (aDN1/aDN2 100.6/71.1 Hz, aBN1 71.7 Hz under JO-C/E and 0 under JO-F).
    - Sensitivity:
      - Rule C gives the same pass/fail pattern, except that BANC P6 now fails (0.7 Hz).
      - Raw BANC also fails taste.
      - Raw male CNS passes everything, but it is in runaway (about 2,900 active matched types per condition).
    - Descriptive diagnostic (computed after the runs, not a criterion): output synapses per stimulated sugar GRN are FlyWire 344, **BANC 51**, male CNS 394. So BANC GRN output is much sparser. The male CNS has FlyWire-like GRN output, so its taste failure comes with the ×0.478 weight scale.
22. **T3.3 agreement at the frozen settings** (`results/xconn/agreement_t32.csv`). Primary scales, FlyWire exact.
    - Spearman ρ, FlyWire–BANC vs FlyWire–male CNS:

      | condition | FW–BANC | FW–male CNS |
      |---|---|---|
      | sugar | 0.22 | 0.35 |
      | water | 0.40 | 0.01 |
      | sugar+bitter | 0.26 | −0.01 |
      | sugar+Ir94e | 0.27 | 0.08 |
      | jo_all | 0.05 | 0.19 |
      | jo_ce | 0.00 | 0.22 |
      | jo_f | 0.22 | 0.34 |

    - Top-20 overlap is 0.20–0.50 (BANC) and 0.10–0.50 (male CNS).
    - Neither pair is consistently higher. Rule C gives nearly the same values.
    - Raw scaling drives the male CNS to ρ ≈ 0 and top-20 = 0 (runaway).
    - Caveat: in the taste conditions BANC has only 6–18 active types, so ρ there depends mostly on FlyWire-only active types tied at 0.
    - No RQ3 conclusion.
23. **T4.2 null implemented, but the frozen null turned out uninformative (proposed amendment, not applied).**
    - Implementation: `load_dataset(shuffle_seed=…)`, `t32_run.py --shuffle_seed`, and `t32_evaluate.py` (`results/xconn/null_t32*.csv`). TASKS named `src/nulls.py`; the code lives in these scripts instead.
    - CPU test: 3 shuffles, 10 trials, on sugar, water, jo_all and jo_ce.
    - Shuffled BANC and male CNS are almost silent: 0–10 and 3–86 active types. Null ρ is negative (−0.22 to −0.82) or undefined, and null top-20 overlap is 0.
    - So the observed agreement is "above all nulls" in every defined case, but trivially: the null removes activity rather than testing structure.
    - **Proposed amendment (needs approval):** add a null that keeps each dataset's activity level, e.g. permuting canonical-type labels among active types of the same superclass, or rescaling shuffled networks to the same R1 response (rule D).
    - The frozen null stays as specified and is still reported.
24. **H100 script** `scripts/h100_run.sh`. It:
    - checks the frozen hash;
    - re-runs the validation on CUDA;
    - runs T3.2 primary and the sensitivity scales with 30 trials;
    - runs N_SHUF=100 shuffles;
    - evaluates.

    Not tested on a GPU.
25. **Leftover smoke outputs** (`results/xconn/t32/smoke/`, `results/xconn/*smoke_exact*`) are 1-trial, 50–100 ms code checks with no scientific use. They were not deleted, because deletion was refused earlier.

## 2026-12-05 (round 4)

26. **Amendment 1 to the frozen plan (null models).** Coordinator decision under delegated authority. "Amendment 1, 2026-12-05" was appended to `notes/calibration.md`; the frozen section F1–F6 is unchanged, and its hash is still verifiable from `data/calibration_frozen_2026-12-05.md`.
    - Adds null (a), PRIMARY: type-label permutation within superclass, 1000 permutations.
    - Adds null (b), SECONDARY: degree-preserving shuffle re-scaled to the R1 reference by rule D, 100 shuffles on the H100.
    - **sha256 of notes/calibration.md after Amendment 1: `5ed9179924f0fa04c021a40a1b5790c1df674b8c44a89451b6926ebe8ea63eeb`.** A copy is at `data/calibration_amendment1_2026-12-05.md`.
27. **Null (a), type-label permutation (Amendment 1, primary null), run in full on CPU:** 1000 permutations on the existing T3.2 outputs, all conditions and scale variants (`results/xconn/null_a_labelperm.csv`).
    - Primary scales, FlyWire exact. p is the share of permutations with ρ ≥ observed; p < 0.05 counts as beating the null.

      | condition | FW–BANC ρ (p) | FW–male CNS ρ (p) |
      |---|---|---|
      | sugar | 0.22 (0.001) | 0.35 (0.001) |
      | water | 0.40 (0.001) | 0.01 (0.66) |
      | sugar+bitter | 0.26 (0.02) | −0.01 (0.33) |
      | sugar+Ir94e | 0.27 (0.001) | 0.08 (0.009) |
      | jo_all | 0.05 (0.17) | 0.19 (0.001) |
      | jo_ce | 0.00 (0.43) | 0.22 (0.001) |
      | jo_f | 0.22 (0.12) | 0.34 (0.007) |

    - FW–BANC beats null (a) in 4/7 conditions (all taste, no grooming). FW–male CNS beats it in 5/7 (sugar, Ir94e and all grooming; not water or bitter).
    - Top-20 overlap p values are in the CSV.
28. **Null (b), shuffles re-scaled to the R1 reference: implemented and tested on CPU** with 2 shuffles × 4 conditions × 10 trials (`results/xconn/null_b_rescaled.csv`).
    - Rule-D scales found for the shuffles: BANC 3.08 and 2.87; male CNS 1.49 and 1.45. All matched R1 within 10%.
    - Null ρ:

      | condition | FW–BANC | FW–male CNS |
      |---|---|---|
      | sugar | −0.65 / −0.56 | −0.81 / −0.80 |
      | water | −0.85 / −0.83 | −0.82 / −0.80 |
      | jo_all | −0.05 / −0.04 | 0.03 / −0.20 |
      | jo_ce | −0.07 / −0.13 | −0.08 / −0.25 |

    - Null top-20 overlap is 0–0.05.
    - The observed ρ exceeds both null values in all 8 pair × condition cases. This is indicative only (2 shuffles).
    - Note: even when re-scaled, the shuffled networks respond weakly to taste stimuli (33–171 active types) and run away under JO stimuli (2,100–6,500 active types).
    - Added to `scripts/h100_run.sh` with N_SHUF_B=100 (seeds 1001–1100).
29. **EXPLORATORY post-freeze diagnosis of the taste failures** (data in `results/xconn/diagnosis/*.csv`; scripts `src/diagnose_*.py`; the summary file write was refused, so the summary is here):
    - (i) **Paths.** All intermediate types on FlyWire's 10 strongest sugar → MN9 type routes exist in BANC and the male CNS, with similar input fractions; only one route (via CB2039 → CB0216) is missing in the male CNS. The weaker links are BANC's first hop (GRN → CB0616 input fraction 0.08–0.10 vs 0.17–0.19), BANC MN9 input (2,445–3,178 synapses vs about 5,600–5,900 in FlyWire), and one male CNS MN9 with only 555 input synapses.
    - (ii) **BANC GRN sparsity is a left-side reconstruction gap.** Left vs right, output synapses per neuron are LB3b 37 vs 211 and LB3d 26 vs 225. Cable length is 104–127 vs 252–258 µm. 21–50% of left GRNs carry TRACING_ISSUE/UNROOTED status flags (0% on the right), although all are `proofread = TRUE`. But stimulating the complete right-side GRNs also leaves MN9 at 0 Hz at ×0.751.
    - (iii) **The male CNS has a sugar → MN9 window at scale 0.65–0.70.** MN9 mean is 4.9–12.3 Hz with only 0.2–0.3% of neurons active; MN9 is 0 at ≤ 0.6 and the network runs away at ≥ 0.8. The window lies above the R1 runaway onset (0.57), so the frozen criterion excludes it. BANC has no window up to ×3.
    - None of this changes the frozen results.

## 2026-12-06 (round 5)

30. **Amendment 2 (EXPLORATORY) appended to `notes/calibration.md`** (coordinator decision, delegated authority).
    - A2.1: male CNS sensitivity runs at scales 0.65 and 0.70.
    - A2.2: BANC side swap (right side, and both sides).
    - The frozen primary result stands; Amendment 2 results are labelled exploratory everywhere.
    - **sha256 after Amendment 2: `9003af9af7f5478806fb6ec45a22188331d29c1e40f1e7440cc49c17ceb8526e`.** Copy at `data/calibration_amendment2_2026-12-06.md`.
    - Code: `t32_run.py` gained scale sets `explA2_065` / `explA2_070` and `--side right|both`.
31. **Amendment 2 results (EXPLORATORY; the frozen primary result stands).** 30 trials each (`results/xconn/exploratory_A2_{replication,agreement}.csv`).
    - **A2.1, male CNS ×0.65 / ×0.70: P1–P7 all pass.**
      - Sugar MN9 4.5 / 14.0 Hz; water 8.4 / 20.9 Hz.
      - Inhibition ratio: bitter 0.00 / 0.00; Ir94e 0.24 / 0.03.
      - aDN1/aDN2 88/73 and 88/74 Hz.
      - aBN1 89.9 vs 6.4 Hz (×0.65) and 93.4 vs 11.7 Hz (×0.70), JO-C/E vs JO-F.
      - Agreement with FlyWire: sugar ρ 0.29 / 0.24 (null (a) p = 0.001); water 0.12 (p = 0.08) / 0.20 (p = 0.001).
      - The sugar+inhibitor and JO conditions activate 1,957–2,388 types (near runaway). There ρ is −0.10 to 0.15 and top-20 overlap is 0–0.05.
    - **A2.2, BANC side swap (×0.751).**
      - Right side: P1, P2, P5 and P6 fail; P3, P4 and P7 are not testable.
      - Both sides: P1, P2 and P5 fail; P6 passes (2.1 Hz); P7 passes.
      - Taste agreement: water ρ 0.44 (right) / 0.49 (both); sugar 0.23 / 0.20 (null (a) p ≤ 0.002).
    - **FlyWire scale scan** (exploratory, 10 trials, `results/xconn/diagnosis/scale_scan_flywire.csv`): sugar → MN9 is 0.85 Hz at ×0.7 and 35 Hz at ×0.85. Fewer than 1.1% of neurons are active up to ×1.5.
    - **T4.4 figures** are in `results/figures/` (fig1–fig4), made by `src/make_figures.py`. They use a colour-blind-validated palette (blue/orange/aqua, all pairs pass the CVD checks) plus word or text labels.
    - **T4.1** `src/sweep.py` is written. Its grid is {count, input_fraction} × threshold {1,3,5} × Poisson edge noise {0,1,2,3} × seed. Every variant is re-calibrated with rule D, so the planned "density" normalisation is subsumed by "count": rule D picks the scale anyway.
      - It was only smoke-tested on CPU: 1 trial, 100 ms, 3 rescale steps (outputs in `results/sweep/`, no scientific use).
      - Full run on the H100.
    - **T5.1** `paper/notes.md` is written as bullets only.
    - `scripts/h100_run.sh` now also covers Amendment 2, null (b) with 100 shuffles and the sweep, with time estimates per block. H100 times are assumed, not measured.
32. **CPU fallback for the heavy blocks (round 6, 2026-12-06).** `scripts/cpu_fallback_run.sh` is running detached (nohup + caffeinate -i, nice; OMP_NUM_THREADS=6 of 8 cores). It logs to `results/cpu_fallback_run.log`.
    - Block A: Amendment-1 null (b), 100 shuffles (seeds 1001–1100), all seven conditions, 10 trials.
    - Block B: the T4.1 sweep, 24 variants, 30 trials.
    - Then evaluation.
    - The same hash checks as `h100_run.sh` (frozen + Amendment 1) passed at start.
    - Resumable: a shuffle counts as done when its folder has a `DONE` marker; a sweep variant when it has `DONE.json`. Finished items are skipped on restart.
    - `sweep.py` was changed to resume this way. A finished variant is re-evaluated from its saved rates.
    - The F6 null is not run on CPU.

## 2026-12-07 (round 7)

33. **No H100; all compute runs on CPU** (the student confirmed, relayed by the coordinator).
    - Docs updated:
      - TASKS: the "Where things run" header; T0.1 note; Phase 4 title; T4.1, T4.2 and T4.3 notes; T4.4 and T5.1 notes.
      - PROPOSAL: §Compute, §6 step 5 and the timeline row 3.
      - README: pipeline line plus a new "Where things run" paragraph.
    - **CUDA validation is dropped.** The CPU PyTorch-vs-Brian2 validation already passed (T2.2), and there is no GPU.
    - `scripts/h100_run.sh` is kept, with a "NOT USED" header.
    - `CLAUDE.md` still says "big sweeps run on a remote H100". I did not edit it, because agent messages cannot authorise changes to CLAUDE.md. **The student should update it.**
34. **Amendment 3 (2026-12-07), written before its runs:**
    - A3.1: the F6 null on CPU (seeds 1–100, all seven conditions, 10 trials).
    - A3.2: a reduced T4.3 screen. 127 matched sensory types (list frozen in `config/screen_types.json`), both sides, 100 Hz, 10 trials, frozen scales, with pre-specified summaries (i)–(iii).
    - **sha256 of notes/calibration.md after Amendment 3: `ab86b96d80ed6cf027efed5d59f29af715dafc5a35d96baba23c39a612c76868`.** Copy at `data/calibration_amendment3_2026-12-07.md`.
    - New code: `src/screen.py` (smoke-tested in the scratchpad with 3 types, 1 trial).
35. **Job chain.**
    - The running `scripts/cpu_fallback_run.sh` (PID 73867, caffeinate 73869) is not interrupted. Null (b) is done (100/100 shuffles, mean 1,164 s each); the sweep is at 8/24 variants (about 44 min per variant).
    - `scripts/cpu_followup.sh` (PID 6065, caffeinate 6067; log `results/cpu_followup_run.log`) waits for it. Then it runs the F6 null, the T4.3 screen, evaluation and figures.
    - It uses the same nice level, 6-thread cap and hash checks, and is resumable through `DONE` markers and per-type files.

## 2026-12-08 to 2026-12-14 (catch-up)

36. **CPU runs finished** (`scripts/cpu_fallback_run.sh` 2026-12-09 02:35; `scripts/cpu_followup.sh` 2026-12-10 13:18, "ALL DONE"). These were the sweep (24/24 variants), the F6 null (100/100 shuffles), the T4.3 screen (127 types × 3 datasets), evaluation and figures. A reboot on 2026-12-07 ~19:22 was resumed (log line 2).
37. **First full commit pushed** 2026-12-10 (5bc6444). `*.log` is now git-ignored because run logs contain local paths. One local path was stripped from `results/xconn/diagnosis/grn_banc_by_type_side.txt`.
38. **paper/notes.md updated** (2026-12-14) with bullet results of null (b) (100 shuffles), the F6 null (100), the T4.3 screen and the T4.1 sweep. Bullets only; the student writes the paper.

## 2026-12-15

39. **AI-drafted paper revised** (`paper/draft_paper_ai.md`, the new editable source; HTML and PDF re-rendered). Done by the AI assistant at the student's request. The student still writes the final paper personally (CLAUDE.md).
    - **Number audit.** Every number in the draft is mapped to its source file in `paper/numbers_provenance.md`. 18 discrepancies in the 14 Dec draft were fixed (listed in section A of that file). The main ones:
      - the sweep used 30 trials, not 10;
      - the sweep's noise values 1–3 are independent Poisson draws, not noise levels;
      - null (b) p floor is 0.0099;
      - Shiu's model size is ">125,000 neurons" (v630), not ~139,000;
      - "validated spike-for-spike" was overstated;
      - the male CNS window is not "just above" ×0.478;
      - A2.1 active-type range;
      - reference details.
    - **New caveat found in the audit** (from `results/sweep/*/info.json`): in the T4.1 sweep, rule-D re-calibration did not reach the R1 target (±10%) in 11/12 FlyWire and 10/12 male CNS input-fraction variants. The only converged FlyWire input-fraction variant (thr5, noise0) is the only one where FlyWire P1 passes. So FlyWire's normalisation dependence is partly a calibration-convergence effect. Also, 8/100 BANC null (b) shuffles were not R1-matched. Both are now reported in the draft and added to `paper/notes.md` §2c.
    - **Coverage.** The draft now covers null (b) (100 shuffles), the F6 null (100), the T4.3 screen (RQ3 secondary test: male CNS > BANC; the frozen 7-condition analysis made no RQ3 claim) and the T4.1 sweep (single seed per variant). A status table separates frozen primary, Amendments 1/3, the planned RQ4 sweep, and exploratory work (Amendment 2 and the diagnosis). The draft also states that Amendment 1 was written after the frozen agreement values were known (before the null runs).
    - **Citations.** Checked against Crossref, DataCite, the arXiv API, Europe PMC and the publisher pages. Dataset citations were added: FlyWire Zenodo, BANC Dataverse, male CNS v1.0, FlyWire annotations, Shiu code. Still [UNVERIFIED]: the author order of Chen & Xi 2025 (bioRxiv and Crossref disagree), the preferred citation format for the male CNS dataset (no DOI found), and the licence of the flywire_annotations repo.
    - **Figures.** Placeholders were added for `results/figures/fig5_screen_rq3.png` and `fig6_sweep.png`; these figures are being generated on another branch. They were not generated here. Paper figure numbers follow the order of appearance; the mapping to file names is in `paper/numbers_provenance.md` §C.
    - **New file:** `paper/render_draft.py`, a stdlib-only Markdown → HTML renderer. The PDF is printed with headless Chrome.
    - TASKS.md: T4.1–T4.3 ticked (finished per item 36), and Phase 5 updated.
