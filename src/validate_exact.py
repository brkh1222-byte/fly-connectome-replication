"""Deterministic spike-for-spike check of src/lif_torch.py against Shiu's Brian2 model.py.

Idea: the only randomness in the model is the Poisson input. If the Poisson
rate is set to 1 / dt = 10,000 Hz, the chance of an input event in each 0.1 ms
step is exactly 1, so the input is no longer random. Then Brian2 and PyTorch
must produce *identical* spike trains if they implement the same equations,
delays, refractory period and update order.

We build a small random network (default 300 neurons, signed synapse counts),
write it in Shiu's file format, run Shiu's unchanged ``create_model``/``poi``
from model.py in Brian2, run lif_torch.simulate on the same network, and compare
every spike (neuron, time step).

This complements src/validate_lif.py, which checks the full brain statistically.
Usage: python src/validate_exact.py [--n 300] [--t_run 200]
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lif_torch import Connectome, simulate  # noqa: E402
from run_brian2 import load_shiu_model  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--p_conn", type=float, default=0.05)
    ap.add_argument("--t_run", type=float, default=200.0)
    ap.add_argument("--n_stim", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument("--float32", action="store_true", help="use float32 in torch (default float64, like Brian2)")
    a = ap.parse_args()
    import torch

    rng = np.random.default_rng(a.seed)
    n = a.n
    mask = (rng.random((n, n)) < a.p_conn) & ~np.eye(n, dtype=bool)
    pre, post = np.nonzero(mask)
    count = rng.geometric(0.3, size=len(pre))  # synapse counts 1, 2, 3, ...
    sign = np.where(rng.random(n) < 0.3, -1, 1)[pre]  # 30% inhibitory neurons
    wsc = count * sign
    ids = np.arange(10**6, 10**6 + n)
    exc = list(range(a.n_stim))

    from brian2 import Hz, Network, defaultclock, ms, prefs
    prefs.codegen.target = "numpy"  # simplest backend; no compilation needed
    m = load_shiu_model()
    params = dict(m.default_params)
    params["r_poi"] = 10000 * Hz  # p = rate * dt = 1 -> deterministic input
    with tempfile.TemporaryDirectory() as td:
        comp, con = Path(td) / "comp.csv", Path(td) / "con.parquet"
        pd.DataFrame({"Completed": True}, index=pd.Index(ids, name="")).to_csv(comp)
        pd.DataFrame({"Presynaptic_ID": ids[pre], "Postsynaptic_ID": ids[post], "Presynaptic_Index": pre,
                      "Postsynaptic_Index": post, "Connectivity": count, "Excitatory": sign,
                      "Excitatory x Connectivity": wsc}).to_parquet(con)
        neu, syn, mon = m.create_model(comp, con, params)
        pois, neu = m.poi(neu, exc, [], params)
        net = Network(neu, syn, mon, *pois)
        net.run(a.t_run * ms)
    dt = float(defaultclock.dt / ms)
    b_spk = set(zip(np.asarray(mon.i).tolist(), np.round(np.asarray(mon.t / ms) / dt).astype(int).tolist()))

    conn = Connectome.from_edges(n, pre, post, wsc.astype(np.float32), a.device)
    _, spikes = simulate(conn, exc, n_trials=1, t_run_ms=a.t_run, params=dict(r_poi=10000.0), device=a.device,
                         record_spikes=True, dtype=torch.float32 if a.float32 else torch.float64)
    t_spk = {(int(i), int(s)) for s, ii, bb in spikes for i in ii.tolist()}
    only_b, only_t = b_spk - t_spk, t_spk - b_spk
    print(f"Brian2 spikes: {len(b_spk)}, torch spikes: {len(t_spk)}, common: {len(b_spk & t_spk)}, "
          f"only Brian2: {len(only_b)}, only torch: {len(only_t)}")
    nonstim_b = sum(1 for i, _ in b_spk if i >= a.n_stim)
    print(f"spikes in non-stimulated neurons (Brian2): {nonstim_b}")
    if only_b or only_t:
        print("first differences (neuron, step):", sorted(only_b, key=lambda x: x[1])[:5],
              sorted(only_t, key=lambda x: x[1])[:5])
        return 1
    print("EXACT MATCH")
    return 0


if __name__ == "__main__":
    sys.exit(main())
