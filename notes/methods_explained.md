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
