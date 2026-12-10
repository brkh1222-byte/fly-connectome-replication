"""Evaluate the frozen T3.2 runs: replication table (P1-P7) and agreement (T3.3, T4.2 null).

Everything here follows notes/calibration.md, "Frozen 2026-12-05":

* F4 success criteria. The readout rate is the mean over all neurons of the
  readout type (both sides).
* F5 agreement. Type-mean rates; Spearman over types present in both datasets
  and active (> 1 Hz) in either; top-k overlap with k = 20. Types containing a
  stimulated neuron (in either dataset) are excluded, and for grooming so is
  every type starting with "JO".
* F6 null. Agreement of FlyWire with degree-preserving shuffles of BANC or
  the male CNS. "Beats null" = observed rho above the 95th percentile of the
  null rhos (with only a few CPU shuffles, the percentile is crude).

Usage: python src/t32_evaluate.py
Outputs: results/xconn/replication_table.csv, results/xconn/agreement_t32.csv,
         results/xconn/null_t32.csv
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
T32 = ROOT / "results/xconn/t32"
OUT = ROOT / "results/xconn"
ACTIVE = 1.0
K = 20
GROOM = {"jo_all", "jo_ce", "jo_f"}


def pick(prefix):
    """Tag with the most trials among results/xconn/t32/<prefix>_n<trials> (no shuffles)."""
    import re
    c = [d.name for d in T32.glob(f"{prefix}_n*") if re.fullmatch(rf"{prefix}_n\d+", d.name)]
    return max(c, key=lambda t: int(t.split("_n")[1])) if c else f"{prefix}_n0"


def load(tag):
    p = T32 / tag / "info.json"
    return json.loads(p.read_text())["runs"] if p.exists() else {}


def ro(runs, ds, cond, name):
    r = runs.get(f"{ds}|{cond}")
    if r is None or not r["readouts"].get(name):
        return np.nan
    return float(np.mean(r["readouts"][name]))


def replication(runs, ds, scales):
    g = lambda c, n: ro(runs, ds, c, n)  # noqa: E731
    rows = []

    def add(pid, desc, crit, val, ok, testable=True, extra=""):
        res = "not testable" if not testable else ("NaN" if ok is None else ("pass" if ok else "fail"))
        rows.append(dict(scales=scales, dataset=ds, prediction=pid, description=desc, criterion=crit,
                         value=val, extra=extra, result=res))

    s, w = g("sugar", "MN9"), g("water", "MN9")
    add("P1", "sugar GRNs 100 Hz -> MN9", "MN9 >= 1 Hz", round(s, 2), s >= ACTIVE)
    add("P2", "water GRNs 160 Hz -> MN9", "MN9 >= 1 Hz", round(w, 2), w >= ACTIVE)
    for pid, c in (("P3", "sugar+bitter"), ("P4", "sugar+ir94e")):
        v = g(c, "MN9")
        add(pid, f"{c.split('+')[1]} 200 Hz inhibits sugar-evoked MN9", "MN9(combo) <= 0.8 x MN9(sugar)",
            round(v, 2), v <= 0.8 * s if s >= ACTIVE else None, testable=s >= ACTIVE,
            extra=f"MN9 sugar alone {s:.2f}; ratio {v / s:.2f}" if s > 0 else "MN9 sugar alone 0")
    d1, d2 = g("jo_all", "aDN1"), g("jo_all", "aDN2")
    add("P5", "JO-C/E+JO-F 160 Hz -> aDN1 and aDN2", "aDN1 >= 1 and aDN2 >= 1 Hz",
        f"{d1:.2f} / {d2:.2f}", d1 >= ACTIVE and d2 >= ACTIVE)
    ce, f = g("jo_ce", "aBN1"), g("jo_f", "aBN1")
    add("P6", "JO-C/E 150 Hz -> aBN1", "aBN1 >= 1 Hz", round(ce, 2), ce >= ACTIVE)
    add("P7", "JO-F 150 Hz does not drive aBN1", "aBN1(JO-F) < 0.2 x aBN1(JO-C/E)", round(f, 2),
        f < 0.2 * ce if ce >= ACTIVE else None, testable=ce >= ACTIVE,
        extra=f"ratio {f / ce:.2f}" if ce > 0 else "")
    return rows


def type_means(df, col):
    return df.dropna(subset=["canonical_type"]).groupby("canonical_type")[col].mean()


def agreement(fw_df, fw_runs, fw_name, ot_df, ot_runs, ot_name, cond):
    x, y = type_means(fw_df, cond), type_means(ot_df, cond)
    excl = set(fw_runs[f"{fw_name}|{cond}"]["stim_types"]) | set(ot_runs[f"{ot_name}|{cond}"]["stim_types"])
    common = x.index.intersection(y.index)
    common = [t for t in common if t not in excl and not (cond in GROOM and str(t).startswith("JO"))]
    x, y = x.reindex(common), y.reindex(common)
    act = (x > ACTIVE) | (y > ACTIVE)
    rho = spearmanr(x[act], y[act]).statistic if act.sum() > 2 else np.nan
    tx = set(x[x > ACTIVE].sort_values(ascending=False).index[:K])
    ty = set(y[y > ACTIVE].sort_values(ascending=False).index[:K])
    return dict(n_common_types=len(common), n_active_types=int(act.sum()),
                n_active_fw=int((x > ACTIVE).sum()), n_active_other=int((y > ACTIVE).sum()),
                spearman=round(float(rho), 4), top20_overlap=round(len(tx & ty) / len(tx), 3) if tx else np.nan,
                top20_k_eff=len(tx))


def main() -> int:
    ptag, ctag, rtag = pick("primary"), pick("ruleC"), pick("raw")
    prim = load(ptag)
    sens = {"ruleC": load(ctag), "raw": load(rtag)}
    # replication table
    rows = []
    for ds in ["flywire", "flywire_lfl", "banc", "male_cns"]:
        if any(k.startswith(ds + "|") for k in prim):
            rows += replication(prim, ds, f"primary ({ptag})")
    for sname, runs in sens.items():
        for ds in ["banc", "male_cns"]:
            if any(k.startswith(ds + "|") for k in runs):
                rows += replication(runs, ds, f"{sname} ({ctag if sname == 'ruleC' else rtag})")
    rep = pd.DataFrame(rows)
    rep.to_csv(OUT / "replication_table.csv", index=False)
    print(rep.to_string(index=False))

    # agreement
    fw = {m: pd.read_parquet(T32 / ptag / f"rates_{m}.parquet") for m in ["flywire", "flywire_lfl"]
          if (T32 / ptag / f"rates_{m}.parquet").exists()}
    arows = []
    for sname, tag, runs in [("primary", ptag, prim), ("ruleC", ctag, sens["ruleC"]),
                             ("raw", rtag, sens["raw"])]:
        for other in ["banc", "male_cns"]:
            p = T32 / tag / f"rates_{other}.parquet"
            if not p.exists():
                continue
            od = pd.read_parquet(p)
            for fwm, fdf in fw.items():
                for cond in [c for c in od.columns if f"{other}|{c}" in runs]:
                    if f"{fwm}|{cond}" not in prim:
                        continue
                    r = agreement(fdf, prim, fwm, od, runs, other, cond)
                    arows.append(dict(scales=sname, flywire_set="exact" if fwm == "flywire" else "like-for-like",
                                      pair=f"flywire-{other}", condition=cond, **r))
    ag = pd.DataFrame(arows)
    ag.to_csv(OUT / "agreement_t32.csv", index=False)
    print(ag.to_string(index=False))

    # null
    nrows = []
    for tagdir in sorted(d for d in T32.glob("primary_n*_shuf*") if not d.name.endswith("_r1")):
        runs = load(tagdir.name)
        seed = int(tagdir.name.split("shuf")[1])
        for other in ["banc", "male_cns"]:
            p = tagdir / f"rates_{other}.parquet"
            if not p.exists() or "flywire" not in fw:
                continue
            od = pd.read_parquet(p)
            for cond in [c for c in od.columns if f"{other}|{c}" in runs]:
                r = agreement(fw["flywire"], prim, "flywire", od, runs, other, cond)
                nrows.append(dict(shuffle_seed=seed, pair=f"flywire-{other}", condition=cond, **r))
    if nrows:
        nl = pd.DataFrame(nrows)
        nl.to_csv(OUT / "null_t32.csv", index=False)
        obs = ag[(ag.scales == "primary") & (ag.flywire_set == "exact")].set_index(["pair", "condition"])
        summ = []
        for (pair, cond), g in nl.groupby(["pair", "condition"]):
            o = obs.loc[(pair, cond)] if (pair, cond) in obs.index else None
            summ.append(dict(pair=pair, condition=cond, n_shuffles=len(g),
                             null_rho=";".join(f"{v:.3f}" for v in g.spearman),
                             null_rho_max=round(g.spearman.max(), 4),
                             null_top20=";".join(f"{v:.2f}" for v in g.top20_overlap),
                             observed_rho=None if o is None else o.spearman,
                             observed_top20=None if o is None else o.top20_overlap,
                             null_n_active_other=";".join(str(v) for v in g.n_active_other),
                             obs_above_all_null=None if o is None else bool(o.spearman > g.spearman.max())))
        sm = pd.DataFrame(summ)
        sm.to_csv(OUT / "null_t32_summary.csv", index=False)
        print(sm.to_string(index=False))

    # Amendment 1, null (a): type-label permutation within superclass (1000 permutations)
    sc = type_superclass()
    rng_rows = []
    for sname, tag, runs in [("primary", ptag, prim), ("ruleC", ctag, sens["ruleC"]), ("raw", rtag, sens["raw"])]:
        for other in ["banc", "male_cns"]:
            p = T32 / tag / f"rates_{other}.parquet"
            if not p.exists():
                continue
            od = pd.read_parquet(p)
            for fwm, fdf in fw.items():
                for cond in [c for c in od.columns if f"{other}|{c}" in runs and f"{fwm}|{c}" in prim]:
                    r = label_perm_null(fdf, prim, fwm, od, runs, other, cond, sc)
                    rng_rows.append(dict(scales=sname, flywire_set="exact" if fwm == "flywire" else "like-for-like",
                                         pair=f"flywire-{other}", condition=cond, **r))
    na = pd.DataFrame(rng_rows)
    na.to_csv(OUT / "null_a_labelperm.csv", index=False)
    print(na.to_string(index=False))

    # Amendment 1, null (b): shuffles re-scaled to the R1 reference
    brow = []
    for tagdir in sorted(T32.glob("primary_n*_shuf*_r1")):
        runs = load(tagdir.name)
        resc = json.loads((tagdir / "info.json").read_text()).get("rescale", {})
        seed = int(tagdir.name.split("shuf")[1].split("_")[0])
        for other in ["banc", "male_cns"]:
            p = tagdir / f"rates_{other}.parquet"
            if not p.exists() or "flywire" not in fw:
                continue
            od = pd.read_parquet(p)
            for cond in [c for c in od.columns if f"{other}|{c}" in runs]:
                r = agreement(fw["flywire"], prim, "flywire", od, runs, other, cond)
                brow.append(dict(shuffle_seed=seed, pair=f"flywire-{other}", condition=cond,
                                 shuffle_scale=resc.get(other, {}).get("scale"),
                                 r1_matched=resc.get(other, {}).get("matched"), **r))
    if brow:
        nb = pd.DataFrame(brow)
        nb.to_csv(OUT / "null_b_rescaled.csv", index=False)
        obs = ag[(ag.scales == "primary") & (ag.flywire_set == "exact")].set_index(["pair", "condition"])
        nb["observed_rho"] = [obs.spearman.get((p, c)) for p, c in zip(nb.pair, nb.condition)]
        nb["observed_top20"] = [obs.top20_overlap.get((p, c)) for p, c in zip(nb.pair, nb.condition)]
        print(nb.to_string(index=False))

    # Amendment 2 (EXPLORATORY): male CNS weight window and BANC side swap
    exploratory_a2(prim, fw, sc)
    return 0


A2_TAGS = {"explA2_065_n30": ("male_cns", "A2.1 male CNS x0.65"),
           "explA2_070_n30": ("male_cns", "A2.1 male CNS x0.70"),
           "primary_n30_sideright": ("banc", "A2.2 BANC right-side stimuli x0.751"),
           "primary_n30_sideboth": ("banc", "A2.2 BANC both-side stimuli x0.751")}


def exploratory_a2(prim, fw, sc):
    rep, agr = [], []
    for tag, (ds, label) in A2_TAGS.items():
        runs = load(tag)
        p = T32 / tag / f"rates_{ds}.parquet"
        if not runs or not p.exists():
            continue
        for r in replication(runs, ds, f"EXPLORATORY {label}"):
            r["n_stim_by_condition"] = {c: runs[f"{ds}|{c}"]["n_stim"] for c in CONDITIONS_ORDER if f"{ds}|{c}" in runs}
            rep.append(r)
        od = pd.read_parquet(p)
        for cond in [c for c in od.columns if f"{ds}|{c}" in runs and f"flywire|{c}" in prim]:
            a = agreement(fw["flywire"], prim, "flywire", od, runs, ds, cond)
            nl = label_perm_null(fw["flywire"], prim, "flywire", od, runs, ds, cond, sc)
            agr.append(dict(analysis=f"EXPLORATORY {label}", pair=f"flywire-{ds}", condition=cond,
                            n_active_other=a["n_active_other"], spearman=a["spearman"], top20_overlap=a["top20_overlap"],
                            null_a_p_rho=nl["p_rho"], null_a_p_top20=nl["p_top20"]))
    if rep:
        pd.DataFrame(rep).to_csv(OUT / "exploratory_A2_replication.csv", index=False)
        pd.DataFrame(agr).to_csv(OUT / "exploratory_A2_agreement.csv", index=False)
        print(pd.DataFrame(rep).drop(columns=["n_stim_by_condition"]).to_string(index=False))
        print(pd.DataFrame(agr).to_string(index=False))


CONDITIONS_ORDER = ["sugar", "water", "sugar+bitter", "sugar+ir94e", "jo_all", "jo_ce", "jo_f"]


def type_superclass() -> pd.Series:
    """Canonical type -> most common superclass among its FlyWire neurons (Amendment 1)."""
    n = pd.read_parquet(ROOT / "data/std/flywire/neurons.parquet").merge(
        pd.read_parquet(ROOT / "data/std/flywire/canonical_types.parquet"), on="id")
    return n.dropna(subset=["canonical_type"]).groupby("canonical_type")["superclass"].agg(
        lambda v: v.astype(str).value_counts().index[0])


def label_perm_null(fw_df, fw_runs, fw_name, ot_df, ot_runs, ot_name, cond, sc, n_perm=1000, seed=0,
                    return_samples=False):
    """Amendment 1, null (a). Permute the other dataset's type-mean rates among the types of the
    evaluation set E (F5) that share a superclass; recompute Spearman and top-20 overlap."""
    x, y = type_means(fw_df, cond), type_means(ot_df, cond)
    excl = set(fw_runs[f"{fw_name}|{cond}"]["stim_types"]) | set(ot_runs[f"{ot_name}|{cond}"]["stim_types"])
    common = [t for t in x.index.intersection(y.index)
              if t not in excl and not (cond in GROOM and str(t).startswith("JO"))]
    x, y = x.reindex(common), y.reindex(common)
    act = (x > ACTIVE) | (y > ACTIVE)
    xe, ye = x[act], y[act]
    tx = set(xe[xe > ACTIVE].sort_values(ascending=False).index[:K])

    def metrics(yv: pd.Series):
        rho = spearmanr(xe.to_numpy(), yv.reindex(xe.index).to_numpy()).statistic if len(xe) > 2 else np.nan
        ty = set(yv[yv > ACTIVE].sort_values(ascending=False).index[:K])
        return rho, (len(tx & ty) / len(tx) if tx else np.nan)

    obs_rho, obs_top = metrics(ye)
    groups = pd.Series(sc.reindex(ye.index).fillna("unknown").to_numpy(), index=ye.index)
    rng = np.random.default_rng(seed)
    vals = ye.to_numpy().copy()
    gidx = [np.flatnonzero((groups == g).to_numpy()) for g in groups.unique()]
    nr, nt = np.empty(n_perm), np.empty(n_perm)
    for i in range(n_perm):
        v = vals.copy()
        for ix in gidx:
            v[ix] = vals[rng.permutation(ix)]
        nr[i], nt[i] = metrics(pd.Series(v, index=ye.index))
    ok = lambda a: a[~np.isnan(a)]  # noqa: E731
    if return_samples:
        return obs_rho, obs_top, nr, nt
    return dict(n_eval_types=int(len(xe)), n_superclasses=len(gidx),
                observed_rho=round(float(obs_rho), 4), null_rho_mean=round(float(np.nanmean(nr)), 4),
                null_rho_p95=round(float(np.nanpercentile(nr, 95)), 4) if len(ok(nr)) else np.nan,
                p_rho=round((1 + (ok(nr) >= obs_rho).sum()) / (1 + len(ok(nr))), 4) if obs_rho == obs_rho else np.nan,
                observed_top20=obs_top, null_top20_mean=round(float(np.nanmean(nt)), 3),
                p_top20=round((1 + (ok(nt) >= obs_top).sum()) / (1 + len(ok(nt))), 4) if obs_top == obs_top else np.nan)


if __name__ == "__main__":
    sys.exit(main())
