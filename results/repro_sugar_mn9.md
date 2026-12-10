# T2.1: Sugar GRN → MN9 reproduction (Brian2, FlyWire v783)

- Simulator: Shiu et al.'s unchanged `model.py` (commit 91bdd1e), default parameters, run through `src/repro_sugar_mn9.py`. Each trial runs in a fresh process (see `src/run_brian2.py`).
- Inputs: `Completeness_783.csv` / `Connectivity_783.parquet` from Shiu's repo (138,639 neurons, 15,091,983 edges).
- Stimulus: Shiu's 21 v630 sugar GRN IDs, of which 20 are unchanged in v783 (`config/stimuli_flywire783.json`, `sugarR_shiu`).
- Readout: both MN9 neurons (FlyWire type CB0701). Each point is the mean ± SD over 30 trials of 1 s.

| sugar GRN rate (Hz) | MN9 720575940660219265 (Hz) | MN9 720575940618238523 (Hz) |
|---|---|---|
| 25 | 0.03 ± 0.18 | 0.0 ± 0.0 |
| 50 | 12.9 ± 5.1 | 10.9 ± 4.4 |
| 75 | 46.3 ± 5.2 | 36.6 ± 4.2 |
| 100 | 62.4 ± 4.9 | 49.0 ± 4.1 |
| 150 | 80.1 ± 5.8 | 59.0 ± 6.2 |
| 200 | 90.2 ± 3.4 | 62.2 ± 4.1 |

At 150 Hz, the two MN9 neurons are the 14th and 50th most active of the 419 non-stimulated active neurons.

**Comparison with Shiu's own published example output.** Shiu's repo has `results/example/sugarR.parquet` and `sugarR_100Hz.parquet`, both FlyWire **v630**, 21 neurons, 30 trials. In those files MN9 (720575940660219265) fires at **93.3 ± 3.2 Hz** in "sugarR" and **67.0 ± 6.6 Hz** at 100 Hz. Our v783 value at 100 Hz is 62.4 ± 4.9 Hz.

The example notebook does not state the rate used for "sugarR" clearly. The text says 200 Hz, but the code default is 150 Hz. Our v783 values are 80.1 Hz at 150 Hz and 90.2 Hz at 200 Hz.

Conclusion for T2.1: sugar GRN stimulation activates MN9 in v783. Activation starts between 25 and 50 Hz and rises with the stimulation rate, which matches the paper's qualitative result. We did **not** compare against the exact numbers in the paper's Fig. 1, which used v630. The student should look at that figure and decide whether this counts as "as in the paper".

Figure: `results/repro_sugar_mn9.png`. Raw spikes: `results/brian2/sugarR_shiu_<rate>Hz_n30.parquet`.
