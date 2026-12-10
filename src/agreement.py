"""T3.3  How similar are the simulated responses across connectomes?

Because neurons cannot be matched one-to-one, we compare **cell types**. For
each experiment and dataset we average the firing rate over all neurons of each
canonical (FlyWire) type. Then, for a pair of datasets (FlyWire-BANC and
FlyWire-male CNS):

* **Spearman rank correlation** of type-mean rates over the types that exist in
  both datasets and are active (> 1 Hz) in at least one of them. Spearman uses
  ranks, so it asks "are the same types strongly and weakly driven?" without
  caring about absolute rates. Absolute rates differ anyway if synapse counts
  differ.
* **Top-k overlap**: of the k most active types in FlyWire, the fraction that
  are also among the k most active in the other dataset (k = 20, 50). Only
  active types (> 1 Hz) count, and stimulated types are excluded because they
  are active by construction. If FlyWire has fewer than k active types, k_eff
  is smaller (reported).

Research question 3 asks whether FlyWire-BANC agreement (female vs female) is
higher than FlyWire-male CNS agreement (female vs male). This script reports
both, side by side. It makes no claim from a single run; Phase 4 adds seeds,
nulls and bootstraps.

Usage: python src/agreement.py --tag brain_like_raw_rule_150Hz
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiments import STIMULI  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/xconn"


def type_means(df: pd.DataFrame, col: str) -> pd.Series:
    return df.dropna(subset=["canonical_type"]).groupby("canonical_type")[col].mean()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tag", default="brain_like_raw_rule_150Hz")
    ap.add_argument("--active_hz", type=float, default=1.0)
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"], help="unused")
    a = ap.parse_args()
    data = {ds: pd.read_parquet(OUT / f"rates_{ds}_{a.tag}.parquet") for ds in ["flywire", "banc", "male_cns"]}
    exps = [c for c in data["flywire"].columns if any(c.startswith(e + "_") for e in STIMULI) and not c.endswith("_sd")]
    rows = []
    for exp in exps:
        stim_types = set(STIMULI[exp.split("_")[0]])
        fw = type_means(data["flywire"], exp)
        for other in ["banc", "male_cns"]:
            if exp not in data[other]:
                continue
            ot = type_means(data[other], exp)
            common = fw.index.intersection(ot.index).difference(stim_types)
            x, y = fw.reindex(common), ot.reindex(common)
            act = (x > a.active_hz) | (y > a.active_hz)
            rho = spearmanr(x[act], y[act]).statistic if act.sum() > 2 else np.nan
            row = dict(experiment=exp, pair=f"flywire-{other}", n_common_types=len(common),
                       n_active_types=int(act.sum()), spearman=round(float(rho), 4))
            row["n_active_flywire"] = int((x > a.active_hz).sum())
            row[f"n_active_{'other'}"] = int((y > a.active_hz).sum())
            for k in (20, 50):
                # only active types can be "top"; if FlyWire has fewer than k active types,
                # the overlap is computed over the ones it has (k_eff)
                tx = set(x[x > a.active_hz].sort_values(ascending=False).index[:k])
                ty = set(y[y > a.active_hz].sort_values(ascending=False).index[:k])
                row[f"top{k}_overlap"] = round(len(tx & ty) / len(tx), 3) if tx else np.nan
                row[f"top{k}_k_eff"] = len(tx)
            rows.append(row)
    res = pd.DataFrame(rows)
    res.to_csv(OUT / f"agreement_{a.tag}.csv", index=False)
    print(res.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
