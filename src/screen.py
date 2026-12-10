"""T4.3 stimulation screen (reduced CPU design, pre-specified in notes/calibration.md, Amendment 3).

For each of the 127 matched sensory types in config/screen_types.json, stimulate all neurons of
the type (both sides) at 100 Hz, 10 trials x 1000 ms, at the frozen primary scales. Store the
type-mean firing rates. Then compare FlyWire with BANC and with the male CNS (Spearman rho,
top-20 overlap, null (a) p) and compute the pre-specified summaries:
  (i)   per pair, the fraction of evaluable types that beat null (a) (p < 0.05);
  (ii)  a Wilcoxon signed-rank test of rho(FW-BANC) - rho(FW-male CNS) over types evaluable in both pairs;
  (iii) (ii) without the calibration types ORN_DM6 and ORN_VA1v.

Resumable: one small file per (dataset, type) in results/screen/<dataset>/; existing files are skipped.
Usage: python src/screen.py [--simulate] [--evaluate]   (default: both)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr, wilcoxon

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiments import load_dataset  # noqa: E402
from lif_torch import simulate  # noqa: E402
from t32_evaluate import type_superclass  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/screen"
SCALES = {"flywire": 1.0, "banc": 0.751, "male_cns": 0.478}  # frozen F1
RATE, N_RUN, T_RUN, K, ACTIVE = 100.0, 10, 1000.0, 20, 1.0
CALIB = {"ORN_DM6", "ORN_VA1v"}


def safe(t: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", t)


def run_simulations(types, device):
    for k, ds in enumerate(["flywire", "banc", "male_cns"]):
        d = OUT / ds
        d.mkdir(parents=True, exist_ok=True)
        todo = [t for t in types if not (d / f"{safe(t)}.parquet").exists()]
        if not todo:
            continue
        neu, conn, _ = load_dataset(ds, "brain_like", "raw", "rule", None)
        conn.w = conn.w * SCALES[ds]
        ct = neu["canonical_type"].astype("string")
        for t in todo:
            stim = np.flatnonzero((ct == t).fillna(False).to_numpy())
            t0 = time.time()
            r = simulate(conn, stim.tolist(), n_trials=N_RUN, t_run_ms=T_RUN, params=dict(r_poi=RATE),
                         seed=1000 * k, device=device).numpy().mean(1) / (T_RUN / 1000)
            nonstim = np.delete(r, stim)
            tm = pd.DataFrame({"canonical_type": ct.to_numpy(), "rate": r}).dropna().groupby("canonical_type")["rate"].mean()
            out = tm.reset_index()
            out.attrs = {}
            out.to_parquet(d / f"{safe(t)}.parquet", index=False)
            meta = dict(dataset=ds, type=t, n_stim=int(len(stim)), n_active_nonstim=int((nonstim > ACTIVE).sum()),
                        frac_active=float((nonstim > ACTIVE).mean()), wall_s=round(time.time() - t0, 1))
            with open(OUT / "sim_log.jsonl", "a") as f:
                f.write(json.dumps(meta) + "\n")
            print(json.dumps(meta), flush=True)


def evaluate(types, n_perm=1000):
    log = pd.read_json(OUT / "sim_log.jsonl", lines=True).drop_duplicates(["dataset", "type"], keep="last")
    log = log.set_index(["dataset", "type"])
    sc = type_superclass()
    rows = []
    rng = np.random.default_rng(0)
    for t in types:
        tm = {ds: pd.read_parquet(OUT / ds / f"{safe(t)}.parquet").set_index("canonical_type")["rate"]
              for ds in ["flywire", "banc", "male_cns"] if (OUT / ds / f"{safe(t)}.parquet").exists()}
        if len(tm) < 3:
            continue
        x = tm["flywire"]
        for other in ["banc", "male_cns"]:
            y = tm[other]
            common = [c for c in x.index.intersection(y.index)
                      if c != t and not (str(t).startswith("JO") and str(c).startswith("JO"))]
            xe, ye = x.reindex(common), y.reindex(common)
            act = (xe > ACTIVE) | (ye > ACTIVE)
            xe, ye = xe[act], ye[act]
            runaway = bool(log.loc[("flywire", t), "frac_active"] > 0.05 or log.loc[(other, t), "frac_active"] > 0.05)
            row = dict(type=t, pair=f"flywire-{other}", n_eval_types=int(len(xe)), runaway=runaway,
                       calibration_type=t in CALIB, n_stim_fw=int(log.loc[("flywire", t), "n_stim"]),
                       n_stim_other=int(log.loc[(other, t), "n_stim"]),
                       frac_active_fw=round(float(log.loc[("flywire", t), "frac_active"]), 5),
                       frac_active_other=round(float(log.loc[(other, t), "frac_active"]), 5))
            if len(xe) < 3:
                rows.append(dict(row, no_response=True))
                continue
            tx = set(xe[xe > ACTIVE].sort_values(ascending=False).index[:K])

            def met(yv):
                rho = spearmanr(xe.to_numpy(), yv.to_numpy()).statistic
                ty = set(yv[yv > ACTIVE].sort_values(ascending=False).index[:K])
                return rho, (len(tx & ty) / len(tx) if tx else np.nan)

            o_rho, o_top = met(ye)
            grp = sc.reindex(ye.index).fillna("unknown").to_numpy()
            gidx = [np.flatnonzero(grp == g) for g in np.unique(grp)]
            vals = ye.to_numpy()
            nr = np.empty(n_perm)
            nt = np.empty(n_perm)
            for i in range(n_perm):
                v = vals.copy()
                for ix in gidx:
                    v[ix] = vals[rng.permutation(ix)]
                nr[i], nt[i] = met(pd.Series(v, index=ye.index))
            okr = nr[~np.isnan(nr)]
            okt = nt[~np.isnan(nt)]
            rows.append(dict(row, no_response=False, spearman=round(float(o_rho), 4) if o_rho == o_rho else np.nan,
                             top20_overlap=o_top,
                             p_rho=(1 + (okr >= o_rho).sum()) / (1 + len(okr)) if o_rho == o_rho and len(okr) else np.nan,
                             p_top20=(1 + (okt >= o_top).sum()) / (1 + len(okt)) if o_top == o_top and len(okt) else np.nan))
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "screen_agreement.csv", index=False)
    ev = res[(~res.no_response) & (~res.runaway) & res.spearman.notna()]
    summ = {}
    for pair, g in ev.groupby("pair"):
        summ[f"(i) {pair}: n evaluable"] = int(len(g))
        summ[f"(i) {pair}: fraction beating null (a), p<0.05"] = round(float((g.p_rho < 0.05).mean()), 3)
        summ[f"(i) {pair}: median rho"] = round(float(g.spearman.median()), 3)
    for label, sub in [("(ii) all evaluable types", ev), ("(iii) without calibration types", ev[~ev.calibration_type])]:
        w = sub.pivot(index="type", columns="pair", values="spearman").dropna()
        if len(w) >= 5:
            dlt = w["flywire-banc"] - w["flywire-male_cns"]
            st = wilcoxon(dlt)
            summ[f"{label}: n paired"] = int(len(w))
            summ[f"{label}: median rho(FW-BANC) - rho(FW-maleCNS)"] = round(float(dlt.median()), 4)
            summ[f"{label}: Wilcoxon p (two-sided)"] = float(st.pvalue)
    (OUT / "screen_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ, indent=1))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--evaluate", action="store_true")
    ap.add_argument("--types", nargs="*", default=None, help="subset (testing only)")
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    a = ap.parse_args()
    types = a.types or json.loads((ROOT / "config/screen_types.json").read_text())
    if not (a.simulate or a.evaluate):
        a.simulate = a.evaluate = True
    if a.simulate:
        run_simulations(types, a.device)
    if a.evaluate:
        evaluate(types)
    return 0


if __name__ == "__main__":
    sys.exit(main())
