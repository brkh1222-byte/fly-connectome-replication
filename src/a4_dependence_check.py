"""Amendment 4, part A4.3 (POST-HOC, written 2026-12-15 AFTER seeing the screen results).

Dependence-aware sensitivity check of the pre-specified T4.3 screen test (Amendment 3, summary (ii)).

The problem
-----------
The pre-specified test is a two-sided Wilcoxon signed-rank test on
    delta(type) = rho(FlyWire-BANC) - rho(FlyWire-male CNS)
over the 117 sensory types that are evaluable in both pairs (median -0.101, p = 1.0e-9).
The Wilcoxon test assumes the 117 deltas are independent. They are not: 54 of the 117 types
(49 olfactory, 5 thermo/hygro) drive FlyWire into almost the same "generic" network state
(3.2-3.6% of neurons active, close to the R1 calibration level; plan_changes item 40). Their deltas are
nearly identical (IQR -0.103 to -0.098), so the test counts what is roughly one observation 54 times.

What this script does (no simulation; reads committed files only)
------------------------------------------------------------------
Inputs:  results/screen/screen_agreement.csv           (pre-specified screen output, committed)
         results/exploratory/screen_type_features.csv (per-type table incl. modality; committed)
Output:  results/screen/a4_dependence_check.json

Clusters. A "cluster" is a group of types whose deltas are treated as ONE independent unit.
  * Main clustering: the generic-state types (FlyWire >= 2% of non-stimulated neurons active) form one
    cluster; every other type is its own cluster (63 singletons + 1 = 64 clusters).
  * Threshold sensitivity: the same with 1% and 3% (the FlyWire active fraction is bimodal: every type
    is < 0.6% or >= 3.2%, except R1-6 at 1.8%, so only R1-6 moves).
  * Most conservative clustering: one cluster per sensory modality (6 clusters).

Tests.
  T0  the pre-specified Wilcoxon, reproduced (n = 117).
  T1  collapsed Wilcoxon: each cluster contributes its median delta (n = number of clusters).
      Also an exact sign test on the same cluster medians.
  T2  cluster sign-flip permutation test. Under H0 (no systematic difference) each cluster's deltas are
      symmetric around 0, so the sign of each WHOLE cluster can be flipped. Statistic: the median of
      the type-level deltas (the pre-specified summary), two-sided; 100,000 random flips (numpy seed 0),
      p = (1 + #{|T*| >= |T|}) / (1 + B). This keeps the pre-specified type weighting but lets the
      54 generic types move together.
  T3  cluster bootstrap 95% CIs (10,000 resamples of clusters with replacement, seed 0):
      (a) median of the type-level deltas, a drawn cluster bringing all its member types;
      (b) median of the cluster medians (each cluster weighted equally).
  T4  modality clustering: exact sign-flip test on the 6 modality medians (2^6 = 64 sign patterns).

Everything here is POST-HOC and must be labelled so. It does not replace the pre-specified result; it
shows how much of its strength comes from counting near-duplicates as independent.

Usage: python src/a4_dependence_check.py
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, wilcoxon

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/screen/a4_dependence_check.json"
SEED = 0
N_FLIP = 100_000
N_BOOT = 10_000


def paired_table() -> pd.DataFrame:
    s = pd.read_csv(ROOT / "results/screen/screen_agreement.csv")
    s = s[(~s.no_response.astype(bool)) & (~s.runaway.astype(bool)) & s.spearman.notna()]
    w = s.pivot(index="type", columns="pair", values="spearman").dropna()
    t = pd.DataFrame({"delta": w["flywire-banc"] - w["flywire-male_cns"]})
    fw = s.drop_duplicates("type").set_index("type")
    t["fa_fw"] = fw["frac_active_fw"].reindex(t.index)
    t["calibration_type"] = fw["calibration_type"].reindex(t.index).astype(bool)
    feat = pd.read_csv(ROOT / "results/exploratory/screen_type_features.csv").set_index("type")
    t["modality"] = feat["modality"].reindex(t.index).fillna("unknown")
    return t


def clusters_generic(t: pd.DataFrame, thr: float) -> pd.Series:
    return pd.Series(np.where(t.fa_fw >= thr, "GENERIC", t.index), index=t.index)


def collapsed(t, cl):
    return t.delta.groupby(cl).median()


def signflip_median(t, cl, rng, b=N_FLIP):
    """Two-sided cluster sign-flip test with the type-level median as statistic."""
    codes, uniq = pd.factorize(cl)
    d = t.delta.to_numpy()
    obs = np.median(d)
    cnt = 0
    chunk = 5000
    for start in range(0, b, chunk):
        m = min(chunk, b - start)
        s = rng.choice([-1.0, 1.0], size=(m, len(uniq)))
        stat = np.median(s[:, codes] * d[None, :], axis=1)
        cnt += int((np.abs(stat) >= abs(obs) - 1e-12).sum())
    return float(obs), (1 + cnt) / (1 + b)


def cluster_boot(t, cl, rng, b=N_BOOT):
    groups = [g.to_numpy() for _, g in t.delta.groupby(cl)]
    meds = np.array([np.median(g) for g in groups])
    k = len(groups)
    type_level, equal_w = np.empty(b), np.empty(b)
    for i in range(b):
        pick = rng.integers(0, k, k)
        type_level[i] = np.median(np.concatenate([groups[j] for j in pick]))
        equal_w[i] = np.median(meds[pick])
    q = lambda a: [round(float(x), 4) for x in np.percentile(a, [2.5, 97.5])]  # noqa: E731
    return q(type_level), q(equal_w)


def summarise(t, cl, label, rng):
    cm = collapsed(t, cl)
    wx = wilcoxon(cm)
    neg = int((cm < 0).sum())
    obs_med, p_flip = signflip_median(t, cl, rng)
    ci_type, ci_eq = cluster_boot(t, cl, rng)
    return {
        "clustering": label,
        "n_types": int(len(t)), "n_clusters": int(cm.size),
        "largest_cluster_size": int(cl.value_counts().iloc[0]),
        "T1 collapsed: median of cluster medians": round(float(cm.median()), 4),
        "T1 collapsed: clusters with BANC lower (delta < 0)": f"{neg}/{cm.size}",
        "T1 collapsed: Wilcoxon p (two-sided)": float(wx.pvalue),
        "T1 collapsed: exact sign test p (two-sided)": float(binomtest(neg, int((cm != 0).sum())).pvalue),
        "T2 cluster sign-flip: observed type-level median delta": round(obs_med, 4),
        f"T2 cluster sign-flip: p (two-sided, {N_FLIP} flips)": p_flip,
        f"T3 cluster bootstrap 95% CI, type-level median ({N_BOOT})": ci_type,
        f"T3 cluster bootstrap 95% CI, median of cluster medians ({N_BOOT})": ci_eq,
    }


def main() -> int:
    t = paired_table()
    rng = np.random.default_rng(SEED)
    res = {
        "status": "POST-HOC (Amendment 4, A4.3), written 2026-12-15 after the screen results were known. "
                  "Sensitivity check only; the pre-specified Amendment 3 (ii) result is reported unchanged.",
        "inputs": ["results/screen/screen_agreement.csv", "results/exploratory/screen_type_features.csv"],
        "delta": "rho(FlyWire-BANC) - rho(FlyWire-male CNS) per stimulated type; negative = male CNS agrees more",
    }
    w0 = wilcoxon(t.delta)
    res["T0 pre-specified (reproduced)"] = {
        "n": int(len(t)), "median_delta": round(float(t.delta.median()), 4),
        "types with delta < 0": f"{int((t.delta < 0).sum())}/{len(t)}", "Wilcoxon p (two-sided)": float(w0.pvalue)}
    gen = t.fa_fw >= 0.02
    res["generic-state types (FlyWire >= 2% active)"] = {
        "n": int(gen.sum()), "delta IQR": [round(float(x), 4) for x in t.delta[gen].quantile([0.25, 0.75])],
        "delta median": round(float(t.delta[gen].median()), 4),
        "by modality": t[gen].modality.value_counts().to_dict()}
    res["main"] = summarise(t, clusters_generic(t, 0.02), "generic-state types = 1 cluster (FlyWire >= 2% active)", rng)
    res["threshold sensitivity"] = [summarise(t, clusters_generic(t, thr), f"generic threshold {thr:.0%}", rng)
                                    for thr in (0.01, 0.03)]
    tt = t[~t.calibration_type]
    res["without calibration types (as Amendment 3 (iii))"] = summarise(
        tt, clusters_generic(tt, 0.02), "generic = 1 cluster; ORN_DM6/ORN_VA1v removed", rng)
    # T4: one cluster per modality, exact sign-flip test on the modality medians
    mm = t.delta.groupby(t.modality).median()
    stats = [abs(np.mean(np.array(s) * mm.to_numpy())) for s in itertools.product([-1, 1], repeat=len(mm))]
    obs = abs(float(mm.mean()))
    res["T4 modality clustering (most conservative)"] = {
        "modality medians": {k: round(float(v), 4) for k, v in mm.items()},
        "modality sizes": t.modality.value_counts().to_dict(),
        "modalities with delta < 0": f"{int((mm < 0).sum())}/{len(mm)}",
        "exact sign-flip p (two-sided, mean of modality medians, 2^6 patterns)":
            float(np.mean(np.array(stats) >= obs - 1e-12)),
        "note": "smallest possible p with 6 clusters is 2/64 = 0.031"}
    res["caveat"] = ("Only near-duplicates that are visible in the committed files (the generic-state group) are "
                     "handled. Smaller groups of similar responses among the 63 specific types cannot be identified, "
                     "because the per-type rate vectors (results/screen/<dataset>/*.parquet) are not in git and "
                     "are not on this machine.")
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
