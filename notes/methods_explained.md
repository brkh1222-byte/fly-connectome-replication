# Methods explained (for the student)

These notes explain, in plain language, what each piece of code does and why. They are study notes, not paper text. Write the paper's methods in your own words, from your own understanding.

---

## 1. The data and how it is turned into one format (`src/get_*.py`, `src/standardise.py`)

A **connectome** is a list of neurons plus a list of who connects to whom, and with how many synapses. We use three of them:

| | FlyWire v783 | BANC v888 | male CNS v1.0 |
|---|---|---|---|
| animal | female, brain only | female, brain + ventral nerve cord (VNC) | male, brain + VNC |
| neuron IDs | "root IDs" (18 digits) | BANC root IDs (stored as text) | "body IDs" |
| our neuron set | 139,255 proofread neurons | 150,802 proofread neurons (no glia) | bodies with status "Traced" |

`standardise.py` rewrites every dataset into two tables with the same columns (described at the top of that file). Each choice it makes is listed there:

- which neurons count;
- which neurotransmitter column is used;
- how sides and superclasses are renamed.

Things to know:

- **Synapse counts are not comparable as-is.** The labs used different synapse detectors and thresholds. For example, BANC v3 counts only synapses of at least 10 voxels. The brain part of BANC has about 26 M synapses between proofread neurons, while FlyWire has about 54 M. This is why the proposal plans weight normalisations (raw / density / input fraction).
- **FlyWire is brain-only.** For fair comparisons, BANC and the male CNS should be cut down to their brain neurons (`region` in `brain`/`optic`). Neurons crossing the neck (`neck`) need a decision.
- **Excitatory or inhibitory?** Each neuron has a predicted transmitter. As in Shiu et al., GABA and glutamate are counted as inhibitory (sign −1), and everything else as excitatory (+1).
  - In FlyWire, this rule applied to the Schlegel et al. `top_nt` agrees with the sign Shiu used in `Connectivity_783.parquet` for **95.6%** of presynaptic neurons (138,005 neurons). Applied to the synapse-weighted transmitter averages in the Zenodo edge table, it agrees for 95.7%.
  - We could not find which source gives Shiu's exact signs without using CAVE/Codex. Shiu's signs are therefore kept in a column `sign_shiu`, so that both choices can be compared.
- **Edges.** The Zenodo FlyWire table has one row per (pre, post, brain region). Summing over regions gives **exactly** Shiu's 15,091,983 edges and 54,492,922 synapses. So our FlyWire edge list and Shiu's are identical.

## 2. The model (Shiu et al. 2024) and our PyTorch version (`src/lif_torch.py`)

Read the docstring at the top of `src/lif_torch.py`. In short, each neuron is a **leaky integrate-and-fire (LIF)** unit:

- The voltage `v` leaks back to rest (−52 mV) with a 20 ms time constant.
- It is pushed by a synaptic input `g` that fades with a 5 ms time constant.
- When `v` passes −45 mV the neuron spikes, is reset, and is silent for 2.2 ms.
- A spike adds `(signed synapse count) × 0.275 mV` to the input of every target, 1.8 ms later.
- Stimulated neurons get random (Poisson) input at a chosen rate.

The only free parameter is the weight per synapse, 0.275 mV.

**Exact solution of the equations.** Between spikes the two equations are linear, so they can be solved exactly for one 0.1 ms step instead of being approximated. That is what Brian2's `method='linear'` does. Our code uses the same formula.

**A subtle detail we discovered.** In Brian2, `v` and `g` are marked "(unless refractory)". Brian2 then *ignores all input that arrives while a neuron is refractory*, including on the step it spikes. Our first PyTorch version kept that input, and spike times drifted apart. We found the cause by running both simulators with *non-random* input (`src/validate_exact.py`, Poisson rate = 1/dt, so an input arrives every step). Brian2's source code confirms it (`set_conditional_write` in `brian2/groups/neurongroup.py`). After copying this rule, the two simulators produce **identical spike trains**:

- 300 neurons for 200 ms (5,209 spikes);
- 500 neurons for 500 ms (57,820 spikes);
- 1,000 neurons for 300 ms (89,621 spikes, float64).

**float32 vs float64.** The GPU version uses 32-bit numbers for speed. With them, 8 of the 89,621 spikes moved by one time step (0.1 ms). This is rounding, not a model difference.

**Batches of trials.** Many trials run at once as columns of a matrix. Only the outgoing synapses of neurons that actually spiked are updated ("event-driven"). One second of whole-brain simulation (10,000 steps, about 139k neurons, 15M synapses) takes seconds on this laptop.

## 3. Validation on the full brain (`src/validate_lif.py`, `results/gpu_validation.md`)

Real experiments use random input, so the two simulators can only agree *statistically*. We compare mean firing rates over 30 trials, and ask whether the PyTorch–Brian2 difference is no bigger than the difference between two halves of the Brian2 trials (the "seed noise"). The thresholds were fixed before running. See the docstring of `validate_lif.py`.

## 4. Mapping Shiu's neurons to v783 without CAVE (`src/stimuli.py`)

Shiu listed stimulated neurons by v630 IDs. Of the 21 "sugar" neurons, 20 still have the same ID in v783. Shiu's MN9 ID also still exists and is annotated as cell type **CB0701** (ingestion motor neuron, pharyngeal nerve). We therefore use both CB0701 neurons as MN9. The male CNS annotations confirm this independently: type `MN9` has `flywireType` = `CB0701`. Two observations to think about:

- In the current annotations, Shiu's "right" sugar neurons have `side = left`. FlyWire's left/right naming appears to have changed between the v630-era work and the current annotations. Treat "side" labels carefully when matching across datasets.
- Of Shiu's 20 sugar neurons, the v783 annotations type 9 as LB3c ("sugar"), 2 as LB3b ("sugar/low_salt"), 4 as LB4b ("putative_attractive") and 5 as LB3d ("high_salt/heavy_metal"). The cell-type labels have been refined since 2023. For cross-connectome work, stimulating by **type** (e.g. LB3b+LB3c) is more meaningful than copying Shiu's exact list. `stimuli.py` builds both versions.

## 5. Matching cell types across datasets (`src/match_types.py`)

Neurons are not matched one-to-one. Each neuron gets a **canonical type**, which is a FlyWire cell-type name. The rules for each dataset are in the docstring. In short:

- BANC uses its own FlyWire match (`fafb_cell_type`), with the `auto:` prefix of automatically typed optic-lobe neurons removed.
- The male CNS uses `flywireType`. Where that label is coarser (e.g. `LB3`) or a list (`LB1a,LB1d`), the more specific male CNS type name is used instead (e.g. `LB3c`).

Every neuron's `match_source` records which rule gave its type, so you can later repeat an analysis on only the strictest matches.

Coverage: 92% of BANC and 95% of male CNS brain/optic neurons get a canonical type. Of 8,846 FlyWire types, 6,852 occur in all three datasets. Important gaps:

- BANC has only 19 JO-C/E and no JO-F neurons with a FlyWire type, so the antennal-grooming experiments cannot be tested in BANC as currently typed.
- BANC has 3 left and 15 right water GRNs (LB3a), compared with 15/15 in FlyWire.

Check whether these gaps are truncated sensory neurons (PROPOSAL risk table) or just missing labels.

## 6. Cross-connectome experiments (`src/experiments.py`, `src/agreement.py`)

The same PyTorch model is built from each standardised connectome. Read the docstring for the options:

- `--subset brain_like` keeps brain, optic lobe and neck-crossing neurons, to mimic brain-only FlyWire.
- `--norm raw|density`: the synapse counts differ a lot. Mean input synapses per neuron in the brain-like subset are FlyWire 391, BANC 230 and male CNS 701. `density` rescales the per-synapse weight so each dataset has FlyWire's mean.
- Stimulation is bilateral by default, because left/right labels may not agree across datasets.

`agreement.py` averages firing rates per canonical type. It then compares FlyWire with BANC and FlyWire with the male CNS, using the Spearman rank correlation and the top-k overlap of the most active types. These single runs are descriptive only. Seeds, edge-noise bootstraps and shuffled-connectome nulls (Phase 4) are needed before any claim.

## 7. Post-hoc exploratory analyses of the screen and the sweep (`src/explore_posthoc.py`, 2026-12-15)

**Status: EXPLORATORY.** These analyses were chosen *after* seeing the results. They can suggest explanations, but they cannot confirm them. Never report their p-values as if they were planned tests. No new simulations were run; the script takes about a second.

**What "post-hoc" costs you.** If you look at the data and then pick a test, you can always find *something* with p < 0.05. Sixteen subsets and twenty correlations were tried here, so a few "significant" p-values are expected by chance alone. Read the numbers as effect sizes plus rough uncertainty, not as discoveries.

**7.1 Per-type features.** For each of the 127 screened sensory types we collect:
- **Match quality:** |log2(n_other / n_FlyWire)|, where n is the number of neurons of that type. A value of 0 means the same count as in FlyWire; 1 means twice or half as many. This is only a rough proxy: equal counts do not prove a good match.
- **Modality:** the most common `cell_class` of the type's FlyWire neurons in the Schlegel et al. (2024) annotation table (olfactory, gustatory, mechanosensory, thermo/hygro, visual, unknown).
- **Evaluation-set size:** how many matched types are active (> 1 Hz) in either dataset. This sets how many points the Spearman ρ is computed over.

**7.2 Spearman correlation between a feature and ρ.** This asks: do types with a larger feature value tend to have a higher (or lower) agreement? It uses ranks, so a few extreme types cannot dominate.

**7.3 Paired difference and the Wilcoxon signed-rank test.** For each type, Δ = ρ(FW–BANC) − ρ(FW–male CNS). Pairing removes everything the two comparisons share for that type (for example, how strongly FlyWire responds). The Wilcoxon signed-rank test asks whether positive and negative Δ values are balanced around 0, giving more weight to large differences. Its key assumption is that **the types are independent observations**. Section 7.5 shows why that assumption fails here.

**7.4 Bootstrap confidence interval of the median.** Draw 117 types *with replacement* from the 117 types, take the median Δ, and repeat 10,000 times. The middle 95% of those medians is the "percentile bootstrap" 95% CI. It shows how much the median could move if we had seen a different sample of types. It also assumes independent types.

**7.5 The "generic state" (an important finding).** In FlyWire, the fraction of non-stimulated neurons that respond to a screened type is bimodal. It is either below 0.6% or 3.2–3.6% (R1-6 alone sits between, at 1.8%). 54 of the 117 paired types (49 olfactory, 5 thermo/hygro) are in the high mode. These types all give almost the same downstream pattern, with about 1,100–1,500 types in the evaluation set, and almost the same Δ (interquartile range −0.103 to −0.098). The high mode is close to the level that rule D calibrates every dataset to (R1 reference: 5,024 neurons, about 3.6%). This makes sense: rule D was matched using two ORN types at 100 Hz, and the screen also stimulates at 100 Hz. So these 54 types are effectively **one** observation repeated 54 times. This inflates n in the Wilcoxon test and makes the bootstrap CI look far too narrow. The fix tried here is to count them once (their median) and test the remaining "specific-response" types separately. The 2% cut-off was chosen by looking at the data, so it is post-hoc too.

**7.6 Linear model with a bootstrap CI (adjusting for nuisance differences).** We fit Δ = b0 + b1·(match-quality difference) + b2·log2(evaluation-set size BANC / male CNS) by ordinary least squares. The covariates are 0 for a type matched equally well in both datasets and with equally large evaluation sets, so b0 is the expected Δ for such a type. The 95% CI comes from resampling types (2,000 times). This is a descriptive adjustment, not a causal model, and it shares the independence problem of 7.5.

**7.7 BANC left/right reconstruction index.** The screen stimulated *both* sides of each type, so we cannot compare left-stimulated with right-stimulated types. Instead, for each type we measure how much weaker BANC's left neurons are than its right neurons, using the BANC metadata table:
- log2(mean output connections left / right);
- log2(mean cable length left / right);
- the left-minus-right fraction of neurons flagged TRACING_ISSUE/UNROOTED.

Negative values mean "left weaker". The BANC neurons and canonical types are rebuilt exactly as in `standardise.py` and `match_types.py`. As a check, the rebuilt neuron count equals the screen's BANC `n_stim` for all 127 types. Two caveats:
- these indices describe the *stimulated* type only, but missing synapses anywhere downstream also affect ρ;
- `output_connections` comes from the BANC team's table, not from the edge list we simulate (v3), so it is a relative completeness index, not our model's input.

**7.8 Sweep check (E4).** For each frozen condition, we count in how many of the 24 sweep variants ρ(FW–male CNS) > ρ(FW–BANC). The variants share data and seed, so they are not independent replicates. This shows consistency only.

## 8. Amendment 4 (2026-12-15): fixing the sweep calibration, and a dependence-aware check of the screen test

### 8.1 What went wrong in the sweep calibration (`src/a4_diagnose_calibration.py`)
Every sweep variant changes the network (threshold, noise, normalisation), so its weights must be re-scaled to the same overall excitability as frozen FlyWire. "Excitability" is measured with the R1 reference stimulus: stimulate the ORNs of glomeruli DM6 and VA1v at 100 Hz and count non-stimulated neurons above 1 Hz. Rule D looks for the scale s at which this count is 5,024 ± 10%.

**Bisection** is the search used for this. You know the count is too low at s = 0.05 and too high at s = 20. Try the middle (on a log scale, √(0.05·20) = 1). If the count is too low, the answer is above 1, so search [1, 20]; if too high, search [0.05, 1]. Each step halves the interval (in log terms). After 12 steps the interval is about 0.15% wide.

Bisection assumes the count **rises smoothly** with s. Under input-fraction normalisation it does not. The stored search traces show the count jumping from about 3,800 to about 9,000 within a 0.15% change in s. The target band (4,522–5,526) lies inside the jump, so no s can hit it. Picture a staircase with a step that is taller than your target zone: you can stand below the step or above it, never in the zone. The old code then took whichever visited point was closest, sometimes below the step and sometimes above it. So "re-calibrated" input-fraction networks were not equally excitable at all.

Why might input fraction cause a jump? It gives every neuron the same total input weight. Then many neurons sit at a similar distance from threshold, and once activity starts to spread, they all join at once (an "all-or-none" or "ignition" transition). With raw counts, total input varies hugely between neurons, so they join one by one and the count rises gradually. This is a plausible explanation, not something we tested.

Two more words used in the diagnosis:
- **Non-monotone:** a bigger s gave a *smaller* count. Near a jump, each of the 4 R1 trials either ignites or does not, so the count can go down even when s goes up.
- **Knife-edge match:** the search did land inside the band, but a point 2% away gives a very different count. Such a match is luck: a tiny change (a different seed, more trials) would knock the network off the edge.

### 8.2 The fixed procedure (`src/calib_a4.py`)
The frozen plan already said what to do: use rule D only if the R1 count (i) rises with s around the target and (ii) stays below runaway (5% of neurons active); otherwise use rule C. The old code never checked. The new code does:
1. Bisection as before, but up to 16 steps and stopping when the interval is 0.2% wide.
2. **Validity check:** if a scale s_D inside the band is found, also measure the count at s_D/1.02 and s_D×1.02. D is valid only if the count goes up between them, both stay within ±25% of 5,024 (no cliff nearby), and the upper one is below 5% of neurons.
3. If D is not valid for any of the three datasets of a variant, **all three use rule C**. Rule C finds the runaway onset s\* (where the R1 count first exceeds 5% of neurons; found by bisection on "above 5% or not") and sets s = s\* / s\*_ref. Here s\*_ref is the runaway onset of frozen FlyWire, measured the same way. So every network sits at the same fraction of its own runaway point as frozen FlyWire does (about 80%). A cliff is not a problem for rule C: a cliff *is* a very clear runaway onset.
4. Why switch all three datasets together? Agreement compares FlyWire with BANC and the male CNS. If FlyWire used rule C and BANC rule D, they would be calibrated to different things, and differences in agreement could come from that alone.

**Count variants are checked, not re-run.** For each count variant the old scale is tested with step 2 (three R1 runs). If it passes, the old results stand. The FlyWire count/thr1/noise0 network at s = 1 is the frozen network, so its count must again be about 5,024. This also checks that the iMac reproduces the earlier runs.

### 8.3 Checkpoints and resuming (`src/sweep.py --calibration a4`)
A variant takes 1–2.5 hours. To lose little when the Mac restarts, the script saves a file after each finished step: `calib_<dataset>.json` after each calibration, `runs_<dataset>.json` plus the rate file after each dataset's 7 conditions, `DONE.json` at the end. Files are written to a temporary name and then renamed, so a crash never leaves half a file. On restart, everything already saved is skipped. The summary tables are rebuilt from *all* finished variant folders each time. The old script wrote them from the variants of the current call only, so a second call could wipe earlier rows.

### 8.4 The data check before simulating (`src/a4_verify_data.py`)
The downloaded data must be the same as last time, or A4 is not comparable with the first sweep. The rebuilt `dataset_summary.csv` must equal the committed one. The neuron counts of all 127 screen types, the R1 sets (146/153/188 neurons) and the stimulus sets of the seven conditions must equal the logged numbers. One differing number stops the run.

### 8.5 Dependence-aware check of the screen test (`src/a4_dependence_check.py`; POST-HOC)
The Wilcoxon test assumes every type is an independent observation. 54 of the 117 types put FlyWire into the same generic state and give almost the same Δ (section 7.5), so they are closer to one observation than to 54. Three standard ways to respect that:
- **Collapse each cluster to one value.** The 54 generic types become one observation (their median); the other 63 types stay as they are. Then run the Wilcoxon test (n = 64) and a **sign test**. The sign test only counts how many of the 64 are negative and asks how surprising that is if negative and positive were equally likely (like counting heads in 64 coin flips). It ignores sizes, so it is robust but weak.
- **Cluster sign-flip permutation test.** If there were no real difference, each Δ would be equally likely to be positive or negative. So flip the signs at random many times (100,000) and see how often the median Δ is as far from 0 as the real one. The key point: the 54 generic types are flipped **together**, as one coin, because they are one observation. This keeps the pre-specified statistic (median over all 117) but gives it honest uncertainty.
- **Cluster bootstrap.** Like the bootstrap of section 7.4, but you draw *clusters* with replacement (64 of them), not types. When the generic cluster is drawn, all 54 of its types come along. That is why the CI gets much wider.
- **Most conservative version:** treat each modality as one cluster (6 clusters). With 6 clusters there are only 2⁶ = 64 possible sign patterns, so the smallest possible p is 2/64 = 0.031. All 6 modality medians are negative, which gives exactly that.

How to read the result: the direction (the male CNS agrees with FlyWire more than BANC does) holds in every version. But the strength of evidence drops from p = 10⁻⁹ to roughly p = 0.002 (sign-flip) or p = 0.06 (sign test). An honest summary is "consistent direction, moderate evidence". This analysis was chosen after seeing the data, so it is a sensitivity check and must be labelled post-hoc.

### 8.6 Null (b) without the unmatched shuffles
8 of the 100 BANC null (b) shuffles never reached the R1 band, and 18 more were knife-edge matches. Leaving them out (92 or 74 shuffles left) changes no conclusion (`results/xconn/a4_null_b_matched_only.csv`). With fewer shuffles, the smallest possible p rises from 1/101 = 0.0099 to 1/93 = 0.011 or 1/75 = 0.013.
