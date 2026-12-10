"""EXPLORATORY, post-freeze (round 4): BANC taste predictions with the other (right) side's GRNs.

Finding behind this check: in BANC, the left-side labellar GRNs (the side the
frozen plan uses, because Shiu's lists are labelled left in v783) are much
shorter, and many carry TRACING_ISSUE/UNROOTED status flags. The right-side
GRNs look like FlyWire's (results/xconn/diagnosis/grn_banc_by_type_side.txt).
This script re-runs P1-P4 in BANC with the same (type) sets taken from the
right side instead, at the frozen primary scale (x0.751), with 10 trials.
It does NOT replace the frozen result.

Output: results/xconn/diagnosis/banc_right_side.csv
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiments import exact_sets, load_dataset  # noqa: E402
from lif_torch import simulate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/xconn/diagnosis"


def main() -> int:
    fw, _, _ = load_dataset("flywire", "brain_like", "raw", "rule", None)
    ex = exact_sets(fw)
    neu, conn, _ = load_dataset("banc", "brain_like", "raw", "rule", None)
    conn.w = conn.w * 0.751
    mn9 = np.flatnonzero((neu["canonical_type"] == "CB0701").fillna(False).to_numpy())
    rows = []
    for side in ["right", "left"]:
        def sset(key):
            types = sorted({t for t, _ in ex[key][1]})
            return np.flatnonzero((neu["canonical_type"].isin(types) & (neu["side"] == side)).fillna(False).to_numpy())
        for cond, (a, ra, b, rb) in {"sugar": ("sugar", 100, None, 0), "water": ("water", 160, None, 0),
                                     "sugar+bitter": ("sugar", 100, "bitter", 200),
                                     "sugar+ir94e": ("sugar", 100, "ir94e", 200)}.items():
            i1 = sset(a)
            i2 = sset(b) if b else np.array([], int)
            r = simulate(conn, i1.tolist(), n_trials=10, t_run_ms=1000.0, params=dict(r_poi=ra, r_poi2=rb),
                         exc2=i2.tolist() or None, seed=1000, device="cpu").numpy().mean(1)
            row = dict(side=side, condition=cond, n_stim=len(i1), n_stim2=len(i2),
                       mn9_rates=[round(float(x), 2) for x in r[mn9]], mn9_mean=round(float(r[mn9].mean()), 2),
                       n_active_nonstim=int((np.delete(r, np.union1d(i1, i2)) > 1).sum()))
            rows.append(row)
            print(json.dumps(row), flush=True)
            pd.DataFrame(rows).to_csv(OUT / "banc_right_side.csv", index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
