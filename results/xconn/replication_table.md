# T3.2 replication table (frozen settings, 2026-12-05, CPU)

- Settings: `notes/calibration.md`, section "Frozen 2026-12-05" (sha256 4ad51776…dd4d20).
- Runs: `src/t32_run.py`. Evaluation: `src/t32_evaluate.py`.
- Full table: `results/xconn/replication_table.csv`. Agreement: `results/xconn/agreement_t32.csv`.
- The readout rate is the mean over all neurons of the readout type, in Hz.
- Primary scales (30 trials): FlyWire ×1, BANC ×0.751, male CNS ×0.478.

## Primary scales

| Prediction | Criterion | FlyWire (exact) | FlyWire (like-for-like) | BANC | male CNS |
|---|---|---|---|---|---|
| P1 sugar 100 Hz → MN9 | ≥ 1 Hz | 54.6 pass | 81.3 pass | 0.0 **fail** | 0.0 **fail** |
| P2 water 160 Hz → MN9 | ≥ 1 Hz | 7.1 pass | 63.4 pass | 0.0 **fail** | 0.0 **fail** |
| P3 bitter 200 Hz inhibits sugar MN9 | ≤ 0.8 × sugar | 0.08 (ratio 0.00) pass | 3.2 (0.04) pass | not testable | not testable |
| P4 Ir94e 200 Hz inhibits sugar MN9 | ≤ 0.8 × sugar | 2.2 (0.04) pass | 33.9 (0.42) pass | not testable | not testable |
| P5 JO 160 Hz → aDN1 & aDN2 | both ≥ 1 Hz | 11.0 / 11.8 pass | 16.1 / 16.4 pass | 0.0 / 0.0 **fail** | 100.6 / 71.1 pass |
| P6 JO-C/E 150 Hz → aBN1 | ≥ 1 Hz | 24.9 pass | 33.2 pass | 1.23 pass (marginal) | 71.7 pass |
| P7 JO-F does not drive aBN1 | < 0.2 × P6 | 0.65 (0.03) pass | 0.13 (0.00) pass | 0.0 pass | 0.0 pass |

## Sensitivity (10 trials)

| Prediction | BANC rule C ×0.716 | BANC raw ×1 | male CNS rule C ×0.453 | male CNS raw ×1 (runaway) |
|---|---|---|---|---|
| P1 | fail (0) | fail (0) | fail (0) | pass (60.2) |
| P2 | fail (0) | fail (0) | fail (0) | pass (70.4) |
| P3 / P4 | not testable | not testable | not testable | pass / pass |
| P5 | fail | fail | pass (98.3 / 67.0) | pass |
| P6 | fail (0.7) | pass (8.1) | pass (66.5) | pass |
| P7 | not testable | pass | pass | pass |

In the male CNS raw runs, about 2,900 matched types are active in every condition. That is runaway activity, so those passes are not specific to the stimulus.
