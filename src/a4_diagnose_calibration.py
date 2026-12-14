"""Amendment 4, part A4.1 (diagnosis, 2026-12-15): why did rule-D re-calibration miss its target?

No simulation. Reads the committed R1 search traces:
  * results/sweep/<variant>/info.json             (T4.1 sweep, 24 variants x 3 datasets)
  * results/xconn/t32/primary_n10_shuf<seed>_r1/info.json  (Amendment 1 null (b), 100 shuffles x 2 datasets)
and the committed null (b) agreement table results/xconn/null_b_rescaled.csv.

Each trace is the list of (scale, R1 response) points that the log-bisection of t32_run.rescale_rule_d
visited (R1 = ORN DM6 + VA1v at 100 Hz, 4 trials x 500 ms, seed 7; response = non-stimulated neurons
above 1 Hz; target 5,024 +-10%, i.e. 4,522-5,526; search range [0.05, 20]; at most 12 steps).

For every (run, dataset) it records
  * matched           : whether a point inside +-10% was found (as stored);
  * steps             : number of R1 evaluations (12 = the step cap was reached);
  * bracket_lo/hi     : the closest visited scales below / above the band
                        (largest scale with response < 4,522; smallest scale with response > 5,526);
  * bracket_ratio     : hi / lo (how finely the search had narrowed down);
  * n_lo, n_hi, jump  : responses at those two scales and their ratio;
  * non_monotone      : a larger scale gave a clearly SMALLER response (by > 25%) somewhere in the trace;
  * knife_edge        : (matched runs only) a visited point within 2% of the chosen scale differs from
                        the chosen response by > 25% (the "match" sits on a cliff);
  * category          : "matched, locally smooth" (a visited point within 2% agrees within 25%),
                        "matched, slope unchecked" (no visited point within 2%, so a cliff cannot be excluded),
                        "knife-edge match", "jump" (unmatched, the
                        response leaps across the whole band within the final bracket, jump >= 1.5),
                        "step cap" (unmatched, no such jump: more steps would probably have matched).

It also recomputes the null (b) p-values with and without the shuffles that were not R1-matched.

Outputs: results/sweep/a4_calibration_diagnosis.csv, results/sweep/a4_calibration_diagnosis.json,
         results/xconn/a4_null_b_matched_only.csv
Usage:   python src/a4_diagnose_calibration.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TARGET = 5024
LO_BAND, HI_BAND = 0.9 * TARGET, 1.1 * TARGET


def describe(trace, matched, scale):
    tr = sorted((float(s), int(n)) for s, n in trace)
    below = [(s, n) for s, n in tr if n < LO_BAND]
    above = [(s, n) for s, n in tr if n > HI_BAND]
    lo = max(below, key=lambda x: x[0]) if below else (np.nan, np.nan)
    hi = min(above, key=lambda x: x[0]) if above else (np.nan, np.nan)
    nonmono = any(n1 > 1.25 * n2 and s1 < s2 for i, (s1, n1) in enumerate(tr) for s2, n2 in tr[i + 1:])
    chosen = dict(tr).get(round(scale, 4), None)
    if chosen is None:  # scales are stored rounded; find the nearest visited point
        chosen = min(tr, key=lambda x: abs(x[0] - scale))[1]
    near = [(s, n) for s, n in tr if abs(s - scale) > 1e-6 and abs(np.log(s / scale)) <= np.log(1.02)]
    knife = matched and any(abs(n - chosen) > 0.25 * chosen for s, n in near)
    ratio = hi[0] / lo[0] if lo[0] == lo[0] and hi[0] == hi[0] else np.nan
    jump = hi[1] / lo[1] if lo[1] == lo[1] and hi[1] == hi[1] and lo[1] > 0 else np.nan
    if matched:
        cat = "knife-edge match" if knife else ("matched, locally smooth" if near else "matched, slope unchecked")
    else:
        cat = "jump" if (jump == jump and jump >= 1.5 and ratio < 1.02) else "step cap"
    return dict(matched=bool(matched), steps=len(tr), chosen_scale=scale, chosen_n=chosen,
                bracket_lo=lo[0], n_lo=lo[1], bracket_hi=hi[0], n_hi=hi[1],
                bracket_ratio=round(ratio, 5) if ratio == ratio else np.nan,
                jump=round(jump, 2) if jump == jump else np.nan, non_monotone=bool(nonmono),
                knife_edge=bool(knife), category=cat)


def main() -> int:
    rows = []
    for f in sorted((ROOT / "results/sweep").glob("*/info.json")):
        info = json.loads(f.read_text())
        norm = "input_fraction" if f.parent.name.startswith("input_fraction") else "count"
        for ds, r in info["rescale"].items():
            rows.append(dict(source="sweep", run=f.parent.name, normalisation=norm, dataset=ds,
                             **describe(r["trace"], r["matched"], r["scale"])))
    for f in sorted((ROOT / "results/xconn/t32").glob("primary_n10_shuf*_r1/info.json")):
        if not 1001 <= int(f.parent.name.split("shuf")[1].split("_")[0]) <= 1100:
            continue  # seeds 1-2 were the 2-shuffle CPU test of round 3 (4 conditions), not the 100-shuffle null
        info = json.loads(f.read_text())
        for ds, r in info.get("rescale", {}).items():
            rows.append(dict(source="null_b", run=f.parent.name, normalisation="count (shuffled)", dataset=ds,
                             **describe(r["trace"], r["matched"], r["scale"])))
    d = pd.DataFrame(rows)
    out = ROOT / "results/sweep/a4_calibration_diagnosis.csv"
    d.to_csv(out, index=False)

    summ = {"status": "Amendment 4 diagnosis (2026-12-15), from committed traces; no simulation",
            "target band": [LO_BAND, HI_BAND]}
    for (src, norm, ds), g in d.groupby(["source", "normalisation", "dataset"]):
        summ[f"{src} | {norm} | {ds}"] = {
            "n": int(len(g)), "matched": int(g.matched.sum()),
            "categories": g.category.value_counts().to_dict(),
            "non-monotone traces": int(g.non_monotone.sum()),
            "unmatched: median final bracket ratio hi/lo": (round(float(g[~g.matched].bracket_ratio.median()), 5)
                                                            if (~g.matched).any() else None),
            "unmatched: median response jump n_hi/n_lo": (round(float(g[~g.matched].jump.median()), 2)
                                                         if (~g.matched).any() else None),
            "unmatched: steps used": sorted(g[~g.matched].steps.unique().tolist())}

    # null (b) p-values with and without unmatched shuffles
    nb_all = pd.read_csv(ROOT / "results/xconn/null_b_rescaled.csv")
    # The committed table also holds seeds 1-2 (the round-3 CPU test, 4 conditions), so sugar, water, jo_all
    # and jo_ce have 102 rows. The Amendment-1 null is seeds 1001-1100; both versions are reported.
    summ["null (b): rows per pair x condition in null_b_rescaled.csv"] = sorted(
        set(nb_all.groupby(["pair", "condition"]).size().tolist()))
    nb = nb_all[nb_all.shuffle_seed.between(1001, 1100)]
    ag = pd.read_csv(ROOT / "results/xconn/agreement_t32.csv")
    obs = ag[(ag.scales == "primary") & (ag.flywire_set == "exact")].set_index(["pair", "condition"]).spearman
    prow = []
    for (pair, cond), g in nb.groupby(["pair", "condition"]):
        o = float(obs.get((pair, cond), np.nan))
        g102 = nb_all[(nb_all.pair == pair) & (nb_all.condition == cond)]
        other = pair.split("-")[1]
        bad = set(d[(d.source == "null_b") & (d.dataset == other) & (~d.matched | d.knife_edge)].run.str.extract(
            r"shuf(\d+)")[0].astype(int))
        for lab, sub in [("all 100 shuffles (seeds 1001-1100)", g),
                         ("R1-matched shuffles only", g[g.r1_matched.astype(bool)]),
                         ("matched and not knife-edge", g[~g.shuffle_seed.isin(bad)]),
                         ("as committed table (incl. seeds 1-2 where present)", g102)]:
            v = sub.spearman.to_numpy(float)
            n = len(v)
            prow.append(dict(pair=pair, condition=cond, shuffles=lab, n_shuffles=n,
                             n_rho_defined=int(np.isfinite(v).sum()), observed_rho=o,
                             null_rho_max=round(float(np.nanmax(v)), 4) if np.isfinite(v).any() else np.nan,
                             p_one_sided=round((1 + int((v[np.isfinite(v)] >= o).sum())) / (1 + n), 4)))
    pb = pd.DataFrame(prow)
    pb.to_csv(ROOT / "results/xconn/a4_null_b_matched_only.csv", index=False)
    wide = pb.pivot_table(index=["pair", "condition"], columns="shuffles", values="p_one_sided")
    A, M, C = ("all 100 shuffles (seeds 1001-1100)", "R1-matched shuffles only",
               "as committed table (incl. seeds 1-2 where present)")
    changed = wide[(wide[A] < 0.05) != (wide[M] < 0.05)]
    summ["null (b): unmatched shuffles"] = d[(d.source == "null_b") & ~d.matched].run.str.extract(
        r"shuf(\d+)")[0].astype(int).tolist()
    summ["null (b): cases whose p < 0.05 verdict changes when unmatched shuffles are dropped"] = \
        [f"{p} {c}" for p, c in changed.index]
    K = "matched and not knife-edge"
    changed2 = wide[(wide[A] < 0.05) != (wide[K] < 0.05)]
    summ["null (b): cases whose p < 0.05 verdict changes when unmatched AND knife-edge shuffles are dropped"] = \
        [f"{p} {c}" for p, c in changed2.index]
    summ["null (b): p as [all 100, R1-matched only, matched and not knife-edge, committed table incl. seeds 1-2]"] = {
        f"{p} {c}": [float(a), float(b), float(k), float(x)] for (p, c), (a, b, k, x) in wide[[A, M, K, C]].iterrows()}
    summ["null (b): n shuffles matched and not knife-edge per pair"] = {
        p: int(pb[(pb.shuffles == K) & (pb.pair == p)].n_shuffles.iloc[0]) for p in pb.pair.unique()}
    summ["null (b): n R1-matched shuffles per pair"] = {
        p: int(g.drop_duplicates("shuffle_seed").r1_matched.astype(bool).sum()) for p, g in nb.groupby("pair")}
    (ROOT / "results/sweep/a4_calibration_diagnosis.json").write_text(json.dumps(summ, indent=1))
    print(d[d.source == "sweep"].drop(columns=["source"]).to_string(index=False))
    print(json.dumps(summ, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
