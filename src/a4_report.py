"""Amendment 4 report: compare the re-calibrated input_fraction variants with the first sweep.

Pre-specified in notes/calibration.md, Amendment 4 (A4.2, "Analysis"). Descriptive only (one simulation seed per
variant; no test). Reads
  results/sweep/summary_replication.csv, results/sweep/summary_agreement.csv          (first sweep, committed)
  results/sweep_a4/summary_replication.csv, summary_agreement.csv, summary_calibration.csv
  results/sweep_a4/summary_count_verification.csv                                      (if the count check ran)
Writes
  results/sweep_a4/a4_vs_first_sweep_replication.csv   one row per variant x dataset x prediction
  results/sweep_a4/a4_report.json                      the pre-specified summaries
  results/figures/fig7_sweep_a4.png                    passes / testable variants, first sweep vs A4
Usage: python src/a4_report.py [--out results/sweep_a4]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIRST = ROOT / "results/sweep"
DS = ["flywire", "banc", "male_cns"]
NAME = {"flywire": "FlyWire v783", "banc": "BANC v888", "male_cns": "male CNS v1.0"}
PREDS = ["P1", "P2", "P3", "P4", "P5", "P6", "P7"]
INK, INK2, NT_BG = "#191919", "#666666", "#eeeeee"


def norm_of(v: pd.Series) -> np.ndarray:
    return np.where(v.str.startswith("input_fraction"), "input_fraction", "count")


def pass_counts(r: pd.DataFrame) -> dict:
    out = {}
    for (ds, p), g in r.groupby(["dataset", "prediction"]):
        out[f"{ds} {p}"] = f"{int((g.result == 'pass').sum())}/{int((g.result != 'not testable').sum())}"
    return out


def rq3_direction(agr: pd.DataFrame) -> dict:
    w = agr.pivot_table(index=["variant", "condition"], columns="pair", values="spearman")
    if not {"flywire-banc", "flywire-male_cns"} <= set(w.columns):
        return {}
    w = w.dropna()
    return {c: f"{int((g['flywire-male_cns'] > g['flywire-banc']).sum())}/{len(g)}"
            for c, g in w.groupby(level="condition")}


def figure(first: pd.DataFrame, a4: pd.DataFrame, path: Path) -> None:
    blues = matplotlib.colors.LinearSegmentedColormap.from_list(
        "seqblue", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
    cols = []
    for ds in DS:
        cols += [(ds, first[(first.dataset == ds) & (first.norm == "count")], "count\n(first sweep)"),
                 (ds, first[(first.dataset == ds) & (first.norm == "input_fraction")], "input fraction\nfirst sweep*"),
                 (ds, a4[a4.dataset == ds], "input fraction\nAmendment 4")]
    fig, ax = plt.subplots(figsize=(10.5, 4.9))
    gap = 0.35
    desc = first.drop_duplicates("prediction").set_index("prediction")["description"]
    for j, (ds, g, lab) in enumerate(cols):
        x = j + gap * (j // 3)
        for i, p in enumerate(PREDS):
            h = g[g.prediction == p]
            n_test, n_pass = int((h.result != "not testable").sum()), int((h.result == "pass").sum())
            if n_test == 0:
                ax.add_patch(plt.Rectangle((x + 0.03, i + 0.03), 0.94, 0.94, color=NT_BG, lw=0))
                ax.text(x + 0.5, i + 0.5, "not\ntestable" if len(h) else "no data", ha="center", va="center",
                        fontsize=6.5, color=INK2)
                continue
            frac = n_pass / n_test
            ax.add_patch(plt.Rectangle((x + 0.03, i + 0.03), 0.94, 0.94, color=blues(frac), lw=0))
            ax.text(x + 0.5, i + 0.5, f"{n_pass}/{n_test}", ha="center", va="center", fontsize=8,
                    color="white" if frac > 0.55 else INK)
        ax.text(x + 0.5, -0.12, lab, ha="center", va="bottom", fontsize=7, color=INK)
        if j % 3 == 0:
            ax.text(x + 1.5, -0.85, NAME[ds], ha="center", va="bottom", fontsize=9, color=INK, weight="bold")
    ax.set_xlim(0, len(cols) + gap * 2)
    ax.set_ylim(len(PREDS), -1.15)
    ax.set_yticks([i + 0.5 for i in range(len(PREDS))])
    ax.set_yticklabels([f"{p}  {desc.get(p, '')}" for p in PREDS], fontsize=8, color=INK)
    ax.set_xticks([])
    for sp_ in ax.spines.values():
        sp_.set_visible(False)
    ax.tick_params(length=0)
    fig.suptitle("Amendment 4: T4.1 sweep, passes / testable variants (12 per column; one simulation seed each).\n"
                 "*first-sweep input-fraction variants: rule-D calibration missed its target in most of them "
                 "(see notes/calibration.md, Amendment 4).\nDarker blue = larger pass fraction; gray = never testable",
                 fontsize=8.5, x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "results/sweep_a4")
    ap.add_argument("--fig", type=Path, default=ROOT / "results/figures/fig7_sweep_a4.png")
    a = ap.parse_args()
    out = a.out if a.out.is_absolute() else ROOT / a.out
    a.fig = a.fig if a.fig.is_absolute() else ROOT / a.fig
    first = pd.read_csv(FIRST / "summary_replication.csv").rename(columns={"scales": "variant"})
    first["norm"] = norm_of(first.variant)
    rep = {"status": "Amendment 4 (pre-specified 2026-12-15, before the re-run); descriptive, one seed per variant"}
    p = out / "summary_replication.csv"
    if p.exists():
        a4 = pd.read_csv(p).rename(columns={"scales": "variant"})
        a4["norm"] = norm_of(a4.variant)
        a4 = a4[a4.norm == "input_fraction"]
        m = first[first.norm == "input_fraction"].merge(a4, on=["variant", "dataset", "prediction"], how="outer",
                                                        suffixes=("_first", "_a4"))
        m[["variant", "dataset", "prediction", "value_first", "result_first", "value_a4", "result_a4"]].to_csv(
            out / "a4_vs_first_sweep_replication.csv", index=False)
        rep["(1) input_fraction passes, first sweep"] = pass_counts(first[first.norm == "input_fraction"])
        rep["(1) input_fraction passes, Amendment 4"] = pass_counts(a4)
        rep["(1) count passes, first sweep (unchanged)"] = pass_counts(first[first.norm == "count"])
        rep["(1) n input_fraction variants finished"] = int(a4.variant.nunique())
        rep["(2) predictions whose input_fraction verdict changed (variant x dataset)"] = int(
            (m.result_first != m.result_a4).sum())
        figure(first, a4, a.fig)
        rep["figure"] = str(a.fig.relative_to(ROOT))
    c = out / "summary_calibration.csv"
    if c.exists():
        cal = pd.read_csv(c)
        cal = cal[norm_of(cal.variant) == "input_fraction"]
        rep["(3) calibration rule used (variant x dataset)"] = cal.groupby(["dataset", "rule"]).size().astype(
            int).unstack(fill_value=0).to_dict("index")
        rep["(3) rule-D valid (variant x dataset)"] = {ds: f"{int(g.d_valid.sum())}/{len(g)}"
                                                      for ds, g in cal.groupby("dataset")}
        rep["(3) flagged (rule A)"] = cal[cal.rule == "A"][["variant", "dataset"]].values.tolist()
    ag = out / "summary_agreement.csv"
    if ag.exists():
        g1 = pd.read_csv(FIRST / "summary_agreement.csv")
        g2 = pd.read_csv(ag)
        rep["(4) male CNS agrees more than BANC (rho), input_fraction, first sweep"] = rq3_direction(
            g1[norm_of(g1.variant) == "input_fraction"])
        rep["(4) male CNS agrees more than BANC (rho), input_fraction, Amendment 4"] = rq3_direction(
            g2[norm_of(g2.variant) == "input_fraction"])
    v = out / "summary_count_verification.csv"
    if v.exists():
        ver = pd.read_csv(v)
        rep["(5) count variants: first-sweep scale passes the A4 rule-D checks"] = {
            ds: f"{int(g.verified.sum())}/{len(g)}" for ds, g in ver.groupby("dataset")}
        rep["(5) count variants not verified"] = ver[~ver.verified][["variant", "dataset"]].values.tolist()
        rep["(5) R1 at the first-sweep scale reproduced exactly"] = f"{int(ver.reproduced_exactly.sum())}/{len(ver)}"
        rep["(5) max |R1 now - R1 first sweep| / R1 first sweep"] = round(float(
            (np.abs(ver.r1_now - ver.r1_first_sweep) / ver.r1_first_sweep).max()), 4)
    (out / "a4_report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
