"""T4.4 figures (results/figures/). Every figure says whether it shows FROZEN or EXPLORATORY results.

Colours are colour-blind-safe. The three datasets use a validated categorical palette:
blue #257de0 (FlyWire), orange #f47230 (BANC), aqua #00b894 (male CNS); all pairs pass the
CVD and normal-vision checks. Those colours are below 3:1 contrast on white, so every
coloured mark also carries a direct text label. Pass/fail is always written as a word in
the cell, so colour is never the only cue.

Figures
1. fig1_replication_matrix.png: prediction x connectome; pass/fail/not testable plus the readout rate.
   Frozen primary columns on the left; exploratory (Amendment 2) columns on the right, separated.
2. fig2_agreement_vs_null_a.png: per condition, the null-(a) distribution of Spearman rho
   (1000 type-label permutations), drawn as a 5-95% bar with the median marked, and the observed rho.
   Frozen primary scales, FlyWire exact lists.
3. fig3_mn9_vs_scale.png: mean MN9 rate (sugar 100 Hz, water 160 Hz) and the fraction of active
   neurons vs weight scale, one column per dataset, with the frozen scale and the R1 runaway onset marked.
   EXPLORATORY scan, 10 trials.
4. fig4_banc_grn_completeness.png: BANC labellar GRNs left vs right, output synapses per neuron and
   cable length per type, with FlyWire's output for reference.
5. fig5_screen_rq3.png: T4.3 screen. Left: per-type rho FW-BANC vs FW-male CNS (paired; identity line) with the
   pre-specified Wilcoxon result. Right (EXPLORATORY): the paired difference split by FlyWire cell class
   (needs results/exploratory/screen_type_features.csv from src/explore_posthoc.py).
6. fig6_sweep.png: T4.1 sweep. Passes / testable variants per prediction x dataset over the 24 variants,
   also split by normalisation.

Git-ignored inputs (per-neuron rate files, connectome files) may be absent. fig2 and fig4 are then redrawn from
the summary CSVs saved next to them (fig2_data.csv, fig4_data.csv) by the last full run.

Usage: python src/make_figures.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t32_evaluate import label_perm_null, load, type_superclass  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "results/figures"
X = ROOT / "results/xconn"
COL = {"flywire": "#257de0", "banc": "#f47230", "male_cns": "#00b894"}
NAME = {"flywire": "FlyWire v783", "banc": "BANC v888", "male_cns": "male CNS v1.0"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
PASS_BG, FAIL_BG, NT_BG = "#cce3fd", "#fcd9c6", "#eeeeee"  # blue tint / orange tint / gray
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False})


def fig1():
    rep = pd.read_csv(X / "replication_table.csv")
    prim = rep[rep.scales.str.startswith("primary")]
    cols = [("flywire", "FlyWire\nexact lists"), ("flywire_lfl", "FlyWire\nlike-for-like"),
            ("banc", "BANC\n(left GRNs)"), ("male_cns", "male CNS")]
    data = {c: prim[prim.dataset == c].set_index("prediction") for c, _ in cols}
    ex = X / "exploratory_A2_replication.csv"
    if ex.exists():
        e = pd.read_csv(ex)
        for lab, short in [("A2.2 BANC right-side stimuli x0.751", "BANC\nright side"),
                           ("A2.2 BANC both-side stimuli x0.751", "BANC\nboth sides"),
                           ("A2.1 male CNS x0.65", "male CNS\nx0.65"), ("A2.1 male CNS x0.70", "male CNS\nx0.70")]:
            d = e[e.scales == f"EXPLORATORY {lab}"]
            if len(d):
                cols.append((lab, short))
                data[lab] = d.set_index("prediction")
    preds = ["P1", "P2", "P3", "P4", "P5", "P6", "P7"]
    desc = prim[prim.dataset == "flywire"].set_index("prediction")["description"]
    fig, ax = plt.subplots(figsize=(1.25 * len(cols) + 3.2, 4.6))
    gap = 0.5
    xs = [i + (gap if i >= 4 else 0) for i in range(len(cols))]
    for j, (c, lab) in enumerate(cols):
        for i, p in enumerate(preds):
            r = data[c].loc[p] if p in data[c].index else None
            res = "n/a" if r is None else r["result"]
            bg = PASS_BG if res == "pass" else FAIL_BG if res == "fail" else NT_BG
            ax.add_patch(plt.Rectangle((xs[j] + 0.03, i + 0.03), 0.94, 0.94, color=bg, lw=0))
            val = "" if r is None else str(r["value"])
            try:
                val = f"{float(val):.1f} Hz"
            except ValueError:
                val = f"{val} Hz" if val else ""
            word = {"pass": "pass", "fail": "FAIL", "not testable": "not testable"}.get(res, res)
            ax.text(xs[j] + 0.5, i + 0.42, word, ha="center", va="center", color=INK,
                    fontsize=8.5, weight="bold" if res == "fail" else "normal")
            ax.text(xs[j] + 0.5, i + 0.72, val, ha="center", va="center", color=INK2, fontsize=7)
        ax.text(xs[j] + 0.5, -0.15, lab, ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xlim(0, xs[-1] + 1)
    ax.set_ylim(len(preds), -1.0)
    ax.set_yticks([i + 0.5 for i in range(len(preds))])
    ax.set_yticklabels([f"{p}  {desc.get(p, '')}" for p in preds], fontsize=8, color=INK)
    ax.set_xticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    ax.text(2.0, -0.95, "FROZEN primary (FlyWire x1, BANC x0.751, male CNS x0.478; 30 trials)", ha="center",
            fontsize=8.5, color=INK, weight="bold")
    if len(cols) > 4:
        ax.text((xs[4] + xs[-1] + 1) / 2, -0.95, "EXPLORATORY, post-freeze (Amendment 2; 30 trials)", ha="center",
                fontsize=8.5, color=INK, weight="bold")
        ax.axvline(xs[4] - gap / 2, color=INK2, lw=1, ls=(0, (2, 2)))
    fig.suptitle("Replication of Shiu et al. (2024) predictions per connectome.\nEach cell: result (word) and mean "
                 "readout rate; P3/P4 show MN9 under sugar + inhibitor", fontsize=9, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "fig1_replication_matrix.png", dpi=200)
    plt.close(fig)


def fig2():
    conds = ["sugar", "water", "sugar+bitter", "sugar+ir94e", "jo_all", "jo_ce", "jo_f"]
    rates = X / "t32/primary_n30/rates_flywire.parquet"
    saved = None
    if not rates.exists():
        # The per-neuron rate files are git-ignored and may be absent. Then the figure is redrawn from the
        # null-(a) summary that the last full run saved (fig2_data.csv); the numbers are the same.
        saved = pd.read_csv(FIG / "fig2_data.csv").set_index(["pair", "condition"])
        print("fig2: rate files absent; redrawing from fig2_data.csv", flush=True)
    else:
        prim = load("primary_n30")
        fw = pd.read_parquet(rates)
        sc = type_superclass()
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    rows = []
    for ax, other in zip(axes, ["banc", "male_cns"]):
        if saved is None:
            od = pd.read_parquet(X / f"t32/primary_n30/rates_{other}.parquet")
        for i, c in enumerate(conds):
            if saved is None:
                o_rho, _, nr, _ = label_perm_null(fw, prim, "flywire", od, prim, other, c, sc, return_samples=True)
                q5, q50, q95 = np.nanpercentile(nr, [5, 50, 95])
                p = (1 + (nr[~np.isnan(nr)] >= o_rho).sum()) / (1 + (~np.isnan(nr)).sum())
            else:
                r = saved.loc[(other, c)]
                o_rho, q5, q50, q95, p = r.observed, r.null_q5, r.null_q50, r.null_q95, r.p
            rows.append(dict(pair=other, condition=c, observed=o_rho, null_q5=q5, null_q50=q50, null_q95=q95, p=p))
            ax.plot([i, i], [q5, q95], color="#9c9c9c", lw=6, solid_capstyle="butt")
            ax.plot([i - 0.18, i + 0.18], [q50, q50], color=INK2, lw=1.5)
            ax.plot(i, o_rho, "o", ms=8, color=COL[other], mec="white", mew=2, zorder=3)
            ax.text(i + 0.22, o_rho, f"{o_rho:.2f}\np={p:.3f}", fontsize=7, color=INK, va="center")
        ax.axhline(0, color=GRID, lw=1, zorder=0)
        ax.set_xticks(range(len(conds)))
        ax.set_xticklabels(conds, rotation=30, ha="right")
        ax.set_title(f"FlyWire vs {NAME[other]}", fontsize=9, color=INK, loc="left")
        ax.set_xlim(-0.5, len(conds) - 0.2)
    axes[0].set_ylabel("Spearman rho of type-mean rates")
    fig.suptitle("FROZEN primary scales: observed agreement (dot, labelled) vs null (a): 1000 type-label permutations "
                 "within superclass (gray bar = 5-95%, tick = median)", fontsize=9, x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig2_agreement_vs_null_a.png", dpi=200)
    plt.close(fig)
    if saved is None:
        pd.DataFrame(rows).to_csv(FIG / "fig2_data.csv", index=False)


def fig3():
    d = pd.read_csv(X / "diagnosis/scale_scan.csv")
    f = X / "diagnosis/scale_scan_flywire.csv"
    if f.exists():
        d = pd.concat([pd.read_csv(f), d])
    sc = pd.read_csv(ROOT / "results/calibration/scales.csv")
    r1 = sc[sc.reference == "ORN_DM6_VA1v"].set_index("dataset")
    frozen = {"flywire": 1.0, "banc": 0.751, "male_cns": 0.478}
    dss = [x for x in ["flywire", "banc", "male_cns"] if x in set(d.dataset)]
    fig, axes = plt.subplots(2, len(dss), figsize=(3.4 * len(dss), 5.2), sharex="col")
    axes = np.atleast_2d(axes).reshape(2, len(dss))
    for j, ds in enumerate(dss):
        g = d[d.dataset == ds]
        for cond, ls, mk in (("sugar", "-", "o"), ("water", (0, (3, 2)), "s")):
            h = g[g.condition == cond].sort_values("scale")
            axes[0, j].plot(h.scale, h.mn9_mean, ls=ls, marker=mk, ms=4.5, lw=2, color=COL[ds])
            axes[0, j].text(h.scale.iloc[-1], h.mn9_mean.iloc[-1], f" {cond}", fontsize=7.5, color=INK, va="center")
            axes[1, j].plot(h.scale, 100 * h.frac_active, ls=ls, marker=mk, ms=4.5, lw=2, color=COL[ds])
        for row in (0, 1):
            ax = axes[row, j]
            ax.set_xscale("log")
            ax.axvline(frozen[ds], color=INK, lw=1)
            s_star = r1.loc[ds, "s_star_runaway"]
            ax.axvline(s_star, color=INK2, lw=1, ls=(0, (1, 2)))
            ax.grid(axis="y", color=GRID, lw=0.8)
        top = axes[0, j].get_ylim()[1]
        axes[0, j].text(frozen[ds], top, " frozen", fontsize=7, color=INK, va="top")
        axes[0, j].text(s_star, top * 0.85, " R1 runaway\n onset", fontsize=7, color=INK2, va="top")
        axes[1, j].axhline(5, color="#9c9c9c", lw=0.8)
        axes[1, j].text(axes[1, j].get_xlim()[0], 5, " 5% line", fontsize=7, color=INK2, va="bottom")
        axes[0, j].set_title(NAME[ds], fontsize=9, color=INK, loc="left")
        axes[1, j].set_xlabel("weight scale s (x 0.275 mV per synapse)")
        ticks = [v for v in sorted(set(g.scale)) if v not in (0.5, 0.55)]
        axes[1, j].set_xticks(ticks)
        axes[1, j].set_xticklabels([f"{v:g}" for v in ticks], rotation=45, fontsize=7)
        axes[1, j].minorticks_off()
    axes[0, 0].set_ylabel("MN9 mean rate (Hz)")
    axes[1, 0].set_ylabel("non-stimulated neurons\nactive (> 1 Hz), %")
    fig.suptitle("EXPLORATORY scale scan, 10 trials (sugar 100 Hz solid, water 160 Hz dashed).\nSolid vertical line = "
                 "frozen scale; dotted = runaway onset under the R1 reference stimulus", fontsize=9, x=0.01, ha="left",
                 color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig3_mn9_vs_scale.png", dpi=200)
    plt.close(fig)


def fig4():
    types = ["LB3a", "LB3b", "LB3c", "LB3d", "LB4b", "LB1a", "LB1b", "LB1c", "LB1d", "LB1e"]
    need = [ROOT / "data/raw/banc/banc_888_meta.feather"] + [ROOT / f"data/std/{d}/{f}.parquet" for d in
                                                              ("flywire", "banc") for f in ("neurons", "edges", "canonical_types")]
    if all(p.exists() for p in need):
        b, f = fig4_data(types)
    else:
        # connectome files are git-ignored; redraw from the per-type summary saved by the last full run
        print("fig4: connectome files absent; redrawing from fig4_data.csv", flush=True)
        d = pd.read_csv(FIG / "fig4_data.csv", index_col=[0, 1, 2])
        b, f = d.loc["banc"], d.loc["flywire"][["out", "n"]]
    fig4_draw(types, b, f)


def fig4_data(types):
    meta = pd.read_feather(ROOT / "data/raw/banc/banc_888_meta.feather")
    meta["id"] = pd.to_numeric(meta["root_id"], errors="coerce").astype("Int64")
    meta = meta.drop_duplicates("id").set_index("id")
    res = {}
    for ds in ["flywire", "banc"]:
        neu = pd.read_parquet(ROOT / f"data/std/{ds}/neurons.parquet").merge(
            pd.read_parquet(ROOT / f"data/std/{ds}/canonical_types.parquet"), on="id")
        e = pd.read_parquet(ROOT / f"data/std/{ds}/edges.parquet", columns=["pre", "n_syn"])
        o = e.groupby("pre")["n_syn"].sum()
        del e
        g = neu[neu.canonical_type.isin(types)].copy()
        g["out"] = o.reindex(g.id).fillna(0).to_numpy()
        if ds == "banc":
            g["cable"] = pd.to_numeric(meta.reindex(g.id)["l2_cable_length_um"], errors="coerce").to_numpy()
            g["issue"] = meta.reindex(g.id)["status"].astype(str).str.contains("TRACING_ISSUE|UNROOTED").to_numpy()
        res[ds] = g
    b = res["banc"].groupby(["canonical_type", "side"]).agg(out=("out", "mean"), cable=("cable", "mean"),
                                                             issue=("issue", "mean"), n=("id", "size"))
    f = res["flywire"].groupby(["canonical_type", "side"]).agg(out=("out", "mean"), n=("id", "size"))
    pd.concat({"banc": b, "flywire": f}).to_csv(FIG / "fig4_data.csv")
    return b, f


def fig4_draw(types, b, f):
    x = np.arange(len(types))
    w = 0.38
    fig, axes = plt.subplots(2, 1, figsize=(9, 5.6), sharex=True)
    # BANC keeps its dataset colour (orange); sides differ by lightness AND hatching, plus the legend
    side_col = {"left": "#fbc4a6", "right": "#f47230"}
    side_hatch = {"left": "////", "right": None}
    for k, side in enumerate(["left", "right"]):
        off = (k - 0.5) * w
        vals = [b.loc[(t, side), "out"] if (t, side) in b.index else 0 for t in types]
        fwv = [f.loc[(t, side), "out"] if (t, side) in f.index else np.nan for t in types]
        axes[0].bar(x + off, vals, width=w - 0.04, color=side_col[side], hatch=side_hatch[side], edgecolor="white",
                    label=f"BANC {side}")
        axes[0].plot(x + off, fwv, "_", ms=12, mew=2, color=INK, label="FlyWire same side" if k == 0 else None)
        cab = [b.loc[(t, side), "cable"] if (t, side) in b.index else 0 for t in types]
        axes[1].bar(x + off, cab, width=w - 0.04, color=side_col[side], hatch=side_hatch[side], edgecolor="white",
                    label=f"BANC {side}")
        for xi, t in zip(x, types):
            if (t, side) in b.index:
                fr = b.loc[(t, side), "issue"]
                axes[1].text(xi + off, b.loc[(t, side), "cable"] + 8, f"{fr:.0%}", ha="center", fontsize=6.5,
                             color=INK2)
    axes[0].set_ylabel("output synapses\nper neuron")
    axes[1].set_ylabel("cable length (um)\n(label: % flagged\nTRACING_ISSUE/UNROOTED)")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(types)
    for ax in axes:
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    axes[0].legend(frameon=False, fontsize=8, ncol=3, loc="upper left")
    fig.suptitle("EXPLORATORY: BANC labellar GRNs, left vs right side (black tick = FlyWire mean for the same side "
                 "label).\nLeft-side GRNs are shorter, have fewer output synapses and more often carry tracing-issue flags",
                 fontsize=9, x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig4_banc_grn_completeness.png", dpi=200)
    plt.close(fig)


def fig5():
    """T4.3 screen, RQ3: per-type rho FW-BANC vs FW-male CNS, paired, with the pre-specified Wilcoxon test (A3.2 (ii))."""
    scr = ROOT / "results/screen"
    s = pd.read_csv(scr / "screen_agreement.csv")
    summ = json.loads((scr / "screen_summary.json").read_text())
    ev = s[(~s.no_response) & (~s.runaway) & s.spearman.notna()]
    w = ev.pivot(index="type", columns="pair", values="spearman").dropna()
    w.columns = ["banc", "male_cns"] if list(w.columns) == ["flywire-banc", "flywire-male_cns"] else w.columns
    d = w["banc"] - w["male_cns"]
    feat = ROOT / "results/exploratory/screen_type_features.csv"  # written by src/explore_posthoc.py
    mod = pd.read_csv(feat, index_col=0)["modality"] if feat.exists() else None
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.0), gridspec_kw=dict(width_ratios=[1, 1.15], wspace=0.45))
    ax = axes[0]
    ax.plot([-1, 1], [-1, 1], color=INK2, lw=1, ls=(0, (3, 2)), zorder=1)
    gen = None
    if feat.exists():
        gen = pd.read_csv(feat, index_col=0)["generic_state"].reindex(w.index).fillna(False).astype(bool)
    if gen is None:
        ax.scatter(w["banc"], w["male_cns"], s=22, color=COL["male_cns"], edgecolor="white", lw=0.8, zorder=3)
    else:
        ax.scatter(w.loc[~gen, "banc"], w.loc[~gen, "male_cns"], s=22, color=COL["male_cns"], edgecolor="white",
                   lw=0.8, zorder=3, label=f"specific response ({int((~gen).sum())} types)")
        ax.scatter(w.loc[gen, "banc"], w.loc[gen, "male_cns"], s=30, facecolor="none", edgecolor=INK, lw=0.9,
                   zorder=4, label=f"generic ~3.5%-active state ({int(gen.sum())} types;\nexploratory label, see "
                                   "notes/methods_explained.md)")
        ax.legend(loc="lower left", bbox_to_anchor=(0.0, 0.07), frameon=False, fontsize=6.5)
    ax.set_xlim(-1, 1)
    ax.set_ylim(-1, 1)
    ax.set_aspect("equal")
    ax.grid(color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Spearman rho, FlyWire vs BANC")
    ax.set_ylabel("Spearman rho, FlyWire vs male CNS")
    ax.text(-0.95, 0.93, "above the line:\nmale CNS agrees more", fontsize=7.5, color=INK, va="top")
    ax.text(0.95, -0.40, "below the line:\nBANC agrees more", fontsize=7.5, color=INK, ha="right", va="top")
    for t in d.abs().sort_values(ascending=False).index[:3]:
        ax.annotate(t, (w.loc[t, "banc"], w.loc[t, "male_cns"]), xytext=(4, -9), textcoords="offset points",
                    fontsize=7, color=INK2)
    n = summ["(ii) all evaluable types: n paired"]
    ax.set_title(f"PRE-SPECIFIED (Amendment 3, A3.2 ii): {n} types evaluable in both pairs;\n"
                 f"median rho(FW-BANC) - rho(FW-male CNS) = "
                 f"{summ['(ii) all evaluable types: median rho(FW-BANC) - rho(FW-maleCNS)']:+.3f}, Wilcoxon two-sided\n"
                 f"p = {summ['(ii) all evaluable types: Wilcoxon p (two-sided)']:.1e}; "
                 f"{(d < 0).sum()}/{len(d)} types above the line", fontsize=8, color=INK, loc="left")
    ax = axes[1]
    if mod is not None:
        m = mod.reindex(d.index).fillna("unknown")
        order = m.value_counts().index.tolist()
        rng = np.random.default_rng(0)
        for i, g in enumerate(order):
            v = d[m == g]
            ax.scatter(v.to_numpy(), i + rng.uniform(-0.18, 0.18, len(v)), s=16, color=COL["banc"], edgecolor="white",
                       lw=0.6, zorder=3)
            ax.plot([v.median()] * 2, [i - 0.3, i + 0.3], color=INK, lw=2, zorder=4)
            ax.text(1.02, i, f"n={len(v)}, median {v.median():+.2f}", fontsize=7, color=INK, va="center",
                    transform=ax.get_yaxis_transform())
        ax.set_yticks(range(len(order)))
        ax.set_yticklabels(order)
        ax.set_ylim(len(order) - 0.5, -0.5)
        ax.axvline(0, color=INK2, lw=1)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.set_xlabel("rho(FW-BANC) - rho(FW-male CNS) per type\n(left of 0: male CNS agrees more; tick = median)")
        ax.set_title("EXPLORATORY (post-hoc, 2026-12-15):\nthe same paired differences split by FlyWire cell class",
                     fontsize=8, color=INK, loc="left")
    else:
        ax.axis("off")
    fig.suptitle("T4.3 stimulation screen (127 matched sensory types, 100 Hz, 10 trials, frozen scales)",
                 fontsize=9, x=0.01, ha="left", color=INK)
    fig.subplots_adjust(left=0.08, right=0.86, top=0.80, bottom=0.14, wspace=0.45)
    fig.savefig(FIG / "fig5_screen_rq3.png", dpi=200)
    plt.close(fig)


def fig6():
    """T4.1 sweep: passes per prediction x dataset across the 24 variants (single seed per variant)."""
    r = pd.read_csv(ROOT / "results/sweep/summary_replication.csv")
    r["norm"] = np.where(r.scales.str.startswith("input_fraction"), "input_fraction", "count")
    preds = ["P1", "P2", "P3", "P4", "P5", "P6", "P7"]
    desc = r.drop_duplicates("prediction").set_index("prediction")["description"]
    cols = []
    for ds in ["flywire", "banc", "male_cns"]:
        for norm, lab in (("all", "all 24"), ("count", "count"), ("input_fraction", "input\nfraction")):
            cols.append((ds, norm, lab))
    blues = matplotlib.colors.LinearSegmentedColormap.from_list(
        "seqblue", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
    fig, ax = plt.subplots(figsize=(10.5, 4.9))
    gap = 0.35
    for j, (ds, norm, lab) in enumerate(cols):
        x = j + gap * (j // 3)
        g = r[r.dataset == ds] if norm == "all" else r[(r.dataset == ds) & (r.norm == norm)]
        for i, p in enumerate(preds):
            h = g[g.prediction == p]
            n_test = int((h.result != "not testable").sum())
            n_pass = int((h.result == "pass").sum())
            if n_test == 0:
                ax.add_patch(plt.Rectangle((x + 0.03, i + 0.03), 0.94, 0.94, color=NT_BG, lw=0))
                ax.text(x + 0.5, i + 0.5, f"not\ntestable", ha="center", va="center", fontsize=6.5, color=INK2)
                continue
            frac = n_pass / n_test
            ax.add_patch(plt.Rectangle((x + 0.03, i + 0.03), 0.94, 0.94, color=blues(frac), lw=0))
            txt = f"{n_pass}/{n_test}"
            ax.text(x + 0.5, i + 0.5, txt, ha="center", va="center", fontsize=8,
                    color="white" if frac > 0.55 else INK, weight="bold" if norm == "all" else "normal")
        ax.text(x + 0.5, -0.12, lab, ha="center", va="bottom", fontsize=7.5, color=INK)
        if norm == "all":
            ax.text(x + 1.5, -0.75, NAME[ds], ha="center", va="bottom", fontsize=9, color=INK, weight="bold")
    ax.set_xlim(0, len(cols) + gap * 2)
    ax.set_ylim(len(preds), -1.05)
    ax.set_yticks([i + 0.5 for i in range(len(preds))])
    ax.set_yticklabels([f"{p}  {desc.get(p, '')}" for p in preds], fontsize=8, color=INK)
    ax.set_xticks([])
    for sp_ in ax.spines.values():
        sp_.set_visible(False)
    ax.tick_params(length=0)
    fig.suptitle("T4.1 robustness sweep: passes / testable variants per prediction. 24 variants = normalisation "
                 "{count, input fraction}\nx synapse threshold {1, 3, 5} x edge noise {none, 3 Poisson draws}, each "
                 "re-calibrated with rule D; ONE simulation seed per variant, 30 trials.\nDarker blue = larger pass "
                 "fraction; gray = never testable (P3/P4 need sugar-evoked MN9; P7 needs P6 to pass)",
                 fontsize=8.5, x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig6_sweep.png", dpi=200)
    plt.close(fig)


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    for fn in (fig1, fig2, fig3, fig4, fig5, fig6):
        fn()
        print("done", fn.__name__, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
