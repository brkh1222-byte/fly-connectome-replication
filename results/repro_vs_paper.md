# Our FlyWire v783 Brian2 runs vs the numbers published by Shiu et al. (2024)

Generated 2026-12-05 by `src/compare_paper.py` (tables: `results/compare_paper_{sugar,water}_{mn9,pattern}.csv`).

## Where the numbers come from

**The paper's numbers** come from Shiu et al. 2024, Nature 634:210–219, doi:10.1038/s41586-024-07763-9, Supplementary Information file `41586_2024_7763_MOESM2_ESM.xlsx` (CC BY 4.0, stored in `data/raw/shiu_paper/`, md5 bd7aef4041c514f07663b398832e6268).
- Sugar: Supplementary Table 1A (the data behind Fig. 1c/d), 30 trials per rate.
- Water: Supplementary Table 6A (Fig. 4a).

**The paper's runs** used FlyWire v630.

**Our runs** use Shiu's own code at commit 91bdd1e and Shiu's own neuron lists, on v783, 30 trials per rate.
- The paper's "MN9_r" keeps the same ID in v783.
- Its "MN9_l" ID changed between versions, so we use the other CB0701 neuron (720575940618238523).

**How to read z:** z = (ours − paper) / combined standard error over trials. It only measures trial noise. The v630 → v783 proofreading changes are not part of it, so modest |z| does not mean a failure.

## MN9 firing rate (Hz, mean ± SD over 30 trials)

| Stimulus | Paper MN9_r | Ours MN9_r | z | Paper MN9_l | Ours (CB0701, other) | z |
|---|---|---|---|---|---|---|
| sugar 50 Hz | 19.4 ± 6.5 | 12.9 ± 5.1 | −4.4 | 16.0 ± 5.2 | 10.9 ± 4.4 | −4.1 |
| sugar 100 Hz | 65.7 ± 3.3 | 62.4 ± 4.9 | −3.0 | 49.7 ± 4.4 | 49.0 ± 4.2 | −0.6 |
| sugar 150 Hz | 83.7 ± 5.1 | 80.1 ± 5.9 | −2.6 | 60.1 ± 4.7 | 59.0 ± 6.2 | −0.8 |
| sugar 200 Hz | 93.2 ± 5.2 | 90.2 ± 3.4 | −2.7 | 62.9 ± 3.6 | 62.2 ± 4.1 | −0.7 |
| water 100 Hz | 0.03 | 0.0 | −1.0 | 0.0 | 0.0 | 0 |
| water 140 Hz | 3.4 ± 2.4 | 2.3 ± 2.5 | −1.8 | 0.7 ± 1.1 | 0.3 ± 1.3 | −1.5 |
| water 160 Hz | 10.0 ± 3.2 | 12.6 ± 4.2 | +2.6 | 2.9 ± 2.3 | 3.9 ± 2.6 | +1.6 |
| water 200 Hz | 30.7 ± 5.4 | 32.0 ± 5.3 | +0.9 | 13.0 ± 3.9 | 13.6 ± 4.0 | +0.6 |
| water 260 Hz | 50.3 ± 5.1 | 52.6 ± 3.5 | +2.1 | 23.4 ± 4.4 | 24.1 ± 4.5 | +0.6 |

**Other paper checks:**
- The paper says MN9 is activated "in 100% of simulations when sugar-sensing neurons are activated at 100 Hz". Ours: MN9 spikes in 30/30 trials for both CB0701 neurons (at least 43 spikes per trial).
- The paper chose W_syn so that sugar at 100 Hz gives "roughly 80% of maximal MN9 firing". In the paper's own table, MN9_r at 100 Hz is 65.7 Hz, which is 70% of its 200 Hz value. Ours is 62.4 Hz, which is 69% of our 200 Hz value.

## Whole response pattern (non-stimulated neurons whose root ID is unchanged in v783)

| Stimulus | Neurons compared | Paper active | Ours active | Pearson | Spearman | Top-50 overlap |
|---|---|---|---|---|---|---|
| sugar 50 Hz | 404 | 336 | 315 | 0.990 | 0.982 | 0.84 |
| sugar 100 Hz | 404 | 390 | 371 | 0.997 | 0.993 | 0.90 |
| sugar 150 Hz | 404 | 415 | 416 | 0.998 | 0.997 | 0.88 |
| sugar 200 Hz | 404 | 435 | 425 | 0.999 | 0.996 | 0.90 |
| water 100 Hz | 380 | 82 | 78 | 1.000 | 0.967 | 0.92 |
| water 140 Hz | 380 | 229 | 231 | 1.000 | 0.966 | 0.92 |
| water 160 Hz | 380 | 280 | 256 | 1.000 | 0.972 | 0.92 |
| water 200 Hz | 380 | 359 | 359 | 1.000 | 0.990 | 0.92 |
| water 260 Hz | 380 | 428 | 440 | 1.000 | 0.994 | 0.90 |

Caveats:
- The paper's table lists only neurons that fired, so these correlations leave out neurons that are silent in the paper.
- The "active" columns are counts of neurons with a rate above 0.

## Verdict

**Sugar → MN9 (Fig. 1c/d, ST 1A): partially matched.**
- The shape of the rate–response curve, the all-trials activation and the overall response pattern match closely (Spearman ≥ 0.98, top-50 overlap 0.84–0.90).
- MN9_r is systematically 3–4 Hz lower at 100–200 Hz.
- Both MN9 neurons are about a third lower at 50 Hz (12.9 vs 19.4 and 10.9 vs 16.0 Hz).
- The connectome version changed (v630 → v783). For MN9_l the matched neuron is an assumption, because its ID changed.

**Water → MN9 (Fig. 4a, ST 6A): matched.**
- All rates are within |z| ≤ 2.6.
- The activation threshold matches: no MN9 firing at ≤ 100 Hz, onset at 140 Hz.
- The response pattern matches.
