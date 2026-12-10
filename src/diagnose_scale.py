"""EXPLORATORY, post-freeze (round 4): at which weight scale does sugar -> MN9 appear,
and is the network already in runaway there?

For BANC and the male CNS, runs the frozen sugar (100 Hz) and water (160 Hz)
conditions with the frozen "equivalent" stimulus sets over a grid of weight
scales (10 trials x 1000 ms). Records the mean MN9 rate and the number and fraction
of non-stimulated neurons above 1 Hz. Runaway onset under R1 (calibration) is
0.57 for the male CNS and 0.90 for BANC (results/calibration/scales.csv).

This is a diagnosis, not a test: it does not change the frozen analysis.
Output: results/xconn/diagnosis/scale_scan.csv
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiments import load_dataset  # noqa: E402
from lif_torch import simulate  # noqa: E402
from t32_run import stim_masks  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/xconn/diagnosis"
GRID = {"male_cns": [0.478, 0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 1.0],
        "banc": [0.751, 1.0, 1.4, 2.0, 3.0],
        "flywire": [0.4, 0.5, 0.6, 0.7, 0.85, 1.0, 1.26, 1.5]}


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=["male_cns", "banc"])
    ap.add_argument("--out", default="scale_scan.csv")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    fw, _, _ = load_dataset("flywire", "brain_like", "raw", "rule", None)
    rows = []
    for ds in args.datasets:
        k = {"flywire": 0, "banc": 1, "male_cns": 2}[ds]
        neu, conn, _ = load_dataset(ds, "brain_like", "raw", "rule", None)
        w0 = conn.w.clone()
        m = stim_masks(ds, neu, fw, "exact" if ds == "flywire" else "lfl")
        mn9 = np.flatnonzero((neu["canonical_type"] == "CB0701").fillna(False).to_numpy())
        for s in GRID[ds]:
            conn.w = w0 * s
            for cond, key, rate in (("sugar", "sugar", 100.0), ("water", "water", 160.0)):
                stim = np.flatnonzero(m[key])
                r = simulate(conn, stim.tolist(), n_trials=10, t_run_ms=1000.0, params=dict(r_poi=rate),
                             seed=1000 * k, device="cpu").numpy().mean(1)
                act = np.delete(r, stim) > 1.0
                row = dict(dataset=ds, scale=s, condition=cond, mn9_rates=[round(float(x), 2) for x in r[mn9]],
                           mn9_mean=round(float(r[mn9].mean()), 2), n_active_nonstim=int(act.sum()),
                           frac_active=round(float(act.mean()), 5))
                rows.append(row)
                print(json.dumps(row), flush=True)
                pd.DataFrame(rows).to_csv(OUT / args.out, index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
