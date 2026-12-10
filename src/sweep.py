"""T4.1 robustness sweep (meant for the H100; a CPU smoke test is possible with tiny settings).

The grid covers:
* normalisation:
  - "count" (frozen): weight = signed synapse count;
  - "input_fraction": weight = signed count / all input synapses of the target, times the dataset's mean input.
    Every neuron then receives the same total input weight;
* synapse threshold: drop connections with fewer than T synapses (T = 1, 3, 5);
* edge-noise bootstrap: replace each count n by a Poisson(n) draw (seed b). 0 = no noise;
* simulation seed.

**Calibration in every variant.** Each dataset, FlyWire included, is re-scaled with rule D: its R1 response is
matched to FlyWire's frozen R1 target (5,024 active neurons). Each variant is therefore calibrated in the same
pre-specified way as the frozen analysis. FlyWire is no longer fixed at x1 here, because thresholds and noise
change FlyWire too.

For each variant the script runs the frozen conditions with the frozen stimulus sets. It writes per-dataset rates
plus info.json in the same format as src/t32_run.py, then a replication table (P1-P7) and the agreement
metrics (Spearman, top-20) with null (a) p-values.

Usage (H100):
  python src/sweep.py --device cuda --n_run 30
CPU smoke test:
  python src/sweep.py --norms count --thresholds 5 --noise 0 --n_run 1 --t_run 100 --conditions sugar --rescale_steps 3
Outputs: results/sweep/<variant>/..., results/sweep/summary_replication.csv, results/sweep/summary_agreement.csv
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lif_torch import Connectome, simulate  # noqa: E402
from t32_evaluate import agreement, label_perm_null, replication, type_superclass  # noqa: E402
from t32_run import CONDITIONS, READOUTS, rescale_rule_d, stim_masks  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STD = ROOT / "data/std"
OUT = ROOT / "results/sweep"


def build(ds, norm, thr, noise_seed, device):
    neu = pd.read_parquet(STD / ds / "neurons.parquet").merge(
        pd.read_parquet(STD / ds / "canonical_types.parquet"), on="id", how="left")
    neu = neu[neu["region"].isin(["brain", "optic", "neck"])].reset_index(drop=True)
    idx = pd.Series(np.arange(len(neu)), index=neu["id"].to_numpy())
    e = pd.read_parquet(STD / ds / "edges.parquet", columns=["pre", "post", "n_syn"])
    e = e[e["pre"].isin(idx.index) & e["post"].isin(idx.index)]
    n = e["n_syn"].to_numpy().astype(np.float64)
    if noise_seed:
        n = np.random.default_rng(noise_seed).poisson(n).astype(np.float64)
    keep = n >= thr
    pre, post, n = idx.loc[e["pre"]].to_numpy()[keep], idx.loc[e["post"]].to_numpy()[keep], n[keep]
    w = n * neu["sign"].to_numpy().astype(np.float64)[pre]
    if norm == "input_fraction":
        tot = np.bincount(post, weights=n, minlength=len(neu))
        w = w / np.maximum(tot[post], 1) * (n.sum() / len(neu))
    return neu, Connectome.from_edges(len(neu), pre, post, w.astype(np.float32), device=device)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--datasets", nargs="+", default=["flywire", "banc", "male_cns"])
    ap.add_argument("--norms", nargs="+", default=["count", "input_fraction"])
    ap.add_argument("--thresholds", type=int, nargs="+", default=[1, 3, 5])
    ap.add_argument("--noise", type=int, nargs="+", default=[0, 1, 2, 3], help="0 = none; k>0 = Poisson seed k")
    ap.add_argument("--sim_seeds", type=int, nargs="+", default=[0])
    ap.add_argument("--conditions", nargs="+", default=list(CONDITIONS))
    ap.add_argument("--n_run", type=int, default=30)
    ap.add_argument("--t_run", type=float, default=1000.0)
    ap.add_argument("--rescale_steps", type=int, default=12)
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    a = ap.parse_args()
    gv = ROOT / "results/gpu_validation.md"
    if not gv.exists() or "Overall: **PASS**" not in gv.read_text():
        raise SystemExit("Refusing to run: validation has not passed (CLAUDE.md).")
    sc = type_superclass()
    rep_all, agr_all = [], []
    for norm, thr, noise, sseed in itertools.product(a.norms, a.thresholds, a.noise, a.sim_seeds):
        var = f"{norm}_thr{thr}_noise{noise}_seed{sseed}"
        out = OUT / var
        out.mkdir(parents=True, exist_ok=True)
        done_flag = out / "DONE.json"
        if done_flag.exists() and json.loads(done_flag.read_text()).get("n_run") == a.n_run \
                and all((out / f"rates_{ds}.parquet").exists() for ds in a.datasets):
            # resumable: a finished variant is not re-simulated; its saved rates are re-evaluated
            info = json.loads((out / "info.json").read_text())
            runs = info["runs"]
            rates = {ds: pd.read_parquet(out / f"rates_{ds}.parquet") for ds in a.datasets}
            print(json.dumps({"variant": var, "skipped": "already done"}), flush=True)
        else:
            runs, rates = simulate_variant(a, var, out, norm, thr, noise, sseed)
            done_flag.write_text(json.dumps({"n_run": a.n_run, "t_run": a.t_run, "finished": time.ctime()}))
        for ds in a.datasets:
            for r in replication(runs, ds, var):
                rep_all.append(r)
            if ds == "flywire" or "flywire" not in rates:
                continue
            for cond in a.conditions:
                g = agreement(rates["flywire"], runs, "flywire", rates[ds], runs, ds, cond)
                nl = label_perm_null(rates["flywire"], runs, "flywire", rates[ds], runs, ds, cond, sc, n_perm=1000)
                agr_all.append(dict(variant=var, pair=f"flywire-{ds}", condition=cond, **g,
                                    null_a_p_rho=nl["p_rho"], null_a_p_top20=nl["p_top20"]))
        pd.DataFrame(rep_all).to_csv(OUT / "summary_replication.csv", index=False)
        pd.DataFrame(agr_all).to_csv(OUT / "summary_agreement.csv", index=False)
    return 0


def simulate_variant(a, var, out, norm, thr, noise, sseed):
    runs, rates, info = {}, {}, {"variant": var, "rescale": {}}
    fw_neu = None
    if True:
        for k, ds in enumerate(a.datasets):
            neu, conn = build(ds, norm, thr, noise, a.device)
            if ds == "flywire":
                fw_neu = neu
            scale, n_r1, ok, trace = rescale_rule_d(conn, neu, a.device, steps=a.rescale_steps)
            info["rescale"][ds] = dict(scale=round(scale, 4), r1_n_active=n_r1, matched=ok, trace=trace)
            conn.w = conn.w * scale
            masks = stim_masks(ds, neu, fw_neu, "exact" if ds == "flywire" else "lfl")
            ro = {r: np.flatnonzero((neu["canonical_type"] == t).fillna(False).to_numpy()) for r, t in READOUTS.items()}
            df = neu[["id", "canonical_type", "side"]].copy()
            for cond in a.conditions:
                s1, r1, s2, r2 = CONDITIONS[cond]
                i1 = np.flatnonzero(masks[s1])
                i2 = np.flatnonzero(masks[s2]) if s2 else np.array([], int)
                t0 = time.time()
                c = simulate(conn, i1.tolist(), n_trials=a.n_run, t_run_ms=a.t_run, params=dict(r_poi=r1, r_poi2=r2),
                             exc2=i2.tolist() or None, seed=1000 * k + sseed, device=a.device).numpy() / (a.t_run / 1000)
                r = c.mean(1)
                df[cond] = r
                stim_idx = np.union1d(i1, i2)
                runs[f"{ds}|{cond}"] = dict(
                    n_stim=int(len(i1)), stim_types=sorted(neu["canonical_type"].iloc[stim_idx].dropna().astype(str).unique()),
                    readouts={rn: [round(float(x), 3) for x in r[ix]] for rn, ix in ro.items()},
                    n_active_nonstim=int((np.delete(r, stim_idx) > 1.0).sum()), wall_s=round(time.time() - t0, 1))
                print(json.dumps({"variant": var, "dataset": ds, "condition": cond, "scale": round(scale, 4),
                                  **{x: runs[f"{ds}|{cond}"][x] for x in ("readouts", "n_active_nonstim", "wall_s")}}),
                      flush=True)
            df.to_parquet(out / f"rates_{ds}.parquet", index=False)
            rates[ds] = df
        info["runs"] = runs
        (out / "info.json").write_text(json.dumps(info, indent=1))
    return runs, rates


if __name__ == "__main__":
    sys.exit(main())
