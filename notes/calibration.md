# Weight calibration across connectomes (T3.0)

Status: rule **pre-specified on 2026-12-05, before any agreement analysis with calibrated weights**. Results of the calibration run are at the bottom. Agreement (`src/agreement.py`) has **not** been run with calibrated weights.

## The problem

Shiu et al. have one free parameter, `W_syn` = 0.275 mV per synapse. In the paper's words, it was chosen "such that activation of sugar GRNs at 100 Hz resulted in roughly 80% of maximal MN9 firing" (Methods). That calibration used FlyWire v630 and the very prediction we want to test (sugar → MN9). We cannot recalibrate BANC and the male CNS the same way. A sugar → MN9 calibration would build the answer into the test.

The connectomes differ a lot in synapse counts. In the brain-like subset (brain + optic + neck neurons), the mean number of input synapses per neuron is:

| Dataset | Mean input synapses per neuron |
|---|---|
| FlyWire | 391 |
| BANC (v3 edge list) | 230 |
| male CNS | 701 |

The first cross-connectome run showed what this does:

- With raw weights, about 14,000 male CNS neurons became active in every experiment.
- With BANC scaled to FlyWire's mean input (×1.70), about 12,000–14,000 BANC neurons became active.

Runaway activity like this hides any circuit-specific signal. So each dataset needs a weight scale `s`, with `w_syn = 0.275 mV × s`. FlyWire keeps `s = 1`, which is Shiu's validated setting.

## Rules for choosing a rule (fixed before looking at outcomes)

1. **Allowed inputs:** network properties (synapse counts, degrees), and simulated responses to **reference stimuli that are not tested predictions**.
2. **Not allowed:** anything involving the tested pathways. That means sugar, water, bitter or Ir94e GRNs, JO neurons, MN9 or the grooming DNs. Cross-connectome agreement is also not allowed.
3. **FlyWire stays at `s = 1`.**
4. **A dataset's calibrated network must not be in runaway under the reference stimuli.** Runaway means more than 5% of neurons active.

## Candidate rules

**A. Input matching.**
- Formula: `s_A = mean_in_syn(FlyWire) / mean_in_syn(dataset)`.
- Uses only the network. This is the "density" option of `experiments.py`.
- Weakness: a mean does not capture how input is distributed, and it already failed criterion 4 for BANC (×1.70 → runaway).

**D. Reference-response matching.**
- `s_D` is the scale at which the dataset's response to reference stimulus R1 equals FlyWire's response to R1 at `s = 1`. The response is the number of non-stimulated neurons above 1 Hz.
- R1: all ORNs of glomeruli DM6 and VA1v, both sides, at 100 Hz, matched by canonical type. Olfaction is not one of the tested predictions.
- It directly matches overall excitability, the property that broke the first comparison.

**C. Equal distance to runaway.**
- Formula: `s_C = s*_dataset / s*_FlyWire`.
- `s*` is the scale at which more than 5% of neurons become active under R1.
- This keeps each network the same relative distance from instability as FlyWire.

A second reference stimulus, R2 (a random 1% of brain-like neurons at 100 Hz, fixed seed), is used only as a robustness check. It shows whether the chosen scale depends on which reference is used.

## Pre-specified decision

- **Primary rule: D (reference-response matching, R1)**, provided that:
  - (i) the R1 response rises with `s` around the target;
  - (ii) `s_D` is below that dataset's runaway onset `s*`;
  - (iii) `s_D` from R2 is within a factor 1.5 of `s_D` from R1.
- If D fails (i) or (ii) for a dataset, use C. If C also fails, use A and flag the dataset.
- **Rules A and C are always reported as sensitivity analyses** (RQ4), whichever rule is primary.
- Rationale for D: it is the only candidate that targets the observed failure mode (runaway or overall excitability) directly, without involving any tested pathway.

The student should review this before the calibrated scales are used in T3.2.

## Calibration run (2026-12-05, `src/calibrate.py`, CPU)

**Setup**
- Brain-like subset, GABA/Glu sign rule.
- Reference rate 100 Hz; 4 trials of 500 ms per point.
- Scale grid: 0.25, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0.
- Log-linear interpolation between grid points.
- The Poisson input amplitude was held fixed.

**Stimulus sizes**

| Dataset | R1 (ORN DM6+VA1v) | R2 (random 1%) | Brain-like neurons |
|---|---|---|---|
| FlyWire | 146 | 1,392 | 139,255 |
| BANC | 153 | 1,287 | 128,743 |
| male CNS | 188 | 1,441 | 144,183 |

**Non-stimulated neurons above 1 Hz** (`results/calibration/curves.csv`)

| scale s | R1 FlyWire | R1 BANC | R1 male CNS | R2 FlyWire | R2 BANC | R2 male CNS |
|---|---|---|---|---|---|---|
| 0.25 | 22 | 50 | 1,250 | 351 | 522 | 1,537 |
| 0.35 | 31 | 798 | 2,165 | 922 | 892 | 2,952 |
| 0.5 | 48 | 2,137 | 5,445 | 1,880 | 2,327 | 7,100 |
| 0.7 | 2,696 | 4,476 | 10,005 | 3,639 | 5,349 | 11,627 |
| 1.0 | 5,024 | 7,263 | 14,478 | 6,651 | 9,294 | 15,938 |
| 1.4 | 7,881 | 12,400 | 17,946 | 10,105 | 12,970 | 19,842 |
| 2.0 | 11,402 | 16,248 | 23,939 | 14,839 | 17,683 | 25,985 |

**Candidate scales** (`results/calibration/scales.csv`)

| Dataset | s_A (input) | s_D, R1 (primary) | s_D, R2 | runaway onset s*, R1 | s_C, R1 | s_C, R2 |
|---|---|---|---|---|---|---|
| FlyWire | 1 | 1 | 1 | 1.26 | 1 | 1 |
| BANC | 1.70 | **0.751** | 0.787 | 0.90 | 0.716 | 0.749 |
| male CNS | 0.558 | **0.478** | 0.481 | 0.57 | 0.453 | 0.489 |

**Applying the pre-specified decision**
- Rule D passes all three conditions for both datasets:
  - (i) the R1 response rises with s;
  - (ii) s_D < s* (BANC 0.751 < 0.90; male CNS 0.478 < 0.57);
  - (iii) R2/R1 ratio is BANC 1.05 and male CNS 1.01, both ≤ 1.5.
- **Primary scales: BANC 0.751, male CNS 0.478, FlyWire 1.**
- Sensitivity analyses: rule C (BANC 0.716, male CNS 0.453) and rule A (BANC 1.70, male CNS 0.558).

**Observations (no interpretation of replication)**
1. Rule A points the wrong way for BANC. BANC has fewer synapses per neuron, yet it needs *weaker* weights to respond like FlyWire. So the per-synapse count alone does not predict network excitability across datasets.
2. Rules C and D agree within 5–6%, and the two reference stimuli agree within 5%.
3. FlyWire itself is close to the 5% "runaway" line under these broad reference stimuli: 3.6% of neurons are active under R1, and 4.8% under R2, at s = 1. The 5% threshold is therefore a coarse criterion.

**Limits**
- Only 4 trials, a coarse grid and interpolation, so treat the scales as ±~5%.
- The run was on CPU. The H100 can refine it with a finer grid and more trials.
- Agreement analyses with these scales have **not** been run; that waits for the student's review.

## Frozen 2026-12-05 (analysis plan for T3.2 / T3.3 / T4.2)

The coordinator approved this on 2026-12-05, with decision authority delegated by the student. It was written **before** any T3.2 run or agreement analysis with calibrated weights. Its sha256 is recorded in `notes/plan_changes.md`. Any later change goes in a dated **Amendment** section below; this section is never edited.

### F1. Weights
- Rule D (reference-response matching, R1) is primary: **FlyWire ×1, BANC ×0.751, male CNS ×0.478** on w_syn = 0.275 mV.
- The Poisson input amplitude stays at 68.75 mV.
- Sensitivity analyses:
  - rule C: BANC ×0.716, male CNS ×0.453;
  - unscaled (raw counts): ×1 for all.
- Rule A (BANC ×1.70, male CNS ×0.558) is reported only from the calibration curves, because ×1.70 already puts BANC in runaway.
- Fixed for every run: the brain-like subset, the GABA/Glu sign rule, and the PyTorch LIF (validated vs Brian2, T2.2).

### F2. Stimulus sets
**Primary ("exact"):**
- On FlyWire: Shiu's exact neuron lists (`config/stimuli_flywire783.json`).
- On BANC and the male CNS, taste: all neurons with the same (canonical type, side) pairs as Shiu's list has in v783.
- On BANC and the male CNS, grooming: the JO-C/E group and/or the JO-F group (label prefix, `jo_groups.parquet`), side left, because Shiu's JON lists are all labelled left in v783.

**Secondary ("like-for-like"):** FlyWire is also run with the same (type, side) or group sets as the other datasets.

**Tertiary:** whole-type, both-side sets (`--stimset type`) are kept from the earlier runs and not re-run here.

### F3. Conditions, rates, trials
Rates are taken from the paper's figures and tables:

| id | stimulus (rate) | readout | rate source |
|---|---|---|---|
| sugar | sugar GRNs 100 Hz | MN9 (CB0701) | W_syn calibration point; Fig. 1 |
| water | water GRNs 160 Hz | MN9 | Fig. 4c / ED Fig. 2 silencing rate |
| sugar+bitter | sugar 100 Hz + bitter GRNs 200 Hz | MN9 | Fig. 3b grid (0–200 Hz) |
| sugar+ir94e | sugar 100 Hz + Ir94e GRNs 200 Hz | MN9 | Fig. 3c grid |
| jo_all | JO-C/E + JO-F 160 Hz | aDN1 (DNg62), aDN2 (DNge078), aBN1 (SAD093) | Fig. 5b (20–220 Hz); 160 Hz is in the Fig. 5d range |
| jo_ce | JO-C/E 150 Hz | aBN1, aDN1, aDN2 | Supplementary Table 8 (150 Hz) |
| jo_f | JO-F 150 Hz | aBN1, aDN1, aDN2 | Supplementary Table 8 |

- `jo_all` leaves out Shiu's 16 JO-D_m neurons: they have no group equivalent in BANC or the male CNS.
- Primary scales: **30 trials × 1000 ms** per condition. Sensitivity scales: **10 trials × 1000 ms**.
- Seeds: dataset k uses seed 1000·k.
- Neurons count as active above 1 Hz (mean over trials).

### F4. Success criterion for each prediction (per dataset)
The readout rate is the mean over all neurons of the readout type, both sides.

- **P1 sugar → MN9:** MN9 ≥ 1 Hz.
- **P2 water → MN9:** MN9 ≥ 1 Hz.
- **P3 bitter inhibits sugar-evoked MN9:** MN9(sugar+bitter) ≤ 0.8 × MN9(sugar). This is the paper's own 20% criterion. "Not testable" if MN9(sugar) < 1 Hz.
- **P4 Ir94e inhibits sugar-evoked MN9:** same rule with Ir94e.
- **P5 JO → aDN1 and aDN2:** both aDN1 ≥ 1 Hz and aDN2 ≥ 1 Hz under jo_all.
- **P6 JO-C/E drives aBN1:** aBN1 ≥ 1 Hz under jo_ce.
- **P7 JO-F does not drive aBN1** (paper: "JO-F neurons will not"): aBN1(jo_f) < 0.2 × aBN1(jo_ce). "Not testable" if P6 fails.

A prediction **replicates** in BANC or the male CNS if it passes there; FlyWire is the reference. Absolute rates are reported for every condition, but they are not criteria.

### F5. Agreement metrics (T3.3)
For each condition, rates are averaged per canonical type. The pairs are FlyWire–BANC and FlyWire–male CNS. Two metrics:
- **Spearman ρ** over types present in both datasets that are active (> 1 Hz) in either.
- **Top-k overlap with k = 20:** of FlyWire's 20 most active types, the fraction also in the other dataset's top 20. Only active types count; if fewer are active, k_eff is reported.

**Excluded from both metrics:** every canonical type that contains a stimulated neuron in either dataset. For grooming conditions, every type starting with "JO" is excluded too.

**Primary comparison:** FlyWire exact vs the others' equivalents, at the primary scales. Secondary comparisons: FlyWire like-for-like, rule-C scales, unscaled.

RQ3 is descriptive at this stage: the difference ρ(FW–BANC) − ρ(FW–male CNS) per condition. No claim is made until the nulls/bootstraps (T4) exist.

### F6. Null (T4.2)
- The null is a **degree-preserving shuffle** of the non-FlyWire connectome. Each edge's target is randomly permuted among all edges (with its weight attached). This keeps every neuron's number of outgoing and incoming edges, and its total outgoing synapses. Duplicate pairs are summed and self-loops are kept.
- The same scale, stimulus set and agreement metric are then applied to the shuffled network.
- "Beats null" means the observed ρ is above the 95th percentile of null ρ.
- CPU: a few shuffles and 10 trials, so only indicative. The H100 runs ≥ 100 shuffles (`scripts/h100_run.sh`).

## Amendment 1, 2026-12-05 (null models; adds to F6, does not change F1–F6)

**Why.** The frozen F6 null (degree-preserving shuffle at the dataset's frozen scale) leaves the shuffled networks almost silent: 0–86 active types against hundreds in FlyWire. Its agreement values are therefore trivially low (plan_changes item 23). The coordinator decided on 2026-12-05, under authority delegated by the student, to add two nulls. F6 is still computed and reported.

**Null (a), PRIMARY: type-label permutation within superclass.**
1. For each condition, pair, scale variant and FlyWire stimulus set, take the evaluation set E from F5: types present in both datasets, not excluded, and active (> 1 Hz) in either.
2. Give each canonical type the superclass most common among its FlyWire neurons.
3. Permute the other dataset's type-mean rates among the types of E that share a superclass. Do this 1000 times with numpy seed 0.
4. For each permutation, recompute Spearman ρ over E, and the top-20 overlap (the other dataset's top 20 among its active types, under the permuted labels).
5. p = (1 + #{null ≥ observed}) / (1 + 1000), computed separately for ρ and for top-20 overlap.
6. "Beats null (a)" means p < 0.05.

This tests whether the identity of the responding types matters, given each superclass's distribution of rates.

**Null (b), SECONDARY: degree-preserving shuffle re-scaled to the reference response.**
1. For each shuffle seed, build the F6 shuffle of BANC or the male CNS.
2. Find its own weight scale s_D^shuf with rule D: the scale at which the R1 response equals FlyWire's R1 target (5,024 non-stimulated neurons above 1 Hz).
   - R1 settings as in `calibrate.py`: 100 Hz, 4 trials × 500 ms, seed 7.
   - Search by log-bisection in [0.05, 20], at most 12 steps, stopping within ±10% of the target.
   - If the target is not reached, record "unmatched" and use the closest scale.
3. Stimulate the frozen conditions at that scale (10 trials) and compute the F5 metrics against FlyWire exact (primary run).
4. "Beats null (b)" means the observed ρ is above the 95th percentile of the null ρ values.

Shuffle counts: CPU test with 2 shuffles and 4 conditions (sugar, water, jo_all, jo_ce), which is indicative only. The H100 runs N_SHUF = 100 with all seven conditions (`scripts/h100_run.sh`).

This tests whether wiring structure matters once the activity level is matched.

## Amendment 2 (EXPLORATORY), 2026-12-06: sensitivity analyses suggested by the post-freeze diagnosis

**Status:** these are exploratory sensitivity analyses, chosen *after* seeing frozen results and diagnostics. **The frozen primary result (F1–F6, plus Amendment 1 nulls) stands and is not replaced.** Results from Amendment 2 must always be labelled exploratory. The coordinator decided this on 2026-12-06 under delegated authority.

**A2.1 Male CNS weight window.**
- Run the male CNS at scales 0.65 and 0.70: 30 trials, all seven frozen conditions, frozen stimulus sets.
- Compute the F5 agreement against the FlyWire primary run, and null (a).
- Why: the round-4 scan found that sugar drives MN9 there with fewer than 0.5% of neurons active. Both scales are above the male CNS R1 runaway onset (0.57), so the frozen rule excludes them.
- Tags: `explA2_065_n30`, `explA2_070_n30`.

**A2.2 BANC side swap.**
- Run BANC at the frozen scale (×0.751), 30 trials, all seven frozen conditions, with the stimulus sets taken from the right side, and again from both sides. This applies to the taste GRNs and the JO groups.
- Why: left labial GRNs in BANC are incompletely reconstructed (round-4 diagnosis).
- Tags: `primary_n30_sideright`, `primary_n30_sideboth`.

## Amendment 3, 2026-12-07: compute on CPU; F6 null on CPU; pre-specified reduced T4.3 screen

**Context.** No H100 is available (coordinator, 2026-12-07; the student confirmed). All runs are on the 8-core Mac at low priority. F1–F6 and Amendments 1–2 are unchanged.

**A3.1 F6 null on CPU.**
- 100 degree-preserving shuffles (seeds 1–100) of BANC and the male CNS at the frozen primary scales.
- All seven frozen conditions, 10 trials × 1000 ms. Evaluated exactly as in F6.
- Seeds 1–3 were already run with 4 conditions (round 3). They are re-run with all seven conditions.

**A3.2 T4.3 stimulation screen (reduced design, fixed before running).**
- **Stimulus types.** Every canonical type whose FlyWire superclass is "sensory" and that exists in the brain-like subset of all three datasets: 127 types (list frozen in `config/screen_types.json`). All neurons of the type are stimulated, both sides, because side labels are not comparable across datasets.
- **Simulation.** One rate, 100 Hz. 10 trials × 1000 ms. Frozen primary scales (FlyWire ×1, BANC ×0.751, male CNS ×0.478). Seed 1000·k for dataset k.
- **Metrics per type.** The F5 metrics (Spearman ρ of type-mean rates; top-20 overlap) for FlyWire–BANC and FlyWire–male CNS. The stimulated type is excluded, plus every JO type when a JO type is stimulated. Null (a) uses 1000 label permutations within superclass, with p as in Amendment 1.
- **Flags.**
  - "runaway": > 5% of non-stimulated neurons active in a dataset.
  - "no response": fewer than 3 types active in the evaluation set, so ρ is undefined.
  - "calibration type": ORN_DM6 and ORN_VA1v, which were the R1 reference.
- **Pre-specified summaries.**
  - (i) For each pair, the fraction of evaluable types (not runaway in either dataset, ρ defined) where ρ beats null (a) (p < 0.05).
  - (ii) RQ3 screen test: a two-sided Wilcoxon signed-rank test on the paired difference ρ(FW–BANC) − ρ(FW–male CNS), over types evaluable in both pairs. Report the median difference, n and p.
  - (iii) Sensitivity: (ii) repeated without the calibration types.
- **Cost estimate.** 127 types × 3 datasets × about 45–50 s ≈ 5 h of simulation, plus loading and nulls: about 6–8 h at nice 15.

## Amendment 4, 2026-12-15: re-calibrated input-fraction sweep; post-hoc checks of calibration and of the screen test

**Status and honesty statement.** Written on 2026-12-15, **after** the T4.1 sweep, null (b) and the T4.3 screen results were known, and **before** any A4 simulation. Its motivation comes from those results: plan_changes items 39–40 found that rule-D re-calibration missed its target in most input-fraction variants, and that the only converged FlyWire input-fraction variant is also the only one where FlyWire P1 passes. A4.2 is therefore a pre-specified *re-run* of a design chosen after seeing data; it is not a blind test. A4.3 and A4.4 are post-hoc sensitivity analyses that were run on the day they were written. F1–F6 and Amendments 1–3 are unchanged; all their results stand as reported. The coordinator decided this on 2026-12-15 under authority delegated by the student; the student should review it before the run.

### A4.1 Diagnosis of the calibration failure (no simulation; `src/a4_diagnose_calibration.py`)

The first sweep (`src/sweep.py`, now `--calibration v1`) re-scaled each network with `t32_run.rescale_rule_d`: log-bisection of the scale in [0.05, 20], at most 12 steps, stopping when the R1 response is within ±10% of 5,024 (4,522–5,526), otherwise using the closest visited scale. All visited points are stored in `results/sweep/*/info.json` and `results/xconn/t32/primary_n10_shuf*_r1/info.json`. Findings (`results/sweep/a4_calibration_diagnosis.{csv,json}`):

- **The search range and step size were not the problem.** Every unmatched case used all 12 steps and ended with a bracket only 0.15% wide (median hi/lo = 1.0015).
- **The R1 response jumps across the whole target band.** In 11/12 FlyWire and 10/12 male CNS input-fraction variants, the response at the two ends of that 0.15% bracket differs by a factor of about 2.4–2.6 (medians for the male CNS and FlyWire; e.g. FlyWire thr1/noise0: 3,860 at ×2.6259, 9,133 at ×2.6297). No scale gives a response inside the band. The old code then used the closest point, which lay *below* the jump in some variants (responses 2,054–4,482) and *above* it in others (5,653–7,390).
- **Some traces are non-monotone near the jump** (4 FlyWire variants: a larger scale gave a clearly smaller response). R1 uses 4 trials × 500 ms, so near the jump each trial either "ignites" or not.
- **The 2 male CNS "matches" are knife-edge**: a visited point within 2% of the chosen scale differs by more than 25% (e.g. thr1/noise3: 4,958 at ×0.9390, 3,013 at ×0.9377, 5,908 at ×0.9404).
- **Count normalisation does not show this.** All 36 count calibrations matched, with no non-monotone trace. But no trace has a point within 2% of the chosen scale, so a cliff cannot be excluded from the stored data alone; the same holds for BANC under input fraction (12/12 matched). A4.2 checks this directly.
- **Null (b):** 8/100 BANC shuffles were unmatched (6 by a jump, 2 because the 12-step cap ended near the band); a further 18 BANC shuffles (and 1 male CNS shuffle) are knife-edge matches.
- **Interpretation (not tested):** input-fraction normalisation gives every neuron the same total input weight, so many neurons approach threshold together and recruitment under R1 becomes nearly all-or-none. Under raw counts, total input is spread over a wide range and recruitment is gradual.
- **What the frozen plan already said.** Rule D is defined only if (i) the R1 response rises with s around the target and (ii) s_D is below the runaway onset; otherwise rule C is used ("Pre-specified decision"). The sweep code never checked (i) or (ii). This is an implementation gap, not a new problem of the plan.

### A4.2 Re-run of the 12 input-fraction variants with a fixed calibration procedure (pre-specified here)

**Calibration procedure** (`src/calib_a4.py`; R1 response `ev(s)` exactly as in `t32_run.r1_response`: ORN_DM6 + ORN_VA1v, both sides, 100 Hz, 4 trials × 500 ms, seed 7, non-stimulated neurons above 1 Hz; target 5,024):

1. **Rule-D search.** Log-bisection in [0.05, 20]; stop when ev(s) is within ±10% of 5,024 (candidate s_D), when hi/lo ≤ 1.002, or after 16 steps.
2. **Rule-D validity** (operationalises frozen conditions (i) and (ii)). With a candidate, evaluate ev(s_D/1.02) and ev(s_D×1.02). D is valid if (i) ev(s_D/1.02) < ev(s_D×1.02) and both lie within ±25% of 5,024, and (ii) ev(s_D×1.02) ≤ 5% of the network's neurons. No candidate means D is not valid. (The frozen condition (iii), the R2 cross-check, was not part of the sweep and is not added.)
3. **Runaway onset s\*** (needed only for rule C). The scale at which ev(s) first exceeds 5% of the network's neurons: log-bisection between the largest visited scale at or below 5% and the smallest visited scale above it (earlier evaluations are reused), until hi/lo ≤ 1.002; s\* = √(lo·hi).
4. **Decision per variant.** If D is valid for all three datasets, each dataset uses its s_D. Otherwise **all three datasets use rule C**: s_C = s\* / s\*_ref, where s\*_ref is s\* of the frozen FlyWire network (count, threshold 1, no noise) measured once with step 3 (so that network gets s_C = 1 by construction; the frozen `calibrate.py` value 1.2565 is reported next to it). The whole variant switches so that the three networks are always calibrated the same way. A dataset whose s\* is not found up to ×20 uses rule A (frozen FlyWire mean input 391.32 synapses / the network's mean absolute input weight) and is flagged.
5. Every R1 evaluation, both rules' scales and the reason for the decision are saved (`calib_<dataset>.json`, `calibration_decision.json`, `info.json`).

**Runs.** The 12 input-fraction variants (thresholds 1, 3, 5 × edge noise 0–3), all three datasets, all seven frozen conditions with the frozen stimulus sets, 30 trials × 1000 ms, simulation seed 1000·k (seed 0 per variant, as in the first sweep). Same network construction (`sweep.build`), same evaluation (F4 criteria; F5 agreement; null (a), 1,000 permutations).

**Count variants (verification only, no condition runs).** For each of the 36 count calibrations of the first sweep, evaluate ev at the first-sweep scale and at ±2%, and apply the step-2 checks. A count variant whose scale passes is "verified"; its first-sweep results stand. One that fails is flagged in the paper; it is **not** re-run under this amendment. The FlyWire count/thr1/noise0 point also tests reproducibility on the iMac: ev(1) must be within ±2% of 5,024, otherwise the run stops.

**Data check before simulating.** The connectomes are downloaded again (Zenodo, Janelia GCS, Harvard Dataverse only), standardised, and must reproduce `results/dataset_summary.csv`, `results/type_match_coverage.md`, the screen's per-type neuron counts, the R1 set sizes (146/153/188) and the first sweep's stimulus-set sizes (`src/a4_verify_data.py`). Any difference stops the run.

**Pre-specified summaries** (`src/a4_report.py`; descriptive, one seed per variant, no significance test):
1. passes / testable variants per prediction × dataset for input fraction (A4) next to count and the first-sweep input fraction (figure `fig7_sweep_a4.png`);
2. the number of variant × dataset × prediction verdicts that changed from the first sweep;
3. which calibration rule each variant used, and how often rule D was valid;
4. per condition, in how many input-fraction variants ρ(FW–male CNS) > ρ(FW–BANC);
5. the count-variant verification and the reproducibility check.

**Reporting.** The first-sweep input-fraction results are kept in `results/sweep/` and are reported as "calibration invalid (Amendment 4)"; the A4 results replace them in any statement about normalisation. In particular, the claim that FlyWire P1 depends on normalisation is withheld until A4 is done. If A4 rule C makes the input-fraction networks clearly less active than 5,024 under R1, this is reported as a property of rule C, not adjusted.

**Outputs.** `results/sweep_a4/` (committed: calibration traces, decisions, run summaries, report). Per-neuron rates: `results_local/sweep_a4_rates/` (git-ignored; to be backed up). The summary tables are rebuilt from all finished variants in the output folder, so no later call can overwrite them with a subset (the first sweep's `summary_*.csv` were rewritten on every call).

**Compute.** CPU on the student's iMac: `nice -n 10`, 6 threads (2 of 8 cores free), `caffeinate -i`, detached and resumable per calibration and per dataset (`scripts/imac_a4_run.sh`). Estimate from logged timings: 21 condition runs per variant at 109–135 s (fast period) to 186–339 s (slow period), plus about 30–80 R1 evaluations per variant at about 10–30 s each: about 1–2.5 h per variant, so **about 12–30 h for the 12 variants**, plus about 1–1.5 h for the count verification and about 1 h for download and standardisation.

### A4.3 POST-HOC dependence check of the T4.3 screen test (run 2026-12-15; `src/a4_dependence_check.py`)

The pre-specified Amendment 3 (ii) test (n = 117, median Δ = −0.101, Wilcoxon p = 1.0 × 10⁻⁹; Δ = ρ(FW–BANC) − ρ(FW–male CNS)) treats the 117 types as independent. 54 of them (49 olfactory, 5 thermo/hygro) drive FlyWire into the same generic state (3.2–3.6% of neurons active) and have nearly identical Δ (IQR −0.103 to −0.098). As a post-hoc sensitivity analysis, these 54 types are treated as **one cluster**; every other type is its own cluster (64 clusters). Results (`results/screen/a4_dependence_check.json`):

- collapsed Wilcoxon on the 64 cluster medians: median −0.186, p = 3.5 × 10⁻⁴; but only 40/64 clusters have Δ < 0 (exact sign test p = 0.060);
- cluster sign-flip permutation test of the pre-specified statistic (type-level median Δ, the 54 types flipping together; 100,000 flips): p = 0.0019;
- cluster bootstrap 95% CI of the median Δ: [−0.249, −0.051] (type-level), [−0.266, −0.045] (cluster medians);
- the same with a 1% or 3% generic threshold, or without the calibration types: p = 0.0018–0.0029 (sign-flip), sign test p = 0.06–0.08;
- most conservative clustering (one cluster per modality, 6 clusters): all 6 modality medians are negative, exact sign-flip p = 0.031 (the smallest possible with 6 clusters).

So the direction (male CNS agrees with FlyWire more than BANC) survives every dependence-aware version, but the evidence is about p ≈ 10⁻³–10⁻², not 10⁻⁹, and the majority of independent clusters is modest (40/64). The pre-specified result is still reported first and unchanged. Smaller groups of near-duplicate responses among the 63 specific types cannot be identified from the committed files.

### A4.4 POST-HOC null (b) sensitivity (run 2026-12-15; `results/xconn/a4_null_b_matched_only.csv`)

Recomputing the Amendment-1 null (b) p-values (seeds 1001–1100) without the 8 unmatched BANC shuffles (92 left), or without the unmatched and knife-edge shuffles (74 BANC, 99 male CNS left), changes no p < 0.05 verdict. FlyWire–BANC jo_all and jo_ce stay non-significant (p = 0.21 → 0.18 → 0.17; 0.39 → 0.35 → 0.31). The null (b) shuffles are not re-run.

### A4.5 Corrections of record (the frozen text above is not edited)
- Amendment 3's cost estimate says "at nice 15". The scripts actually ran at `nice -n 10` (`scripts/cpu_fallback_run.sh`, `scripts/cpu_followup.sh`). A4 also uses `nice -n 10`.
- The first sweep's count/thr1/noise0 variant re-calibrated BANC and the male CNS to ×0.7551 and ×0.4729 (its own rule-D bisection), not the frozen ×0.751 and ×0.478. That variant is therefore close to, but not identical with, the frozen primary run for those two datasets (FlyWire is identical).
