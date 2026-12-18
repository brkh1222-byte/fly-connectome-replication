"""Write paper/results_macros.tex from the committed result files.

Usage (from the repository root or from paper/):
    python paper/fill_results.py

Every result number printed in paper/main.tex is a macro defined here (\\R...), read from a file
under results/ (or, for a few set-up facts, from notes/). Nothing is typed in by hand. The source of
each macro is written as a comment next to it in results_macros.tex.

Amendment 4 (A4; notes/calibration.md) is picked up automatically:
  * results/screen/a4_dependence_check.json   A4.3, post-hoc dependence-aware re-check of the screen
                                              Wilcoxon test (src/a4_dependence_check.py); read with
                                              its real nested keys ('T0 ...', 'main', 'T4 ...', ...)
  * results/sweep/a4_calibration_diagnosis.{json,csv}
                                              A4.1, diagnosis of the first sweep's calibration and
                                              A4.4, null (b) without unmatched shuffles
  * an "after Amendment 4: `<sha256>`" line in notes/plan_changes.md
  * results/sweep_a4/                         A4.2 re-run, written on the iMac by
                                              `src/sweep.py --calibration a4 --out results/sweep_a4`
                                              and src/a4_report.py (scripts/imac_a4_run.sh):
                                              summary_replication.csv, summary_calibration.csv,
                                              summary_agreement.csv, summary_count_verification.csv
Until results/sweep_a4/summary_replication.csv exists, the A4.2 macros render as
\\TBD{A4 pending: iMac run} (table cells: \\TBD{A4}).

Needs pandas. Re-run after any result file changes, then recompile: tectonic -X compile main.tex
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
from decimal import ROUND_HALF_UP, Decimal

PAPER = Path(__file__).resolve().parent
ROOT = PAPER.parent
RES = ROOT / "results"
X = RES / "xconn"
NOTES = ROOT / "notes"

macros: list[tuple[str, str, str]] = []  # (name, LaTeX body, source comment)
warnings: list[str] = []
TBD_A4 = r"\TBD{A4 pending}"


def put(name: str, body, src: str) -> None:
    assert re.fullmatch(r"[A-Za-z]+", name), name
    macros.append((name, str(body), src))


# ---------------------------------------------------------------- formatting helpers
def rnd(x, d: int) -> str:
    """Round half up on the decimal string (so 100.55 -> 100.6, as a reader would round it)."""
    q = Decimal(1).scaleb(-d)
    return str(Decimal(str(float(x))).quantize(q, rounding=ROUND_HALF_UP))


def num(x: float, d: int = 2) -> str:
    """Fixed decimals with a typographic minus sign."""
    s = rnd(x, d)
    if s.startswith("-"):
        s = "$-$" + s[1:]
    return s


def thou(x) -> str:
    return f"{int(round(float(x))):,}"


def sci(p: float, d: int = 1) -> str:
    m, e = f"{p:.{d}e}".split("e")
    return rf"${m}\times10^{{{int(e)}}}$"


def rng(a: float, b: float, d: int = 2) -> str:
    lo, hi = sorted([a, b])
    return f"{num(lo, d)}{' to ' if lo < 0 else '--'}{num(hi, d)}"


def pval(p: float) -> str:
    """p as in the draft: 3 decimals below 0.01, else 2 (0.001 floor kept)."""
    if p < 0.01:
        return f"{p:.3f}".rstrip("0") if p >= 0.001 else sci(p)
    return f"{p:.2f}" if round(p, 2) >= 0.01 else f"{p:.3f}"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def grab(pattern: str, text: str, src: str, group: int = 1) -> str:
    m = re.search(pattern, text, flags=re.S)
    if not m:
        raise SystemExit(f"pattern not found in {src}: {pattern}")
    return m.group(group)


DS = {"flywire": "Fw", "banc": "Banc", "male_cns": "Mcns"}
PW = {"P1": "Pone", "P2": "Ptwo", "P3": "Pthree", "P4": "Pfour", "P5": "Pfive", "P6": "Psix", "P7": "Pseven"}
CW = {"sugar": "Sugar", "water": "Water", "sugar+bitter": "Bitter", "sugar+ir94e": "Irnine",
      "jo_all": "JoAll", "jo_ce": "JoCe", "jo_f": "JoF"}
CONDS = list(CW)
PAIR = {"flywire-banc": "Banc", "flywire-male_cns": "Mcns"}

# ---------------------------------------------------------------- data set-up
ds = pd.read_csv(RES / "dataset_summary.csv").set_index("dataset")
src = "results/dataset_summary.csv"
put("NFwNeurons", thou(ds.loc["flywire", "n_neurons"]), src)
put("NFwEdges", thou(ds.loc["flywire", "n_edges"]), src)
put("NFwSyn", thou(ds.loc["flywire", "n_synapses"]), src)
put("NFwSynM", f"{ds.loc['flywire', 'n_synapses'] / 1e6:.2f}", src + " (millions)")
put("NBancNeurons", thou(ds.loc["banc", "n_neurons"]), src)
put("NMcnsNeurons", thou(ds.loc["male_cns", "n_neurons"]), src)

cal = read(NOTES / "calibration.md")
src = "notes/calibration.md, table 'Stimulus sizes'"
for d, lab in (("FlyWire", "Fw"), ("BANC", "Banc"), ("male CNS", "Mcns")):
    put(f"NBrainLike{lab}", grab(rf"\| {d} \| [\d,]+ \| [\d,]+ \| ([\d,]+) \|", cal, src), src)
put("NMcnsRawActive", grab(r"about ([\d,]+) male CNS neurons became active", cal, "notes/calibration.md"),
    "notes/calibration.md ('The problem')")

sc = pd.read_csv(RES / "calibration/scales.csv")
r1 = sc[sc.reference == "ORN_DM6_VA1v"].set_index("dataset")
r2 = sc[sc.reference == "random1pct"].set_index("dataset")
src = "results/calibration/scales.csv"
for d, lab in DS.items():
    put(f"MeanIn{lab}", thou(r1.loc[d, "mean_in_syn"]), src + " mean_in_syn")
put("RoneTarget", thou(r1.loc["flywire", "flywire_target_n_active"]), src)
put("ScaleBanc", f"{r1.loc['banc', 's_D_response_matching']:.3f}", src + " s_D (R1)")
put("ScaleMcns", f"{r1.loc['male_cns', 's_D_response_matching']:.3f}", src + " s_D (R1)")
put("RunawayBanc", f"{r1.loc['banc', 's_star_runaway']:.2f}", src + " s_star_runaway (R1)")
put("RunawayMcns", f"{r1.loc['male_cns', 's_star_runaway']:.2f}", src + " s_star_runaway (R1)")
put("RuleCBanc", f"{r1.loc['banc', 's_C_equal_distance']:.3f}", src)
put("RuleCMcns", f"{r1.loc['male_cns', 's_C_equal_distance']:.3f}", src)
put("RuleABanc", f"{r1.loc['banc', 's_A_input_matching']:.2f}", src)
dev = max(abs(r2.loc[d, "s_D_response_matching"] / r1.loc[d, "s_D_response_matching"] - 1) for d in ("banc", "male_cns"))
put("RtwoMaxDevPct", f"{100 * dev:.0f}", src + " max |s_D(R2)/s_D(R1) - 1| over BANC, male CNS")

tm = read(RES / "type_match_coverage.md")
src = "results/type_match_coverage.md"
put("CovBanc", f"{float(grab(r'\| banc \|[^\n]*\| ([\d.]+) \|\n', tm, src)):.2f}", src + " (brain+optic with type)")
put("CovMcns", f"{float(grab(r'\| male_cns \|[^\n]*\| ([\d.]+) \|\n', tm, src)):.2f}", src + " (brain+optic with type)")
grp = tm.split("Group-level")[1]
put("JoCeBanc", grab(r"\| JO-C/E \| [^|]+\| [^|]*\(total (\d+)\) \|", grp, src), src + " group-level table")
put("JoFBanc", grab(r"\| JO-F \| [^|]+\| [^|]*\(total (\d+)\) \|", grp, src), src + " group-level table")

pc = read(NOTES / "plan_changes.md")
put("SignAgreePct", grab(r"about ([\d.]+)% of neurons", pc, "notes/plan_changes.md item 7"), "notes/plan_changes.md item 7")
put("WaterLBthreec", grab(r"water list in \[1\] includes (\d+)|Shiu's water list contains (\d+)", read(PAPER / "notes.md"),
                          "paper/notes.md", 2), "paper/notes.md §0 (PC 16)")
for lab, pat in (("HashFrozen", r"at freeze: `([0-9a-f]{8})"), ("HashAone", r"after Amendment 1: `([0-9a-f]{8})"),
                 ("HashAtwo", r"after Amendment 2: `([0-9a-f]{8})"), ("HashAthree", r"after Amendment 3: `([0-9a-f]{8})")):
    put(lab, r"\texttt{" + grab(pat, pc, "notes/plan_changes.md") + r"\ldots}", "notes/plan_changes.md")
put("HashFrozenFull", r"\nolinkurl{" + grab(r"at freeze: `([0-9a-f]{64})`", pc, "notes/plan_changes.md") + "}",
    "notes/plan_changes.md item 20")
m = re.search(r"after Amendment 4[^`]*`([0-9a-f]{8})", pc)
put("HashAfour", r"\texttt{" + m.group(1) + r"\ldots}" if m else TBD_A4, "notes/plan_changes.md (Amendment 4)")
m = re.search(r"after Amendment 4[^`]*`([0-9a-f]{64})`", pc)
put("HashAfourFull", r"\nolinkurl{" + m.group(1) + "}" if m else TBD_A4, "notes/plan_changes.md item 41")

# ---------------------------------------------------------------- validation and reproduction
gv = read(RES / "gpu_validation.md")
src = "results/gpu_validation.md"
for exp, lab in (("sugar_150Hz", "SugarOneFifty"), ("sugar_50Hz", "SugarFifty"), ("bitter_150Hz", "BitterOneFifty")):
    row = grab(rf"\| {exp} \|([^\n]*)\n", gv, src).split("|")
    put(f"Val{lab}Ratio", f"{float(row[3]):.2f}", src + f" ratio, {exp}")
    if exp == "sugar_150Hz":
        put("ValPearson", f"{float(row[6]):.4f}", src + " Pearson, sugar_150Hz")
put("ValCriterion", grab(r"≤ ([\d.]+)× the Brian2", gv, src), src)
put("ValSpikes", grab(r"1,000 neurons/300 ms \(([\d,]+) spikes\)", gv, src), src)

rp = read(RES / "repro_vs_paper.md")
src = "results/repro_vs_paper.md"
row = grab(r"\| sugar 100 Hz \| ([\d.]+) ± [\d.]+ \| ([\d.]+) ±", rp, src, 0)
paper_r, ours_r = re.findall(r"\| ([\d.]+) ±", row)[:2]
put("ReproPaperMNnine", paper_r, src)
put("ReproOursMNnine", ours_r, src)
fifty = [re.findall(r"([\d.]+) ±", grab(r"\| sugar 50 Hz \|([^\n]*)\n", rp, src))]
pr, orr, pl_, ol_ = [float(v) for v in fifty[0]]
lows = [100 * (1 - orr / pr), 100 * (1 - ol_ / pl_)]
put("ReproFiftyLowerPct", f"{min(lows):.0f}--{max(lows):.0f}", src + " sugar 50 Hz, both MN9s, % below published")
sp = [float(v) for v in re.findall(r"\| sugar \d+ Hz \| 404 \| \d+ \| \d+ \| [\d.]+ \| ([\d.]+) \|", rp)]
put("ReproSpearmanMin", f"{min(sp):.2f}".rstrip("0"), src + " min sugar pattern Spearman")

# ---------------------------------------------------------------- frozen replication (Table 1)
rep = pd.read_csv(X / "replication_table.csv")
src = "results/xconn/replication_table.csv"
prim = rep[rep.scales.str.startswith("primary")]
OK = {"pass": r"\pass", "fail": r"\fail", "not testable": r"\nt"}


def ratio(extra) -> str:
    return grab(r"ratio ([\d.]+)", str(extra), src)


for d in ("flywire", "flywire_lfl", "banc", "male_cns"):
    lab = {"flywire_lfl": "Lfl"}.get(d, DS.get(d))
    g = prim[prim.dataset == d].set_index("prediction")
    for p, pw in PW.items():
        r = g.loc[p]
        put(f"Res{lab}{pw}", OK[r.result], src)
        v = str(r.value)
        if p in ("P3", "P4"):
            val = r"\textendash" if r.result == "not testable" else "ratio " + ratio(r.extra)
        elif p == "P5":
            a, b = [float(t) for t in v.split("/")]
            val = f"{rnd(a, 1)} / {rnd(b, 1)}" if max(a, b) > 0 else "0 / 0"
        elif p == "P7" and d == "flywire":
            val = f"{float(v):.2f} (ratio {ratio(r.extra)})"
        else:
            f = float(v)
            val = "0" if f == 0 else (rnd(f, 2) if f < 2 else rnd(f, 1))
        put(f"Val{lab}{pw}", val, src)
n_fw = int((prim[prim.dataset == "flywire"].result == "pass").sum())
put("NFwPass", n_fw, src + " (FlyWire exact lists, passes of 7)")
put("BancPsixHz", f"{float(prim[(prim.dataset == 'banc') & (prim.prediction == 'P6')].value.iloc[0]):.2f}", src)
put("BancPsixHzShort", f"{float(prim[(prim.dataset == 'banc') & (prim.prediction == 'P6')].value.iloc[0]):.1f}", src)
rc = rep[rep.scales.str.startswith("ruleC") & (rep.dataset == "banc") & (rep.prediction == "P6")]
put("RuleCBancPsix", f"{float(rc.value.iloc[0]):.1f}", src + " ruleC_n10")

ag = pd.read_csv(X / "agreement_t32.csv")
raw = ag[(ag.scales == "raw") & (ag.flywire_set == "exact") & (ag.pair == "flywire-male_cns")]
put("RawMcnsActiveTypes", f"{thou(raw.n_active_other.min())}--{thou(raw.n_active_other.max())}",
    "results/xconn/agreement_t32.csv (raw, exact, n_active_other)")

# ---------------------------------------------------------------- frozen agreement and nulls (Table 2)
src = "results/xconn/agreement_t32.csv (primary, exact)"
pa = ag[(ag.scales == "primary") & (ag.flywire_set == "exact")]
for pair, pl in PAIR.items():
    g = pa[pa.pair == pair].set_index("condition")
    for c, cw in CW.items():
        put(f"Rho{pl}{cw}", num(g.loc[c, "spearman"]), src)
    put(f"RhoRange{pl}", rng(g.spearman.min(), g.spearman.max()), src)
    put(f"TopRange{pl}", rng(g.top20_overlap.min(), g.top20_overlap.max()), src + " top20_overlap")
tb = pa[(pa.pair == "flywire-banc") & pa.condition.isin(CONDS[:4])]
put("BancTasteActive", f"{tb.n_active_other.min()}--{tb.n_active_other.max()}", src + " n_active_other, taste")
put("RhoRangeAll", rng(pa.spearman.min(), pa.spearman.max()), src)

na = pd.read_csv(X / "null_a_labelperm.csv")
na = na[(na.scales == "primary") & (na.flywire_set == "exact")]
src = "results/xconn/null_a_labelperm.csv (primary, exact, p_rho)"
for pair, pl in PAIR.items():
    g = na[na.pair == pair].set_index("condition")
    for c, cw in CW.items():
        put(f"Pa{pl}{cw}", pval(g.loc[c, "p_rho"]), src)
    put(f"NBeatA{pl}", int((g.p_rho < 0.05).sum()), src + " count p<0.05")
put("NBeatA", int((na.p_rho < 0.05).sum()), src + " count p<0.05")
put("NComparisons", len(na), src)

nb = pd.read_csv(X / "null_b_rescaled.csv")
nb = nb[nb.shuffle_seed >= 1001]
src = "results/xconn/null_b_rescaled.csv (seeds 1001-1100; p = (1 + #null >= obs)/(1 + n))"
n_beat_b, taste_medians = 0, []
for pair, pl in PAIR.items():
    obs = pa[pa.pair == pair].set_index("condition").spearman
    for c, cw in CW.items():
        v = nb[(nb.pair == pair) & (nb.condition == c)].spearman.dropna()
        p = (1 + (v >= obs[c]).sum()) / (1 + len(v))
        n_beat_b += p < 0.05
        put(f"Pb{pl}{cw}", f"{p:.4f}" if p < 0.01 else f"{p:.2f}", src)
        if c in CONDS[:4]:
            taste_medians.append(v.median())
put("NBeatB", n_beat_b, src)
put("PbFloor", f"{1 / (1 + nb.shuffle_seed.nunique()):.4f}", src)
put("NShufB", nb.shuffle_seed.nunique(), src)
put("NullBTasteMedians", rng(max(taste_medians), min(taste_medians)), src + " medians, taste conditions")
um = nb[(nb.pair == "flywire-banc")].drop_duplicates("shuffle_seed")
put("NBancUnmatched", int((~um.r1_matched.astype(bool)).sum()), src + " r1_matched == False")

f6 = pd.read_csv(X / "null_t32_summary.csv").set_index(["pair", "condition"])
src = "results/xconn/null_t32_summary.csv"


def n_undef(pair, cond):
    return sum(t.strip().lower() == "nan" for t in str(f6.loc[(pair, cond), "null_rho"]).split(";"))


put("FsixUndefSugar", n_undef("flywire-banc", "sugar"), src + " count of nan null_rho")
put("FsixUndefWater", n_undef("flywire-banc", "water"), src + " count of nan null_rho")
put("FsixN", int(f6.n_shuffles.iloc[0]), src)
put("FsixAboveAll", int(f6.obs_above_all_null.astype(str).str.lower().eq("true").sum()), src)
put("FsixJoFMax", num(f6.loc[("flywire-banc", "jo_f"), "null_rho_max"]), src)
put("FsixJoFObs", num(f6.loc[("flywire-banc", "jo_f"), "observed_rho"]), src)

# ---------------------------------------------------------------- screen (Amendment 3)
sa = pd.read_csv(RES / "screen/screen_agreement.csv")
ss = json.loads(read(RES / "screen/screen_summary.json"))
src = "results/screen/screen_summary.json"
put("ScrNTypes", sa.type.nunique(), "results/screen/screen_agreement.csv")
put("ScrNOrn", sa[sa.type.str.startswith("ORN_")].type.nunique(), "results/screen/screen_agreement.csv")
put("ScrNRunaway", int(sa.runaway.astype(bool).sum()), "results/screen/screen_agreement.csv")
put("ScrNEvalBanc", ss["(i) flywire-banc: n evaluable"], src)
put("ScrNEvalMcns", ss["(i) flywire-male_cns: n evaluable"], src)
put("ScrFracBanc", f"{100 * ss['(i) flywire-banc: fraction beating null (a), p<0.05']:.1f}", src)
put("ScrFracMcns", f"{100 * ss['(i) flywire-male_cns: fraction beating null (a), p<0.05']:.1f}", src)
put("ScrMedBanc", f"{ss['(i) flywire-banc: median rho']:.2f}", src)
put("ScrMedMcns", f"{ss['(i) flywire-male_cns: median rho']:.2f}", src)
put("ScrNPaired", ss["(ii) all evaluable types: n paired"], src)
put("ScrDelta", num(ss["(ii) all evaluable types: median rho(FW-BANC) - rho(FW-maleCNS)"], 3), src)
put("ScrP", sci(ss["(ii) all evaluable types: Wilcoxon p (two-sided)"]), src)
put("ScrNPairedNoCal", ss["(iii) without calibration types: n paired"], src)
put("ScrDeltaNoCal", num(ss["(iii) without calibration types: median rho(FW-BANC) - rho(FW-maleCNS)"], 3), src)
put("ScrPNoCal", sci(ss["(iii) without calibration types: Wilcoxon p (two-sided)"]), src)
ev = sa[(~sa.no_response.astype(bool)) & (~sa.runaway.astype(bool)) & sa.spearman.notna()]
w = ev.pivot(index="type", columns="pair", values="spearman").dropna()
dlt = w["flywire-banc"] - w["flywire-male_cns"]
assert len(dlt) == ss["(ii) all evaluable types: n paired"]
put("ScrNMcnsHigher", int((dlt < 0).sum()), "results/screen/screen_agreement.csv (paired, evaluable)")

# exploratory post-hoc on the screen
tf = pd.read_csv(RES / "exploratory/screen_type_features.csv")
es = json.loads(read(RES / "exploratory/summary.json"))
sub = pd.read_csv(RES / "exploratory/screen_rq3_subsets.csv").set_index("subset")
src = "results/exploratory/"
gen = tf[tf.paired.astype(bool) & tf.generic_state.astype(bool)]
put("GenN", len(gen), src + "screen_type_features.csv")
put("GenNOlf", int((gen.modality == "olfactory").sum()), src + "screen_type_features.csv")
put("GenNThermo", int((gen.modality == "thermo/hygro").sum()), src + "screen_type_features.csv")
put("GenNMcnsHigher", int((gen.delta < 0).sum()), src + "screen_type_features.csv")
iqr = es["E2 generic-state types: n paired, IQR of delta"][1]
put("GenIQR", f"{num(iqr[0], 3)} to {num(iqr[1], 3)}", src + "summary.json")
put("GenActive", f"{100 * gen.fa_fw.min():.1f}--{100 * gen.fa_fw.max():.1f}", src + "screen_type_features.csv fa_fw")
spec = sub.loc["specific-response types only (FlyWire < 2% active)"]
put("SpecN", int(spec.n), src + "screen_rq3_subsets.csv")
put("SpecDelta", num(spec.median_delta, 3), src + "screen_rq3_subsets.csv")
put("SpecFrac", f"{100 * spec.frac_mcns_higher:.1f}", src + "screen_rq3_subsets.csv")
put("SpecP", sci(spec.wilcoxon_p), src + "screen_rq3_subsets.csv")
ci = [v for k, v in es.items() if k.startswith("E2a") and "specific-response" in k][0]
put("SpecCI", f"[{num(ci[0], 3)}, {num(ci[1], 3)}]", src + "summary.json")
col = sub.loc[[i for i in sub.index if i.startswith("generic-state types collapsed")][0]]
put("CollN", int(col.n), src + "screen_rq3_subsets.csv")
put("CollDelta", num(col.median_delta, 3), src + "screen_rq3_subsets.csv")
put("CollP", sci(col.wilcoxon_p), src + "screen_rq3_subsets.csv")
put("NSubsets", len(sub), src + "screen_rq3_subsets.csv (rows)")

# ---------------------------------------------------------------- sweep (planned RQ4; Table 3)


def sweep_tables(base: Path, tag: str) -> None:
    r = pd.read_csv(base / "summary_replication.csv")
    r["norm"] = r.scales.str.startswith("input_fraction").map({True: "If", False: "Ct"})
    s = f"{base.relative_to(ROOT)}/summary_replication.csv"
    put(f"{tag}NVariants", r.scales.nunique(), s)
    for d, dl in DS.items():
        for norm in ("Ct", "If", "All"):
            g = r[r.dataset == d] if norm == "All" else r[(r.dataset == d) & (r.norm == norm)]
            for p, pw in PW.items():
                h = g[g.prediction == p]
                n_t = int((h.result != "not testable").sum())
                n_p = int((h.result == "pass").sum())
                put(f"{tag}{dl}{norm}{pw}", r"\textendash" if n_t == 0 else f"{n_p}/{n_t}", s)
    # calibration convergence per variant
    unm = {d: [] for d in DS}
    r1s = []
    for info in sorted(base.glob("*/info.json")):
        j = json.loads(read(info))
        v = j.get("variant", info.parent.name)
        if not v.startswith("input_fraction") and not v.startswith("count"):
            continue
        for d in DS:
            rs = j["rescale"][d]
            if not rs["matched"]:
                unm[d].append(v)
                if d == "flywire":
                    r1s.append(rs["r1_n_active"])
    s2 = f"{base.relative_to(ROOT)}/*/info.json (rescale.<ds>.matched)"
    n_if = r[r.norm == "If"].scales.nunique()
    n_ct = r[r.norm == "Ct"].scales.nunique()
    put(f"{tag}NIf", n_if, s)
    for d, dl in DS.items():
        put(f"{tag}Unm{dl}If", sum(v.startswith("input_fraction") for v in unm[d]), s2)
        put(f"{tag}Unm{dl}Ct", sum(v.startswith("count") for v in unm[d]), s2)
    put(f"{tag}NCt", n_ct, s)
    put(f"{tag}FwRoneRange", f"{thou(min(r1s))}--{thou(max(r1s))}" if r1s else r"\textendash", s2 + " r1_n_active")


sweep_tables(RES / "sweep", "Sw")
sw = pd.read_csv(RES / "sweep/summary_replication.csv")
p5 = sw[(sw.dataset == "male_cns") & (sw.prediction == "P5") & (sw.result == "fail")]
put("SwMcnsPfiveNFail", ["zero", "one", "two", "three", "four", "five", "six"][len(p5)] if len(p5) < 7 else len(p5),
    "results/sweep/summary_replication.csv (male CNS P5 failures)")
put("SwMcnsPfiveFailNoise", ",".join(sorted({grab(r"noise(\d)", v, "sweep") for v in p5.scales})),
    "results/sweep/summary_replication.csv")
fwp1 = sw[(sw.dataset == "flywire") & (sw.prediction == "P1") & (sw.result == "pass") & sw.scales.str.startswith("input")]
put("SwFwIfPonePassVariant", ", ".join(grab(r"thr(\d)_noise(\d)", v, "sweep", 0).replace("_", ", ").replace("thr", "threshold ")
                                        .replace("noise0", "no noise") for v in fwp1.scales),
    "results/sweep/summary_replication.csv")
dn = json.loads(read(RES / "sweep/count_thr1_noise0_seed0/DONE.json"))
put("SwTrials", dn.get("n_run", r"\TBD{n\_run}"), "results/sweep/*/DONE.json n_run")

# Amendment 4, A4.2: re-run of the input-fraction sweep with the validity-checked calibration.
# Layout written by `src/sweep.py --calibration a4 --out results/sweep_a4` and `src/a4_report.py`
# (see scripts/imac_a4_run.sh): summary_replication.csv, summary_agreement.csv, summary_calibration.csv
# (variant, dataset, rule, scale, flag, s_D, d_valid, d_reason, s_star, r1_at_s_C, n_r1_evaluations),
# summary_count_verification.csv (count variants: verified, reproduced_exactly, r1_now, ...), a4_report.json.
# A4 info.json has no "matched" field (rule D is either valid or replaced by rule C), so the first-sweep
# helper sweep_tables() is not used here.
TBD_IMAC = r"\TBD{A4 pending: iMac run}"
A4S = RES / "sweep_a4"
A4_SWEEP_NAMES = ([f"Sa{dl}If{pw}" for dl in DS.values() for pw in PW.values()]
                  + ["SaNIf", "SaNRuleD", "SaNRuleC", "SaNRuleA", "SaDValidFw", "SaDValidBanc", "SaDValidMcns",
                     "SaRoneCRange", "SaNChanged", "SaRqThreeDir", "SaCtVerified", "SaCtNVerify", "SaFwRefRone"])
if (A4S / "summary_replication.csv").exists():
    r = pd.read_csv(A4S / "summary_replication.csv")
    r = r[r.scales.str.startswith("input_fraction")]
    s = "results/sweep_a4/summary_replication.csv"
    put("SaNIf", r.scales.nunique(), s + " (input-fraction variants)")
    for d, dl in DS.items():
        for p, pw in PW.items():
            h = r[(r.dataset == d) & (r.prediction == p)]
            n_t, n_p = int((h.result != "not testable").sum()), int((h.result == "pass").sum())
            put(f"Sa{dl}If{pw}", r"\textendash" if n_t == 0 else f"{n_p}/{n_t}", s)
    # verdicts that changed from the first sweep (pre-specified summary (2)); same merge as src/a4_report.py
    f1 = pd.read_csv(RES / "sweep/summary_replication.csv")
    f1 = f1[f1.scales.str.startswith("input_fraction")]
    mm = f1.merge(r, on=["scales", "dataset", "prediction"], how="inner", suffixes=("_first", "_a4"))
    put("SaNChanged", int((mm.result_first != mm.result_a4).sum()), s + " vs results/sweep/summary_replication.csv")
    cal_ = pd.read_csv(A4S / "summary_calibration.csv")
    cal_ = cal_[cal_.variant.str.startswith("input_fraction")]
    s = "results/sweep_a4/summary_calibration.csv"
    rules = cal_.groupby("variant").rule.agg(lambda x: "".join(sorted(set(x))))
    put("SaNRuleD", int((rules == "D").sum()), s + " (variants with rule D for all datasets)")
    put("SaNRuleC", int(rules.str.contains("C").sum()), s + " (variants that switched to rule C)")
    put("SaNRuleA", int((cal_.rule == "A").sum()), s + " (variant x dataset flagged, rule A)")
    for d, dl in DS.items():
        g = cal_[cal_.dataset == d]
        put(f"SaDValid{dl}", f"{int(g.d_valid.astype(bool).sum())}/{len(g)}", s + " d_valid")
    rc = cal_[(cal_.rule == "C") & cal_.r1_at_s_C.notna()].r1_at_s_C
    put("SaRoneCRange", f"{thou(rc.min())}--{thou(rc.max())}" if len(rc) else r"\textendash", s + " r1_at_s_C (rule C)")
    for d, dl in DS.items():  # per-dataset R1 response at the rule-C scale, and as a percentage of the target
        g = cal_[(cal_.dataset == d) & (cal_.rule == "C") & cal_.r1_at_s_C.notna()].r1_at_s_C
        put(f"SaRoneC{dl}", f"{thou(g.min())}--{thou(g.max())}" if len(g) else r"\textendash", s + f" r1_at_s_C, {d}")
        put(f"SaRoneCPct{dl}", f"{round(100 * g.min() / 5024)}--{round(100 * g.max() / 5024)}" if len(g) else r"\textendash",
            s + f" r1_at_s_C / 5,024 (frozen R1 target), {d}")
    ag_ = A4S / "summary_agreement.csv"
    if ag_.exists():  # pre-specified summary (4), same rule as src/a4_report.py rq3_direction()
        g2 = pd.read_csv(ag_)
        g2 = g2[g2.variant.str.startswith("input_fraction")]
        w = g2.pivot_table(index=["variant", "condition"], columns="pair", values="spearman").dropna()
        dirs = {c: f"{int((g['flywire-male_cns'] > g['flywire-banc']).sum())}/{len(g)}"
                for c, g in w.groupby(level="condition")}
        cname = {"jo_all": "JO-all", "jo_ce": "JO-C/E", "jo_f": "JO-F"}
        put("SaRqThreeDir", "; ".join(f"{cname.get(c, c.replace('_', ' '))} {v}" for c, v in dirs.items()),
            "results/sweep_a4/summary_agreement.csv (male CNS rho > BANC rho, variants per condition)")
    else:
        put("SaRqThreeDir", TBD_IMAC, "results/sweep_a4/summary_agreement.csv (absent)")
    vf = A4S / "summary_count_verification.csv"
    if vf.exists():
        ver = pd.read_csv(vf)
        s = "results/sweep_a4/summary_count_verification.csv"
        put("SaCtVerified", int(ver.verified.astype(bool).sum()), s + " verified")
        put("SaCtNVerify", len(ver), s + " (variant x dataset rows)")
        put("SaCtExact", int(ver.reproduced_exactly.astype(bool).sum()), s + " reproduced_exactly")
        put("SaCtMaxDiffPct", f"{100 * ((ver.r1_now - ver.r1_first_sweep) / ver.r1_first_sweep).abs().max():.1f}",
            s + " max |r1_now - r1_first_sweep| / r1_first_sweep, percent")
        ref = ver[(ver.variant == "count_thr1_noise0_seed0") & (ver.dataset == "flywire")]
        put("SaFwRefRone", thou(ref.r1_now.iloc[0]) if len(ref) else r"\textendash",
            s + " r1_now, FlyWire count thr1 noise0 (frozen network)")
    else:
        for k in ("SaCtVerified", "SaCtNVerify", "SaFwRefRone"):
            put(k, TBD_IMAC, "results/sweep_a4/summary_count_verification.csv (absent)")
    put("AfourSweepStatus", "available", "results/sweep_a4/")
else:
    for k in A4_SWEEP_NAMES:
        put(k, r"\TBD{A4}" if re.fullmatch(r"Sa(Fw|Banc|Mcns)If\w+", k) else TBD_IMAC, "results/sweep_a4/ (absent)")
    put("AfourSweepStatus", "pending", "results/sweep_a4/ (absent)")

# Amendment 4, A4.1: diagnosis of the first sweep's calibration (from the stored search traces; no simulation)
dg = json.loads(read(RES / "sweep/a4_calibration_diagnosis.json"))
src = "results/sweep/a4_calibration_diagnosis.json"
ifs = [dg[f"sweep | input_fraction | {d}"] for d in ("flywire", "male_cns")]
put("DiagBracketPct", f"{100 * (max(g['unmatched: median final bracket ratio hi/lo'] for g in ifs) - 1):.2f}",
    src + " median final bracket hi/lo - 1 (FlyWire, male CNS input fraction; larger of the two)")
jumps = sorted(g["unmatched: median response jump n_hi/n_lo"] for g in ifs)
put("DiagJumpRange", f"{rnd(jumps[0], 1)}--{rnd(jumps[1], 1)}", src + " median response jump n_hi/n_lo (male CNS, FlyWire)")
put("DiagFwNonMono", dg["sweep | input_fraction | flywire"]["non-monotone traces"], src)
put("DiagMcnsKnife", dg["sweep | input_fraction | male_cns"]["categories"].get("knife-edge match", 0), src)
put("DiagNCtMatched", sum(dg[f"sweep | count | {d}"]["matched"] for d in DS), src + " (count, all datasets)")
put("DiagNCt", sum(dg[f"sweep | count | {d}"]["n"] for d in DS), src + " (count, all datasets)")
dc = pd.read_csv(RES / "sweep/a4_calibration_diagnosis.csv")
jr = dc[(dc.source == "sweep") & (dc.category == "jump")]
lo_b, hi_b = dg["target band"]
bel, abv = jr[jr.chosen_n < lo_b].chosen_n, jr[jr.chosen_n > hi_b].chosen_n
put("DiagBelowRange", f"{thou(bel.min())}--{thou(bel.max())}", "results/sweep/a4_calibration_diagnosis.csv chosen_n (jump, below band)")
put("DiagAboveRange", f"{thou(abv.min())}--{thou(abv.max())}", "results/sweep/a4_calibration_diagnosis.csv chosen_n (jump, above band)")
ex = dc[(dc.source == "sweep") & (dc.run == "input_fraction_thr1_noise0_seed0") & (dc.dataset == "flywire")].iloc[0]
put("DiagExLo", thou(ex.n_lo), "results/sweep/a4_calibration_diagnosis.csv (FlyWire input fraction thr1 noise0, n_lo)")
put("DiagExHi", thou(ex.n_hi), "results/sweep/a4_calibration_diagnosis.csv (FlyWire input fraction thr1 noise0, n_hi)")
# A4.4: null (b) without the unmatched / knife-edge BANC shuffles
nb4 = dg["null_b | count (shuffled) | banc"]
put("NbUnmatched", len(dg["null (b): unmatched shuffles"]), src + " null (b): unmatched shuffles")
put("NbKnifeBanc", nb4["categories"].get("knife-edge match", 0), src + " null_b banc knife-edge")
put("NbKnifeMcns", dg["null_b | count (shuffled) | male_cns"]["categories"].get("knife-edge match", 0), src)
put("NbNMatchedBanc", dg["null (b): n R1-matched shuffles per pair"]["flywire-banc"], src)
put("NbNCleanBanc", dg["null (b): n shuffles matched and not knife-edge per pair"]["flywire-banc"], src)
chg = (dg["null (b): cases whose p < 0.05 verdict changes when unmatched shuffles are dropped"]
       + dg["null (b): cases whose p < 0.05 verdict changes when unmatched AND knife-edge shuffles are dropped"])
put("NbNVerdictChanged", len(chg), src + " (verdict changes, both versions)")
if chg:
    warnings.append(f"{src}: null (b) verdicts change without unmatched shuffles; main.tex says none do")
pp = dg["null (b): p as [all 100, R1-matched only, matched and not knife-edge, committed table incl. seeds 1-2]"]
for c, lab in (("jo_all", "JoAll"), ("jo_ce", "JoCe")):
    put(f"NbBanc{lab}Seq", r" $\to$ ".join(f"{v:.2f}" for v in pp[f"flywire-banc {c}"][:3]),
        src + f" flywire-banc {c}: all, matched only, matched and not knife-edge")
put("NbOtherMaxP", f"{max(max(v[:3]) for k, v in pp.items() if k not in ('flywire-banc jo_all', 'flywire-banc jo_ce')):.3f}",
    src + " max p over the other 12 pair x condition cases, all three versions")

# Amendment 4, A4.3 (post hoc): dependence-aware re-check of the screen Wilcoxon
# Reads the real nested keys of results/screen/a4_dependence_check.json (src/a4_dependence_check.py).


def p2(p: float) -> str:
    """p with two significant digits (0.0599 -> 0.060); scientific below 0.001."""
    p = float(p)
    if p < 1e-3:
        return sci(p)
    import math
    return rnd(p, 1 - math.floor(math.log10(p)))


def ci(v, d=3) -> str:
    return f"[{num(v[0], d)}, {num(v[1], d)}]"


DEP_NAMES = ["DepNTypes", "DepNGeneric", "DepNGenOlf", "DepNGenThermo", "DepNClusters", "DepClusMed", "DepClusWilP",
             "DepSignNeg", "DepSignP", "DepFlipStat", "DepFlipP", "DepBootCI", "DepBootCIClus", "DepIndepCI",
             "DepSensFlipP", "DepSensSignP", "DepNModal", "DepModNeg", "DepModP", "DepModMinP"]
dep = RES / "screen/a4_dependence_check.json"
if dep.exists():
    dj = json.loads(read(dep))
    s = "results/screen/a4_dependence_check.json"
    t0, mn, gen = dj["T0 pre-specified (reproduced)"], dj["main"], dj["generic-state types (FlyWire >= 2% active)"]
    t4 = dj["T4 modality clustering (most conservative)"]
    nocal = dj["without calibration types (as Amendment 3 (iii))"]
    sens = dj["threshold sensitivity"] + [nocal]
    # consistency with the pre-specified screen result used elsewhere in the paper
    if abs(t0["Wilcoxon p (two-sided)"] - ss["(ii) all evaluable types: Wilcoxon p (two-sided)"]) > 1e-12 or t0["n"] != int(ss["(ii) all evaluable types: n paired"]):
        warnings.append(f"{s}: T0 does not reproduce the pre-specified screen test")
    put("DepNTypes", t0["n"], s + " 'T0 pre-specified (reproduced)'.n")
    put("DepNGeneric", gen["n"], s + " 'generic-state types'.n")
    put("DepNGenOlf", gen["by modality"]["olfactory"], s + " 'generic-state types'.by modality")
    put("DepNGenThermo", gen["by modality"]["thermo/hygro"], s + " 'generic-state types'.by modality")
    put("DepNClusters", mn["n_clusters"], s + " main.n_clusters")
    put("DepClusMed", num(mn["T1 collapsed: median of cluster medians"], 3), s + " main.T1 median of cluster medians")
    put("DepClusWilP", p2(mn["T1 collapsed: Wilcoxon p (two-sided)"]), s + " main.T1 Wilcoxon p")
    put("DepSignNeg", mn["T1 collapsed: clusters with BANC lower (delta < 0)"].split("/")[0], s + " main.T1 clusters delta < 0")
    put("DepSignP", p2(mn["T1 collapsed: exact sign test p (two-sided)"]), s + " main.T1 exact sign test p")
    put("DepFlipStat", num(mn["T2 cluster sign-flip: observed type-level median delta"], 3), s + " main.T2 observed median")
    put("DepFlipP", p2(mn["T2 cluster sign-flip: p (two-sided, 100000 flips)"]), s + " main.T2 sign-flip p")
    put("DepBootCI", ci(mn["T3 cluster bootstrap 95% CI, type-level median (10000)"]), s + " main.T3 type-level median")
    put("DepBootCIClus", ci(mn["T3 cluster bootstrap 95% CI, median of cluster medians (10000)"]),
        s + " main.T3 median of cluster medians")
    ind = es["E2a bootstrap 95% CI of median delta (all paired types; n=117; 10000 resamples)"]
    put("DepIndepCI", ci(ind), "results/exploratory/summary.json E2a (types treated as independent, n=117)")
    fl = [v["T2 cluster sign-flip: p (two-sided, 100000 flips)"] for v in sens]
    sg = [v["T1 collapsed: exact sign test p (two-sided)"] for v in sens]
    put("DepSensFlipP", f"{p2(min(fl))}--{p2(max(fl))}", s + " threshold sensitivity (1%, 3%) + without calibration types, T2 p")
    put("DepSensSignP", f"{rnd(min(sg), 2)}--{rnd(max(sg), 2)}", s + " threshold sensitivity (1%, 3%) + without calibration types, T1 sign p")
    put("DepNModal", len(t4["modality medians"]), s + " T4 modality medians")
    put("DepModNeg", t4["modalities with delta < 0"], s + " T4")
    put("DepModP", p2(t4["exact sign-flip p (two-sided, mean of modality medians, 2^6 patterns)"]), s + " T4 exact sign-flip p")
    put("DepModMinP", p2(2 / 2 ** len(t4["modality medians"])), s + " T4 note: smallest possible p = 2/2^k")
    put("AfourDepStatus", "available", s)
else:
    for name in DEP_NAMES:
        put(name, TBD_A4, "results/screen/a4_dependence_check.json (absent)")
    put("AfourDepStatus", "pending", "results/screen/a4_dependence_check.json (absent)")

# ---------------------------------------------------------------- exploratory diagnosis
pt = pd.read_csv(X / "diagnosis/paths_type_sugar.csv")
src = "results/xconn/diagnosis/paths_type_sugar.csv (GRN -> CB0616)"
h1 = pt[(pt.post_type == "CB0616") & pt.pre_type.isin(["LB3c", "LB3d"])].drop_duplicates(["pre_type", "post_type"])
put("HopBanc", rng(h1.banc_exc_frac.min(), h1.banc_exc_frac.max()), src)
put("HopFw", rng(h1.flywire_exc_frac.min(), h1.flywire_exc_frac.max()), src)
pn = pd.read_csv(X / "diagnosis/paths_neuron_sugar.csv")
src = "results/xconn/diagnosis/paths_neuron_sugar.csv (mn9_input_syn)"
b = pn[pn.dataset == "banc"].mn9_input_syn
f = pn[pn.dataset == "flywire"].mn9_input_syn
put("NRoutes", pt.route.nunique(), "results/xconn/diagnosis/paths_type_sugar.csv")
for d_, lab_ in (("banc", "Banc"), ("male_cns", "Mcns")):
    miss = pt.groupby("route").apply(lambda g: ((g[f"{d_}_syn"].fillna(0) == 0) | (g[f"{d_}_n_pre"].fillna(0) == 0)
                                                | (g[f"{d_}_n_post"].fillna(0) == 0)).any())
    put(f"NRoutesMissing{lab_}", int(miss.sum()), "results/xconn/diagnosis/paths_type_sugar.csv (routes with a missing hop)")
put("MNnineInBanc", f"{thou(b.min())}--{thou(b.max())}", src)
put("MNnineInFw", f"{thou(f.min())}--{thou(f.max())}", src)
put("MNnineInMcnsMin", thou(pn[pn.dataset == "male_cns"].mn9_input_syn.min()), src)

g4 = pd.read_csv(RES / "figures/fig4_data.csv", index_col=[0, 1, 2])
src = "results/figures/fig4_data.csv"
bb = g4.loc["banc"]
for t in ("LB3b", "LB3d"):
    put(f"Out{t[-1].upper()}Left", thou(bb.loc[(t, "left"), "out"]), src)
    put(f"Out{t[-1].upper()}Right", thou(bb.loc[(t, "right"), "out"]), src)
cl = [bb.loc[(t, "left"), "cable"] for t in ("LB3b", "LB3d")]
cr = [bb.loc[(t, "right"), "cable"] for t in ("LB3b", "LB3d")]
put("CableLeft", f"{min(cl):.0f}--{max(cl):.0f}", src + " LB3b, LB3d")
put("CableRight", f"{min(cr):.0f}--{max(cr):.0f}", src + " LB3b, LB3d")
fl = [bb.loc[(t, "left"), "issue"] for t in ("LB3b", "LB3c", "LB3d", "LB4b")]
fr = [bb.loc[(t, "right"), "issue"] for t in ("LB3b", "LB3c", "LB3d", "LB4b")]
put("FlagLeft", f"{100 * min(fl):.0f}--{100 * max(fl):.0f}", src + " sugar GRN types")
put("FlagRight", f"{100 * max(fr):.0f}", src + " sugar GRN types (max)")

ea = pd.read_csv(X / "exploratory_A2_agreement.csv")
src = "results/xconn/exploratory_A2_agreement.csv"


def a2(an, cond, col="spearman"):
    return ea[(ea.analysis == f"EXPLORATORY {an}") & (ea.condition == cond)][col].iloc[0]


R, B = "A2.2 BANC right-side stimuli x0.751", "A2.2 BANC both-side stimuli x0.751"
put("AtwoWaterRight", num(a2(R, "water")), src)
put("AtwoWaterBoth", num(a2(B, "water")), src)
put("AtwoSugarRight", num(a2(R, "sugar")), src)
put("AtwoSugarBoth", num(a2(B, "sugar")), src)
put("AtwoTasteMaxP", f"{max(a2(x, c, 'null_a_p_rho') for x in (R, B) for c in ('sugar', 'water')):.3f}", src)
M65, M70 = "A2.1 male CNS x0.65", "A2.1 male CNS x0.70"
put("AtwoMcnsSugarRhoA", num(a2(M65, "sugar")), src)
put("AtwoMcnsSugarRhoB", num(a2(M70, "sugar")), src)
put("AtwoMcnsSugarP", f"{max(a2(M65, 'sugar', 'null_a_p_rho'), a2(M70, 'sugar', 'null_a_p_rho')):.3f}", src)
near = ea[ea.analysis.str.contains("A2.1") & ea.condition.isin(["sugar+bitter", "sugar+ir94e", "jo_all", "jo_ce"])]
put("AtwoNearTypes", f"{thou(near.n_active_other.min())}--{thou(near.n_active_other.max())}", src)
put("AtwoNearRho", rng(near.spearman.min(), near.spearman.max()), src)
put("AtwoNearTop", f"{near.top20_overlap.min():g}--{near.top20_overlap.max():g}", src)
er = pd.read_csv(X / "exploratory_A2_replication.csv")
src = "results/xconn/exploratory_A2_replication.csv"


def a2r(an, p):
    return er[(er.scales == f"EXPLORATORY {an}") & (er.prediction == p)].iloc[0]


put("AtwoMcnsSugarA", f"{float(a2r(M65, 'P1').value):.1f}", src)
put("AtwoMcnsSugarB", f"{float(a2r(M70, 'P1').value):.1f}", src)
put("AtwoMcnsWaterA", f"{float(a2r(M65, 'P2').value):.1f}", src)
put("AtwoMcnsWaterB", f"{float(a2r(M70, 'P2').value):.1f}", src)
n_all = sum(int((er[er.scales == f"EXPLORATORY {an}"].result == "pass").sum() == 7) for an in (M65, M70))
put("AtwoMcnsAllPassScales", n_all, src + " (scales with 7/7 passes)")
put("AtwoBancBothPsix", f"{float(a2r(B, 'P6').value):.1f}", src)

scn = pd.read_csv(X / "diagnosis/scale_scan.csv")
src = "results/xconn/diagnosis/scale_scan.csv"
mc = scn[scn.dataset == "male_cns"]
put("ScanMcnsBelowMax", f"{mc[mc.scale <= 0.6].mn9_mean.max():.1f}", src + " max MN9 mean at <= x0.6")
put("ScanMcnsWindowActive", f"{100 * mc[mc.scale.isin([0.65, 0.7])].frac_active.max():.1f}", src + " max % active, x0.65-0.70")
put("ScanMcnsRunaway", f"{mc[mc.frac_active > 0.05].scale.min():g}", src + " first scale > 5% active")
bc = scn[scn.dataset == "banc"]
quiet = bc[bc.frac_active <= 0.05]
assert max(max(json.loads(v)) for v in quiet.mn9_rates) < 1
put("ScanBancQuiet", f"{quiet.scale.max():g}", src + " largest non-runaway scale (all MN9 < 1 Hz there)")
at2 = bc[bc.scale == 2.0]
mx = max(max(json.loads(v)) for v in at2.mn9_rates)
put("ScanBancTwoMax", f"{mx:.1f}", src + " max single-MN9 rate at x2")
put("ScanBancTwoActive", f"{100 * at2.frac_active.max():.0f}", src + " % active at x2")
sf = pd.read_csv(X / "diagnosis/scale_scan_flywire.csv")
s_ = sf[sf.condition == "sugar"].set_index("scale").mn9_mean
put("ScanFwSevenTenths", f"{s_.loc[0.7]:.2f}", "results/xconn/diagnosis/scale_scan_flywire.csv")
put("ScanFwEightyFive", f"{s_.loc[0.85]:.0f}", "results/xconn/diagnosis/scale_scan_flywire.csv")

# ---------------------------------------------------------------- write
out = [f"% Generated by paper/fill_results.py. Do not edit by hand; re-run the script.",
       f"% A4 sweep: {dict((n, b) for n, b, _ in macros)['AfourSweepStatus']}; "
       f"A4 dependence check: {dict((n, b) for n, b, _ in macros)['AfourDepStatus']}"]
seen = set()
for n, body, s in macros:
    assert n not in seen, f"duplicate macro {n}"
    seen.add(n)
    out.append(f"\\newcommand{{\\R{n}}}{{{body}}}% {s}")
(PAPER / "results_macros.tex").write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"wrote {len(macros)} macros to {PAPER / 'results_macros.tex'}")
for w_ in warnings:
    print("WARNING:", w_, file=sys.stderr)


# ---------------------------------------------------------------- plain-text abstract for the bioRxiv form
def plain(tex: str) -> str:
    """Very small LaTeX -> plain text converter, enough for the abstract."""
    vals = {n: b for n, b, _ in macros}
    tex = re.sub(r"\\R([A-Za-z]+)\\?", lambda m: vals[m.group(1)] + ("" if m.group(0).endswith("\\") else ""), tex)
    tex = re.sub(r"\\TBD\{([^}]*)\}", r"[TBD: \1]", tex)
    tex = re.sub(r"\\citet\{shiu2024\}", "Shiu et al. (2024)", tex)
    rep = [(r"$-$", "−"), (r"\times10^{", "×10^"), ("\\(\\times\\)", "×"), (r"$\times$", "×"), (r"\times", "×"),
           (r"$\rho$", "ρ"), (r"$\Delta\rho$", "Δρ"), (r"\rho", "ρ"), (r"\Delta", "Δ"), ("---", "—"), ("--", "–"),
           ("~", " "), (r"\%", "%"), ("``", "\""), ("''", "\""), (r"\noindent", ""), (r"\textendash", "–")]
    for a, b in rep:
        tex = tex.replace(a, b)
    tex = re.sub(r"\^(-?\d+)\}", lambda m: "^" + m.group(1).replace("-", "−"), tex)
    tex = re.sub(r"\\textit\{([^}]*)\}", r"\1", tex)
    tex = re.sub(r"\\textbf\{([^}]*)\}", r"\1", tex)
    tex = tex.replace("$", "").replace("{", "").replace("}", "")
    tex = re.sub(r"\\[a-zA-Z]+\s?", "", tex)
    return re.sub(r"\s+", " ", tex).strip()


main = read(PAPER / "main.tex")
ab = main.split(r"\begin{abstract}")[1].split(r"\medskip")[0]
txt = plain(ab)
(PAPER / "biorxiv_abstract.txt").write_text(txt + "\n", encoding="utf-8")
print(f"wrote biorxiv_abstract.txt ({len(txt)} characters)")
