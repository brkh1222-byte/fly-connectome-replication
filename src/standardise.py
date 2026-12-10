"""T1.4  Convert FlyWire v783, BANC v888 and male CNS v1.0 to one common format.

Why
---
The three connectomes come from different labs, so their files, column names,
ID systems and label vocabularies all differ. Every later step (simulation,
matching, comparison) is much simpler if each dataset is first rewritten into
the same two tables:

``data/std/<dataset>/neurons.parquet``  one row per neuron
    id               int64   the dataset's own neuron ID (root ID / body ID)
    type             str     cell type label (dataset's own naming; may be missing)
    side             str     'left' | 'right' | 'center' | <NA>
    superclass       str     coarse class, mapped to a shared vocabulary (see SUPERCLASS_MAP)
    superclass_raw   str     the dataset's original coarse class
    region           str     'brain' | 'optic' | 'vnc' | 'neck' | <NA>  (where the cell body/arbor is)
    neurotransmitter str     predicted transmitter, lower case (acetylcholine, gaba, glutamate, ...)
    sign             int8    +1 excitatory, -1 inhibitory (rule below)
    flywire_type     str     the matching FlyWire cell type, if the dataset provides one (for T3.1)
    sign_shiu        Int8    FlyWire only: the sign Shiu et al. used in Connectivity_783 (<NA> if the
                             neuron has no outgoing edges there)

``data/std/<dataset>/edges.parquet``  one row per connected neuron pair
    pre, post        int64   neuron IDs (both present in neurons.parquet)
    n_syn            int32   number of synapses from pre to post

Sign rule (the same as Shiu et al. 2024): a neuron whose predicted transmitter
is GABA or glutamate is inhibitory (-1). Everything else is excitatory (+1):
acetylcholine, and also dopamine, serotonin, octopamine, tyramine, histamine
and unknown. In the fly, glutamate is mostly inhibitory in the brain (via
GluCl channels), which is why it counts as -1. We checked the rule against
Shiu's own FlyWire file: in Connectivity_783.parquet every presynaptic neuron
has a single sign, and GABA/glutamate neurons are almost all negative. See
notes/methods_explained.md for the numbers.

What counts as a "neuron" in each dataset
------------------------------------------
* FlyWire: the 139,255 proofread root IDs of v783 (Zenodo ``proofread_root_ids_783.npy``).
  Edges are taken from ``proofread_connections_783.feather``, which lists
  synapse counts per (pre, post, neuropil); we sum over neuropils.
* Male CNS: bodies with ``status == 'Traced'`` in the body annotations.
* BANC: neurons with ``proofread == 'TRUE'`` that are not glia, trachea or 'not_a_neuron'.

FlyWire covers the **brain only**. BANC and the male CNS also contain the
ventral nerve cord (VNC). The ``region`` column lets later steps restrict BANC
and the male CNS to the brain for a fair comparison.

Usage:
    python src/standardise.py                 # all datasets that are downloaded
    python src/standardise.py --datasets banc
"""
from __future__ import annotations

import argparse
import gzip
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
STD = ROOT / "data/std"
INHIBITORY = {"gaba", "glutamate"}

# shared coarse vocabulary for superclasses
SUPERCLASS_MAP = {
    # FlyWire (Schlegel et al. 2024)
    "central": "central", "optic": "optic", "sensory": "sensory", "visual_projection": "visual_projection",
    "visual_centrifugal": "visual_centrifugal", "ascending": "ascending", "descending": "descending",
    "motor": "motor", "endocrine": "endocrine", "visceral_circulatory": "visceral_circulatory",
    # male CNS
    "cb_intrinsic": "central", "ol_intrinsic": "optic", "vnc_intrinsic": "vnc_intrinsic",
    "cb_sensory": "sensory", "ol_sensory": "sensory", "vnc_sensory": "sensory", "sensory_ascending": "sensory",
    "ascending_neuron": "ascending", "descending_neuron": "descending", "cb_motor": "motor",
    "vnc_motor": "motor", "vnc_efferent": "efferent", "cb_efferent": "efferent",
    # BANC
    "central_brain_intrinsic": "central", "optic_lobe_intrinsic": "optic",
    "ventral_nerve_cord_intrinsic": "vnc_intrinsic",
}
SIDE_MAP = {"left": "left", "right": "right", "center": "center", "l": "left", "r": "right", "m": "center",
            "centre": "center", "midline": "center"}


def nt_to_sign(nt: pd.Series) -> pd.Series:
    return np.where(nt.str.lower().isin(INHIBITORY), -1, 1).astype(np.int8)


def norm_side(s: pd.Series) -> pd.Series:
    return s.astype("string").str.lower().map(SIDE_MAP).astype("string")


def read_csv_maybe_gz(path: Path) -> pd.DataFrame:
    """Some Dataverse '.csv.gz' files are actually plain CSV; check the magic bytes."""
    with open(path, "rb") as f:
        is_gz = f.read(2) == b"\x1f\x8b"
    return pd.read_csv(path, compression="gzip" if is_gz else None, low_memory=False)


def finish(name: str, neu: pd.DataFrame, edges: pd.DataFrame, extra_cols: tuple = (),
           already_unique: bool = False) -> dict:
    """Common tidy-up: types, drop edges to unknown neurons, write files, return summary stats."""
    neu = neu.drop_duplicates("id").reset_index(drop=True)
    neu["id"] = neu["id"].astype(np.int64)
    for c in ["type", "side", "superclass", "superclass_raw", "region", "neurotransmitter", "flywire_type"]:
        if c not in neu:
            neu[c] = pd.NA
        neu[c] = neu[c].astype("string")
    neu["neurotransmitter"] = neu["neurotransmitter"].str.lower()
    neu["sign"] = nt_to_sign(neu["neurotransmitter"].fillna(""))
    neu = neu[["id", "type", "side", "superclass", "superclass_raw", "region", "neurotransmitter", "sign",
               "flywire_type", *extra_cols]]
    ids = neu["id"].to_numpy()
    n_edges_raw = len(edges)
    keep = edges["pre"].isin(ids) & edges["post"].isin(ids) & (edges["pre"] != edges["post"]) & (edges["n_syn"] > 0)
    edges = edges.loc[keep, ["pre", "post", "n_syn"]].astype({"pre": np.int64, "post": np.int64, "n_syn": np.int32})
    if not already_unique:  # sum rows that describe the same pre->post pair (e.g. per brain region)
        edges = edges.groupby(["pre", "post"], as_index=False, sort=True)["n_syn"].sum()
    elif edges.duplicated(["pre", "post"]).any():
        raise ValueError(f"{name}: duplicate pre/post pairs in an edge list declared unique")
    out = STD / name
    out.mkdir(parents=True, exist_ok=True)
    neu.to_parquet(out / "neurons.parquet", index=False)
    edges.to_parquet(out / "edges.parquet", index=False)

    n, e, s = len(neu), len(edges), int(edges["n_syn"].sum())
    brain = neu["region"].isin(["brain", "optic"])
    bid = neu.loc[brain, "id"].to_numpy()
    eb = edges[edges["pre"].isin(bid) & edges["post"].isin(bid)]
    stats = dict(
        dataset=name, n_neurons=n, n_edges=e, n_synapses=s,
        edge_density=e / (n * (n - 1)), mean_syn_per_edge=s / e, mean_out_syn_per_neuron=s / n,
        frac_typed=float(neu["type"].notna().mean()), frac_nt_known=float(neu["neurotransmitter"].notna().mean()),
        frac_inhibitory=float((neu["sign"] < 0).mean()),
        n_edges_ge5=int((edges["n_syn"] >= 5).sum()),
        n_neurons_brain=int(brain.sum()), n_edges_brain=len(eb), n_synapses_brain=int(eb["n_syn"].sum()),
        n_edges_dropped_nonneuron_or_autapse=int(n_edges_raw - keep.sum()),
    )
    print({k: (round(v, 6) if isinstance(v, float) else v) for k, v in stats.items()})
    return stats


# ------------------------------------------------------------------ FlyWire
def flywire() -> dict:
    d = RAW / "flywire"
    ids = np.load(d / "proofread_root_ids_783.npy")
    ann = pd.read_csv(d / "annotations/Supplemental_file1_neuron_annotations.tsv", sep="\t", low_memory=False)
    ann = ann.drop_duplicates("root_id").set_index("root_id").reindex(ids)
    sc = ann["super_class"]
    region = np.select([sc.isin(["optic", "visual_projection", "visual_centrifugal"]), sc.notna()],
                       ["optic", "brain"], default=pd.NA)
    neu = pd.DataFrame(dict(
        id=ids, type=ann["cell_type"].to_numpy(),
        side=norm_side(ann["side"]).to_numpy(), superclass_raw=sc.to_numpy(),
        superclass=sc.map(SUPERCLASS_MAP).to_numpy(), region=region,
        neurotransmitter=ann["top_nt"].to_numpy(), flywire_type=ann["cell_type"].to_numpy()))
    neu.loc[neu["region"].isna(), "region"] = "brain"  # every FlyWire neuron is in the brain
    # Shiu et al.'s own per-neuron sign for v783 (from Connectivity_783.parquet). It agrees with
    # the GABA/Glu rule applied to `top_nt` for ~95.6% of presynaptic neurons; we could not
    # reproduce their exact NT source from the allowed data. Kept for sensitivity analyses.
    shiu = pd.read_parquet(d / "shiu/Connectivity_783.parquet", columns=["Presynaptic_ID", "Excitatory"])
    shiu_sign = shiu.groupby("Presynaptic_ID")["Excitatory"].first()
    neu["sign_shiu"] = pd.array(shiu_sign.reindex(ids).to_numpy(), dtype="Int8")
    con = pd.read_feather(d / "proofread_connections_783.feather",
                          columns=["pre_pt_root_id", "post_pt_root_id", "syn_count"])
    con = con.rename(columns={"pre_pt_root_id": "pre", "post_pt_root_id": "post", "syn_count": "n_syn"})
    return finish("flywire", neu, con, extra_cols=("sign_shiu",))


# ------------------------------------------------------------------ male CNS
def male_cns() -> dict:
    d = RAW / "male_cns"
    ann = pd.read_feather(d / "body-annotations-male-cns-v1.0-minconf-0.5.feather")
    ann = ann[ann["status"] == "Traced"]
    nt = pd.read_feather(d / "body-neurotransmitters-male-cns-v1.0.feather").set_index("body")
    nt = nt.reindex(ann["bodyId"])
    pred = nt["predicted_nt"].where(nt["predicted_nt"] != "unclear")
    sc = ann["superclass"]
    region = np.select(
        [sc.str.startswith(("ol_", "visual_"), na=False), sc.str.startswith("cb_", na=False),
         sc.str.startswith("vnc_", na=False), sc.isin(["ascending_neuron", "descending_neuron", "sensory_ascending"])],
        ["optic", "brain", "vnc", "neck"], default=pd.NA)
    side = ann["somaSide"].fillna(ann["rootSide"]).replace({"unknown": pd.NA})
    neu = pd.DataFrame(dict(
        id=ann["bodyId"].to_numpy(), type=ann["type"].to_numpy(), side=norm_side(side).to_numpy(),
        superclass_raw=sc.to_numpy(), superclass=sc.map(SUPERCLASS_MAP).to_numpy(), region=region,
        neurotransmitter=pred.to_numpy(), flywire_type=ann["flywireType"].to_numpy()))
    # The weights file has ~152 million rows (all bodies, including tiny fragments).
    # Loading it whole needs ~4 GB of RAM, so we stream it in chunks and keep only
    # edges between Traced neurons. Columns: body_pre, body_post, weight.
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.ipc as ipc
    keep_ids = pa.array(neu["id"].to_numpy())
    reader = ipc.open_file(pa.memory_map(str(d / "connectome-weights-male-cns-v1.0-minconf-0.5.feather")))
    parts = []
    for i in range(reader.num_record_batches):
        b = reader.get_batch(i)
        m = pc.and_(pc.is_in(b["body_pre"], value_set=keep_ids), pc.is_in(b["body_post"], value_set=keep_ids))
        b = b.filter(m)
        if b.num_rows:
            parts.append(pd.DataFrame({"pre": b["body_pre"].to_numpy(), "post": b["body_post"].to_numpy(),
                                       "n_syn": b["weight"].to_numpy().astype(np.int32)}))
    w = pd.concat(parts, ignore_index=True)
    return finish("male_cns", neu, w, already_unique=True)


# ------------------------------------------------------------------ BANC
def banc(edgelist: str = "banc_888_edgelist_simple_v3.feather") -> dict:
    d = RAW / "banc"
    m = pd.read_feather(d / "banc_888_meta.feather")
    m = m[(m["proofread"].astype(str).str.upper() == "TRUE")
          & ~m["super_class"].isin(["glia", "not_a_neuron", "trachea"])]
    reg = m["region"].map({"central_brain": "brain", "optic_lobe": "optic", "ventral_nerve_cord": "vnc"})
    reg = reg.where(~m["super_class"].isin(["ascending", "descending", "sensory_ascending"]), "neck")
    neu = pd.DataFrame(dict(
        id=m["banc_888_id"].astype(np.int64).to_numpy(), type=m["cell_type"].to_numpy(), side=norm_side(m["side"]).to_numpy(),
        superclass_raw=m["super_class"].to_numpy(), superclass=m["super_class"].map(SUPERCLASS_MAP)
        .fillna(m["super_class"]).to_numpy(), region=reg.to_numpy(),
        neurotransmitter=m["neurotransmitter_predicted"].to_numpy(), flywire_type=m["fafb_cell_type"].to_numpy()))
    e = pd.read_feather(d / edgelist, columns=["pre", "post", "count"]).rename(columns={"count": "n_syn"})
    e["pre"], e["post"] = e["pre"].astype(np.int64), e["post"].astype(np.int64)  # IDs are stored as text
    return finish("banc", neu, e)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--datasets", nargs="+", default=["flywire", "banc", "male_cns"])
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"], help="unused; for a uniform CLI")
    a = ap.parse_args()
    fns = dict(flywire=flywire, banc=banc, male_cns=male_cns)
    rows, errors = [], {}
    for name in a.datasets:
        try:
            rows.append(fns[name]())
        except FileNotFoundError as ex:
            errors[name] = f"missing input: {ex}"
            print(f"[skip] {name}: {errors[name]}", file=sys.stderr)
    if rows:
        p = ROOT / "results/dataset_summary.csv"
        new = pd.DataFrame(rows)
        if p.exists():
            old = pd.read_csv(p)
            new = pd.concat([old[~old["dataset"].isin(new["dataset"])], new])
        new.sort_values("dataset").to_csv(p, index=False)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
