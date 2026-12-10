"""T2.1  Reproduce Shiu et al.'s sugar GRN -> MN9 result with their Brian2 model on FlyWire v783.

What the experiment is
----------------------
Shiu et al. (2024) stimulated the labellar sugar-sensing gustatory receptor
neurons (GRNs) with Poisson spikes at different rates. They found that the
motor neuron MN9, which drives proboscis extension (the feeding response),
becomes active. Proboscis extension is the fly's feeding reaction to sugar.
Here we:

1. stimulate Shiu's sugar GRNs (their v630 IDs that are unchanged in v783,
   20 of 21 neurons) at several rates, with the original model and parameters;
2. read out the firing rate of both MN9 neurons (cell type CB0701 in v783);
3. plot MN9 rate vs stimulation rate, and the most active neurons at 150 Hz.

"Small settings": fewer stimulation rates than the paper. The number of trials
per rate (--n_run) defaults to 30, as in the paper; reduce it for a quick test.

Output: results/repro_sugar_mn9.png, results/repro_sugar_mn9.csv
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_brian2 import ROOT, load_stimuli, run  # noqa: E402

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#8a8a8a"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--freqs", type=float, nargs="+", default=[25, 50, 75, 100, 150, 200])
    ap.add_argument("--n_run", type=int, default=30)
    ap.add_argument("--n_proc", type=int, default=1)
    ap.add_argument("--device", default="cpu", choices=["cpu"])
    a = ap.parse_args()

    stim = load_stimuli()
    mn9 = stim["mn9"]["ids"]
    rows, metas = [], []
    for f in a.freqs:
        meta = run("sugarR_shiu", n_run=a.n_run, r_poi=f, n_proc=a.n_proc, tag=f"n{a.n_run}")
        metas.append(meta)
        r = pd.read_csv(ROOT / f"results/brian2/{meta['exp']}_rates.csv", index_col=0)
        for nid in mn9:
            rr = r.reindex([nid]).fillna(0).iloc[0]
            rows.append(dict(stim_hz=f, mn9_id=nid, rate_hz=rr.rate_hz, sd_hz=rr.sd_hz, n_run=a.n_run))
        print(json.dumps(meta))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "results/repro_sugar_mn9.csv", index=False)

    # ---- figure ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw=dict(width_ratios=[1, 1.3]))
    for nid, col in zip(mn9, (BLUE, ORANGE)):
        d = df[df.mn9_id == nid]
        ax1.errorbar(d.stim_hz, d.rate_hz, yerr=d.sd_hz, color=col, lw=2, marker="o", ms=5, capsize=2,
                     label=f"MN9 (CB0701) {str(nid)[-6:]}")
    ax1.set_xlabel("sugar GRN stimulation rate (Hz)")
    ax1.set_ylabel("MN9 firing rate (Hz), mean ± SD")
    ax1.set_title(f"Sugar GRNs → MN9 (Brian2, FlyWire v783, {a.n_run} trials)", fontsize=10)
    ax1.legend(frameon=False, fontsize=8)
    ax1.spines[["top", "right"]].set_visible(False)

    ref = 150.0 if 150.0 in a.freqs else a.freqs[-1]
    meta = [m for m in metas if m["r_poi"] == ref][0]
    r = pd.read_csv(ROOT / f"results/brian2/{meta['exp']}_rates.csv", index_col=0)
    stim_ids = set(stim["sugarR_shiu"]["ids"])
    top = r[~r.index.isin(stim_ids)].sort_values("rate_hz", ascending=False).head(25)
    mn9_col = dict(zip(mn9, (BLUE, ORANGE)))
    cols = [mn9_col.get(i, GREY) for i in top.index]
    ax2.bar(range(len(top)), top.rate_hz, color=cols, width=0.8)
    ax2.set_xticks([])
    ax2.set_xlabel("25 most active non-stimulated neurons (MN9 coloured as in left panel)")
    ax2.set_ylabel("firing rate (Hz)")
    ax2.set_title(f"Most active neurons at {int(ref)} Hz sugar stimulation", fontsize=10)
    ax2.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / "results/repro_sugar_mn9.png", dpi=150)
    rank = {i: k + 1 for k, i in enumerate(r[~r.index.isin(stim_ids)].sort_values("rate_hz", ascending=False).index)}
    print("MN9 rank among non-stimulated neurons at", ref, "Hz:", {i: rank.get(i) for i in mn9})
    return 0


if __name__ == "__main__":
    sys.exit(main())
