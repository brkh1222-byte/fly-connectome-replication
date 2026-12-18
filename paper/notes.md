# Results notes (T5.1): bullets only, not paper text

These are raw result bullets for the student to work from. **The student writes the paper personally.**
"PC n" means item n in `notes/plan_changes.md`. All runs were on CPU (8-core laptop) unless stated.

## 0. Setup facts (verified)
- Data:
  - FlyWire v783: 139,255 neurons, 54.49 M synapses.
  - BANC v888: 150,802 neurons.
  - male CNS v1.0: 165,122 neurons.
  - Brain-like subset, mean input synapses per neuron: FlyWire 391, BANC 230, male CNS 701.
  - PC 3–5; `results/dataset_summary.csv`.
- Neuron typing (brain + optic neurons with a type):
  - BANC 0.92, male CNS 0.95 (`results/type_match_coverage.md`).
  - JO neurons typed at group level: BANC JO-C/E 407, JO-F 149 (PC 17).
- Model validation (T2.2): PyTorch LIF matches Brian2.
  - sugar 150 Hz: noise-normalised error ratio 0.93, Pearson 0.9998, 0 neurons with |z| > 4.
  - Spike-for-spike identical on random networks.
  - `results/gpu_validation.md`.
- Reproduction of Shiu et al. on v783 (Brian2, 30 trials; `results/repro_vs_paper.md`):
  - Sugar is partially matched. MN9_r is 62.4 vs paper 65.7 Hz at 100 Hz; at 50 Hz both MN9s are about 1/3 lower. Pattern Spearman ≥ 0.98.
  - Water is matched (160 Hz: 12.6/3.9 vs 10.0/2.9 Hz).
  - Shiu's water list contains 7 neurons that v783 annotates as LB3c (sugar) (PC 16).

## 1. FROZEN primary results (`notes/calibration.md`, "Frozen 2026-12-05", sha256 4ad51776…; PC 20)
- Weight scales (rule D, matched to the R1 ORN reference): FlyWire ×1, BANC ×0.751, male CNS ×0.478 (PC 15).
- Replication, 30 trials (`results/xconn/replication_table.csv`; fig1). Readout rates in Hz:

  | prediction | FlyWire | BANC | male CNS |
  |---|---|---|---|
  | P1 sugar → MN9 | 54.6 pass | 0 FAIL | 0 FAIL |
  | P2 water → MN9 | 7.1 pass | 0 FAIL | 0 FAIL |
  | P3 bitter inhibits sugar-evoked MN9 | pass (ratio 0.00) | not testable | not testable |
  | P4 Ir94e inhibits sugar-evoked MN9 | pass (ratio 0.04) | not testable | not testable |
  | P5 JO → aDN1/aDN2 | 11.0/11.8 pass | 0/0 FAIL | 100.6/71.1 pass |
  | P6 JO-C/E → aBN1 | 24.9 pass | 1.23 pass (marginal) | 71.7 pass |
  | P7 JO-F does not drive aBN1 | pass | pass | pass |

- Sensitivity, 10 trials:
  - Rule C gives the same pattern, except BANC P6 fails (0.7 Hz).
  - Raw weights: BANC still fails taste. The male CNS passes everything but is in runaway (about 2,900 active types) (PC 21).
- Agreement, Spearman ρ of type-mean rates, FlyWire exact lists (`results/xconn/agreement_t32.csv`; PC 22):

  | condition | FW–BANC | FW–male CNS |
  |---|---|---|
  | sugar | 0.22 | 0.35 |
  | water | 0.40 | 0.01 |
  | sugar+bitter | 0.26 | −0.01 |
  | sugar+Ir94e | 0.27 | 0.08 |
  | jo_all | 0.05 | 0.19 |
  | jo_ce | 0.00 | 0.22 |
  | jo_f | 0.22 | 0.34 |

  - Top-20 overlap: 0.20–0.50 (BANC) and 0.10–0.50 (male CNS).
  - Neither pair is consistently higher. **No RQ3 claim.**
- Frozen F6 null (degree-preserving shuffle at the frozen scale):
  - First test, 3 shuffles: shuffled networks are almost silent, so null ρ ranges from −0.22 to −0.82 or is undefined. Uninformative (PC 23).
  - **Full run, 100 shuffles (Amendment 3, A3.1; `results/xconn/null_t32_summary.csv`):** the observed ρ is above every defined null ρ in all 14 pair × condition cases.
    - Many shuffles are still too silent for ρ to be defined: FW–BANC sugar 99/100 undefined, water 92, sugar+bitter 41, jo_f 33, sugar+ir94e 18. Male CNS: jo_f 19, all others 0.
    - Null ρ max is mostly negative (e.g. FW–male CNS sugar −0.13 vs observed 0.35). The exception is FW–BANC jo_f: null max 0.20 vs observed 0.22.
    - Still largely uninformative for BANC taste, because the shuffled networks do not respond.

## 2. Amendments (pre-specified before their runs; coordinator decisions under delegated authority)
- **Amendment 1** (sha256 5ed91799…; PC 26), the null models:
  - **Null (a), PRIMARY:** type-label permutation within superclass, 1000 permutations, run in full (`results/xconn/null_a_labelperm.csv`; fig2; PC 27).
    - FW–BANC beats null (a) (p < 0.05) in 4/7 conditions: sugar, water, sugar+bitter, sugar+Ir94e. It does not in any grooming condition.
    - FW–male CNS beats it in 5/7: sugar, sugar+Ir94e, jo_all, jo_ce, jo_f. It does not in water or sugar+bitter.
  - **Null (b), SECONDARY:** degree-preserving shuffles re-scaled to the R1 reference.
    - CPU test first: 2 shuffles × 4 conditions (PC 28); observed ρ above both null values in all 8 cases.
    - **Full run, 100 shuffles on CPU (seeds 1001–1100, all 7 conditions; `results/xconn/null_b_rescaled.csv`; the 2 test shuffles, seeds 1–2, are excluded).** Shuffle scales: BANC 2.67–3.67, male CNS 1.36–1.60. One-sided p = (1 + #null ≥ obs)/101; 0.0099 is the floor.

      | condition | FW–BANC obs ρ | null median / max | p | FW–male CNS obs ρ | null median / max | p |
      |---|---|---|---|---|---|---|
      | sugar | 0.222 | −0.59 / −0.34 | 0.0099 | 0.353 | −0.78 / −0.60 | 0.0099 |
      | water | 0.403 | −0.82 / −0.33 | 0.0099 | 0.013 | −0.81 / −0.64 | 0.0099 |
      | sugar+bitter | 0.259 | −0.81 / 0.03 | 0.0099 | −0.006 | −0.61 / −0.32 | 0.0099 |
      | sugar+ir94e | 0.272 | −0.77 / 0.11 | 0.0099 | 0.080 | −0.78 / −0.38 | 0.0099 |
      | jo_all | 0.053 | 0.01 / 0.07 | 0.21 | 0.191 | 0.02 / 0.06 | 0.0099 |
      | jo_ce | 0.004 | −0.02 / 0.05 | 0.39 | 0.218 | 0.00 / 0.03 | 0.0099 |
      | jo_f | 0.217 | −0.80 / 0.05 | 0.0099 | 0.344 | −0.70 / −0.43 | 0.0099 |

    - So 12/14 cases beat null (b). The two that do not are FW–BANC jo_all and jo_ce. Null (b) ρ is strongly negative in taste conditions, so beating it is a weak bar there (e.g. FW–male CNS water ρ = 0.01 "beats" it).
- **Amendment 2 (EXPLORATORY)** (sha256 9003af9a…; PC 30): see section 3. **The frozen primary result stands.**

## 3. EXPLORATORY results (post-freeze; hypothesis-generating only)
- Diagnosis of the taste failures (PC 29; `results/xconn/diagnosis/`):
  - **Paths:** FlyWire's 10 strongest type-level sugar → MN9 routes have all their intermediate types in BANC and the male CNS. All hops are present, except one route in the male CNS. The main route LB3c → CB0616 → CB0553 → MN9 exists in all three.
  - **BANC weaker links:**
    - First hop GRN → CB0616 input fraction 0.08–0.10, vs 0.17–0.19 in FlyWire.
    - MN9 input: 2,445–3,178 synapses vs about 5,600–5,900.
    - One male CNS MN9 has only 555 input synapses.
  - **BANC left labial GRNs look incompletely reconstructed** (fig4):
    - Output synapses per neuron, left vs right: LB3b 37 vs 211; LB3d 26 vs 225.
    - Cable length: 104–127 vs 252–258 µm.
    - Tracing-issue/unrooted status flags: 21–50% on the left vs 0% on the right, although all are marked proofread.
  - **Scale scan, 10 trials** (fig3):
    - FlyWire: sugar → MN9 appears between ×0.7 (0.9 Hz) and ×0.85 (35 Hz); no runaway up to ×1.5.
    - Male CNS: MN9 is 0 at ≤ ×0.6, 4.9 Hz at ×0.65 and 12.3 Hz at ×0.70 with < 0.5% of neurons active. Runaway (> 5%) at ×0.8. The R1 runaway onset is ×0.57.
    - BANC: MN9 ≤ 1.4 Hz until runaway at ×2.
- A2.1, male CNS at ×0.65 and ×0.70 (30 trials; `results/xconn/exploratory_A2_*.csv`):
  - **P1–P7 all pass at both scales.**
    - Sugar MN9: 4.5 Hz (×0.65) and 14.0 Hz (×0.70).
    - Water: 8.4 and 20.9 Hz.
    - Bitter ratio 0.00; Ir94e ratio 0.24 and 0.03.
    - aDN1/aDN2: 88/73 and 88/74 Hz.
    - aBN1: 89.9/93.4 Hz under JO-C/E vs 6.4/11.7 Hz under JO-F.
  - Agreement with FlyWire:
    - Sugar ρ = 0.29 / 0.24, which beats null (a).
    - Water ρ = 0.12 (p = 0.08) / 0.20 (p = 0.001).
    - The sugar+inhibitor and JO conditions activate about 2,000–2,400 types, so ρ ≈ −0.10 to 0.15 and top-20 overlap is 0–0.05. These conditions are near runaway.
- A2.2, BANC side swap at ×0.751 (30 trials):
  - Right-side stimuli: P1, P2, P5 and P6 fail; P3, P4 and P7 are not testable.
  - Both sides: P1, P2 and P5 fail; P6 passes (2.1 Hz); P7 passes.
  - Taste agreement is similar to the frozen run (e.g. water ρ = 0.44 right / 0.49 both; sugar 0.23 / 0.20, all p ≤ 0.002 against null (a)).
  - So the left-side reconstruction gap does not explain BANC's MN9 failure on its own.

## 2b. Amendment 3 runs (pre-specified 2026-12-07, before running; calibration.md sha256 ab86b96d…; PC 34)
- **A3.1 F6 null, 100 shuffles:** see section 1.
- **A3.2 T4.3 stimulation screen** (127 matched sensory types, both sides, 100 Hz, 10 trials, frozen scales; `results/screen/screen_summary.json`, `screen_agreement.csv`):
  - No type was flagged runaway in any dataset (0/254 type × pair rows).
  - (i) Fraction of evaluable types where ρ beats null (a) (p < 0.05):
    - FW–BANC 0.684 of 117 types, median ρ 0.36;
    - FW–male CNS 0.852 of 122 types, median ρ 0.46.
  - (ii) RQ3 screen test, ρ(FW–BANC) − ρ(FW–male CNS), paired over 117 types: median −0.101, Wilcoxon two-sided p = 1.0 × 10⁻⁹. **FlyWire agrees more with the male CNS than with BANC across sensory types.**
  - (iii) Without the 2 calibration types (ORN_DM6, ORN_VA1v): n = 115, median −0.101, p = 1.7 × 10⁻⁹.
  - Note for the write-up: the frozen 7-condition agreement (section 1) made no RQ3 claim. This pre-specified screen is a broader secondary test, and it points to male CNS > BANC. Both should be reported; the student decides how to frame them.

## 2c. T4.1 robustness sweep (24 variants, CPU; `results/sweep/summary_replication.csv`; PC 31)
- Grid: normalisation {count, input_fraction} × synapse threshold {1, 3, 5} × Poisson edge noise {0, 1, 2, 3} × seed 0. Each variant is re-calibrated with rule D.
- Passes per prediction (out of testable variants):

  | dataset | P1 | P2 | P3 | P4 | P5 | P6 | P7 |
  |---|---|---|---|---|---|---|---|
  | FlyWire | 13/24 | 13/24 | 13/13 | 12/13 | 24/24 | 24/24 | 8/24 |
  | BANC | 0/24 | 0/24 | – | – | 0/24 | 6/24 | 6/6 |
  | male CNS | 0/24 | 0/24 | – | – | 21/24 | 24/24 | 24/24 |

- FlyWire's own taste predictions depend on the normalisation:
  - P1 passes in all 12 count variants, but in only 1 of 12 input_fraction variants (thr 5, noise 0).
  - P7 passes in 8 of 12 count variants and 0 of 12 input_fraction variants.
- The BANC and male CNS taste failures (P1, P2) hold in every variant. The male CNS's only P5 failures are input_fraction with noise 2 (3 variants).
- BANC P6 is fragile: 6/24 passes, scattered.
- Each cell is a single seed per variant.
- *Added 2026-12-15 (paper audit, PC 39):*
  - 30 trials per condition (`results/sweep/*/DONE.json`).
  - Noise values 1–3 are independent Poisson draws, not levels.
  - FlyWire is also re-scaled by rule D in every variant.
  - **Rule D did not reach the R1 target (±10%) in 11/12 FlyWire and 10/12 male CNS input_fraction variants** (`results/sweep/*/info.json`, `matched` = False; FlyWire R1 3,405–5,913 vs 5,024). The only converged FlyWire input_fraction variant (thr 5, noise 0) is the one where P1 passes. So the normalisation dependence is partly a calibration-convergence effect. All count variants and all BANC variants converged.
  - Separately, 8/100 null (b) BANC shuffles were not R1-matched (`null_b_rescaled.csv`).

## 4. Deviations from the original plan (all logged)
- Licence: MIT, decided by delegation (PC 1).
- Shiu's v630 IDs were translated without CAVE: unchanged IDs kept, gaps filled with types (PC 3).
- Brain-only comparison subset (PC 5).
- Signs come from the GABA/Glu rule, which agrees with Shiu's v783 signs for about 95.6% of neurons (PC 7).
- Brian2 runs use one fresh process per trial (PC 8).
- Validation was done on CPU only (PC 9).
- Bilateral stimulation in the first T3.2 runs; later replaced (PC 11, PC 18).
- New task T3.0, weight calibration (PC 13, PC 15).
- The water definition follows Shiu's list, which includes LB3c (PC 16).
- Grooming uses group-level JO typing (PC 17).
- Stimulus sets: exact lists are primary, whole types secondary (PC 18).
- Freeze (PC 20). Amendment 1 (PC 26). Amendment 2 exploratory (PC 30).
- The frozen F6 null is degenerate (PC 23).
- `nulls.py` is implemented inside `t32_run.py` / `t32_evaluate.py` (PC 23).
- `sweep.py` uses rule-D re-calibration per variant, so "density" collapses into "count" (PC 31).
- Report files that could not be written: `results/xconn/summary.md` and `diagnosis/summary.md`. Their content is in plan_changes (PC 13, PC 29).
- Smoke-test leftovers, which have no scientific use: `results/xconn/t32/smoke/`, `*smoke_exact*`, `results/sweep/input_fraction_thr5_noise1_seed0/` (PC 25, PC 31).

## 5. Not done yet
- Done on CPU since 2026-12-07 (no H100): null (b) 100 shuffles, F6 null 100 shuffles, T4.1 sweep, T4.3 screen (sections 1, 2, 2b, 2c). CUDA validation dropped (PC 33).
- Bootstrap confidence intervals for the RQ3 difference.
- TASKS T4.1–T4.3 still show as open and should be ticked. CLAUDE.md still says "remote H100" (PC 33; the student should update it).

## 3b. EXPLORATORY post-hoc analyses (2026-12-15; PC 39; `results/exploratory/`; hypothesis-generating only)
- Figures: fig5 (`fig5_screen_rq3.png`, T4.3 screen RQ3) and fig6 (`fig6_sweep.png`, T4.1 pass counts). Their left panel and fig6 show planned results; fig5's right panel is exploratory.
- **Screen "generic state":** 54/117 paired types (49 olfactory, 5 thermo/hygro) put FlyWire in nearly the same state, with about 3.5% of neurons active (the R1 calibration level). They give nearly identical Δρ (IQR −0.103 to −0.098). The pre-specified Wilcoxon (n = 117, p = 1.0 × 10⁻⁹) counts them as 54 independent types.
- Specific-response types only (n = 63): median Δρ −0.187, male CNS higher in 62%, Wilcoxon p = 4.0 × 10⁻⁴, bootstrap 95% CI of the median [−0.287, 0.003]. The male CNS > BANC direction holds, but the evidence is weaker than the pre-specified p suggests.
- Not explained by type-match quality: types matched within ×1.5 in both datasets (n = 59) give median Δρ −0.100, p = 6.1 × 10⁻⁵. Median Δρ is negative in every modality.
- BANC left-side gap as the explanation: **inconclusive.** The gap is mainly in gustatory and mechanosensory types; olfactory types are left/right balanced. A stronger left deficit goes with a *less* negative Δρ (Spearman −0.20, p = 0.04).
- Sweep: the male CNS agrees with FlyWire more than BANC does in sugar (23/24 variants) and grooming (20–24/24). BANC agrees more in sugar+bitter and sugar+Ir94e (23–24/24). So RQ3 depends on the condition.

## 6. Corrections and Amendment 4 (2026-12-15; plan_changes item 41). The bullets above are kept as written.
- **§5 correction:** "CLAUDE.md still says 'remote H100'" is out of date. The current CLAUDE.md already says there is no H100 (checked 2026-12-15). Nothing for the student to change there. Also in §5: TASKS T4.1–T4.3 were ticked on 2026-12-15 (PC 39–40).
- **§4 correction:** `results/sweep/input_fraction_thr5_noise1_seed0/` is **not** a smoke-test leftover. It is one of the 24 full sweep variants (30 trials, `DONE.json` 2026-12-08 22:42). The only smoke-test leftovers are `results/xconn/t32/smoke/` and `results/xconn/*smoke_exact*`.
- **Sweep baseline:** the count/thr1/noise0 variant is close to, but not identical with, the frozen primary run. Its own rule-D bisection gave BANC ×0.7551 and male CNS ×0.4729 (frozen ×0.751 / ×0.478). Example differences: BANC P6 1.32 vs 1.23 Hz; male CNS P5 99.9/70.1 vs 100.6/71.1 Hz. FlyWire is identical (PC 40c).
- **Speed:** "about 44 min per variant" (PC 35) held only for the first 8 sweep variants. The last 16 took 1.8–2.0 h each (PC 40b).
- **nice level:** Amendment 3 says "nice 15"; the scripts ran at `nice -n 10` (corrected of record in calibration.md A4.5).
- **§2c, calibration (Amendment 4 diagnosis, `results/sweep/a4_calibration_diagnosis.json`):** the input-fraction misses are not a search-range or step-count problem. The R1 response jumps by ×2.4–2.6 within a 0.15% change of scale, across the whole ±10% band. The 2 male CNS "matches" are knife-edge. "All count variants and all BANC variants converged" is true, but no stored search point lies within 2% of the chosen scale, so smoothness there is unchecked. A4 checks the 36 count scales on the iMac.
- **§2c, status:** the input-fraction rows of the first sweep are now "calibration invalid (Amendment 4)". Do not use them for claims about normalisation until the A4 re-run (`results/sweep_a4/`) is done.
- **Null (b), post-hoc (A4.4):** dropping the 8 unmatched (and also the 18 knife-edge) BANC shuffles changes no verdict (jo_all p 0.21 → 0.18 → 0.17; jo_ce 0.39 → 0.35 → 0.31). The committed `null_b_rescaled.csv` also holds seeds 1–2 of the round-3 test (102 rows for 4 conditions). The reported p-values use seeds 1001–1100 only, as Amendment 1 specifies; they are correct.
- **Screen, post-hoc dependence check (A4.3, `results/screen/a4_dependence_check.json`):**
  - with the 54 generic-state types as one cluster (64 clusters): median of cluster medians −0.186, Wilcoxon p = 3.5 × 10⁻⁴, but only 40/64 negative (sign test p = 0.060);
  - cluster sign-flip test of the pre-specified median (−0.101): p = 0.0019;
  - cluster-bootstrap 95% CI [−0.249, −0.051];
  - modality clusters: 6/6 negative, p = 0.031 (minimum possible).

  So: the same direction, moderate evidence, not p = 10⁻⁹.
- **Citations:** [9], [D3] and [D4] are resolved (`notes/citation_check.md`). [D4] now also needs Tastekin et al. 2026 and Matsliah et al. 2024, which the annotation repository (v3.2.0) asks users to cite.
