# Environment (T0.1)

## H100 machine (Linux + CUDA)

```bash
conda env create -f environment.yml
conda activate fly-connectome
python -c "import torch, brian2; print(torch.cuda.is_available(), brian2.__version__)"
```

`environment.yml` pins Python 3.11 and the CUDA build of PyTorch (`pytorch-cuda=12.1`). If the H100's driver needs a different CUDA version, change that one line. This has **not** been tested on the H100 yet.

## Local CPU setup (Mac, tested 2026-12-05)

This laptop has no conda and only Python 3.14 (`/Library/Frameworks/Python.framework`). A project-local venv is used, which does not change the global Python:

```bash
python3 -m venv .venv          # .venv/ is git-ignored
.venv/bin/pip install numpy scipy pandas pyarrow matplotlib seaborn tqdm pyyaml requests joblib brian2 torch
```

Versions installed and imported successfully: Python 3.14.7, brian2 2.11.0, torch 2.11.0 (CPU; `torch.backends.mps.is_available()` returned False on this machine), numpy 2.5.5, pandas 3.1.2, pyarrow 26.0.1.

The Python version differs from the H100 file (3.14 locally, 3.11 there). This should not matter for this code, but keep it in mind if results differ between machines.

Run everything with `--device cpu` and the `small:` settings in `config/default.yaml`.
