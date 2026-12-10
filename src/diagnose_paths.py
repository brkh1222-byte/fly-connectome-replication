"""EXPLORATORY, post-freeze (round 4): paths from the stimulated taste GRNs to MN9.

Question: why does sugar/water -> MN9 fail in BANC and the male CNS at the
frozen scales? Do the intermediate cell types on FlyWire's main GRN -> MN9
routes exist and connect in the other connectomes?

Method, explained:
* Graph: brain-like neurons; an edge j->i carries n_syn synapses.
  "Input fraction" = n_syn(j->i) / all input synapses of i. That is the share
  of i's input that comes from j, which is what matters for driving i in a LIF
  model with a fixed weight per synapse.
* Neuron level:
  - fewest hops from any stimulated GRN to each MN9 neuron, over excitatory
    edges with >= 5 synapses;
  - strongest path: the path that maximises the product of input fractions
    over excitatory edges (Dijkstra on -log(fraction)).
* Type level: edges summed by (canonical type of pre, canonical type of post).
  In FlyWire we find the 10 strongest type-level routes (<= 4 hops) from the
  stimulated GRN types to CB0701 (MN9). We then check every hop of these
  routes in BANC and the male CNS: synapses and input fraction.

Not a test: it does not change the frozen analysis.
Outputs: results/xconn/diagnosis/paths_neuron_<cond>.csv,
         results/xconn/diagnosis/paths_type_<cond>.csv
"""
from __future__ import annotations

import gc
import sys
from itertools import islice
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiments import load_dataset  # noqa: E402
from t32_run import stim_masks  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STD = ROOT / "data/std"
OUT = ROOT / "results/xconn/diagnosis"
MN9 = "CB0701"


def load(ds, fw_neu):
    neu = pd.read_parquet(STD / ds / "neurons.parquet").merge(
        pd.read_parquet(STD / ds / "canonical_types.parquet"), on="id", how="left")
    neu = neu[neu["region"].isin(["brain", "optic", "neck"])].reset_index(drop=True)
    idx = pd.Series(np.arange(len(neu)), index=neu["id"].to_numpy())
    e = pd.read_parquet(STD / ds / "edges.parquet", columns=["pre", "post", "n_syn"])
    e = e[e["pre"].isin(idx.index) & e["post"].isin(idx.index)]
    pre = idx.loc[e["pre"]].to_numpy()
    post = idx.loc[e["post"]].to_numpy()
    n = e["n_syn"].to_numpy().astype(np.float64)
    del e
    gc.collect()
    masks = stim_masks(ds, neu, fw_neu, "exact" if ds == "flywire" else "lfl")
    return neu, pre, post, n, masks


def neuron_level(ds, neu, pre, post, n, stim, cond):
    N = len(neu)
    in_tot = np.bincount(post, weights=n, minlength=N)
    exc = neu["sign"].to_numpy()[pre] > 0
    frac = n / np.maximum(in_tot[post], 1)
    mn9 = np.flatnonzero((neu["canonical_type"] == MN9).fillna(False).to_numpy())
    rows = []
    sel = exc & (n >= 5)
    A = csr_matrix((np.ones(sel.sum()), (pre[sel], post[sel])), shape=(N, N))
    hops = dijkstra(A, indices=stim, unweighted=True, min_only=True)
    B = csr_matrix((-np.log(np.clip(frac[exc], 1e-12, 1)), (pre[exc], post[exc])), shape=(N, N))
    dist, pred, _ = dijkstra(B, indices=stim, min_only=True, return_predecessors=True)
    ct = neu["canonical_type"].astype("string").fillna("?").to_numpy()
    for m in mn9:
        path, cur = [m], m
        while pred[cur] >= 0 and len(path) < 50:
            cur = pred[cur]
            path.append(cur)
        path = path[::-1]
        rows.append(dict(dataset=ds, condition=cond, mn9_id=int(neu["id"].iloc[m]), mn9_side=neu["side"].iloc[m],
                         min_hops_exc_ge5=hops[m], strongest_path_hops=len(path) - 1,
                         strongest_path_product=float(np.exp(-dist[m])) if np.isfinite(dist[m]) else 0.0,
                         strongest_path_types=" > ".join(ct[path]), mn9_input_syn=int(in_tot[m])))
    return rows


def type_graph(neu, pre, post, n):
    ct = neu["canonical_type"].astype("string").fillna("?").to_numpy()
    sgn = neu["sign"].to_numpy()
    df = pd.DataFrame({"a": ct[pre], "b": ct[post], "n": n, "exc_n": n * (sgn[pre] > 0)})
    g = df.groupby(["a", "b"], sort=False)[["n", "exc_n"]].sum()
    tin = df.groupby("b")["n"].sum()
    del df
    g = g.reset_index()
    g["frac"] = g["n"] / g["b"].map(tin)
    g["exc_frac"] = g["exc_n"] / g["b"].map(tin)
    counts = pd.Series(ct).value_counts()
    return g, counts


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fw_neu, _, _ = load_dataset("flywire", "brain_like", "raw", "rule", None)
    for cond in ["sugar", "water"]:
        nrows, tg = [], {}
        for ds in ["flywire", "banc", "male_cns"]:
            neu, pre, post, n, masks = load(ds, fw_neu)
            stim = np.flatnonzero(masks[cond])
            nrows += neuron_level(ds, neu, pre, post, n, stim, cond)
            stim_types = sorted(set(neu["canonical_type"].iloc[stim].dropna().astype(str)))
            g, counts = type_graph(neu, pre, post, n)
            tg[ds] = (g.set_index(["a", "b"]), counts, stim_types)
            del neu, pre, post, n
            gc.collect()
        pd.DataFrame(nrows).to_csv(OUT / f"paths_neuron_{cond}.csv", index=False)
        # FlyWire type-level strongest routes
        g, counts, st = tg["flywire"]
        gg = g[(g["exc_frac"] >= 0.005)].reset_index()
        G = nx.DiGraph()
        for a, b, f in zip(gg["a"], gg["b"], gg["exc_frac"]):
            if a != b and a != "?" and b != "?":
                G.add_edge(a, b, w=-np.log(f))
        for t in st:
            if t in G:
                G.add_edge("SRC", t, w=0.0)
        routes = []
        if "SRC" in G and MN9 in G:
            for p in islice(nx.shortest_simple_paths(G, "SRC", MN9, weight="w"), 200):
                p = p[1:]
                if len(p) - 1 <= 4:
                    routes.append(p)
                if len(routes) >= 10:
                    break
        rows = []
        for r_i, p in enumerate(routes, 1):
            for h, (a, b) in enumerate(zip(p[:-1], p[1:]), 1):
                row = dict(condition=cond, route=r_i, route_types=" > ".join(p), hop=h, pre_type=a, post_type=b)
                for ds, (gd, cnt, _) in tg.items():
                    v = gd.loc[(a, b)] if (a, b) in gd.index else None
                    row[f"{ds}_n_pre"] = int(cnt.get(a, 0))
                    row[f"{ds}_n_post"] = int(cnt.get(b, 0))
                    row[f"{ds}_syn"] = int(v["n"]) if v is not None else 0
                    row[f"{ds}_exc_frac"] = round(float(v["exc_frac"]), 4) if v is not None else 0.0
                rows.append(row)
        pd.DataFrame(rows).to_csv(OUT / f"paths_type_{cond}.csv", index=False)
        print(pd.DataFrame(nrows).drop(columns=["strongest_path_types"]).to_string(index=False))
        print(pd.DataFrame(rows).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
