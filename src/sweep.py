"""T4.1 robustness sweep (CPU; first run 2026-12-07/09; Amendment 4 re-run prepared 2026-12-15).

The grid covers:
* normalisation:
  - "count" (frozen): weight = signed synapse count;
  - "input_fraction": weight = signed count / all input synapses of the target, times the dataset's mean input.
    Every neuron then receives the same total input weight;
* synapse threshold: drop connections with fewer than T synapses (T = 1, 3, 5);
* edge-noise bootstrap: replace each count n by a Poisson(n) draw (seed b). 0 = no noise;
* simulation seed.

**Calibration in every variant.** Each dataset, FlyWire included, is re-scaled so that its response to the
R1 reference stimulus matches FlyWire's frozen R1 target (5,024 active neurons). Two procedures exist:

* `--calibration v1` (the first sweep, results/sweep/): log-bisection that stops within +-10% of the target and
  otherwise silently uses the closest scale (t32_run.rescale_rule_d). It failed for most input_fraction variants
  (see results/sweep/a4_calibration_diagnosis.csv).
* `--calibration a4` (Amendment 4, notes/calibration.md): rule D with the frozen validity checks, and the frozen
  fallback to rule C for the whole variant when D is not valid for every dataset (src/calib_a4.py). Requires
  `--out` to be a new folder (not results/sweep).

For each variant the script runs the frozen conditions with the frozen stimulus sets, then writes a replication
table (P1-P7) and the agreement metrics (Spearman, top-20) with null (a) p-values.

Outputs (folder --out):
  <variant>/info.json, <variant>/DONE.json        (committed)
  <variant>/calib_<dataset>.json, runs_<dataset>.json (a4 only; per-dataset checkpoints, committed)
  summary_replication.csv, summary_agreement.csv  (rebuilt from ALL finished variants in --out, so a later call
                                                   with other variants never drops earlier rows)
  summary_calibration.csv                         (a4 only)
Per-neuron rates: --rates_dir/<variant>/rates_<dataset>.parquet. For a4 the default is
results_local/sweep_a4_rates/ (git-ignored, back it up yourself). For v1 the old location <variant>/ is kept.

Resumable: a finished variant has DONE.json; with a4, finished calibrations and finished datasets inside a variant
are also skipped on restart.

Usage
  first sweep (as run):  python src/sweep.py --device cpu --n_run 30
  Amendment 4:           python src/sweep.py --calibration a4 --norms input_fraction --out results/sweep_a4 --n_run 30
  A4 count check:        python src/sweep.py --calibration a4 --norms count --out results/sweep_a4 \
                             --verify_scales_from results/sweep        (R1 checks only, no condition runs)
  CPU smoke test:        python src/sweep.py --norms count --thresholds 5 --noise 0 --n_run 1 --t_run 100 \
                             --conditions sugar --rescale_steps 3
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calib_a4  # noqa: E402
from lif_torch import Connectome, simulate  # noqa: E402
from t32_evaluate import agreement, label_perm_null, replication, type_superclass  # noqa: E402
from t32_run import CONDITIONS, READOUTS, r1_response, rescale_rule_d, stim_masks  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STD = ROOT / "data/std"
OUT_V1 = ROOT / "results/sweep"
DATASETS = ["flywire", "banc", "male_cns"]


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
    conn = Connectome.from_edges(len(neu), pre, post, w.astype(np.float32), device=device)
    conn.mean_abs_in_weight = float(np.abs(w).sum() / len(neu))  # for rule A (a4 last resort)
    return neu, conn


def wjson(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1))
    os.replace(tmp, path)  # atomic: a crash never leaves a half-written checkpoint


# ----------------------------------------------------------------------------- simulation of one dataset
def run_conditions(a, var, ds, k, neu, conn, fw_neu, sseed, scale):
    masks = stim_masks(ds, neu, fw_neu, "exact" if ds == "flywire" else "lfl")
    ro = {r: np.flatnonzero((neu["canonical_type"] == t).fillna(False).to_numpy()) for r, t in READOUTS.items()}
    df = neu[["id", "canonical_type", "side"]].copy()
    runs = {}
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
    return runs, df


def simulate_variant_v1(a, var, out, rates_dir, norm, thr, noise, sseed):
    runs, rates, info = {}, {}, {"variant": var, "rescale": {}}
    fw_neu = None
    for k, ds in enumerate(a.datasets):
        neu, conn = build(ds, norm, thr, noise, a.device)
        if ds == "flywire":
            fw_neu = neu
        scale, n_r1, ok, trace = rescale_rule_d(conn, neu, a.device, steps=a.rescale_steps)
        info["rescale"][ds] = dict(scale=round(scale, 4), r1_n_active=n_r1, matched=ok, trace=trace)
        conn.w = conn.w * scale
        r, df = run_conditions(a, var, ds, k, neu, conn, fw_neu, sseed, scale)
        runs.update(r)
        df.to_parquet(rates_dir / f"rates_{ds}.parquet", index=False)
        rates[ds] = df
    info["runs"] = runs
    wjson(out / "info.json", info)
    return runs, rates


# ----------------------------------------------------------------------------- Amendment 4
def r1_fn(conn, neu, device):
    return lambda s: r1_response(conn, neu, s, device)


def reference_s_star(a) -> float:
    """s* of the frozen FlyWire network (count, thr 1, no noise) with the A4 Step 3 (cached in --out)."""
    p = a.out / "reference_s_star.json"
    if p.exists():
        return json.loads(p.read_text())["s_star_ref"]
    neu, conn = build("flywire", "count", 1, 0, a.device)
    ev = calib_a4.Evaluator(r1_fn(conn, neu, a.device))
    r = calib_a4.runaway_onset(ev, len(neu))
    if r["s_star"] is None:
        raise SystemExit(f"reference s* not found: {r}")
    wjson(p, dict(s_star_ref=r["s_star"], frozen_calibrate_py_value=calib_a4.S_STAR_FW_FROZEN, **r,
                  trace=ev.trace, n_neurons=len(neu), finished=time.ctime()))
    print(json.dumps({"reference_s_star": r["s_star"]}), flush=True)
    return r["s_star"]


def calibrate_variant_a4(a, var, out, norm, thr, noise):
    """Steps 1-3 of calib_a4 for every dataset; per-dataset checkpoints calib_<ds>.json."""
    per = {}
    cache = {}
    for ds in a.datasets:
        p = out / f"calib_{ds}.json"
        if p.exists():
            per[ds] = json.loads(p.read_text())
            continue
        t0 = time.time()
        neu, conn = build(ds, norm, thr, noise, a.device)
        ev = calib_a4.Evaluator(r1_fn(conn, neu, a.device))
        d = calib_a4.rule_d(ev, len(neu), target=a.target)
        per[ds] = dict(dataset=ds, n_neurons=len(neu), mean_abs_in_weight=conn.mean_abs_in_weight, **d,
                       trace=ev.trace, wall_s=round(time.time() - t0, 1))
        wjson(p, per[ds])
        cache[ds] = (neu, conn, ev)
        print(json.dumps({"variant": var, "dataset": ds, "rule_D": {x: per[ds].get(x) for x in
                                                                   ("s_D", "d_valid", "d_reason")}}), flush=True)
    if not all(v["d_valid"] for v in per.values()):
        s_ref = reference_s_star(a)
        for ds in a.datasets:
            if "s_star_reason" in per[ds]:
                continue
            t0 = time.time()
            neu, conn, ev = cache.get(ds) or (None, None, None)
            if ev is None:
                neu, conn = build(ds, norm, thr, noise, a.device)
                ev = calib_a4.Evaluator(r1_fn(conn, neu, a.device), trace=per[ds]["trace"])
            r = calib_a4.runaway_onset(ev, len(neu))
            per[ds].update(r)
            if r["s_star"]:
                per[ds]["s_C"] = r["s_star"] / s_ref
                per[ds]["r1_at_s_C"] = ev(per[ds]["s_C"])
            per[ds]["trace"] = ev.trace
            per[ds]["wall_s"] = round(per[ds]["wall_s"] + time.time() - t0, 1)
            wjson(out / f"calib_{ds}.json", per[ds])
            print(json.dumps({"variant": var, "dataset": ds, "rule_C": {x: per[ds].get(x) for x in
                                                                       ("s_star", "s_C", "r1_at_s_C")}}), flush=True)
    else:
        s_ref = None
    dec = calib_a4.decide(per, s_ref)
    wjson(out / "calibration_decision.json", dict(variant=var, s_star_ref=s_ref, decision=dec))
    return per, dec


def simulate_variant_a4(a, var, out, rates_dir, norm, thr, noise, sseed):
    per, dec = calibrate_variant_a4(a, var, out, norm, thr, noise)
    runs, rates, fw_neu = {}, {}, None
    for k, ds in enumerate(a.datasets):
        rp, jp = rates_dir / f"rates_{ds}.parquet", out / f"runs_{ds}.json"
        if jp.exists() and rp.exists() and json.loads(jp.read_text()).get("n_run") == a.n_run:
            runs.update(json.loads(jp.read_text())["runs"])
            rates[ds] = pd.read_parquet(rp)
            print(json.dumps({"variant": var, "dataset": ds, "skipped": "already simulated"}), flush=True)
            continue
        neu, conn = build(ds, norm, thr, noise, a.device)
        if fw_neu is None:  # FlyWire's neuron table defines the frozen stimulus sets of every dataset
            fw_neu = neu if ds == "flywire" else build("flywire", norm, thr, noise, a.device)[0]
        scale = dec[ds]["scale"]
        conn.w = conn.w * scale
        r, df = run_conditions(a, var, ds, k, neu, conn, fw_neu, sseed, scale)
        df.to_parquet(rp, index=False)
        wjson(jp, dict(n_run=a.n_run, t_run=a.t_run, rule=dec[ds]["rule"], scale=scale, runs=r,
                       finished=time.ctime()))
        runs.update(r)
        rates[ds] = df
    info = {"variant": var, "calibration": "a4", "decision": dec,
            "rescale": {ds: dict(rule=dec[ds]["rule"], scale=round(dec[ds]["scale"], 4), flag=dec[ds]["flag"],
                                 s_D=per[ds].get("s_D"), d_valid=per[ds].get("d_valid"),
                                 d_reason=per[ds].get("d_reason"), s_star=per[ds].get("s_star"),
                                 r1_at_s_C=per[ds].get("r1_at_s_C"), trace=per[ds]["trace"])
                        for ds in a.datasets},
            "runs": runs}
    wjson(out / "info.json", info)
    return runs, rates


def verify_variant_a4(a, var, out, norm, thr, noise):
    """Count-variant check: are the scales of the first sweep valid under the A4 rule-D checks?"""
    old = json.loads((a.verify_scales_from / var / "info.json").read_text())["rescale"]
    res = {}
    for ds in a.datasets:
        p = out / f"verify_{ds}.json"
        if p.exists():
            res[ds] = json.loads(p.read_text())
            continue
        t0 = time.time()
        neu, conn = build(ds, norm, thr, noise, a.device)
        s0 = float(old[ds]["scale"])
        ev = calib_a4.Evaluator(r1_fn(conn, neu, a.device))
        nm, n0, npl = ev(s0 / calib_a4.CHECK_STEP), ev(s0), ev(s0 * calib_a4.CHECK_STEP)
        lo_b, hi_b = (1 - calib_a4.CHECK_BAND) * a.target, (1 + calib_a4.CHECK_BAND) * a.target
        in_band = abs(n0 - a.target) <= calib_a4.BAND * a.target
        ok_i = nm < npl and lo_b <= nm <= hi_b and lo_b <= npl <= hi_b
        ok_ii = npl <= calib_a4.RUNAWAY * len(neu)
        res[ds] = dict(dataset=ds, scale_first_sweep=s0, r1_first_sweep=old[ds]["r1_n_active"],
                       r1_now=n0, r1_minus2pct=nm, r1_plus2pct=npl, in_band=bool(in_band), d_i=bool(ok_i),
                       d_ii=bool(ok_ii), verified=bool(in_band and ok_i and ok_ii),
                       reproduced_exactly=bool(n0 == old[ds]["r1_n_active"]), wall_s=round(time.time() - t0, 1))
        wjson(p, res[ds])
        print(json.dumps({"variant": var, **res[ds]}), flush=True)
    wjson(out / "DONE_verify.json", dict(finished=time.ctime(), verified_all=all(v["verified"] for v in res.values())))
    return res


# ----------------------------------------------------------------------------- summaries
def rebuild_summaries(a, sc):
    """Rebuild the summary tables from every finished variant folder in --out (never from this call only)."""
    rep_all, agr_all, cal_all, ver_all = [], [], [], []
    for vdir in sorted(p for p in a.out.iterdir() if p.is_dir()):
        var = vdir.name
        if (vdir / "DONE_verify.json").exists():
            for f in sorted(vdir.glob("verify_*.json")):
                ver_all.append(dict(variant=var, **json.loads(f.read_text())))
        if not (vdir / "DONE.json").exists():
            continue
        info = json.loads((vdir / "info.json").read_text())
        runs = info["runs"]
        for ds in DATASETS:
            if any(k.startswith(f"{ds}|") for k in runs):
                rep_all += replication(runs, ds, var)
            r = info["rescale"].get(ds)
            if r is not None:
                cal_all.append(dict(variant=var, dataset=ds, **{k: v for k, v in r.items() if k != "trace"},
                                    n_r1_evaluations=len(r.get("trace", []))))
        agr_all += variant_agreement(a, var, vdir, runs, sc)
    if rep_all:
        pd.DataFrame(rep_all).to_csv(a.out / "summary_replication.csv", index=False)
    if agr_all:
        pd.DataFrame(agr_all).to_csv(a.out / "summary_agreement.csv", index=False)
    if a.calibration == "a4" and cal_all:
        pd.DataFrame(cal_all).to_csv(a.out / "summary_calibration.csv", index=False)
    if ver_all:
        pd.DataFrame(ver_all).to_csv(a.out / "summary_count_verification.csv", index=False)


def variant_agreement(a, var, vdir, runs, sc) -> list:
    """Agreement + null (a) of one finished variant; cached in <variant>/eval_agreement.csv (computed once)."""
    cache = vdir / "eval_agreement.csv"
    if cache.exists():
        return pd.read_csv(cache).to_dict("records")
    rdir = rates_dir_for(a, var)
    rates = {ds: pd.read_parquet(rdir / f"rates_{ds}.parquet") for ds in DATASETS
             if (rdir / f"rates_{ds}.parquet").exists()}
    rows = []
    if "flywire" not in rates:
        return rows
    for ds in [d for d in DATASETS if d != "flywire" and d in rates]:
        for cond in [c for c in CONDITIONS if f"{ds}|{c}" in runs and f"flywire|{c}" in runs]:
            g = agreement(rates["flywire"], runs, "flywire", rates[ds], runs, ds, cond)
            nl = label_perm_null(rates["flywire"], runs, "flywire", rates[ds], runs, ds, cond, sc, n_perm=1000)
            rows.append(dict(variant=var, pair=f"flywire-{ds}", condition=cond, **g,
                             null_a_p_rho=nl["p_rho"], null_a_p_top20=nl["p_top20"]))
    if rows and a.calibration == "a4":
        pd.DataFrame(rows).to_csv(cache, index=False)
    return rows


def rates_dir_for(a, var) -> Path:
    return (a.rates_dir / var) if a.rates_dir else (a.out / var)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--datasets", nargs="+", default=DATASETS)
    ap.add_argument("--norms", nargs="+", default=["count", "input_fraction"])
    ap.add_argument("--thresholds", type=int, nargs="+", default=[1, 3, 5])
    ap.add_argument("--noise", type=int, nargs="+", default=[0, 1, 2, 3], help="0 = none; k>0 = Poisson seed k")
    ap.add_argument("--sim_seeds", type=int, nargs="+", default=[0])
    ap.add_argument("--conditions", nargs="+", default=list(CONDITIONS))
    ap.add_argument("--n_run", type=int, default=30)
    ap.add_argument("--t_run", type=float, default=1000.0)
    ap.add_argument("--rescale_steps", type=int, default=12, help="v1 only")
    ap.add_argument("--calibration", default="v1", choices=["v1", "a4"])
    ap.add_argument("--out", type=Path, default=None, help="output folder (default results/sweep for v1)")
    ap.add_argument("--rates_dir", type=Path, default=None,
                    help="per-neuron rates folder (default: results_local/sweep_a4_rates for a4; the variant "
                         "folder for v1)")
    ap.add_argument("--verify_scales_from", type=Path, default=None,
                    help="a4 only: re-check the scales of an earlier sweep with the A4 rule-D checks (no condition "
                         "runs)")
    ap.add_argument("--evaluate_only", action="store_true", help="only rebuild the summaries from finished variants")
    ap.add_argument("--smoke_r1_target", type=int, default=0, help=argparse.SUPPRESS)  # synthetic smoke test only
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    a = ap.parse_args()
    gv = ROOT / "results/gpu_validation.md"
    if not gv.exists() or "Overall: **PASS**" not in gv.read_text():
        raise SystemExit("Refusing to run: validation has not passed (CLAUDE.md).")
    a.target = a.smoke_r1_target or calib_a4.TARGET
    if a.out is None:
        if a.calibration == "a4":
            raise SystemExit("--calibration a4 needs --out (e.g. results/sweep_a4); results/sweep is the first sweep.")
        a.out = OUT_V1
    a.out = a.out if a.out.is_absolute() else ROOT / a.out
    if a.calibration == "a4" and a.out.resolve() == OUT_V1.resolve():
        raise SystemExit("Refusing to write Amendment-4 results into results/sweep (the first sweep).")
    if a.calibration == "a4" and a.rates_dir is None:
        a.rates_dir = ROOT / "results_local/sweep_a4_rates"
    if a.rates_dir is not None and not a.rates_dir.is_absolute():
        a.rates_dir = ROOT / a.rates_dir
    if a.verify_scales_from is not None and not a.verify_scales_from.is_absolute():
        a.verify_scales_from = ROOT / a.verify_scales_from
    a.out.mkdir(parents=True, exist_ok=True)
    if a.rates_dir:
        a.rates_dir.mkdir(parents=True, exist_ok=True)
        readme = a.rates_dir / "README.txt"
        if not readme.exists():
            readme.write_text("Per-neuron firing rates of the sweep (one parquet per variant x dataset).\n"
                              "NOT in git (too large; *.parquet is git-ignored). Back this folder up (external "
                              "drive, later Zenodo).\nWithout it, agreement metrics cannot be recomputed.\n")
    sc = type_superclass()
    if not a.evaluate_only:
        for norm, thr, noise, sseed in itertools.product(a.norms, a.thresholds, a.noise, a.sim_seeds):
            var = f"{norm}_thr{thr}_noise{noise}_seed{sseed}"
            out = a.out / var
            out.mkdir(parents=True, exist_ok=True)
            if a.verify_scales_from is not None:
                if a.calibration != "a4":
                    raise SystemExit("--verify_scales_from needs --calibration a4")
                if (out / "DONE_verify.json").exists():
                    print(json.dumps({"variant": var, "skipped": "already verified"}), flush=True)
                    continue
                verify_variant_a4(a, var, out, norm, thr, noise)
                continue
            rdir = rates_dir_for(a, var)
            rdir.mkdir(parents=True, exist_ok=True)
            done_flag = out / "DONE.json"
            if done_flag.exists() and json.loads(done_flag.read_text()).get("n_run") == a.n_run \
                    and all((rdir / f"rates_{ds}.parquet").exists() for ds in a.datasets):
                print(json.dumps({"variant": var, "skipped": "already done"}), flush=True)
                continue
            t0 = time.time()
            if a.calibration == "a4":
                simulate_variant_a4(a, var, out, rdir, norm, thr, noise, sseed)
            else:
                simulate_variant_v1(a, var, out, rdir, norm, thr, noise, sseed)
            wjson(done_flag, {"n_run": a.n_run, "t_run": a.t_run, "calibration": a.calibration,
                              "finished": time.ctime(), "elapsed_s": round(time.time() - t0)})
            rebuild_summaries(a, sc)  # after every variant, so partial results are always readable
    rebuild_summaries(a, sc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
