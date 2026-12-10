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
- Frozen F6 null (degree-preserving shuffle at the frozen scale; 3 shuffles, CPU):
  - Shuffled networks are almost silent, so null ρ ranges from −0.22 to −0.82 or is undefined.
  - Uninformative (PC 23).

## 2. Amendments (pre-specified before their runs; coordinator decisions under delegated authority)
- **Amendment 1** (sha256 5ed91799…; PC 26), the null models:
  - **Null (a), PRIMARY:** type-label permutation within superclass, 1000 permutations, run in full (`results/xconn/null_a_labelperm.csv`; fig2; PC 27).
    - FW–BANC beats null (a) (p < 0.05) in 4/7 conditions: sugar, water, sugar+bitter, sugar+Ir94e. It does not in any grooming condition.
    - FW–male CNS beats it in 5/7: sugar, sugar+Ir94e, jo_all, jo_ce, jo_f. It does not in water or sugar+bitter.
  - **Null (b), SECONDARY:** degree-preserving shuffles re-scaled to the R1 reference. CPU test only: 2 shuffles × 4 conditions (PC 28).
    - Shuffle scales: BANC 2.87–3.08, male CNS 1.45–1.49.
    - The observed ρ exceeded both null values in all 8 cases. Indicative only.
    - 100 shuffles are planned on the H100.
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
- H100: re-run validation on CUDA, run null (b) with 100 shuffles, the F6 null with 100 shuffles, and the T4.1 sweep (`scripts/h100_run.sh`, time estimates in its header).
- T4.3, the stimulation screen over all matched sensory types.
- Bootstrap confidence intervals for the RQ3 difference.
