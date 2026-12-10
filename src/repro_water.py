"""Water GRN -> MN9 check (round 2): Shiu's own water list and rates, Brian2, FlyWire v783.

Why: in the first cross-connectome run, stimulating the v783 water type (LB3a,
both sides, 150 Hz) gave no MN9 activity. Shiu et al. report water-driven MN9
activity. This script tests the possible reasons one at a time:

1. the **rate**: the paper used 20-260 Hz, and MN9 only starts firing at high
   rates (Supplementary Table 6A);
2. the **neuron list**: Shiu's 18 "water" GRNs (v630 IDs, all unchanged in
   v783) are, according to the v783 annotations, 11 LB3a (water) and 7 LB3c
   (sugar) neurons. We stimulate the full list, then each part on its own.

Output: results/repro_water_mn9.csv (MN9 mean/SD per condition).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_brian2 import ROOT, load_stimuli, run  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n_run", type=int, default=30)
    ap.add_argument("--n_proc", type=int, default=2)
    ap.add_argument("--device", default="cpu", choices=["cpu"])
    a = ap.parse_args()
    mn9 = load_stimuli()["mn9"]["ids"]
    plan = [("water_shiu", f) for f in (100, 140, 160, 200, 260)] + \
           [("water_shiu_LB3a", f) for f in (160, 260)] + [("water_shiu_LB3c", f) for f in (160, 260)]
    rows = []
    for exp, f in plan:
        meta = run(exp, n_run=a.n_run, r_poi=f, n_proc=a.n_proc, tag=f"n{a.n_run}")
        r = pd.read_csv(ROOT / f"results/brian2/{meta['exp']}_rates.csv", index_col=0)
        for nid in mn9:
            rr = r.reindex([nid]).fillna(0).iloc[0]
            rows.append(dict(stim=exp, stim_hz=f, mn9_id=nid, rate_hz=round(rr.rate_hz, 3), sd_hz=round(rr.sd_hz, 3),
                             n_run=a.n_run, n_active=meta["n_active"]))
        print(rows[-2], rows[-1], flush=True)
        pd.DataFrame(rows).to_csv(ROOT / "results/repro_water_mn9.csv", index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
