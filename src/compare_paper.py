"""Compare our Brian2 v783 runs with the numbers published by Shiu et al. (2024).

Source of the paper's numbers: Supplementary Information file
41586_2024_7763_MOESM2_ESM.xlsx (Nature, CC BY 4.0), which we store as
data/raw/shiu_paper/. Supplementary Table 1A (sheet "Supplemental Table 1A
Sugar Fir") lists, for every neuron that fired, the mean firing rate and SD over
30 trials at each sugar GRN rate 10-200 Hz. ST 6A is the same for water GRNs
(20-260 Hz). The paper used FlyWire **v630**; we use v783.

What is compared
----------------
* MN9: mean +/- SD per rate, side by side, with a z-score
  z = (ours - paper) / sqrt(sd_ours^2/30 + sd_paper^2/30).
  z only reflects trial noise. It ignores the v630 -> v783 connectome changes,
  so modest |z| values are expected even for a faithful reproduction.
* Whole response pattern: for neurons whose root ID is the same in v630 and
  v783 (non-stimulated), the correlation between paper and our rates, and the
  overlap of the 50 most active neurons.

Output: results/compare_paper_<sugar|water>.csv and printed tables.
Usage: python src/compare_paper.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parents[1]
XLSX = ROOT / "data/raw/shiu_paper/41586_2024_7763_MOESM2_ESM.xlsx"
# paper MN9 IDs (v630) -> v783 CB0701 IDs
MN9_MAP = {720575940660219265: 720575940660219265,  # unchanged ID ("MN9_r" in the paper)
           720575940645521262: 720575940618238523}  # changed ID ("MN9_l"); other CB0701 in v783


def load_sheet(sheet: str, prefix: str):
    d = pd.read_excel(XLSX, sheet_name=sheet).set_index("Flywire ID")
    rate_cols = [c for c in d.columns if str(c).startswith(prefix) and not str(c).endswith(".1")]
    rates = d[rate_cols].rename(columns=lambda c: int(c.replace(prefix, "").replace("Hz", "")))
    sds = d[[c + ".1" for c in rate_cols]].rename(columns=lambda c: int(c[:-2].replace(prefix, "").replace("Hz", "")))
    return d["Neuron Name"], rates, sds


def compare(kind: str, sheet: str, prefix: str, stim_key: str, our_name: str, n_run: int = 30):
    names, rates, sds = load_sheet(sheet, prefix)
    comp = pd.read_csv(ROOT / "data/raw/flywire/shiu/Completeness_783.csv", index_col=0)
    stim = set(json.loads((ROOT / "config/stimuli_flywire783.json").read_text())[stim_key]["ids"])
    rows, pat = [], []
    for hz in rates.columns:
        f = ROOT / f"results/brian2/{our_name}_{hz}Hz_n{n_run}_rates.csv"
        if not f.exists():
            continue
        ours = pd.read_csv(f, index_col=0)
        for pid, oid in MN9_MAP.items():
            o = ours.reindex([oid]).fillna(0).iloc[0]
            pr, ps = rates.loc[pid, hz], sds.loc[pid, hz]
            se = np.sqrt(o.sd_hz ** 2 / n_run + ps ** 2 / n_run)
            rows.append(dict(kind=kind, stim_hz=hz, paper_neuron=names[pid], paper_id_v630=pid, our_id_v783=oid,
                             paper_rate=round(pr, 2), paper_sd=round(ps, 2), our_rate=round(o.rate_hz, 2),
                             our_sd=round(o.sd_hz, 2), z=round((o.rate_hz - pr) / se, 2) if se > 0 else 0.0))
        # whole pattern over neurons with unchanged IDs, excluding stimulated neurons
        ids = [i for i in rates.index if i in comp.index and i not in stim]
        orate = ours["rate_hz"]
        x, y = rates.loc[ids, hz].fillna(0), orate.reindex(ids).fillna(0)
        p_top = set(x.sort_values(ascending=False).index[:50])
        o_nonstim = orate[~orate.index.isin(stim)]
        o_top = set(o_nonstim.sort_values(ascending=False).index[:50])
        pat.append(dict(kind=kind, stim_hz=hz, n_paper_listed=len(rates), n_unchanged_ids_compared=len(ids),
                        paper_active=int((rates[hz].drop(list(stim), errors="ignore") > 0).sum()),
                        ours_active_nonstim=int((o_nonstim > 0).sum()),
                        pearson=round(pearsonr(x, y)[0], 4), spearman=round(spearmanr(x, y)[0], 4),
                        top50_overlap=round(len(p_top & o_top) / 50, 2)))
    mn9 = pd.DataFrame(rows)
    pattern = pd.DataFrame(pat)
    mn9.to_csv(ROOT / f"results/compare_paper_{kind}_mn9.csv", index=False)
    pattern.to_csv(ROOT / f"results/compare_paper_{kind}_pattern.csv", index=False)
    print(mn9.to_string(index=False))
    print(pattern.to_string(index=False))


def main() -> int:
    compare("sugar", "Supplemental Table 1A Sugar Fir", "sugarR_", "sugarR_shiu", "sugarR_shiu")
    compare("water", "ST 6A Water Firing Rates", "waterR_", "water_shiu", "water_shiu")
    return 0


if __name__ == "__main__":
    sys.exit(main())
