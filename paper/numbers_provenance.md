# Number provenance for `paper/draft_paper_ai.md` (AI-drafted; revision of 2026-12-15)

Every number in the draft is listed here with the file it comes from. Paths are relative to the repo root. "PC n" means item n in `notes/plan_changes.md`.
- **direct**: the number is in the file as written, or rounded from it.
- **derived**: the AI computed it from the file during the 15 Dec audit, with the standard library only; the method is given.

No number in the draft comes from anywhere else.

## A. Discrepancies found in the 14 Dec draft and fixed

| # | 14 Dec draft said | Correct (source) |
|---|---|---|
| 1 | Sweep: "10 trials, one seed" | **30 trials** per condition, one simulation seed per variant (`results/sweep/*/DONE.json` → `n_run: 30` for all 24; `scripts/cpu_fallback_run.sh` line 40) |
| 2 | Sweep: "Poisson edge noise (0–3)"; male CNS P5 "failed only with input fraction and edge noise level 2" | The noise values 1–3 are **seeds of independent Poisson resamplings**, not levels; 0 = no noise (`src/sweep.py` docstring). So the failures are "Poisson draw 2", not "noise level 2" |
| 3 | Sweep: no mention of how FlyWire was calibrated, or whether calibration worked | In every variant FlyWire is **also re-scaled** by rule D (`src/sweep.py`). Rule D **did not converge** (R1 not within ±10% of 5,024) in 11/12 FlyWire and 10/12 male CNS input-fraction variants (`results/sweep/*/info.json`, `rescale.<ds>.matched`). The only converged FlyWire input-fraction variant (thr5, noise0) is the only one where FlyWire P1 passes. This was new; it is not in `paper/notes.md` |
| 4 | Null (b) p shown as "0.010" | 0.0099 (= 1/101), the floor (`paper/notes.md` §2; recomputed from `results/xconn/null_b_rescaled.csv`) |
| 5 | Null (b): "each re-calibrated with rule D" | 8 of 100 BANC shuffles (seeds 1011, 1013, 1016, 1039, 1040, 1063, 1086, 1093) did not reach the R1 target, so the closest scale was used (`null_b_rescaled.csv`, column `r1_matched` = False). Added |
| 6 | Shiu et al. "modelled all ~139,000 neurons" | Shiu's abstract: the connectome has "more than 125,000 neurons and 50 million synaptic connections" (their version, v630; Europe PMC record for doi:10.1038/s41586-024-07763-9). 139,255 is our v783 count |
| 7 | Abstract: model "validated spike-for-spike against the original Brian2 code" | Spike-for-spike identity holds only on small random networks with deterministic input. The full brain matched within seed noise (`results/gpu_validation.md`) |
| 8 | Abstract: male CNS all-pass window "just above the pre-specified" scale | ×0.65–0.70 vs ×0.478, which is 36–46% higher and above the R1 runaway onset 0.57. Not "just above" |
| 9 | Abstract: exploratory analyses "traced the BANC taste failure partly to…" | Reworded. The complete right-side GRNs also fail (A2.2), so the gap does not explain the failure (`exploratory_A2_replication.csv`) |
| 10 | A2.1: "activate 2,000–2,400 types" in "the sugar+inhibitor and JO conditions" | 1,957–2,388 (`exploratory_A2_agreement.csv`, `n_active_other`). This applies to sugar+bitter, sugar+Ir94e, jo_all and jo_ce **only**; jo_f activates 353 / 516 types |
| 11 | Scale scan: male CNS "MN9 is silent at ≤ ×0.6" | MN9 mean is below 1 Hz (sugar 0.15, water 0.6 Hz at ×0.6) (`results/xconn/diagnosis/scale_scan.csv`) |
| 12 | Sign rule agrees "for 95.6% of presynaptic neurons" | "95.6% of neurons" (PC 7) |
| 13 | Ref [7] "[Authors to verify]" | Yad, M. A. A. & Nabila, N. T., verified with the arXiv API |
| 14 | Ref [5] pages 5504–5526 | 5504–5526.e15 (Crossref) |
| 15 | "the first complete male central nervous system" | "first" not verified; changed to "a complete male central nervous system" |
| 16 | Null (a): "added in Amendment 1 before its run" | True, but Amendment 1 was written **after** the frozen agreement values were known (PC 22 is round 3; PC 26 is round 4). Now stated in the Methods and the Limitations |
| 17 | "Grooming … mostly not to BANC" | BANC: P5 fail, P6 marginal pass, P7 pass, so "only partly" |
| 18 | Datasets cited only inside other references | Separate data and software citations [D1]–[D4], [S1] added |

## B. Numbers by section

### Abstract and Introduction
| Number | Source | Type |
|---|---|---|
| 7/7 on FlyWire; male CNS P5–P7 pass, P1–P2 fail; BANC P6 (1.2 Hz), P7 pass, others fail or n.t. | `results/xconn/replication_table.csv` (primary_n30) | direct |
| ρ −0.01 to 0.40 | `results/xconn/agreement_t32.csv` (primary, exact) | direct |
| 9 of 14 beat null (a) | `results/xconn/null_a_labelperm.csv` (primary, exact; p_rho < 0.05: BANC 4, male CNS 5) | derived (count) |
| 12 of 14 beat null (b) | `null_b_rescaled.csv` (seeds ≥ 1001) | derived (recomputed p) |
| 127 types; median Δρ −0.101; n = 117; p = 1.0 × 10⁻⁹ | `results/screen/screen_summary.json` (−0.1008; 9.96e−10) | direct |
| sweep: taste failures in 24/24; FlyWire P1 12/12 count, 1/12 input fraction; P2 11/12, 2/12 | `results/sweep/summary_replication.csv` | derived (count by normalisation) |
| ×0.65–0.70 vs ×0.478 | `exploratory_A2_replication.csv`; `notes/calibration.md` F1 | direct |
| >125,000 neurons, 50 M synapses; 0.275 mV | Shiu et al. 2024 abstract (Europe PMC); `src/lif_torch.py` | direct |

### 2.1–2.3 Data, matching, model, validation
| Number | Source | Type |
|---|---|---|
| FlyWire 139,255 neurons; 54.49 M synapses; 15,091,983 edges; 54,492,922 synapses | `results/dataset_summary.csv`; `notes/methods_explained.md` l.30; `notes/data_access.md` l.25 | direct |
| BANC 150,802; male CNS 165,122 ("Traced") | `results/dataset_summary.csv`; `notes/methods_explained.md` l.15 | direct |
| BANC v3 edge list, ≥ 10 voxels | `notes/data_access.md` l.60; `notes/methods_explained.md` l.25 | direct |
| brain-like subset 139,255 / 128,743 / 144,183 neurons | `notes/calibration.md`, table "Stimulus sizes" | direct |
| mean input 391 / 230 / 701 | `results/calibration/scales.csv` (`mean_in_syn` 391.32, 230.13, 700.8) | direct |
| sign agreement 95.6% | PC 7 | direct |
| typed coverage 0.92 / 0.95 | `results/type_match_coverage.md` (0.916, 0.954) | direct |
| JO groups in BANC: 407 JO-C/E, 149 JO-F | PC 17 | direct |
| LIF parameters (−52, −45 mV, 20, 5, 2.2, 1.8 ms, 0.275 mV, 68.75 mV) | `src/lif_torch.py` l.12–80 | direct |
| 89,621 spikes, 1,000 neurons, 300 ms | `results/gpu_validation.md` (last paragraph) | direct |
| error ratios 0.93 / 1.03 / 0.84; criterion ≤ 1.25; Pearson 0.9998 | `results/gpu_validation.md` (0.934, 1.029, 0.838; 0.99984) | direct |
| MN9 62.4 vs 65.7 Hz; one third lower at 50 Hz; Spearman ≥ 0.98 | `results/repro_vs_paper.md` | direct |
| 7 of 18 water-list neurons are LB3c | PC 16 | direct |

### 2.4–2.8 Calibration, criteria, nulls, screen, sweep
| Number | Source | Type |
|---|---|---|
| about 14,000 active neurons with raw male CNS weights | `notes/calibration.md` "The problem" | direct |
| R1 = ORN DM6+VA1v, 100 Hz; target 5,024 | `notes/calibration.md`; `results/calibration/scales.csv` | direct |
| scales 1 / 0.751 / 0.478; R2 within 5% (1.05, 1.01); runaway onset 0.90 / 0.57; rule C 0.716 / 0.453; rule A 1.70 | `results/calibration/scales.csv`; `notes/calibration.md` | direct |
| criteria (≥ 1 Hz, ≤ 0.8 ×, < 0.2 ×), 30 trials × 1 s | `notes/calibration.md` F3–F4 | direct |
| 1,000 permutations; 100 shuffles, seeds 1001–1100, 10 trials; floor 0.0099 | `notes/calibration.md` Amendment 1; PC 32; `null_b_rescaled.csv` | direct |
| 8/100 BANC shuffles unmatched | `null_b_rescaled.csv` (`r1_matched`) | derived |
| F6: 100 shuffles × 10 trials | `notes/calibration.md` A3.1; `null_t32_summary.csv` (`n_shuffles`) | direct |
| screen: 127 types, 53 ORN types, 100 Hz, 10 trials | `notes/calibration.md` A3.2; `results/screen/screen_agreement.csv` (type names starting "ORN_": 53) | direct / derived |
| sweep grid; 24 variants; 30 trials | `src/sweep.py`; `results/sweep/*/DONE.json` | direct |
| hashes 4ad51776…, 5ed91799…, 9003af9a…, ab86b96d… | PC 20, 26, 30, 34 | direct |
| dates 5, 6 and 7 Dec 2026 | PC 20, 26, 30–31, 34 | direct |

### 3.1 Replication (Table 1)
| Number | Source | Type |
|---|---|---|
| every rate in Table 1 (54.6, 7.1, ratios 0.00 / 0.04, 11.0 / 11.8, 24.9, 0.65 (0.03), 0 / 0, 1.23, 100.6 / 71.1, 71.7) | `results/xconn/replication_table.csv` (primary_n30) | direct |
| like-for-like FlyWire passes all 7 | `replication_table.csv` (`flywire_lfl`) | direct |
| rule C BANC P6 0.7 Hz; raw BANC fails taste; raw male CNS about 2,900 active types | `replication_table.csv`; `results/xconn/replication_table.md` | direct |

### 3.2 Agreement and nulls (Table 2)
| Number | Source | Type |
|---|---|---|
| ρ values; top-20 0.20–0.50 / 0.10–0.50 | `results/xconn/agreement_t32.csv` (primary, exact) | direct |
| BANC 6–18 active types in taste conditions | `agreement_t32.csv`, `n_active_other` (7, 6, 18, 17) | direct |
| p null (a) | `null_a_labelperm.csv`, `p_rho` (0.1738 → 0.17; 0.4306 → 0.43; 0.1169 → 0.12; 0.6643 → 0.66; 0.3257 → 0.33) | direct |
| p null (b) 0.0099; 0.21; 0.39; medians −0.59 to −0.82 | `null_b_rescaled.csv`, recomputed as (1 + #null ≥ obs)/101 over seeds 1001–1100 (0.2079, 0.3861); matches `paper/notes.md` §2 | derived |
| F6: 99/100 and 92/100 undefined; observed above every defined null ρ in 14/14; jo_f null max 0.20 vs 0.22 | `results/xconn/null_t32_summary.csv` (count of "nan" in `null_rho`; `obs_above_all_null`; `null_rho_max`) | derived |

### 3.3 Screen
| Number | Source | Type |
|---|---|---|
| no runaway; 68.4% of 117 (median 0.36); 85.2% of 122 (median 0.46); −0.101, p = 1.0 × 10⁻⁹; n = 115, −0.101, p = 1.7 × 10⁻⁹ | `results/screen/screen_summary.json`; `screen_agreement.csv` (`runaway` all False) | direct |
| 93 of 117 types with ρ(FW–BANC) < ρ(FW–male CNS) | `screen_agreement.csv`: paired types, both evaluable (not runaway, ρ defined); 93 negative and 24 positive differences | derived |

### 3.4 Sweep (Table 3)
| Number | Source | Type |
|---|---|---|
| all pass counts in Table 3, split by normalisation | `results/sweep/summary_replication.csv` (variant prefix `count_` / `input_fraction_`; "not testable" excluded from the denominator) | derived |
| totals rows | as above; they match `paper/notes.md` §2c | derived |
| male CNS P5 failures: input fraction, draw 2 (thr 1, 3, 5), aDN2 0.00 / 0.02 / 0.75 Hz | `summary_replication.csv` | direct |
| rule D unmatched: FlyWire 11/12, male CNS 10/12 input-fraction variants; BANC 0/24, all count variants matched; FlyWire R1 3,405–5,913 | `results/sweep/*/info.json` (`rescale.<ds>.matched`, `r1_n_active`) | derived |

### 3.5 Exploratory
| Number | Source | Type |
|---|---|---|
| first-hop input fraction 0.08–0.10 vs 0.17–0.19 | `results/xconn/diagnosis/paths_type_sugar.csv` (`*_exc_frac`, LB3c/LB3d → CB0616) | direct |
| MN9 input 2,445–3,178 vs 5,579–5,886 ("about 5,600–5,900"); male CNS 555 | `results/xconn/diagnosis/paths_neuron_sugar.csv` (`mn9_input_syn`) | direct |
| LB3b 37 vs 211, LB3d 26 vs 225; cable 104–127 vs 252–258 µm; flags 21–50% vs 0% | `results/figures/fig4_data.csv`; `results/xconn/diagnosis/grn_banc_by_type_side.txt` | direct |
| A2.2 water ρ 0.44 / 0.49, sugar 0.23 / 0.20, p ≤ 0.002 | `results/xconn/exploratory_A2_agreement.csv` | direct |
| scan: male CNS < 1 Hz at ≤ ×0.6; < 0.5% active at ×0.65–0.70; runaway at ×0.8; BANC < 1 Hz to ×1.4, max 1.4 Hz at ×2 with 12% active | `results/xconn/diagnosis/scale_scan.csv` | direct |
| FlyWire 0.85 Hz at ×0.7, 35 Hz at ×0.85 | `results/xconn/diagnosis/scale_scan_flywire.csv` | direct |
| A2.1: 4.5 / 14.0 Hz sugar; 8.4 / 20.9 Hz water; sugar ρ 0.29 / 0.24 (p 0.001); 1,957–2,388 types; ρ −0.10 to 0.15; top-20 0–0.05 | `exploratory_A2_replication.csv`, `exploratory_A2_agreement.csv` | direct |

## C. Figure mapping

The paper numbers its figures in order of appearance. The file names are kept as they are, because another branch is regenerating them.

| Paper figure | File | Status on 2026-12-15 |
|---|---|---|
| Figure 1 | `results/figures/fig1_replication_matrix.png` | exists |
| Figure 2 | `results/figures/fig2_agreement_vs_null_a.png` | exists |
| Figure 3 | `results/figures/fig5_screen_rq3.png` | **placeholder** (suggested content is in the caption) |
| Figure 4 | `results/figures/fig6_sweep.png` | **placeholder** (should mark variants where calibration did not converge) |
| Figure 5 | `results/figures/fig3_mn9_vs_scale.png` | exists (exploratory) |
| Figure 6 | `results/figures/fig4_banc_grn_completeness.png` | exists (exploratory) |

Once the regenerated figures land, check each caption against the new figure, then re-render with `python3 paper/render_draft.py`. Missing files are drawn as placeholder boxes.

## D. Citation check (2026-12-15)

| Ref | Checked against | Result |
|---|---|---|
| [1] Shiu 2024, [2] Dorkenwald 2024, [3] Schlegel 2024 | Crossref | authors, title, *Nature* 634, pages, DOI confirmed |
| [4] Bates 2026 | Crossref; female animal confirmed via the BANC tools package description ("adult female fly's Brain And Nerve Cord") | *Nature* 656, 957–970 confirmed |
| [5] Berg 2026 | Crossref; Europe PMC | *Cell* 189, 5504–5526.e15 |
| [6] Stimberg 2019 | Crossref | *eLife* 8, e47314 |
| [7] Yad & Nabila 2026 | arXiv API | title and authors confirmed (v2) |
| [8] An 2026 | Crossref (bioRxiv) | confirmed |
| [9] Chen & Xi 2025 | Crossref and bioRxiv page | title and DOI confirmed; **author order conflicts** (bioRxiv: Chen, Xi; Crossref: Xi first) → [UNVERIFIED] |
| [10] Asis 2026 | arXiv API | confirmed |
| [D1] Zenodo 10.5281/zenodo.10676866 | DataCite | "FlyWire Whole-brain Connectome Connectivity Data", v783.0, FlyWire Consortium, CC BY 4.0 |
| [D2] Dataverse 10.7910/DVN/7WTH1N | DataCite | Bates et al., v3.0, CC BY 4.0 |
| [D3] male CNS v1.0 | male-cns.janelia.org (download page and home page) | "licensed under CC-BY", linking to 4.0; no dataset DOI found → citation format [UNVERIFIED] |
| [D4] flywire_annotations | `notes/data_access.md` | repo has no licence file → [UNVERIFIED] |
| [S1] Shiu code | `notes/data_access.md` (commit 91bdd1e, MIT) | not re-checked online |

### D addendum (2026-12-15): the three [UNVERIFIED] references are resolved
Details and sources: `notes/citation_check.md`.

| Ref | Checked against | Result |
|---|---|---|
| [9] Chen & Xi 2025 | preprint PDF byline; bioRxiv page meta tags; bioRxiv API; Crossref | byline and page: **Chen, Xi**; bioRxiv API and Crossref (submission metadata): Xi first. Cite the byline order, Chen, W.-Q. & Xi, W. → resolved |
| [D3] male CNS v1.0 | male-cns.janelia.org (home, download, release notes); Janelia project page; neuPrint dataset metadata; DataCite; data-availability text of the paper (bioRxiv v2) | no dataset DOI and no "how to cite" anywhere; the paper's data statement points to gs://flyem-male-cns and male-cns.janelia.org. Cite [5] plus a data entry with version, release date (8 Jun 2026), bucket path, landing page, CC BY 4.0 → resolved |
| [D4] flywire_annotations | GitHub API (tags, compare, licence); README at the pinned commit; Crossref | pinned commit = tag **v3.2.0**; README asks (v ≥ 3.2.0) to cite Berg 2026, Schlegel 2024, Tastekin 2026, Matsliah 2024, Dorkenwald 2024; **no licence** on the repo; first version published with Schlegel 2024 (CC BY 4.0). Tastekin (*Cell* 189, 5527–5551.e5) and Matsliah (*Nature* 634, 166–180) confirmed on Crossref → resolved |

### E. Amendment 4 numbers (2026-12-15)

| Number | Source |
|---|---|
| unmatched input-fraction calibrations FlyWire 11/12, male CNS 10/12; final bracket 0.15% (median hi/lo 1.0015); response jump ×2.4–2.6 (medians); 4 non-monotone FlyWire traces; 2 knife-edge male CNS matches | `results/sweep/a4_calibration_diagnosis.json` |
| null (b): 8 unmatched BANC shuffles (6 jump, 2 step cap); 18 BANC + 1 male CNS knife-edge; p-values with 100 / 92 / 74 shuffles | `results/sweep/a4_calibration_diagnosis.json`, `results/xconn/a4_null_b_matched_only.csv` |
| screen dependence check: collapsed n = 64, median −0.186, Wilcoxon p = 3.5 × 10⁻⁴, 40/64 negative, sign test p = 0.060; cluster sign-flip p = 0.0019; cluster bootstrap CI [−0.249, −0.051]; modality clustering 6/6 negative, p = 0.031 | `results/screen/a4_dependence_check.json` |
| null (b) committed table has 102 rows for sugar, water, jo_all, jo_ce (seeds 1–2 of the round-3 test included); the paper's p-values (0.21, 0.39, floor 0.0099) correspond to seeds 1001–1100 only, as Amendment 1 specifies | `results/sweep/a4_calibration_diagnosis.json` |
