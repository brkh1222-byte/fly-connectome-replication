"""EXPLORATORY, post-hoc analyses (2026-12-15). No new simulations; minutes of CPU.

Everything here was chosen AFTER seeing the results (plan_changes item 39). It is hypothesis-generating only and
must never be reported as a pre-specified test. The frozen plan (notes/calibration.md) is not touched.

Questions
E1. Does the per-type screen agreement (T4.3, Spearman rho vs FlyWire) depend on
      - how well the stimulated type is matched (neuron-count ratio other/FlyWire),
      - how many neurons the type has,
      - how many types respond (size of the evaluation set),
      - the sensory modality (FlyWire cell_class)?
E2. Is the screen's RQ3 result (rho(FW-BANC) < rho(FW-male CNS)) still there after allowing for those factors?
      - subsets (well-matched types only; one modality left out at a time),
      - a linear model of the paired difference with a bootstrap CI for its adjusted mean (intercept).
E3. Is the difference driven by BANC's left-side reconstruction gap (plan_changes item 29)?
      The screen stimulated BOTH sides of every type, so stimulated left vs right types cannot be compared
      directly. Instead we measure, per screened type, how much weaker BANC's left neurons are than its right
      neurons (output synapses, cable length, tracing-issue flags; from the BANC metadata) and ask whether types
      with a bigger left deficit have lower FW-BANC agreement.
E4. Sweep (T4.1): across the 24 variants, how often is rho(FW-male CNS) > rho(FW-BANC) per frozen condition?

Inputs
  committed: results/screen/screen_agreement.csv, results/sweep/summary_agreement.csv
  raw data (git-ignored; read only): FlyWire Supplemental_file1_neuron_annotations.tsv (Schlegel et al. 2024),
  BANC banc_888_meta.feather, male CNS body-annotations-male-cns-v1.0-minconf-0.5.feather. Without them, only
  the parts that need no raw data run (E1 without modality, E2 without the modality subsets, E4).
Outputs: results/exploratory/*.csv and results/exploratory/summary.json

Usage:
  python src/explore_posthoc.py [--fw_ann PATH] [--banc_meta PATH] [--mcns_ann PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr, wilcoxon

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/exploratory"
RAW = ROOT / "data/raw"
PAIRS = {"banc": "flywire-banc", "male_cns": "flywire-male_cns"}
FLAG = "TRACING_ISSUE|UNROOTED"
SEED = 0


def first_existing(*paths):
    for p in paths:
        if p and Path(p).exists():
            return Path(p)
    return None


# ----------------------------------------------------------------------------- per-type table
def screen_table() -> pd.DataFrame:
    s = pd.read_csv(ROOT / "results/screen/screen_agreement.csv")
    # same evaluability rule as src/screen.py: not runaway, response in both, rho defined
    s["evaluable"] = ~s.no_response & ~s.runaway & s.spearman.notna()
    w = s.pivot(index="type", columns="pair",
                values=["spearman", "n_eval_types", "n_stim_other", "frac_active_other", "p_rho", "evaluable"])
    t = pd.DataFrame({
        "rho_banc": w[("spearman", PAIRS["banc"])], "rho_mcns": w[("spearman", PAIRS["male_cns"])],
        "eval_banc": w[("evaluable", PAIRS["banc"])].astype(bool),
        "eval_mcns": w[("evaluable", PAIRS["male_cns"])].astype(bool),
        "p_banc": w[("p_rho", PAIRS["banc"])], "p_mcns": w[("p_rho", PAIRS["male_cns"])],
        "neval_banc": w[("n_eval_types", PAIRS["banc"])], "neval_mcns": w[("n_eval_types", PAIRS["male_cns"])],
        "n_banc": w[("n_stim_other", PAIRS["banc"])], "n_mcns": w[("n_stim_other", PAIRS["male_cns"])],
        "fa_banc": w[("frac_active_other", PAIRS["banc"])], "fa_mcns": w[("frac_active_other", PAIRS["male_cns"])],
    })
    for c in t.columns:
        if not c.startswith("eval_"):
            t[c] = pd.to_numeric(t[c])
    fw = s.drop_duplicates("type").set_index("type")
    t["n_fw"] = fw["n_stim_fw"]
    t["fa_fw"] = fw["frac_active_fw"]
    t["calibration_type"] = fw["calibration_type"]
    # match-quality proxy: absolute log2 ratio of neuron counts (0 = same count as FlyWire)
    t["mis_banc"] = np.abs(np.log2(t.n_banc / t.n_fw))
    t["mis_mcns"] = np.abs(np.log2(t.n_mcns / t.n_fw))
    t["delta"] = t.rho_banc - t.rho_mcns
    # "generic state": in FlyWire >= 2% of non-stimulated neurons are active. The FlyWire active fraction is
    # bimodal in the screen (every type is either < 0.6% or >= 3.2%, except R1-6 at 1.8%), and the high mode is the
    # level that rule D calibrates every dataset to (R1 reference: 5,024 neurons, about 3.6%). These types all give
    # nearly the same downstream pattern, so they are not independent observations.
    t["generic_state"] = t.fa_fw >= 0.02
    t["paired"] = t.eval_banc & t.eval_mcns
    return t


def add_modality(t: pd.DataFrame, fw_ann: Path | None) -> pd.DataFrame:
    if fw_ann is None:
        t["modality"] = np.nan
        return t
    a = pd.read_csv(fw_ann, sep="\t", usecols=["cell_type", "cell_class", "side"], low_memory=False)
    a = a[a.cell_type.isin(t.index)]
    cc = a.groupby("cell_type")["cell_class"].agg(lambda x: x.mode().iat[0] if x.notna().any() else "unknown")
    cc = cc.replace({"hygrosensory": "thermo/hygro", "thermosensory": "thermo/hygro",
                     "unknown_sensory": "unknown"})
    t["modality"] = cc.reindex(t.index).fillna("unknown")
    t["fw_n_left"] = a[a.side == "left"].groupby("cell_type").size().reindex(t.index).fillna(0)
    t["fw_n_right"] = a[a.side == "right"].groupby("cell_type").size().reindex(t.index).fillna(0)
    return t


# ----------------------------------------------------------------------------- BANC canonical types (as match_types.py)
def banc_side_table(t: pd.DataFrame, banc_meta: Path | None, fw_ann: Path | None, mcns_ann: Path | None):
    """Per screened type: BANC left vs right neuron counts, mean output synapses, cable and flagged fraction.

    Neurons and canonical types follow src/standardise.py + src/match_types.py (proofread, not glia, brain-like
    region; canonical type = fafb_cell_type, then without 'auto:', then BANC cell_type, then via male CNS name).
    The neuron counts are checked against the screen's n_stim for BANC.
    """
    if banc_meta is None or fw_ann is None:
        return None
    fw_types = set(pd.read_csv(fw_ann, sep="\t", usecols=["cell_type"], low_memory=False).cell_type.dropna())
    m = pd.read_feather(banc_meta)
    m = m[(m["proofread"].astype(str).str.upper() == "TRUE")
          & ~m["super_class"].isin(["glia", "not_a_neuron", "trachea"])]
    reg = m["region"].map({"central_brain": "brain", "optic_lobe": "optic", "ventral_nerve_cord": "vnc"})
    reg = reg.where(~m["super_class"].isin(["ascending", "descending", "sensory_ascending"]), "neck")
    m = m[reg.isin(["brain", "optic", "neck"])].copy()
    tr = {}
    if mcns_ann is not None:
        mc = pd.read_feather(mcns_ann, columns=["type", "flywireType", "status"])
        mc = mc[mc.status == "Traced"].dropna(subset=["type", "flywireType"])
        g = mc.groupby("type")["flywireType"].agg(lambda s: set(s))
        tr = {k: next(iter(v)) for k, v in g.items() if len(v) == 1}
    fafb = m["fafb_cell_type"].astype("string")
    canon = pd.Series(pd.NA, index=m.index, dtype="string")
    for cand in (fafb, fafb.str.removeprefix("auto:"), m["cell_type"].astype("string"), fafb.map(tr).astype("string")):
        ok = canon.isna() & cand.isin(fw_types)
        canon[ok] = cand[ok]
    m["canon"] = canon
    m = m[m.canon.isin(t.index)]
    m["flag"] = m["status"].astype(str).str.contains(FLAG)
    m["side_n"] = m["side"].astype(str).str.lower()
    rows = []
    for ty, g in m.groupby("canon"):
        r = dict(type=ty, banc_n=len(g))
        for side in ("left", "right"):
            h = g[g.side_n == side]
            r[f"banc_n_{side}"] = len(h)
            r[f"banc_out_{side}"] = h.output_connections.mean() if len(h) else np.nan
            r[f"banc_cable_{side}"] = h.l2_cable_length_um.mean() if len(h) else np.nan
            r[f"banc_flag_{side}"] = h.flag.mean() if len(h) else np.nan
        rows.append(r)
    b = pd.DataFrame(rows).set_index("type").reindex(t.index)
    # left-deficit indices (negative = left weaker than right)
    b["lr_out"] = np.log2((b.banc_out_left + 1) / (b.banc_out_right + 1))
    b["lr_cable"] = np.log2(b.banc_cable_left / b.banc_cable_right)
    b["lr_flag"] = b.banc_flag_left - b.banc_flag_right
    b["count_check_ok"] = b.banc_n == t.n_banc
    return b


# ----------------------------------------------------------------------------- statistics helpers
def sp(x, y):
    ok = x.notna() & y.notna()
    if ok.sum() < 5:
        return dict(n=int(ok.sum()), spearman=np.nan, p=np.nan)
    r = spearmanr(x[ok], y[ok])
    return dict(n=int(ok.sum()), spearman=round(float(r.statistic), 3), p=float(r.pvalue))


def wil(d):
    d = d.dropna()
    if len(d) < 6:
        return dict(n=int(len(d)), median_delta=round(float(d.median()), 3) if len(d) else np.nan,
                    frac_mcns_higher=round(float((d < 0).mean()), 3) if len(d) else np.nan, wilcoxon_p=np.nan)
    return dict(n=int(len(d)), median_delta=round(float(d.median()), 3), frac_mcns_higher=round(float((d < 0).mean()), 3),
                wilcoxon_p=float(wilcoxon(d).pvalue))


def ols_intercept(df, ycol, xcols, n_boot=2000):
    """OLS y ~ 1 + x (x as given, NOT centred), so the intercept is the expected delta when every covariate is 0,
    i.e. for a type that is matched with the same neuron count in BANC and the male CNS and has evaluation sets
    of equal size. 95% CI by resampling types with replacement (percentile bootstrap)."""
    d = df[[ycol] + xcols].dropna()
    X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy() for c in xcols])
    y = d[ycol].to_numpy()
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    rng = np.random.default_rng(SEED)
    bs = np.empty((n_boot, X.shape[1]))
    for i in range(n_boot):
        ix = rng.integers(0, len(d), len(d))
        bs[i] = np.linalg.lstsq(X[ix], y[ix], rcond=None)[0]
    lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
    return [dict(term=n, coef=round(float(b), 4), ci_lo=round(float(l), 4), ci_hi=round(float(h), 4), n=len(d))
            for n, b, l, h in zip(["intercept"] + xcols, beta, lo, hi)]


# ----------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fw_ann", default=None)
    ap.add_argument("--banc_meta", default=None)
    ap.add_argument("--mcns_ann", default=None)
    a = ap.parse_args()
    fw_ann = first_existing(a.fw_ann, RAW / "flywire/Supplemental_file1_neuron_annotations.tsv")
    banc_meta = first_existing(a.banc_meta, RAW / "banc/banc_888_meta.feather")
    mcns_ann = first_existing(a.mcns_ann, RAW / "male_cns/body-annotations-male-cns-v1.0-minconf-0.5.feather")
    OUT.mkdir(parents=True, exist_ok=True)
    summ = {"status": "EXPLORATORY post-hoc (2026-12-15); hypothesis-generating only; not pre-specified",
            "raw_inputs_found": dict(fw_ann=fw_ann is not None, banc_meta=banc_meta is not None,
                                     mcns_ann=mcns_ann is not None)}

    t = add_modality(screen_table(), fw_ann)
    b = banc_side_table(t, banc_meta, fw_ann, mcns_ann)
    if b is not None:
        t = t.join(b)
        summ["E3 BANC count check: types whose rebuilt BANC count equals the screen's n_stim"] = \
            f"{int(b.count_check_ok.sum())}/{int(b.banc_n.notna().sum())}"
    t["log10_n_fw"] = np.log10(t.n_fw)
    t.to_csv(OUT / "screen_type_features.csv", float_format="%.5g")

    # check: the pre-specified Wilcoxon is reproduced from the same table
    pr = t[t.paired]
    summ["check: pre-specified (ii) reproduced"] = wil(pr.delta)
    # E2a: percentile-bootstrap 95% CI of the median paired difference (types resampled with replacement)
    rng = np.random.default_rng(SEED)
    for lab, dd in (("all paired types", pr.delta), ("without calibration types", pr[~pr.calibration_type].delta),
                    ("specific-response types only (not generic state)", pr[~pr.generic_state].delta)):
        v = dd.to_numpy()
        meds = np.median(v[rng.integers(0, len(v), (10000, len(v)))], axis=1)
        summ[f"E2a bootstrap 95% CI of median delta ({lab}; n={len(v)}; 10000 resamples)"] = \
            [round(float(x), 3) for x in np.percentile(meds, [2.5, 97.5])]

    # E1: correlates of per-type rho
    rows = []
    for other, lab in (("banc", "FW-BANC"), ("mcns", "FW-male CNS")):
        ev = t[t[f"eval_{other}"]]
        for f, desc in ((f"mis_{other}", "|log2 count ratio| (match quality; 0 = same count)"),
                        ("log10_n_fw", "log10 neurons in type (FlyWire)"),
                        (f"neval_{other}", "types in evaluation set"),
                        (f"fa_{other}", "fraction of neurons active (other dataset)")):
            rows.append(dict(analysis="E1", outcome=f"rho {lab}", feature=desc, **sp(ev[f], ev[f"rho_{other}"])))
    for f, desc in (("mis_diff", "|log2 ratio| BANC minus male CNS"), ("log10_n_fw", "log10 neurons in type (FlyWire)"),
                    ("neval_diff", "log2 eval-set size BANC / male CNS")):
        if f == "mis_diff":
            pr = pr.assign(mis_diff=pr.mis_banc - pr.mis_mcns)
        if f == "neval_diff":
            pr = pr.assign(neval_diff=np.log2(pr.neval_banc / pr.neval_mcns))
        rows.append(dict(analysis="E1", outcome="delta = rho(FW-BANC) - rho(FW-male CNS)", feature=desc,
                         **sp(pr[f], pr.delta)))
    if b is not None:
        ev = t[t.eval_banc]
        for f, desc in (("lr_out", "BANC log2 output synapses left/right"), ("lr_cable", "BANC log2 cable left/right"),
                        ("lr_flag", "BANC flagged fraction left minus right")):
            rows.append(dict(analysis="E3", outcome="rho FW-BANC", feature=desc, **sp(ev[f], ev.rho_banc)))
            rows.append(dict(analysis="E3", outcome="delta", feature=desc, **sp(pr[f], pr.delta)))
            rows.append(dict(analysis="E3", outcome="delta (specific-response types only)", feature=desc,
                             **sp(pr[~pr.generic_state][f], pr[~pr.generic_state].delta)))
    cor = pd.DataFrame(rows)
    cor.to_csv(OUT / "screen_correlates.csv", index=False, float_format="%.4g")

    # E1/E2 by modality
    if t.modality.notna().any():
        mrows = []
        for mod, g in t.groupby("modality"):
            gp = g[g.paired]
            mrows.append(dict(modality=mod, n_types=len(g), n_paired=len(gp),
                              median_rho_banc=round(float(g[g.eval_banc].rho_banc.median()), 3),
                              median_rho_mcns=round(float(g[g.eval_mcns].rho_mcns.median()), 3),
                              beat_null_a_banc=f"{int((g[g.eval_banc].p_banc < 0.05).sum())}/{int(g.eval_banc.sum())}",
                              beat_null_a_mcns=f"{int((g[g.eval_mcns].p_mcns < 0.05).sum())}/{int(g.eval_mcns.sum())}",
                              **{k: v for k, v in wil(gp.delta).items() if k != "n"}))
        pd.DataFrame(mrows).to_csv(OUT / "screen_by_modality.csv", index=False, float_format="%.4g")

    # E2: is the paired difference robust?
    sub = {"all paired types (pre-specified set)": pr,
           "well-matched in both (counts within x1.5 of FlyWire)": pr[(pr.mis_banc <= np.log2(1.5)) & (pr.mis_mcns <= np.log2(1.5))],
           "evaluation sets >= 20 types in both pairs": pr[(pr.neval_banc >= 20) & (pr.neval_mcns >= 20)],
           "generic-state types only (FlyWire >= 2% active)": pr[pr.generic_state],
           "specific-response types only (FlyWire < 2% active)": pr[~pr.generic_state],
           "generic-state types collapsed to ONE observation (their median) + specific types":
               pd.concat([pr[~pr.generic_state].delta, pd.Series([pr[pr.generic_state].delta.median()])]).to_frame("delta")}
    if t.modality.notna().any():
        for mod in sorted(pr.modality.unique()):
            sub[f"without {mod}"] = pr[pr.modality != mod]
    if b is not None:
        sym = (pr.lr_out.abs() <= np.log2(1.5)) & (pr.lr_flag.abs() <= 0.1)
        sub["BANC left/right balanced (output ratio within x1.5, flag diff <= 0.1)"] = pr[sym]
        sub["BANC left weaker (output ratio < 1/1.5 or flag diff > 0.1)"] = pr[~sym & pr.lr_out.notna()]
        spec = ~pr.generic_state
        sub["specific-response AND BANC left/right balanced"] = pr[sym & spec]
        sub["specific-response AND BANC left weaker"] = pr[~sym & pr.lr_out.notna() & spec]
    summ["E2 generic-state types: n paired, IQR of delta"] = [
        int(pr.generic_state.sum()), [round(float(x), 3) for x in pr[pr.generic_state].delta.quantile([0.25, 0.75])]]
    srows = [dict(subset=k, **wil(v.delta)) for k, v in sub.items()]
    pd.DataFrame(srows).to_csv(OUT / "screen_rq3_subsets.csv", index=False, float_format="%.4g")

    pr2 = pr.assign(mis_diff=pr.mis_banc - pr.mis_mcns, neval_diff=np.log2(pr.neval_banc / pr.neval_mcns))
    model = ols_intercept(pr2, "delta", ["mis_diff", "neval_diff"])
    if b is not None:
        model += [dict(r, term="(with lr_out) " + r["term"]) for r in
                  ols_intercept(pr2, "delta", ["mis_diff", "neval_diff", "lr_out"])]
    pd.DataFrame(model).to_csv(OUT / "screen_rq3_model.csv", index=False)

    # E4: sweep, per condition, how often male CNS agreement > BANC agreement
    sw = pd.read_csv(ROOT / "results/sweep/summary_agreement.csv")
    p = sw.pivot_table(index=["variant", "condition"], columns="pair", values="spearman").dropna()
    p["mcns_higher"] = p["flywire-male_cns"] > p["flywire-banc"]
    e4 = p.groupby("condition").agg(n_variants=("mcns_higher", "size"), mcns_higher=("mcns_higher", "sum"),
                                    median_rho_banc=("flywire-banc", "median"),
                                    median_rho_mcns=("flywire-male_cns", "median")).round(3)
    e4.loc["ALL"] = [int(e4.n_variants.sum()), int(e4.mcns_higher.sum()), round(float(p["flywire-banc"].median()), 3),
                     round(float(p["flywire-male_cns"].median()), 3)]
    e4.to_csv(OUT / "sweep_rq3_by_condition.csv")

    summ["files"] = sorted(x.name for x in OUT.glob("*.csv"))
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1, default=str))
    pd.set_option("display.width", 200)
    print(json.dumps(summ, indent=1, default=str))
    print(cor.to_string())
    if (OUT / "screen_by_modality.csv").exists():
        print(pd.read_csv(OUT / "screen_by_modality.csv").to_string())
    print(pd.DataFrame(srows).to_string())
    print(pd.DataFrame(model).to_string())
    print(e4.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
