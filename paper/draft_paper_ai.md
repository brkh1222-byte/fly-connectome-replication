# Do whole-brain connectome simulations replicate across individual flies? Testing the Shiu et al. (2024) *Drosophila* model on FlyWire, BANC and the male CNS

[Author name], [school / affiliation]. Mentor: [name, to be confirmed]. AI-drafted revision of 15 December 2026 (first AI draft: 14 December 2026).

:::notice
**AI-drafted manuscript: read before using.** An AI assistant (Claude, Anthropic) wrote this draft at the author's request, using the project's own code, logs and result files. The AI revised it on 15 December 2026: it audited the numbers, added the finished analyses and checked the citations. The project rules (CLAUDE.md) say the student must understand and write the paper themselves. This draft is a starting point for that, not a finished submission. Before this text is submitted anywhere (a competition, school, journal or preprint server):
(1) check that venue's rules on AI-written text, and disclose AI use as it requires;
(2) make sure you understand and can defend every sentence, and rewrite it in your own words;
(3) check every number against `paper/numbers_provenance.md`, which maps each number to the result file it comes from.
On 15 December 2026, references were checked against Crossref, DataCite, the arXiv API, Europe PMC or the publisher's page. Anything still needing a manual check is marked [UNVERIFIED].
Labels used in this draft: **frozen primary** means the analysis was written down, dated and hashed before any calibrated cross-connectome run. **Amendment** means it was added later, but written down and hashed before its own run. **Exploratory** means it was chosen after seeing the results.
:::

:::abstract
**Abstract.** Shiu et al. (2024) built a leaky integrate-and-fire (LIF) model of the whole adult *Drosophila* brain from the FlyWire connectome. The model has one free parameter. It predicted which neurons drive feeding and antennal grooming, and several predictions were confirmed experimentally. A connectome comes from one animal, so it is not known whether these predictions reflect the species' wiring or one reconstruction. We re-implemented the model in PyTorch and validated it against the original Brian2 code: identical spike trains on small random networks, and differences within trial-to-trial noise on the full brain. We then ran the same simulations on two other whole-CNS connectomes: BANC (female, brain and nerve cord) and the male CNS. Each dataset got one weight scale, fixed in advance from an olfactory reference stimulus that is not part of any tested prediction. We tested seven predictions under a frozen analysis plan.
All seven passed on FlyWire. On the male CNS, the three grooming predictions replicated, but sugar and water stimulation did not drive the feeding motor neuron MN9. On BANC, only the two aBN1 grooming predictions passed (one marginally, at 1.2 Hz); taste and aDN activation failed. Firing-rate patterns across matched cell types agreed only modestly (Spearman ρ = −0.01 to 0.40). Agreement beat a type-label permutation null in 9 of 14 pair × condition comparisons, and an activity-matched shuffle null in 12 of 14. The frozen seven-condition analysis made no claim about which pair agrees more (research question 3). A pre-specified secondary screen of 127 sensory cell types found that FlyWire agreed more with the male CNS than with BANC (median Δρ = −0.101 over 117 types; Wilcoxon p = 1.0 × 10<sup>−9</sup>). An exploratory check found that about half of these types drive the network into the same generic state, so this p-value overstates the evidence; the direction held, more weakly, in the remaining 63 types. Individual, sex and reconstruction pipeline all differ between these datasets at once, so this result cannot be attributed to sex or to individuality. In a 24-variant robustness sweep, the taste failures held in every variant. FlyWire's own taste predictions held in nearly all synapse-count variants, but in only one or two of 12 input-fraction variants. In most of those variants, however, the re-calibration did not reach its target. Exploratory analyses found weaker first-hop taste connections and incompletely reconstructed left-side taste neurons in BANC; stimulating the complete right-side neurons still did not drive MN9. They also found that the male CNS reproduces all seven predictions at weight scales of ×0.65–0.70, above its pre-specified ×0.478. Whole-brain LIF predictions therefore depend strongly on the reconstruction and on how one weight scale is transferred between datasets.
:::

## 1. Introduction

Connectome-constrained models ask how much of a behaviour follows from wiring alone. Shiu et al. [1] modelled the entire adult female *Drosophila* brain in the FlyWire connectome [2] (more than 125,000 neurons and 50 million synaptic connections in the version they used) as LIF units. Each synapse's sign came from the predicted neurotransmitter, and its weight was proportional to the synapse count. The only free parameter was a weight per synapse (0.275 mV). In the model, stimulating sugar-sensing gustatory receptor neurons (GRNs) activated the motor neuron MN9, which drives proboscis extension. Bitter and Ir94e GRNs suppressed this, and Johnston's organ (JO) mechanosensory neurons activated antennal-grooming neurons. Several of these predictions were then tested by optogenetic activation and behavioural experiments [1]. Follow-up modelling studies have compressed the model [8], studied feeding suppression during escape [9] and added odour learning [10]. All of them use FlyWire only.

All of these predictions come from one reconstructed brain. Cell-type-level connectivity is largely stereotyped across animals, but edge weights vary substantially [3]. In one circuit, the fly head-direction system, differences between reconstructions can rival differences between individuals [7]. Two newer connectomes now make a direct test possible at whole-brain scale. BANC is the brain and ventral nerve cord of a second female fly [4]. The male CNS is a complete male central nervous system [5]. Both differ from FlyWire in the individual animal and in the reconstruction pipeline (imaging, synapse detection, proofreading and typing). The male CNS also differs in sex. We asked five questions:

1. **Replication:** do the feeding and grooming predictions of Shiu et al. hold on BANC and the male CNS?
2. **Agreement:** how similar are firing-rate patterns across matched cell types?
3. **Individual vs sex:** is FlyWire–BANC agreement higher than FlyWire–male CNS agreement?
4. **Robustness:** which modelling choices change the answers?
5. **Null:** is cross-connectome agreement above that of suitable null models?

## 2. Methods

### 2.1 Data

We used three connectomes, all licensed CC BY 4.0. The author is under 18, so no data were accessed through flywire.ai, Codex or CAVE, whose terms require parental consent.
- **FlyWire v783** [2, D1]: Zenodo, doi:10.5281/zenodo.10676866. 139,255 proofread neurons and 54.49 M synapses. Summing the region-level edges reproduces exactly the 15,091,983 edges and 54,492,922 synapses in Shiu's v783 connectivity file.
- **BANC v888** [4, D2]: Harvard Dataverse, doi:10.7910/DVN/7WTH1N. 150,802 proofread neurons. We used the v3 edge list, which counts synapses of at least 10 voxels.
- **Male CNS v1.0** [5, D3]: Janelia public bucket. 165,122 bodies with status "Traced".

Each dataset was converted to a common neuron table (id, cell type, side, superclass, neurotransmitter, sign) and a common edge table (pre, post, synapse count).

FlyWire covers only the brain. To compare like with like, BANC and the male CNS were restricted to a "brain-like" subset: brain, optic-lobe and neck-crossing neurons. This subset has 139,255 (FlyWire), 128,743 (BANC) and 144,183 (male CNS) neurons. Mean input synapses per neuron are 391, 230 and 701.

### 2.2 Signs and cell-type matching

As in [1], neurons predicted to release GABA or glutamate were treated as inhibitory and all others as excitatory. On FlyWire, this rule agrees with the per-neuron signs in Shiu's v783 connectivity file for 95.6% of neurons. Shiu's exact signs cannot be rebuilt from the allowed sources.

Neurons were matched across datasets by a canonical type, the FlyWire v783 cell type [3, D4]:
- **BANC:** its FlyWire type match.
- **Male CNS:** its `flywireType`. Where the FlyWire label was coarser than the male CNS's own type, or was a list, the more specific male CNS type was used.

Typed coverage of brain and optic neurons was 0.92 (BANC) and 0.95 (male CNS). MN9 is FlyWire type CB0701; the male CNS type MN9 maps to CB0701 independently. JO neurons were matched at group level (JO-C/E and JO-F), because fine JO subtypes cannot be linked to BANC from the allowed files. Group-level matching gives BANC 407 JO-C/E and 149 JO-F neurons.

### 2.3 Model and validation

Each neuron is an LIF unit with the parameters of [1]:
- resting and reset potential −52 mV, threshold −45 mV;
- membrane time constant 20 ms, synaptic time constant 5 ms;
- refractory period 2.2 ms, synaptic delay 1.8 ms;
- weight 0.275 mV × signed synapse count.

Stimulated neurons received Poisson input; each input event added 68.75 mV. We re-implemented the model in PyTorch with exact integration of the linear dynamics over each 0.1 ms step, and compared it with Shiu's Brian2 [6] code (commit 91bdd1e, MIT licence [S1]).

Brian2 discards synaptic input that arrives while a neuron is refractory, including on the step it spikes. Once our code copied this rule, the two simulators produced identical spike trains on random networks with deterministic input (in float64). For example, 1,000 neurons over 300 ms gave the same 89,621 spikes.

On the full FlyWire brain (30 trials per simulator), the PyTorch–Brian2 difference in mean rates was smaller than Brian2's own trial-to-trial difference. The noise-normalised error ratio was 0.93 for sugar at 150 Hz, 1.03 for sugar at 50 Hz and 0.84 for bitter at 150 Hz (pass criterion ≤ 1.25). For sugar at 150 Hz, Pearson r = 0.9998.

Shiu's own Brian2 model, run on FlyWire v783, matched the published water results. It partly matched sugar: MN9 fired at 62.4 vs 65.7 Hz at 100 Hz stimulation, about one third lower at 50 Hz, and the response-pattern Spearman ρ was ≥ 0.98. The water list in [1] includes 7 neurons that v783 annotates as LB3c (sugar) GRNs.

### 2.4 Weight calibration (frozen primary)

Synapse counts are not comparable across datasets, because each lab used a different synapse detector and threshold. With FlyWire's weight, the male CNS went into runaway activity (about 14,000 active neurons in every experiment). Shiu's weight was calibrated on sugar → MN9, which is one of the predictions under test, so it cannot be recalibrated the same way.

Before any calibrated cross-connectome run, we fixed a rule that uses only stimuli outside the tested pathways ("rule D"). For each dataset, the weight scale *s* (with *w* = 0.275 mV × *s*) was chosen so that the dataset's response to a reference stimulus R1 matched FlyWire's response at *s* = 1. R1 is all olfactory receptor neurons (ORNs) of glomeruli DM6 and VA1v, stimulated at 100 Hz. The response is the number of non-stimulated neurons above 1 Hz; FlyWire's target is 5,024.

The resulting scales were FlyWire ×1, BANC ×0.751 and male CNS ×0.478. A second reference stimulus, a random 1% of neurons, gave scales within 5% of these. Both scales are below the dataset's runaway onset under R1 (more than 5% of neurons active), which is 0.90 for BANC and 0.57 for the male CNS. Two pre-specified sensitivity analyses were run:
- **Rule C** (equal distance to runaway): BANC 0.716, male CNS 0.453.
- **Raw weights** (no scaling).

A third rule, matching mean input per neuron ("rule A"), pointed the wrong way for BANC (×1.70, which gives runaway).

### 2.5 Predictions and pass criteria (frozen primary)

Seven predictions were taken from [1], with the stimulation rates used there (Table 1). Each was run with 30 trials of 1 s at the primary scales.

Stimulus sets:
- On FlyWire: Shiu's exact neuron lists.
- On BANC and the male CNS: all neurons of the same (type, side) pairs that Shiu's lists contain in v783, and the left-side JO groups.
- Secondary check on FlyWire: the same like-for-like sets.

A prediction passed if:
- **P1, P2:** MN9 ≥ 1 Hz.
- **P3, P4:** MN9 under sugar plus the inhibitory stimulus ≤ 0.8 × MN9 under sugar alone (the 20% criterion of [1]). Not testable if sugar alone gave less than 1 Hz.
- **P5:** aDN1 and aDN2 both ≥ 1 Hz.
- **P6:** aBN1 ≥ 1 Hz.
- **P7:** aBN1 under JO-F < 0.2 × aBN1 under JO-C/E. Not testable if P6 failed.

Readout rates are means over all neurons of the readout type, both sides.

### 2.6 Agreement metrics and null models

For each condition, rates were averaged per canonical type. Agreement between FlyWire and each other dataset was measured in two ways:
- **Spearman ρ** over types that are present in both datasets and active (above 1 Hz) in either;
- **top-20 overlap** of the most active types.

Stimulated types were excluded, and so were all JO types in grooming conditions. Three null models were used:
- **F6 (frozen):** degree-preserving edge shuffles of BANC or the male CNS, at the frozen scale. It was pre-specified, but first tests showed that the shuffled networks are nearly silent. It was later run with 100 shuffles × 10 trials (Amendment 3).
- **Null (a), primary (Amendment 1):** 1,000 permutations of type labels within superclass. It asks whether the identity of the responding types matters, given each superclass's distribution of rates.
- **Null (b), secondary (Amendment 1):** 100 degree-preserving shuffles (seeds 1001–1100; 10 trials each), each re-scaled with rule D to FlyWire's R1 target. It asks whether wiring matters once activity levels are matched. For 8 of the 100 BANC shuffles, the scale search did not reach the target within ±10%, and the closest scale was used.

Amendment 1 was written after the frozen agreement values were known, but before either null was run. One-sided p = (1 + #null ≥ observed) / (1 + *n*). With 100 shuffles, the smallest possible p is 0.0099.

### 2.7 Stimulation screen (Amendment 3)

The screen was pre-specified on 7 December 2026, before it was run. Every sensory cell type present in the brain-like subset of all three datasets was stimulated: 127 types, of which 53 are ORN types. Each type was stimulated at 100 Hz on both sides, 10 trials, at the frozen scales. For each pair we computed:
- (i) the fraction of evaluable types whose ρ beat null (a);
- (ii) a two-sided Wilcoxon signed-rank test of ρ(FW–BANC) − ρ(FW–male CNS) over types evaluable in both pairs;
- (iii) test (ii) repeated without the two calibration types (ORN_DM6, ORN_VA1v).

Types that ran away (more than 5% of neurons active) or gave no response (ρ undefined) were not evaluable.

### 2.8 Robustness sweep (planned robustness analysis, RQ4)

The sweep was planned in the proposal. Its grid was fixed in `src/sweep.py` before the full run, but it is not part of the hashed plan or the amendments. The grid has 24 variants:
- **Normalisation:** signed synapse count, or input fraction (count divided by the target's total input, times the dataset's mean input).
- **Synapse threshold:** 1, 3 or 5 synapses.
- **Edge noise:** none, or one of three independent Poisson resamplings of every synapse count (draws 1–3).

In every variant, every dataset, FlyWire included, was re-scaled with rule D to the frozen R1 target. All seven frozen conditions were then run, 30 trials each, with one simulation seed per variant. The planned "density" normalisation is subsumed by count normalisation plus rule-D re-scaling.

### 2.9 Exploratory analyses

After the frozen results were known, we examined the taste failures. We traced sugar → MN9 paths, compared left- and right-side BANC GRN reconstructions, and scanned weight scales (10 trials). Two follow-up runs were written down and hashed before they were run (Amendment 2, 6 December 2026), but they are exploratory because they were chosen after seeing the data:
- A2.1: the male CNS at ×0.65 and ×0.70;
- A2.2: BANC with right-side or both-side stimuli.

Exploratory results are labelled <span class="expl">exploratory</span> throughout.

| Tier | Analyses | When fixed | Runs | Main source |
|---|---|---|---|---|
| Frozen primary | rule-D scales; P1–P7; ρ and top-20 agreement; F6 null | 5 Dec 2026, before any calibrated run (sha256 4ad51776…) | 30 trials; F6 100 shuffles × 10 trials | `results/xconn/replication_table.csv`, `agreement_t32.csv`, `null_t32_summary.csv` |
| Amendment 1 | null (a) primary, null (b) secondary | 5 Dec 2026, after the frozen agreement values, before the null runs (sha256 5ed91799…) | 1,000 permutations; 100 shuffles × 10 trials | `null_a_labelperm.csv`, `null_b_rescaled.csv` |
| Amendment 3 | F6 null on CPU; screen of 127 types | 7 Dec 2026, before the runs (sha256 ab86b96d…) | 10 trials | `results/screen/` |
| Planned (RQ4) | 24-variant sweep | grid fixed in code on 6 Dec 2026, before the full run | 30 trials, 1 seed per variant | `results/sweep/` |
| Exploratory | diagnosis, scale scans, Amendment 2 | after the frozen results (A2 hashed before its runs, sha256 9003af9a…) | 10–30 trials | `results/xconn/diagnosis/`, `exploratory_A2_*.csv` |

**Table 0.** Status of each analysis. Hashes are recorded in `notes/plan_changes.md`.

## 3. Results

### 3.1 Replication of the seven predictions (frozen primary)

All seven predictions passed on FlyWire (Table 1, Fig. 1), with Shiu's exact lists and with the like-for-like sets. Neither of the other connectomes replicated any taste prediction. Sugar and water GRN stimulation left MN9 silent (0.0 Hz) on both BANC and the male CNS, so P3 and P4 could not be tested there.

Grooming replicated on the male CNS. JO stimulation drove aDN1/aDN2 at 100.6/71.1 Hz, JO-C/E drove aBN1 at 71.7 Hz, and JO-F did not drive aBN1. On BANC, aDN1 and aDN2 stayed silent, P6 passed only marginally (aBN1 1.23 Hz), and P7 passed.

The sensitivity runs (10 trials) gave the following:
- **Rule C:** the same pattern, except that BANC P6 failed (0.7 Hz).
- **Raw weights, BANC:** taste still failed.
- **Raw weights, male CNS:** every prediction passed, but the network was in runaway (about 2,900 active matched types per condition), so these passes are not specific to the stimulus.

| Prediction (stimulus, readout) | FlyWire | BANC | male CNS |
|---|---|---|---|
| P1 sugar GRNs 100 Hz → MN9 | 54.6 Hz ✓ | 0 ✗ | 0 ✗ |
| P2 water GRNs 160 Hz → MN9 | 7.1 Hz ✓ | 0 ✗ | 0 ✗ |
| P3 bitter 200 Hz inhibits sugar-evoked MN9 | ratio 0.00 ✓ | n.t. | n.t. |
| P4 Ir94e 200 Hz inhibits sugar-evoked MN9 | ratio 0.04 ✓ | n.t. | n.t. |
| P5 JO-C/E + JO-F 160 Hz → aDN1, aDN2 | 11.0 / 11.8 ✓ | 0 / 0 ✗ | 100.6 / 71.1 ✓ |
| P6 JO-C/E 150 Hz → aBN1 | 24.9 ✓ | 1.23 ✓ (marginal) | 71.7 ✓ |
| P7 JO-F 150 Hz does not drive aBN1 | 0.65 (ratio 0.03) ✓ | 0.0 ✓ | 0.0 ✓ |

**Table 1.** Frozen primary replication: 30 trials; scales FlyWire ×1, BANC ×0.751, male CNS ×0.478. Rates in Hz. n.t.: not testable, because sugar alone did not drive MN9. Source: `results/xconn/replication_table.csv`.

![**Figure 1.** Replication of the seven predictions per connectome. Left: frozen primary analysis (FlyWire with Shiu's exact lists and with like-for-like sets; BANC; male CNS). Right: <span class="expl">exploratory</span> post-freeze runs (Amendment 2): BANC with right-side or both-side stimuli, and the male CNS at ×0.65 and ×0.70. Each cell shows the pass/fail result and the mean readout rate. File: `results/figures/fig1_replication_matrix.png`.](../results/figures/fig1_replication_matrix.png)

### 3.2 Agreement of activity patterns (frozen primary; nulls from Amendments 1 and 3)

Firing-rate patterns across matched types agreed only modestly (Table 2, Fig. 2). FlyWire–BANC ρ ranged from 0.00 to 0.40, and FlyWire–male CNS ρ from −0.01 to 0.35. Top-20 overlaps were 0.20–0.50 and 0.10–0.50. In the BANC taste conditions only 6–18 types were active in BANC, so ρ there mostly reflects FlyWire-active types tied at zero in BANC.

**Null (a).** FlyWire–BANC agreement beat null (a) in the four taste conditions and in none of the three grooming conditions. FlyWire–male CNS agreement beat it for sugar, sugar+Ir94e and all three grooming conditions, but not for water or sugar+bitter. In total, 9 of 14 comparisons beat null (a). Neither pair was consistently higher across the seven conditions. As the frozen plan specified, the seven-condition analysis therefore makes no claim on RQ3.

**Null (b).** The observed ρ was above all 100 re-scaled shuffles in 12 of 14 cases (p = 0.0099, the floor). The exceptions were FlyWire–BANC jo_all (p = 0.21) and jo_ce (p = 0.39). In the taste conditions, null (b) ρ was strongly negative (medians −0.59 to −0.82), so beating it is a weak test there. For example, FlyWire–male CNS water, with ρ = 0.01, "beats" null (b).

**F6.** The frozen F6 null was largely uninformative. Shuffled networks at the frozen scale were often too silent for ρ to be defined: 99 of 100 shuffles for FlyWire–BANC sugar, and 92 for water. Where ρ was defined, the observed value was above every null value in all 14 cases. The closest case was FlyWire–BANC jo_f, with a null maximum of 0.20 against an observed 0.22.

| Condition | FW–BANC ρ | p null (a) | p null (b) | FW–male CNS ρ | p null (a) | p null (b) |
|---|---|---|---|---|---|---|
| sugar | 0.22 | 0.001 | 0.0099 | 0.35 | 0.001 | 0.0099 |
| water | 0.40 | 0.001 | 0.0099 | 0.01 | 0.66 | 0.0099 |
| sugar+bitter | 0.26 | 0.020 | 0.0099 | −0.01 | 0.33 | 0.0099 |
| sugar+Ir94e | 0.27 | 0.001 | 0.0099 | 0.08 | 0.009 | 0.0099 |
| JO all | 0.05 | 0.17 | 0.21 | 0.19 | 0.001 | 0.0099 |
| JO-C/E | 0.00 | 0.43 | 0.39 | 0.22 | 0.001 | 0.0099 |
| JO-F | 0.22 | 0.12 | 0.0099 | 0.34 | 0.007 | 0.0099 |

**Table 2.** Agreement (Spearman ρ of type-mean rates) at the frozen scales, with one-sided p against null (a) (1,000 label permutations; floor 0.001) and null (b) (100 re-scaled degree-preserving shuffles; floor 0.0099). Sources: `results/xconn/agreement_t32.csv`, `null_a_labelperm.csv`, `null_b_rescaled.csv`.

![**Figure 2.** Observed agreement (dots) against null (a) (grey bars: 5–95% of 1,000 permutations; tick: median), for FlyWire vs BANC (left) and FlyWire vs the male CNS (right). Frozen primary scales. File: `results/figures/fig2_agreement_vs_null_a.png`.](../results/figures/fig2_agreement_vs_null_a.png)

### 3.3 Screen of 127 sensory cell types (Amendment 3; secondary test of RQ3)

The pre-specified screen gave the broader comparison that seven conditions could not (Fig. 3). No stimulated type caused runaway in any dataset. Agreement beat null (a) for 68.4% of 117 evaluable types for FlyWire–BANC (median ρ 0.36), and for 85.2% of 122 evaluable types for FlyWire–male CNS (median ρ 0.46).

Paired over the 117 types evaluable in both pairs, ρ(FW–BANC) was lower than ρ(FW–male CNS) in 93 types: median difference −0.101, Wilcoxon two-sided p = 1.0 × 10<sup>−9</sup>. Excluding the two olfactory calibration types gave the same result (n = 115, median −0.101, p = 1.7 × 10<sup>−9</sup>).

Across sensory types, therefore, FlyWire's activity patterns were reproduced better by the male CNS than by the second female connectome. This is a pre-specified secondary test. It points the opposite way to what individual similarity alone would predict, and it does not overturn the frozen analysis, which made no RQ3 claim. Section 4 discusses why it cannot be read as an effect of sex.

*Exploratory, post-hoc (`src/explore_posthoc.py`, `results/exploratory/`):* the pre-specified p-value overstates the evidence. In 54 of the 117 paired types (49 olfactory, 5 thermo/hygrosensory), stimulation put FlyWire into nearly the same non-specific network state, and these types give almost identical differences (IQR −0.103 to −0.098; male CNS higher in all 54). The Wilcoxon test thus counts roughly one observation 54 times. In the remaining 63 specific-response types (FlyWire < 2% of neurons active), the direction holds (median Δρ −0.187, male CNS higher in 61.9%, Wilcoxon p = 4.0 × 10<sup>−4</sup>), but the bootstrap 95% CI of the median is [−0.287, 0.003]. Counting the 54 generic types once (n = 64) gives median −0.186, p = 3.5 × 10<sup>−4</sup>. These subsets were chosen after seeing the data (16 subsets tried), so they are hypothesis-generating only.

![**Figure 3.** Screen of 127 matched sensory types (Amendment 3; 100 Hz, 10 trials, frozen scales). Left (pre-specified): per-type Spearman ρ(FlyWire–BANC) against ρ(FlyWire–male CNS) for the 117 types evaluable in both pairs; points above the identity line are types where the male CNS agrees more (93/117; median Δρ −0.101, Wilcoxon p = 1.0 × 10<sup>−9</sup>). Open circles mark the 54 types that put FlyWire into the same generic ~3.5%-active state (exploratory label). Right (exploratory): the paired differences split by FlyWire sensory class; ticks are medians. Source: `results/screen/screen_agreement.csv`, `results/exploratory/`.](../results/figures/fig5_screen_rq3.png)

### 3.4 Robustness sweep (planned, RQ4)

The taste failures of BANC and the male CNS held in all 24 variants (Table 3, Fig. 4). Grooming predictions on the male CNS were robust. Its only P5 failures were the three input-fraction variants with Poisson draw 2, where aDN2 stayed below 1 Hz. BANC P6 passed in only 6 of 24 variants, scattered across the grid.

The sweep also showed that FlyWire's own predictions depend on modelling choices:
- **P1:** all 12 synapse-count variants, but only 1 of 12 input-fraction variants (threshold 5, no noise).
- **P2:** 11 of 12 count variants, 2 of 12 input-fraction variants.
- **P7:** 8 of 12 count variants and no input-fraction variant. Under input fraction, JO-F drove aBN1 too strongly.

There is a caveat. In 11 of 12 input-fraction variants for FlyWire, and 10 of 12 for the male CNS, the rule-D search did not reach the R1 target within ±10%, and the closest scale was used. FlyWire's R1 response in these variants ranged from 3,405 to 5,913 neurons, against a target of 5,024. The one input-fraction variant where FlyWire P1 passed is also the only one where FlyWire's calibration converged. FlyWire's dependence on normalisation is therefore partly a dependence on whether the calibration worked. All count variants and all BANC variants were matched.

Each variant used one simulation seed, and each noise level is a single Poisson resampling. Single variant outcomes, especially those near the 1 Hz threshold, should not be over-interpreted.

| Dataset | Normalisation | P1 | P2 | P3 | P4 | P5 | P6 | P7 |
|---|---|---|---|---|---|---|---|---|
| FlyWire | count | 12/12 | 11/12 | 12/12 | 12/12 | 12/12 | 12/12 | 8/12 |
| FlyWire | input fraction | 1/12 | 2/12 | 1/1 | 0/1 | 12/12 | 12/12 | 0/12 |
| BANC | count | 0/12 | 0/12 | – | – | 0/12 | 3/12 | 3/3 |
| BANC | input fraction | 0/12 | 0/12 | – | – | 0/12 | 3/12 | 3/3 |
| male CNS | count | 0/12 | 0/12 | – | – | 12/12 | 12/12 | 12/12 |
| male CNS | input fraction | 0/12 | 0/12 | – | – | 9/12 | 12/12 | 12/12 |
| **Total FlyWire** | | 13/24 | 13/24 | 13/13 | 12/13 | 24/24 | 24/24 | 8/24 |
| **Total BANC** | | 0/24 | 0/24 | – | – | 0/24 | 6/24 | 6/6 |
| **Total male CNS** | | 0/24 | 0/24 | – | – | 21/24 | 24/24 | 24/24 |

**Table 3.** Passes per prediction across the 24 sweep variants (3 synapse thresholds × 4 edge-noise settings per normalisation), counted over the variants where the prediction was testable. –: never testable. 30 trials per condition, one seed per variant. Source: `results/sweep/summary_replication.csv`; calibration status per variant: `results/sweep/*/info.json`.

![**Figure 4.** Robustness sweep (planned, RQ4): passes / testable variants for P1–P7 in each dataset, over all 24 variants and split by normalisation (count vs input fraction). Variants: normalisation × synapse threshold {1, 3, 5} × edge noise {none, 3 Poisson resamplings}, each re-calibrated with rule D; one simulation seed per variant, 30 trials. Grey = never testable (P3/P4 need sugar-evoked MN9). Under input-fraction weights the rule-D calibration did not converge in most variants (§3.4). Source: `results/sweep/summary_replication.csv`.](../results/figures/fig6_sweep.png)

### 3.5 Why does taste fail? (exploratory)

<span class="expl">These analyses were chosen after the frozen results were seen. They generate hypotheses only and do not change the frozen results.</span>

**Paths.** The ten strongest type-level sugar → MN9 routes in FlyWire have all their intermediate types present in both other datasets. All hops are present, except one route in the male CNS. The main route, LB3c → CB0616 → CB0553 → MN9, exists in all three. In BANC, however, the first hop (GRN → CB0616) carries a smaller input fraction (0.08–0.10 vs 0.17–0.19 in FlyWire). MN9 also receives fewer synapses: 2,445–3,178 in BANC vs about 5,600–5,900 in FlyWire. One male CNS MN9 has only 555 input synapses.

**BANC left-side GRNs.** BANC left-side labellar GRNs look incompletely reconstructed (Fig. 6):
- Output synapses per neuron, left vs right: LB3b 37 vs 211, LB3d 26 vs 225.
- Cable length: 104–127 vs 252–258 µm.
- Flags: 21–50% of left-side sugar GRNs carry tracing-issue or unrooted status flags, against 0% on the right, although all are marked proofread.

Stimulating right-side or both-side GRNs in BANC (Amendment 2, A2.2, 30 trials) still left MN9 silent, and P5 still failed (Fig. 1). So the reconstruction gap does not explain the failure on its own. Taste agreement with FlyWire stayed similar to the frozen run (water ρ 0.44 right / 0.49 both; sugar 0.23 / 0.20; null (a) p ≤ 0.002).

**Male CNS weight window.** The male CNS behaves differently (Fig. 5). In a 10-trial scale scan, MN9 stays below 1 Hz at ≤ ×0.6. At ×0.65 and ×0.70 sugar drives it, while fewer than 0.5% of neurons are active. Runaway (more than 5% active) begins at ×0.8.

In 30-trial runs at these two scales (A2.1), all seven predictions passed. Sugar → MN9 was 4.5 Hz (×0.65) and 14.0 Hz (×0.70); water → MN9 was 8.4 and 20.9 Hz. Agreement with FlyWire for sugar was ρ = 0.29 and 0.24 (null (a) p = 0.001). However, the sugar+inhibitor, jo_all and jo_ce conditions activated about 1,960–2,390 types, close to runaway. In those conditions ρ fell to −0.10 to 0.15, and top-20 overlap to 0–0.05.

The frozen rule excludes these scales because they lie above the male CNS's R1 runaway onset (0.57). So the olfactory reference seems to over-excite the male CNS relative to its taste pathway. BANC showed no such window. MN9 stayed below 1 Hz up to ×1.4 and reached at most 1.4 Hz (one neuron) at ×2, where the network had already run away (12% of neurons active). For comparison, FlyWire's own sugar → MN9 response switches on between ×0.7 (0.85 Hz) and ×0.85 (35 Hz).

![**Figure 5.** <span class="expl">Exploratory</span> weight-scale scan, 10 trials. Top: MN9 rate under sugar (solid) and water (dashed). Bottom: percentage of non-stimulated neurons active. Solid line: frozen scale. Dotted line: runaway onset under the R1 reference. File: `results/figures/fig3_mn9_vs_scale.png`.](../results/figures/fig3_mn9_vs_scale.png)

![**Figure 6.** <span class="expl">Exploratory</span>: BANC labellar GRNs, left vs right side. Top: output synapses per neuron (black tick: FlyWire mean for the same side label). Bottom: cable length, labelled with the percentage of neurons carrying tracing-issue or unrooted flags. File: `results/figures/fig4_banc_grn_completeness.png`.](../results/figures/fig4_banc_grn_completeness.png)

## 4. Discussion

**RQ1 (replication).** A model that reproduces feeding and grooming predictions on one connectome did not reproduce its taste predictions on two others. This held under a calibration fixed in advance and across 24 modelling variants. Grooming predictions transferred fully to the male CNS, but only partly to BANC: P5 failed there and P6 passed only marginally.

**RQ2 and RQ5 (agreement and nulls).** Activity patterns over matched types agreed modestly. In the frozen conditions, agreement was above the label-permutation null in 9 of 14 comparisons and above the activity-matched shuffle null in 12 of 14. In the screen, it was above the label-permutation null for most sensory types. The degree-preserving nulls are weak bars in the taste conditions, where shuffled networks respond very differently, so null (a) is the more informative test.

**RQ3 (individual vs sex).** The two analyses must be reported together:
- The frozen seven-condition agreement made no RQ3 claim: neither pair was consistently higher, and the plan deferred any claim until nulls existed.
- The pre-specified screen is a broader secondary test. It found that FlyWire agreed more with the male CNS than with BANC.

The screen result should not be read as "sex matters less than individuality". The three datasets differ at the same time in individual, in sex, and in reconstruction pipeline: imaging, synapse detection (BANC counts only synapses of at least 10 voxels), proofreading completeness (Fig. 6) and typing coverage (0.92 vs 0.95). With one connectome per condition, these factors cannot be separated. The screen has further limits:
- 53 of its 127 types are ORN types.
- It used one rate and 10 trials.
- The Wilcoxon test treats sensory types as independent, but they share downstream circuits, so the p-value probably overstates the evidence.
- No bootstrap confidence interval for the difference was computed.

The result fits reports that reconstruction differences can rival individual differences in a single circuit [7].

**RQ4 (robustness).** The sweep shows that even the reference model's taste predictions depend on the choice of weight normalisation. At least part of this dependence comes from the reference-matching calibration failing to converge under input-fraction weights. Weight transfer between datasets is therefore a central modelling choice, not a detail. The male CNS's all-pass window at ×0.65–0.70 (exploratory) makes the same point: one global scale fitted to an olfactory reference does not set the gain of the taste pathway.

**Limitations.**
(i) There is one weight scale per dataset: the reference stimulus fixes overall excitability, not pathway-specific gain (Fig. 5).
(ii) Synapse counts come from different detectors, and edge weights are used without any per-dataset correction beyond the scale.
(iii) Signs are predicted from neurotransmitters; the sign rule agrees with Shiu's signs for 95.6% of FlyWire neurons.
(iv) Cell-type matching is coarse in places; JO neurons are matched at group level only.
(v) The comparison uses a brain-like subset of two whole-CNS datasets, so loops through the ventral nerve cord are cut.
(vi) The sweep used one seed per variant and a single Poisson draw per noise setting, and rule-D re-calibration did not converge in most input-fraction variants.
(vii) Null (b) is a weak bar in the taste conditions, and F6 was largely degenerate.
(viii) Amendment 1 was written after the frozen agreement values were seen, although before the nulls were run.
(ix) The exploratory results (§3.5) were chosen after seeing the data.
(x) The screen's RQ3 test has the caveats listed above.

**Future work.** Calibrate per pathway on independent stimuli; add bootstrap intervals for the RQ3 difference; test more individual connectomes as they appear; and use functional recordings to decide which model output is correct.

## 5. Pre-specification, data and code availability

The calibration rule, conditions, criteria and metrics were frozen on 5 December 2026 (`notes/calibration.md`; sha256 recorded in `notes/plan_changes.md`; byte-identical copy in `data/calibration_frozen_2026-12-05.md`). This was before any calibrated cross-connectome run. Amendments 1 and 3 were written and hashed before their runs. Amendment 2 is explicitly exploratory. All deviations from the plan are logged in `notes/plan_changes.md`.

Code: github.com/brkh1222-byte/fly-connectome-replication (MIT licence). The model was re-implemented from the equations in [1], with reference to Shiu's MIT-licensed code [S1]; no code was copied from GPL sources. All computation ran on the CPU of an 8-core iMac.

Data: FlyWire v783 [D1], BANC v888 [D2] and male CNS v1.0 [D3], all CC BY 4.0, plus FlyWire cell-type annotations [D4].

## Use of AI tools

An AI assistant (Claude, Anthropic) helped write the analysis code. It ran the computations under the author's supervision and under decisions the author delegated, which are logged in `notes/plan_changes.md`. At the author's request, it drafted this manuscript (14 December 2026) and revised it (15 December 2026). The revision checked every number against the result files (`paper/numbers_provenance.md`), corrected discrepancies, added the null (b), F6, screen and sweep results, separated frozen, amendment and exploratory analyses, and checked the references against bibliographic databases. The author is responsible for understanding, checking and rewriting the text before any submission.

## References

:::refs
[1] Shiu, P. K. et al. A *Drosophila* computational brain model reveals sensorimotor processing. *Nature* 634, 210–219 (2024). doi:10.1038/s41586-024-07763-9

[2] Dorkenwald, S. et al. Neuronal wiring diagram of an adult brain. *Nature* 634, 124–138 (2024). doi:10.1038/s41586-024-07558-y

[3] Schlegel, P. et al. Whole-brain annotation and multi-connectome cell typing of *Drosophila*. *Nature* 634, 139–152 (2024). doi:10.1038/s41586-024-07686-5

[4] Bates, A. S. et al. Distributed control circuits across a brain-and-cord connectome. *Nature* 656, 957–970 (2026). doi:10.1038/s41586-026-10735-w

[5] Berg, S. et al. Sexual dimorphism in the complete *Drosophila* male central nervous system connectome. *Cell* 189, 5504–5526.e15 (2026). doi:10.1016/j.cell.2026.08.015

[6] Stimberg, M., Brette, R. & Goodman, D. F. M. Brian 2, an intuitive and efficient neural simulator. *eLife* 8, e47314 (2019). doi:10.7554/eLife.47314

[7] Yad, M. A. A. & Nabila, N. T. Reconstruction differences rival individual differences in the fly compass connectome and break trained circuit models. arXiv:2610.29205 (2026).

[8] An, D. How sparse can a fly-brain model be? Connection strength, wiring placement, network state and task jointly determine function-preserving compression of the *Drosophila* connectome. bioRxiv (2026). doi:10.64898/2026.09.19.752860

[9] Chen, W.-Q. & Xi, W. Whole-brain connectomics of *Drosophila* reveals a robust, distributed architecture for the suppression of feeding during escape. bioRxiv (2025). doi:10.64898/2025.12.14.694122

[10] Asis, D. F. Specific, cumulative and reversible odour learning in a whole-brain connectome model of *Drosophila*. arXiv:2611.09930 (2026).

**Data and software**

[D1] FlyWire Consortium. FlyWire Whole-brain Connectome Connectivity Data, version 783.0. Zenodo (2024). doi:10.5281/zenodo.10676866. CC BY 4.0.

[D2] Bates, A. S. et al. Publication version: Distributed control circuits across a brain-and-cord connectome (dataset, version 3.0; BANC v888 files). Harvard Dataverse (2026). doi:10.7910/DVN/7WTH1N. CC BY 4.0.

[D3] Male CNS connectome, version 1.0 (FlyEM Project Team, HHMI Janelia; Department of Zoology, University of Cambridge; MRC Laboratory of Molecular Biology; Google Research). Released 8 June 2026. Flat connectome files, gs://flyem-male-cns/v1.0/connectome-data/flat-connectome/ (https://male-cns.janelia.org/download/). CC BY 4.0. No dataset DOI exists; the release is described in [5].

[D4] FlyWire cell-type annotations, version 3.2.0 (github.com/flyconnectome/flywire_annotations, tag v3.2.0 = commit a83b2776; file supplemental_files/Supplemental_file1_neuron_annotations.tsv). As the repository asks for this version, cite [5], [3], [2], Tastekin, I. et al. The complete gustatory connectome of adult *Drosophila* reveals how taste guides feeding, foraging, and social behavior. *Cell* 189, 5527–5551.e5 (2026). doi:10.1016/j.cell.2026.08.016, and Matsliah, A. et al. Neuronal parts list and wiring diagram for a visual system. *Nature* 634, 166–180 (2024). doi:10.1038/s41586-024-07981-1. The repository has no licence file or licence statement; the first version of these annotations was published as supplementary data of [3] (CC BY 4.0). The file was used as input only and is not redistributed.

[S1] Shiu, P. K. et al. Drosophila_brain_model (code), github.com/philshiu/Drosophila_brain_model, commit 91bdd1e. MIT licence.
:::
