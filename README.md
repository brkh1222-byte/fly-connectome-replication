# fly-connectome-replication

Do whole-brain connectome simulations replicate across individual flies? This repo runs the Shiu et al. (2024) Drosophila LIF model on FlyWire, BANC and the male CNS.

📄 **Read the research proposal:** [PROPOSAL.md](PROPOSAL.md) · **Tasks:** [TASKS.md](TASKS.md)

## Plan

Reproduce Shiu on FlyWire v783 → GPU port (PyTorch) → standardise BANC and the male CNS → cell-type matching → replicate the feeding and grooming predictions → robustness sweeps and shuffled nulls (CPU)

**Where things run (2026-12-07):** there is no H100, so everything runs on CPU on this Mac. Long jobs run detached at low priority: `scripts/cpu_fallback_run.sh` (null (b) and the T4.1 sweep), then `scripts/cpu_followup.sh` (F6 null and the T4.3 screen). `scripts/h100_run.sh` is kept for reference but is **not used**.

## Status

✅ Finished (18 December 2026). Preprint: [paper/main.pdf](paper/main.pdf) (LaTeX source in `paper/`). Archived on Zenodo (DOI in the paper and on the release page).

## How to run (CPU, small settings)

```bash
python3 -m venv .venv && .venv/bin/pip install numpy scipy pandas pyarrow matplotlib seaborn tqdm pyyaml requests joblib cython brian2 torch
.venv/bin/python src/get_flywire.py --list      # then without --list to download (also get_banc.py, get_male_cns.py)
.venv/bin/python src/standardise.py             # -> data/std/*, results/dataset_summary.csv
.venv/bin/python src/stimuli.py                 # -> config/stimuli_flywire783.json
.venv/bin/python src/repro_sugar_mn9.py         # Brian2 reference -> results/repro_sugar_mn9.png
.venv/bin/python src/validate_exact.py          # PyTorch vs Brian2, spike-for-spike on a small network
.venv/bin/python src/validate_lif.py            # PyTorch vs Brian2 on the whole brain -> results/gpu_validation.md
```

Method notes for the student: `notes/methods_explained.md`. Data access: `notes/data_access.md`. Changes to the plan: `notes/plan_changes.md`.

## Data credit

FlyWire (Dorkenwald et al. 2024, doi:10.1038/s41586-024-07558-y; Schlegel et al. 2024, doi:10.1038/s41586-024-07686-5; data doi:10.5281/zenodo.10676866), BANC (Bates et al. 2026, doi:10.1038/s41586-026-10735-w; data doi:10.7910/DVN/7WTH1N), Male CNS (Berg et al. 2026, doi:10.1016/j.cell.2026.08.015); all CC BY 4.0. Model: Shiu et al. 2024, doi:10.1038/s41586-024-07763-9 (code MIT). This repo: MIT (see LICENSE).
