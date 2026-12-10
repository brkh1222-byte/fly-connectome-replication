"""T3.2  Run Shiu et al.'s stimulation experiments on FlyWire, BANC and the male CNS.

ONLY RUN THIS AFTER src/validate_lif.py PASSES (results/gpu_validation.md).

What it does
------------
For each connectome it builds the same LIF model (src/lif_torch.py, Shiu's
parameters) from the standardised tables in data/std/<dataset>/. It stimulates
a group of sensory neurons chosen by **canonical cell type** (FlyWire type
names, from src/match_types.py) and records every neuron's firing rate.

Choices (all can be changed with flags; defaults are the "small CPU" settings):

* --subset brain_like (default): keep neurons in the brain, optic lobes and the
  neck-crossing neurons (descending/ascending). This mimics FlyWire, which is a
  brain-only dataset in which ascending/descending neurons are cut at the neck.
  VNC-intrinsic and VNC sensory/motor neurons of BANC and the male CNS are dropped.
  ``--subset all`` keeps everything.
* --norm raw (default): weight = signed synapse count x 0.275 mV, exactly as in
  Shiu. ``--norm density`` rescales the per-synapse weight so the dataset's
  mean number of input synapses per neuron matches FlyWire's. This corrects for
  different synapse-detection sensitivity. (More options belong to T4.1.)
* --sign rule (default): GABA/glutamate = inhibitory. For FlyWire,
  ``--sign shiu`` uses Shiu's own signs instead.
* Stimulation: Poisson input at --rate Hz (default 150) to all neurons of the
  stimulus types, on side left, right, or both. Side labels are per dataset and
  may not mean the same thing across datasets (see notes/methods_explained.md),
  so "both" is the safest comparison.

Output: results/xconn/rates_<dataset>.parquet (one row per neuron x experiment)
and results/xconn/replication_table.csv (MN9 response per dataset x experiment).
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
from lif_torch import Connectome, simulate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STD = ROOT / "data/std"
OUT = ROOT / "results/xconn"

STIMULI = {  # experiment -> canonical (FlyWire) types to stimulate
    "sugar": ["LB3b", "LB3c"],
    "water": ["LB3a"],
    "bitter": ["LB1a", "LB1b", "LB1c", "LB1d"],
    "ir94e": ["LB1e"],
}
# Primary stimulus sets (decided 2026-12-05, notes/plan_changes.md): Shiu's exact neuron lists
# (config/stimuli_flywire783.json). On FlyWire the exact IDs are used. On the other datasets the
# "exact-equivalent" set is every neuron with the same (canonical type, side) pairs as Shiu's
# list has in FlyWire v783 (e.g. water = LB3a-left + LB3c-left, because Shiu's water list
# contains 7 neurons that v783 annotates as LB3c). Whole-type sets (STIMULI) are secondary.
EXACT_KEYS = {"sugar": "sugarR_shiu", "water": "water_shiu", "bitter": "bitter_shiu", "ir94e": "ir94e_shiu"}
READOUT = {"MN9": ["CB0701"]}


def exact_sets(fw_neu: pd.DataFrame) -> dict:
    """experiment -> (list of FlyWire IDs, list of (canonical_type, side) pairs those IDs have)."""
    stim = json.loads((ROOT / "config/stimuli_flywire783.json").read_text())
    by_id = fw_neu.set_index("id")
    out = {}
    for exp, key in EXACT_KEYS.items():
        ids = [i for i in stim[key]["ids"] if i in by_id.index]
        pairs = sorted(set(zip(by_id.loc[ids, "canonical_type"].astype(str), by_id.loc[ids, "side"].astype(str))))
        out[exp] = (ids, pairs)
    return out
ACTIVE_HZ = 1.0  # a neuron counts as "activated" if its mean rate exceeds this


def load_dataset(name: str, subset: str, norm: str, sign: str, ref_in_syn: float | None,
                 shuffle_seed: int | None = None):
    neu = pd.read_parquet(STD / name / "neurons.parquet")
    ct = pd.read_parquet(STD / name / "canonical_types.parquet")
    neu = neu.merge(ct, on="id", how="left")
    if subset == "brain_like":
        neu = neu[neu["region"].isin(["brain", "optic", "neck"])]
    neu = neu.reset_index(drop=True)
    e = pd.read_parquet(STD / name / "edges.parquet")
    idx = pd.Series(np.arange(len(neu)), index=neu["id"].to_numpy())
    e = e[e["pre"].isin(idx.index) & e["post"].isin(idx.index)]
    pre, post = idx.loc[e["pre"]].to_numpy(), idx.loc[e["post"]].to_numpy()
    if sign == "shiu":
        if "sign_shiu" not in neu:
            raise SystemExit("--sign shiu only exists for flywire")
        s = neu["sign_shiu"].fillna(neu["sign"]).to_numpy().astype(np.int8)
    else:
        s = neu["sign"].to_numpy().astype(np.int8)
    w = e["n_syn"].to_numpy().astype(np.float32) * s[pre]
    if shuffle_seed is not None:
        # T4.2 null: degree-preserving shuffle. Permuting the targets across all edges keeps every
        # neuron's number of outgoing and incoming edges and its total (signed) output; which
        # neuron it talks to becomes random. Duplicate pairs are summed by the simulator.
        post = np.random.default_rng(shuffle_seed).permutation(post)
    in_syn = e["n_syn"].sum() / len(neu)
    scale = 1.0
    if norm == "density":
        scale = ref_in_syn / in_syn
    conn = Connectome.from_edges(len(neu), pre, post, w * scale)
    info = dict(dataset=name, n_neurons=len(neu), n_edges=len(e), mean_in_syn=round(float(in_syn), 2),
                weight_scale=round(float(scale), 4))
    return neu, conn, info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--datasets", nargs="+", default=["flywire", "banc", "male_cns"])
    ap.add_argument("--experiments", nargs="+", default=list(STIMULI))
    ap.add_argument("--sides", nargs="+", default=["both", "left", "right"],
                    help="only used with --stimset type")
    ap.add_argument("--stimset", default="exact", choices=["exact", "type"],
                    help="exact (primary): Shiu's neuron lists / their (type, side) equivalents; type: whole types")
    ap.add_argument("--weight_scale", nargs="*", default=[],
                    help="per-dataset extra weight scale, e.g. banc=0.8 male_cns=0.4 (calibration, T3.0)")
    ap.add_argument("--rate", type=float, default=150.0)
    ap.add_argument("--n_run", type=int, default=10)
    ap.add_argument("--t_run", type=float, default=1000.0)
    ap.add_argument("--subset", default="brain_like", choices=["brain_like", "all"])
    ap.add_argument("--norm", default="raw", choices=["raw", "density"])
    ap.add_argument("--sign", default="rule", choices=["rule", "shiu"])
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()

    if not (ROOT / "results/gpu_validation.md").exists() or "Overall: **PASS**" not in \
            (ROOT / "results/gpu_validation.md").read_text():
        raise SystemExit("Refusing to run: results/gpu_validation.md does not report an overall PASS (CLAUDE.md).")

    OUT.mkdir(parents=True, exist_ok=True)
    tag = a.tag or f"{a.subset}_{a.norm}_{a.sign}_{int(a.rate)}Hz" + ("_typeset" if a.stimset == "type" else "")
    wscale = {k: float(v) for k, v in (x.split("=") for x in a.weight_scale)}
    if wscale:
        tag += "_cal" + "_".join(f"{k}{v:g}" for k, v in sorted(wscale.items()))
    ref_in_syn = None
    fw_neu, _, _ = load_dataset("flywire", a.subset, "raw", "rule", None)
    exact = exact_sets(fw_neu)
    if a.norm == "density":
        _, _, fi = load_dataset("flywire", a.subset, "raw", "rule", None)
        ref_in_syn = fi["mean_in_syn"]
    table, infos = [], []
    for k, ds in enumerate(a.datasets):
        neu, conn, info = load_dataset(ds, a.subset, a.norm, a.sign if ds == "flywire" else "rule", ref_in_syn)
        if ds in wscale:
            conn.w = conn.w * wscale[ds]
            info["weight_scale"] = round(info["weight_scale"] * wscale[ds], 4)
        infos.append(info)
        print(json.dumps(info), flush=True)
        ro = {r: np.flatnonzero(neu["canonical_type"].isin(t).to_numpy()) for r, t in READOUT.items()}
        rate_cols = {}
        for exp in a.experiments:
            for side in (["exact"] if a.stimset == "exact" else a.sides):
                if side == "exact":
                    ids, pairs = exact[exp]
                    if ds == "flywire":
                        m = neu["id"].isin(ids)
                    else:
                        m = pd.Series(False, index=neu.index)
                        for t, sd_ in pairs:
                            m |= (neu["canonical_type"] == t) & (neu["side"] == sd_)
                        m = m.fillna(False).astype(bool)
                else:
                    m = neu["canonical_type"].isin(STIMULI[exp])
                    if side != "both":
                        m &= neu["side"] == side
                stim = np.flatnonzero(m.to_numpy())
                key = f"{exp}_{side}"
                if len(stim) == 0:
                    table.append(dict(dataset=ds, experiment=key, n_stim=0, note="no stimulus neurons"))
                    continue
                t0 = time.time()
                c = simulate(conn, stim.tolist(), n_trials=a.n_run, t_run_ms=a.t_run, params=dict(r_poi=a.rate),
                             seed=a.seed + 1000 * k, device=a.device).numpy() / (a.t_run / 1000)
                r, sd = c.mean(1), c.std(1)
                rate_cols[key], rate_cols[key + "_sd"] = r, sd
                for rname, ix in ro.items():
                    row = dict(dataset=ds, experiment=key, n_stim=len(stim), readout=rname, n_readout=len(ix),
                               readout_rates_hz=[round(float(x), 2) for x in r[ix]],
                               readout_sd_hz=[round(float(x), 2) for x in sd[ix]],
                               readout_sides=neu["side"].iloc[ix].fillna("?").tolist(),
                               max_readout_hz=round(float(r[ix].max()), 2) if len(ix) else np.nan,
                               activated=bool(len(ix) and r[ix].max() > ACTIVE_HZ),
                               n_active_neurons=int((r > ACTIVE_HZ).sum() - (r[stim] > ACTIVE_HZ).sum()),
                               wall_s=round(time.time() - t0, 1))
                    table.append(row)
                    print(json.dumps(row), flush=True)
        df = neu[["id", "canonical_type", "type", "side", "superclass", "region"]].copy()
        for col, v in rate_cols.items():
            df[col] = v
        df.to_parquet(OUT / f"rates_{ds}_{tag}.parquet", index=False)
    pd.DataFrame(table).to_csv(OUT / f"replication_table_{tag}.csv", index=False)
    (OUT / f"run_info_{tag}.json").write_text(json.dumps(dict(args=vars(a), datasets=infos), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
