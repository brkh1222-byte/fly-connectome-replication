"""Run Shiu et al.'s own Brian2 model (unchanged model.py, MIT licence) on FlyWire v783.

This is the *reference* simulator. src/lif_torch.py is validated against it.
Trials are run with Shiu's own `run_trial` function, one fresh process per trial
(see run_exp_fresh_processes for why).

The script loads ``model.py`` from data/raw/flywire/shiu/ (downloaded by
src/get_flywire.py, pinned to a commit) and calls its ``run_exp`` with smaller
settings than the paper (fewer trials) so it finishes on a laptop CPU.

Output: one parquet file of spike times per experiment (Shiu's format: columns
t, trial, flywire_id, exp_name) in results/brian2/, plus a CSV of mean rates.

Example:
    python src/run_brian2.py --exp sugarR --n_run 4 --n_proc 4 --r_poi 150
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SHIU = ROOT / "data/raw/flywire/shiu"


def load_shiu_model():
    spec = importlib.util.spec_from_file_location("shiu_model", SHIU / "model.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_stimuli() -> dict:
    with open(ROOT / "config/stimuli_flywire783.json") as f:
        return json.load(f)


def rates_from_spikes(df: pd.DataFrame, n_run: int, t_run_s: float) -> pd.DataFrame:
    """Mean and SD of firing rate (Hz) across trials for every neuron that spiked."""
    cnt = df.groupby(["flywire_id", "trial"]).size().unstack(fill_value=0)
    cnt = cnt.reindex(columns=range(n_run), fill_value=0)
    r = cnt / t_run_s
    return pd.DataFrame({"rate_hz": r.mean(axis=1), "sd_hz": r.std(axis=1, ddof=0)})


def _trial(args):
    """One trial, run in its own fresh process (see run_exp_fresh_processes)."""
    exc, exc2, params_dict = args
    m = load_shiu_model()
    return m.run_trial(exc, exc2, [], SHIU / "Completeness_783.csv", SHIU / "Connectivity_783.parquet", params_dict)


def run_exp_fresh_processes(m, name, neu_exc, neu_exc2, path_save, params, n_proc):
    """Same as Shiu's ``run_exp`` (same per-trial function ``run_trial``, same output
    format), but every trial runs in a brand-new process.

    Why: Brian2 gives each new object an automatic name (poissoninput_1, _2, ...)
    that keeps counting up inside one process, and the name is part of the
    generated C++ code. With Brian2's fast 'cython' backend, every trial after the
    first in the same process therefore triggers ~20 slow recompilations. Shiu's
    joblib/loky workers reuse processes, so on this laptop a 30-trial run took
    >10 min instead of ~4 min. A fresh process per trial keeps the names, and so
    the compiled-code cache, identical.
    """
    import multiprocessing as mp
    comp = pd.read_csv(SHIU / "Completeness_783.csv", index_col=0)
    flyid2i = {j: i for i, j in enumerate(comp.index)}
    i2flyid = {i: j for j, i in flyid2i.items()}
    exc = [flyid2i[n] for n in neu_exc]
    exc2 = [flyid2i[n] for n in neu_exc2]
    ctx = mp.get_context("spawn")
    with ctx.Pool(processes=n_proc, maxtasksperchild=1) as pool:
        res = pool.map(_trial, [(exc, exc2, params)] * params["n_run"], chunksize=1)
    df = m.construct_dataframe(res, name, i2flyid)
    df.to_parquet(path_save, compression="brotli")


def run(exp, exp2=None, n_run=4, t_run=1000.0, r_poi=150.0, r_poi2=0.0, n_proc=4, tag="", force=False,
        out=None):
    """Run one Brian2 experiment; returns a dict with metadata. Rates go to <name>_rates.csv."""
    from brian2 import Hz, ms
    m = load_shiu_model()
    stim = load_stimuli()
    params = dict(m.default_params)
    params.update(t_run=t_run * ms, n_run=n_run, r_poi=r_poi * Hz, r_poi2=r_poi2 * Hz)
    name = exp + (f"+{exp2}" if exp2 else "") + f"_{int(r_poi)}Hz" + (f"_{int(r_poi2)}Hz" if exp2 else "") \
        + (f"_{tag}" if tag else "")
    out = Path(out) if out else ROOT / "results/brian2"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    path_save = out / f"{name}.parquet"
    if force or not path_save.exists():
        run_exp_fresh_processes(m, name, stim[exp]["ids"], stim[exp2]["ids"] if exp2 else [], path_save,
                                params, n_proc)
    df = pd.read_parquet(path_save)
    rates = rates_from_spikes(df, n_run, t_run / 1000)
    rates.to_csv(out / f"{name}_rates.csv")
    meta = dict(exp=name, n_run=n_run, t_run_ms=t_run, r_poi=r_poi, r_poi2=r_poi2,
                wall_s=round(time.time() - t0, 1), n_spikes=len(df), n_active=int((rates.rate_hz > 0).sum()))
    (out / f"{name}_meta.json").write_text(json.dumps(meta, indent=1))
    return meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exp", required=True, help="stimulus set name in config/stimuli_flywire783.json")
    ap.add_argument("--exp2", default=None, help="optional second stimulus set (driven at --r_poi2)")
    ap.add_argument("--n_run", type=int, default=4)
    ap.add_argument("--t_run", type=float, default=1000.0, help="ms")
    ap.add_argument("--r_poi", type=float, default=150.0)
    ap.add_argument("--r_poi2", type=float, default=0.0)
    ap.add_argument("--n_proc", type=int, default=4)
    ap.add_argument("--tag", default="")
    ap.add_argument("--device", default="cpu", choices=["cpu"], help="Brian2 runs on CPU only")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    meta = run(a.exp, a.exp2, a.n_run, a.t_run, a.r_poi, a.r_poi2, a.n_proc, a.tag, a.force)
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    sys.exit(main())
