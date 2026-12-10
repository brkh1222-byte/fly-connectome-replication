"""Per-dataset weight calibration (T3.0, see notes/calibration.md).

Problem: Shiu's one free parameter (0.275 mV per synapse) was tuned on FlyWire.
BANC and the male CNS have very different synapse counts per neuron (brain-like
subset, mean input synapses: FlyWire 391, BANC 230, male CNS 701). With raw
weights the male CNS runs away (~10^4 active neurons), and BANC runs away once
it is scaled up to FlyWire's mean input. So each dataset needs a weight scale s
(w_syn = 0.275 mV x s). The rule that picks s must be fixed *before* looking at
cross-connectome agreement, and must use only network properties or responses
to stimuli that are *not* among the tested predictions.

This script measures, for each dataset and a grid of scales s, how many
non-stimulated neurons become active (> 1 Hz) under two **reference stimuli**.
Neither is part of the taste or grooming predictions:

* R1 "ORN": all olfactory receptor neurons of glomeruli DM6 and VA1v (both
  sides, canonical types ORN_DM6 + ORN_VA1v) at 100 Hz.
* R2 "random": a random 1% of brain-like neurons (fixed seed per dataset) at 100 Hz.

From these curves it computes the candidate scales (definitions in
notes/calibration.md):

* s_A, input matching: FlyWire mean input synapses / dataset mean input synapses
  (network property only; no simulation needed).
* s_D, response matching: the scale at which the dataset's R1 response
  (number of active neurons) equals FlyWire's R1 response at s = 1. Log-linear
  interpolation on the grid.
* s_C, equal distance to runaway: s*_dataset / s*_FlyWire, where s* is the
  scale at which more than 5% of neurons become active under R1.

The Poisson input amplitude (68.75 mV per event) is kept fixed when s changes,
so stimulated neurons are driven the same way at every scale.

Output: results/calibration/curves.csv, results/calibration/scales.csv
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiments import load_dataset  # noqa: E402
from lif_torch import DEFAULT_PARAMS, simulate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/calibration"
RUNAWAY_FRAC = 0.05
ACTIVE_HZ = 1.0


def reference_sets(neu: pd.DataFrame, ds_index: int) -> dict:
    ct = neu["canonical_type"].astype("string")
    r1 = np.flatnonzero(ct.isin(["ORN_DM6", "ORN_VA1v"]).fillna(False).to_numpy())
    rng = np.random.default_rng(12345 + ds_index)
    r2 = np.sort(rng.choice(len(neu), size=max(1, len(neu) // 100), replace=False))
    return {"ORN_DM6_VA1v": r1, "random1pct": r2}


def interp_log(scales, values, target):
    """Scale at which `values` (increasing with scale) first reaches `target`, log-linear interpolation."""
    s, v = np.log(np.asarray(scales, float)), np.asarray(values, float)
    for i in range(1, len(v)):
        if v[i - 1] < target <= v[i]:
            f = (target - v[i - 1]) / (v[i] - v[i - 1])
            return float(np.exp(s[i - 1] + f * (s[i] - s[i - 1])))
    return float("nan")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--datasets", nargs="+", default=["flywire", "banc", "male_cns"])
    ap.add_argument("--scales", type=float, nargs="+", default=[0.25, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0])
    ap.add_argument("--rate", type=float, default=100.0)
    ap.add_argument("--n_run", type=int, default=4)
    ap.add_argument("--t_run", type=float, default=500.0)
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    rows, in_syn = [], {}
    for k, ds in enumerate(a.datasets):
        neu, conn, info = load_dataset(ds, "brain_like", "raw", "rule", None)
        in_syn[ds] = info["mean_in_syn"]
        for ref, stim in reference_sets(neu, k).items():
            for s in sorted(a.scales):
                t0 = time.time()
                p = dict(r_poi=a.rate, w_syn=DEFAULT_PARAMS["w_syn"] * s, f_poi=DEFAULT_PARAMS["f_poi"] / s)
                c = simulate(conn, stim.tolist(), n_trials=a.n_run, t_run_ms=a.t_run, params=p,
                             seed=7, device=a.device).numpy() / (a.t_run / 1000)
                r = c.mean(1)
                mask = np.ones(len(r), bool)
                mask[stim] = False
                n_act = int((r[mask] > ACTIVE_HZ).sum())
                row = dict(dataset=ds, reference=ref, scale=s, n_stim=len(stim), n_neurons=len(neu),
                           n_active=n_act, frac_active=n_act / len(neu),
                           mean_rate_active=float(r[mask][r[mask] > ACTIVE_HZ].mean()) if n_act else 0.0,
                           wall_s=round(time.time() - t0, 1))
                rows.append(row)
                print(json.dumps(row), flush=True)
                pd.DataFrame(rows).to_csv(OUT / "curves.csv", index=False)
                if row["frac_active"] > 0.2:  # deep in runaway: larger scales add nothing and are slow
                    break
    cur = pd.DataFrame(rows)
    out = []
    fw = cur[cur.dataset == "flywire"]
    for ref in cur.reference.unique():
        f1 = fw[(fw.reference == ref) & (fw.scale == 1.0)].n_active
        target = float(f1.iloc[0]) if len(f1) else float("nan")
        fwc = fw[fw.reference == ref].sort_values("scale")
        s_star_fw = interp_log(fwc.scale, fwc.frac_active, RUNAWAY_FRAC)
        for ds in cur.dataset.unique():
            d = cur[(cur.dataset == ds) & (cur.reference == ref)].sort_values("scale")
            s_star = interp_log(d.scale, d.frac_active, RUNAWAY_FRAC)
            out.append(dict(dataset=ds, reference=ref, mean_in_syn=in_syn[ds],
                            s_A_input_matching=round(in_syn["flywire"] / in_syn[ds], 4) if "flywire" in in_syn else np.nan,
                            flywire_target_n_active=target,
                            s_D_response_matching=round(interp_log(d.scale, d.n_active, target), 4),
                            s_star_runaway=round(s_star, 4), s_star_flywire=round(s_star_fw, 4),
                            s_C_equal_distance=round(s_star / s_star_fw, 4) if s_star_fw == s_star_fw else np.nan))
    sc = pd.DataFrame(out)
    sc.to_csv(OUT / "scales.csv", index=False)
    print(sc.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
