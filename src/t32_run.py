"""T3.2 runner with the FROZEN settings of notes/calibration.md ("Frozen 2026-12-05").

For each connectome it builds the validated PyTorch LIF model, scales the
weights by the frozen per-dataset scale, and runs the seven frozen conditions
(sugar, water, sugar+bitter, sugar+ir94e, jo_all, jo_ce, jo_f). It saves every
neuron's firing rate, so the same runs feed both the replication table
(src/t32_evaluate.py) and the agreement analysis.

Stimulus sets (frozen F2)
-------------------------
* FlyWire "exact": Shiu's own neuron lists (config/stimuli_flywire783.json).
* FlyWire "lfl" (like-for-like, secondary): the same sets as used for BANC
  and the male CNS.
* BANC and the male CNS: taste = all neurons with the (canonical type, side)
  pairs of Shiu's list in v783; grooming = JO-C/E and/or JO-F group, side left.

Usage (CPU, small):   python src/t32_run.py --scales primary --n_run 30
Sensitivity:          python src/t32_run.py --scales ruleC --n_run 10 --datasets banc male_cns
Null (T4.2):          python src/t32_run.py --scales primary --n_run 10 --datasets banc --shuffle_seed 1
Outputs: results/xconn/t32/<tag>/rates_<dataset>.parquet, info.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiments import exact_sets, load_dataset  # noqa: E402
from lif_torch import DEFAULT_PARAMS, simulate  # noqa: E402

R1_TARGET = 5024  # FlyWire's R1 response at scale 1 (results/calibration/scales.csv)


def r1_response(conn, neu, scale, device):
    """Non-stimulated neurons > 1 Hz under R1 (ORN DM6+VA1v, 100 Hz, 4 x 500 ms, seed 7), as in calibrate.py."""
    stim = np.flatnonzero(neu["canonical_type"].astype("string").isin(["ORN_DM6", "ORN_VA1v"]).fillna(False).to_numpy())
    p = dict(r_poi=100.0, w_syn=DEFAULT_PARAMS["w_syn"] * scale, f_poi=DEFAULT_PARAMS["f_poi"] / scale)
    r = simulate(conn, stim.tolist(), n_trials=4, t_run_ms=500.0, params=p, seed=7, device=device).numpy().mean(1) / 0.5
    r[stim] = 0
    return int((r > 1.0).sum())


def rescale_rule_d(conn, neu, device, lo=0.05, hi=20.0, steps=12):
    """Amendment 1, null (b): log-bisection for the scale whose R1 response matches R1_TARGET (+-10%)."""
    trace = []
    best = None
    for _ in range(steps):
        mid = float(np.sqrt(lo * hi))
        n = r1_response(conn, neu, mid, device)
        trace.append((round(mid, 4), n))
        if best is None or abs(n - R1_TARGET) < abs(best[1] - R1_TARGET):
            best = (mid, n)
        if abs(n - R1_TARGET) <= 0.1 * R1_TARGET:
            break
        lo, hi = (mid, hi) if n < R1_TARGET else (lo, mid)
    matched = abs(best[1] - R1_TARGET) <= 0.1 * R1_TARGET
    return best[0], best[1], matched, trace

ROOT = Path(__file__).resolve().parents[1]
STD = ROOT / "data/std"
OUT = ROOT / "results/xconn/t32"

# Frozen F1
SCALES = {
    "primary": {"flywire": 1.0, "banc": 0.751, "male_cns": 0.478},
    "ruleC": {"flywire": 1.0, "banc": 0.716, "male_cns": 0.453},
    "raw": {"flywire": 1.0, "banc": 1.0, "male_cns": 1.0},
    # Amendment 2 (EXPLORATORY, post-freeze): male CNS sugar->MN9 window found in the round-4 diagnosis
    "explA2_065": {"flywire": 1.0, "banc": 0.751, "male_cns": 0.65},
    "explA2_070": {"flywire": 1.0, "banc": 0.751, "male_cns": 0.70},
}
# Frozen F3: condition -> (stimulus set at r_poi, rate, second set at r_poi2, rate2)
CONDITIONS = {
    "sugar": ("sugar", 100.0, None, 0.0),
    "water": ("water", 160.0, None, 0.0),
    "sugar+bitter": ("sugar", 100.0, "bitter", 200.0),
    "sugar+ir94e": ("sugar", 100.0, "ir94e", 200.0),
    "jo_all": ("jo_all", 160.0, None, 0.0),
    "jo_ce": ("jo_ce", 150.0, None, 0.0),
    "jo_f": ("jo_f", 150.0, None, 0.0),
}
READOUTS = {"MN9": "CB0701", "aDN1": "DNg62", "aDN2": "DNge078", "aBN1": "SAD093"}


def stim_masks(ds: str, neu: pd.DataFrame, fw_neu: pd.DataFrame, fw_mode: str, side: str = "frozen") -> dict:
    """set name -> boolean mask over neu (frozen F2).
    side="frozen" uses the frozen sides (taste: the sides of Shiu's lists in v783 = left; JO: left).
    side="right" / "both" is the EXPLORATORY side swap (Amendment 2) for non-FlyWire datasets."""
    ex = exact_sets(fw_neu)
    stim = json.loads((ROOT / "config/stimuli_flywire783.json").read_text())
    jo = pd.read_parquet(STD / ds / "jo_groups.parquet")
    left = (neu["side"] == "left").fillna(False).to_numpy()
    ce_ids = set(jo.loc[jo["group_JO-C/E"].astype(bool), "id"])
    f_ids = set(jo.loc[jo["group_JO-F"].astype(bool), "id"])
    m = {}
    exact = ds == "flywire" and fw_mode == "exact"
    for key in ("sugar", "water", "bitter", "ir94e"):
        ids, pairs = ex[key]
        if exact:
            m[key] = neu["id"].isin(ids).to_numpy()
        else:
            mk = np.zeros(len(neu), bool)
            for t, sd in pairs:
                sd_ok = (neu["side"] == sd) if side == "frozen" else \
                    ((neu["side"] == "right") if side == "right" else neu["side"].isin(["left", "right"]))
                mk |= ((neu["canonical_type"] == t) & sd_ok).fillna(False).to_numpy()
            m[key] = mk
    if exact:
        m["jo_ce"] = neu["id"].isin(stim["jon_ce_shiu"]["ids"]).to_numpy()
        m["jo_f"] = neu["id"].isin(stim["jon_f_shiu"]["ids"]).to_numpy()
    else:
        sel = left if side == "frozen" else ((neu["side"] == "right").fillna(False).to_numpy() if side == "right"
                                             else np.ones(len(neu), bool))
        m["jo_ce"] = neu["id"].isin(ce_ids).to_numpy() & sel
        m["jo_f"] = neu["id"].isin(f_ids).to_numpy() & sel
    m["jo_all"] = m["jo_ce"] | m["jo_f"]
    return m


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--datasets", nargs="+", default=["flywire", "banc", "male_cns"])
    ap.add_argument("--conditions", nargs="+", default=list(CONDITIONS))
    ap.add_argument("--scales", default="primary", choices=list(SCALES))
    ap.add_argument("--fw_modes", nargs="+", default=["exact", "lfl"], help="FlyWire stimulus sets to run")
    ap.add_argument("--n_run", type=int, default=30)
    ap.add_argument("--t_run", type=float, default=1000.0)
    ap.add_argument("--shuffle_seed", type=int, default=None, help="T4.2 null: shuffle non-FlyWire datasets")
    ap.add_argument("--side", default="frozen", choices=["frozen", "right", "both"],
                    help="EXPLORATORY (Amendment 2): stimulus side for non-FlyWire datasets")
    ap.add_argument("--rescale_r1", action="store_true",
                    help="Amendment 1 null (b): re-scale (shuffled) non-FlyWire datasets to the R1 target by rule D")
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    gv = ROOT / "results/gpu_validation.md"
    if not gv.exists() or "Overall: **PASS**" not in gv.read_text():
        raise SystemExit("Refusing to run: validation has not passed (CLAUDE.md).")
    tag = a.tag or f"{a.scales}_n{a.n_run}" + (f"_shuf{a.shuffle_seed}" if a.shuffle_seed is not None else "") \
        + ("_r1" if a.rescale_r1 else "") + (f"_side{a.side}" if a.side != "frozen" else "")
    out = OUT / tag
    out.mkdir(parents=True, exist_ok=True)
    info_path = out / "info.json"
    info = json.loads(info_path.read_text()) if info_path.exists() else {"runs": {}}
    info["args"] = vars(a)
    fw_neu, _, _ = load_dataset("flywire", "brain_like", "raw", "rule", None)
    for k, ds in enumerate(a.datasets):
        shuf = a.shuffle_seed if (a.shuffle_seed is not None and ds != "flywire") else None
        neu, conn, dinfo = load_dataset(ds, "brain_like", "raw", "rule", None, shuffle_seed=shuf)
        scale = SCALES[a.scales][ds]
        if a.rescale_r1 and ds != "flywire":
            scale, n_r1, matched, trace = rescale_rule_d(conn, neu, a.device)
            info.setdefault("rescale", {})[ds] = dict(scale=round(scale, 4), r1_n_active=n_r1, matched=matched,
                                                       trace=trace)
            print(json.dumps({"dataset": ds, "rescale": info["rescale"][ds]}), flush=True)
        conn.w = conn.w * scale
        ro = {r: np.flatnonzero((neu["canonical_type"] == t).fillna(False).to_numpy()) for r, t in READOUTS.items()}
        for mode in (a.fw_modes if ds == "flywire" else ["equiv"]):
            name = ds if mode in ("exact", "equiv") else f"{ds}_{mode}"
            masks = stim_masks(ds, neu, fw_neu, "exact" if mode == "exact" else "lfl",
                               side=a.side if ds != "flywire" else "frozen")
            df = neu[["id", "canonical_type", "side"]].copy()
            for cond in a.conditions:
                s1, r1, s2, r2 = CONDITIONS[cond]
                i1 = np.flatnonzero(masks[s1])
                i2 = np.flatnonzero(masks[s2]) if s2 else np.array([], int)
                t0 = time.time()
                c = simulate(conn, i1.tolist(), n_trials=a.n_run, t_run_ms=a.t_run,
                             params=dict(r_poi=r1, r_poi2=r2), exc2=i2.tolist() or None,
                             seed=1000 * k, device=a.device).numpy() / (a.t_run / 1000)
                r, sd = c.mean(1), c.std(1)
                df[cond], df[cond + "_sd"] = r, sd
                stim_idx = np.union1d(i1, i2)
                rec = dict(dataset=name, condition=cond, scale=scale, n_stim=int(len(i1)), n_stim2=int(len(i2)),
                           stim_types=sorted(neu["canonical_type"].iloc[stim_idx].dropna().astype(str).unique().tolist()),
                           n_active_nonstim=int((np.delete(r, stim_idx) > 1.0).sum()),
                           readouts={rn: [round(float(x), 3) for x in r[ix]] for rn, ix in ro.items()},
                           readouts_sd={rn: [round(float(x), 3) for x in sd[ix]] for rn, ix in ro.items()},
                           readout_sides={rn: neu["side"].iloc[ix].fillna("?").tolist() for rn, ix in ro.items()},
                           wall_s=round(time.time() - t0, 1), n_run=a.n_run, shuffle_seed=shuf)
                info["runs"][f"{name}|{cond}"] = rec
                print(json.dumps({x: rec[x] for x in ("dataset", "condition", "n_stim", "n_stim2",
                                                     "n_active_nonstim", "readouts", "wall_s")}), flush=True)
                info_path.write_text(json.dumps(info, indent=1))
            df.to_parquet(out / f"rates_{name}.parquet", index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
