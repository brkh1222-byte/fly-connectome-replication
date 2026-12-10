"""EXPLORATORY, post-freeze (round 4): is BANC's sparse taste-GRN output real or a reconstruction gap?

Compares, per dataset, the gustatory receptor neurons used as stimuli with
other sensory neurons (ORNs, JO neurons) and with all neurons:
* mean input and output synapses per neuron, and output partners, from our
  standardised edge lists (all regions, not only brain-like);
* the ratio BANC / FlyWire for each class. If only GRNs are low, the cause is
  specific to GRNs (reconstruction or real); if every class is low by the same
  factor, it is a dataset-wide synapse-detection difference;
* for BANC, its own metadata on these neurons: proofread / roughly_proofread
  / status, cable length (l2_cable_length_um), the synapse totals in the
  metadata (input_connections / output_connections; these may count
  synapses that the edge list drops), the nerve, and the soma or root region.

Output: results/xconn/diagnosis/grn_sparsity.csv, grn_banc_meta.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiments import load_dataset  # noqa: E402
from t32_run import stim_masks  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STD = ROOT / "data/std"
OUT = ROOT / "results/xconn/diagnosis"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fw_neu, _, _ = load_dataset("flywire", "brain_like", "raw", "rule", None)
    rows, banc_classes = [], {}
    for ds in ["flywire", "banc", "male_cns"]:
        neu = pd.read_parquet(STD / ds / "neurons.parquet").merge(
            pd.read_parquet(STD / ds / "canonical_types.parquet"), on="id", how="left")
        e = pd.read_parquet(STD / ds / "edges.parquet", columns=["pre", "post", "n_syn"])
        out_syn = e.groupby("pre")["n_syn"].sum()
        in_syn = e.groupby("post")["n_syn"].sum()
        out_par = e.groupby("pre").size()
        min_syn = int(e["n_syn"].min())
        del e
        bl = neu[neu["region"].isin(["brain", "optic", "neck"])].reset_index(drop=True)
        m = stim_masks(ds, bl, fw_neu, "lfl")
        ct = neu["canonical_type"].astype("string")
        classes = {
            "sugar GRN set (LB3b/c/d, LB4b left)": set(bl["id"][m["sugar"]]),
            "water GRN set (LB3a, LB3c left)": set(bl["id"][m["water"]]),
            "bitter GRN set (LB1a-d left)": set(bl["id"][m["bitter"]]),
            "all labellar GRN types (LB*)": set(neu["id"][ct.str.match(r"^LB\d").fillna(False)]),
            "ORNs (ORN_*)": set(neu["id"][ct.str.startswith("ORN_").fillna(False)]),
            "JO-C/E group (left)": set(bl["id"][m["jo_ce"]]),
            "all neurons": set(neu["id"]),
        }
        if ds == "banc":
            banc_classes = classes
        for cname, ids in classes.items():
            ids = list(ids)
            rows.append(dict(dataset=ds, cls=cname, n=len(ids), edge_list_min_syn=min_syn,
                             mean_out_syn=round(float(out_syn.reindex(ids).fillna(0).mean()), 1),
                             mean_in_syn=round(float(in_syn.reindex(ids).fillna(0).mean()), 1),
                             mean_out_partners=round(float(out_par.reindex(ids).fillna(0).mean()), 1)))
    df = pd.DataFrame(rows)
    fw = df[df.dataset == "flywire"].set_index("cls")
    for col in ["mean_out_syn", "mean_in_syn"]:
        df[f"{col}_ratio_to_flywire"] = [round(r[col] / fw.loc[r["cls"], col], 3) if fw.loc[r["cls"], col] else np.nan
                                         for _, r in df.iterrows()]
    df.to_csv(OUT / "grn_sparsity.csv", index=False)
    print(df.to_string(index=False))
    # BANC's own metadata
    meta = pd.read_feather(ROOT / "data/raw/banc/banc_888_meta.feather")
    meta["id"] = pd.to_numeric(meta["root_id"], errors="coerce").astype("Int64")
    cols = ["proofread", "roughly_proofread", "status", "l2_cable_length_um", "input_connections",
            "output_connections", "nerve", "region", "root_region", "super_class", "cell_type"]
    out = []
    for cname, ids in banc_classes.items():
        if cname == "all neurons":
            continue
        mm = meta[meta["id"].isin(list(ids))]
        rec = dict(cls=cname, n_meta=len(mm))
        for c in ["l2_cable_length_um", "input_connections", "output_connections"]:
            rec[f"mean_{c}"] = round(float(pd.to_numeric(mm[c], errors="coerce").mean()), 1)
        for c in ["proofread", "roughly_proofread", "status", "nerve", "region", "root_region"]:
            rec[c] = mm[c].astype(str).value_counts().head(4).to_dict()
        out.append(rec)
    bm = pd.DataFrame(out)
    bm.to_csv(OUT / "grn_banc_meta.csv", index=False)
    print(bm.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
