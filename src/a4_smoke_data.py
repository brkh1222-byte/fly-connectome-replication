"""Tiny SYNTHETIC connectomes for smoke-testing the Amendment-4 pipeline without the real data.

Writes data/std/<dataset>/{neurons,edges,canonical_types,jo_groups}.parquet for flywire, banc and male_cns under
--root (a scratch copy of the repository, never the real one). The networks are random and have no biological
meaning: they only contain every cell type and every FlyWire neuron ID that the code looks up (R1 ORNs, the
frozen GRN/JO stimulus lists, MN9, aDN1, aDN2, aBN1), so that sweep.py, calib_a4.py and the evaluation can run
end to end in minutes.

Usage: python src/a4_smoke_data.py --root /path/to/scratch/copy [--n 2000]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]


def make(ds: str, k: int, n: int, stim: dict, out: Path) -> None:
    rng = np.random.default_rng(100 + k)
    rows = []

    def add(t, side, count, superclass, ids=None):
        for i in range(count):
            rows.append(dict(id=int(ids[i]) if ids is not None else None, canonical_type=t, side=side,
                             superclass=superclass))

    if ds == "flywire":  # the exact FlyWire IDs of Shiu's lists, with their v783 types (all left)
        for key in ("sugarR_shiu", "water_shiu", "bitter_shiu", "ir94e_shiu", "jon_ce_shiu", "jon_f_shiu"):
            ids = stim[key]["ids"]
            types = [t for t, c in stim[key]["types_in_v783"].items() for _ in range(c)]
            for i, t in zip(ids, types):
                rows.append(dict(id=int(i), canonical_type=t, side="left", superclass="sensory"))
    else:
        for t in ("LB3b", "LB3c", "LB3d", "LB4b", "LB3a", "LB1a", "LB1b", "LB1c", "LB1d", "LB1e", "LB2a", "LB2b", "LB2c"):
            add(t, "left", 4, "sensory")
        for t in ("JO-EV1", "JO-ED1", "JO-CL", "JO-CM", "JO-FV", "JO-FD1"):
            add(t, "left", 8, "sensory")
    for t in ("ORN_DM6", "ORN_VA1v"):
        add(t, "left", 15, "sensory")
        add(t, "right", 15, "sensory")
    for t in ("CB0701", "DNg62", "DNge078", "SAD093"):
        add(t, "left", 1, "central")
        add(t, "right", 1, "central")
    n_fill = n - len(rows)
    for i in range(n_fill):
        rows.append(dict(id=None, canonical_type=f"T{i % 300}", side=("left", "right")[i % 2], superclass="central"))
    neu = pd.DataFrame(rows)
    free = iter(range(10**12, 10**12 + 10 * n))
    neu["id"] = [i if i == i and i is not None else next(free) for i in neu["id"]]
    neu["id"] = neu["id"].astype("int64")
    neu["region"] = "brain"
    neu["sign"] = np.where(rng.random(len(neu)) < 0.3, -1, 1).astype(np.int8)
    neu.loc[neu.superclass == "sensory", "sign"] = 1
    neu["type"] = neu["canonical_type"]
    m = len(neu)
    # random sparse wiring: every neuron gets ~40 inputs; ORNs and GRNs project to the filler neurons and MN9
    pre = rng.integers(0, m, size=40 * m)
    post = np.repeat(np.arange(m), 40)
    nsyn = rng.geometric(0.35, size=len(pre)).astype(np.int32)
    sens = np.flatnonzero(neu.superclass.eq("sensory").to_numpy())
    extra_pre = np.repeat(sens, 25)
    extra_post = rng.integers(0, m, size=len(extra_pre))
    mn9 = np.flatnonzero(neu.canonical_type.eq("CB0701").to_numpy())
    grn = np.flatnonzero(neu.canonical_type.str.startswith("LB3").to_numpy())
    pre = np.concatenate([pre, extra_pre, np.repeat(grn, len(mn9))])
    post = np.concatenate([post, extra_post, np.tile(mn9, len(grn))])
    nsyn = np.concatenate([nsyn, rng.geometric(0.3, size=len(extra_pre)), np.full(len(grn) * len(mn9), 8)])
    e = pd.DataFrame({"pre": neu.id.to_numpy()[pre], "post": neu.id.to_numpy()[post], "n_syn": nsyn.astype(np.int32)})
    e = e[e.pre != e.post].groupby(["pre", "post"], as_index=False)["n_syn"].sum()
    d = out / ds
    d.mkdir(parents=True, exist_ok=True)
    neu[["id", "type", "side", "superclass", "region", "sign"]].to_parquet(d / "neurons.parquet", index=False)
    neu[["id", "canonical_type"]].to_parquet(d / "canonical_types.parquet", index=False)
    e.to_parquet(d / "edges.parquet", index=False)
    ct = neu.canonical_type.astype(str)
    pd.DataFrame({"id": neu.id, "group_JO-C/E": ct.str.startswith(("JO-C", "JO-E")),
                  "group_JO-F": ct.str.startswith("JO-F")}).to_parquet(d / "jo_groups.parquet", index=False)
    print(f"{ds}: {len(neu)} neurons, {len(e)} edges -> {d}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--n", type=int, default=2000)
    a = ap.parse_args()
    if (a.root / ".git").exists() or (a.root / "data/raw").exists():
        raise SystemExit("Refusing to write synthetic data into a real checkout (it has .git or data/raw); "
                         "use a scratch copy.")
    stim = json.loads((REPO / "config/stimuli_flywire783.json").read_text())
    for k, ds in enumerate(["flywire", "banc", "male_cns"]):
        make(ds, k, a.n, stim, a.root / "data/std")
    return 0


if __name__ == "__main__":
    sys.exit(main())
