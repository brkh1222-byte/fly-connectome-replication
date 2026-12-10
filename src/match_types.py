"""T3.1  Match cell types across FlyWire v783, BANC v888 and the male CNS v1.0.

Idea
----
To compare simulations across connectomes we need to know which neuron in BANC
or the male CNS "is the same kind of neuron" as a given FlyWire neuron. Neurons
are matched by **cell type**, not one-to-one. We use FlyWire's cell-type names
as the shared vocabulary (the "canonical type"):

* FlyWire: canonical type = its own ``cell_type`` (Schlegel et al. 2024).
* BANC: canonical type = ``fafb_cell_type`` from the BANC metadata, the BANC
  team's own match to FlyWire. In a few cases BANC uses a literature name that is
  not a FlyWire type name (e.g. "MN9", which FlyWire calls "CB0701"). Such names
  are translated through the male CNS annotations, which list both the male CNS
  type and its FlyWire type (``type`` -> ``flywireType``), if that translation
  is unique.
* Male CNS: canonical type = ``flywireType`` from the male CNS annotations.
  ``flywireType`` is sometimes coarser than FlyWire's own types (e.g. "LB3" for
  LB3a-d) or a list ("LB1a,LB1d"). In those cases the male CNS ``type`` name is
  used if it is a FlyWire type name that is consistent with ``flywireType``.
* BANC labels from automatic optic-lobe typing have an "auto:" prefix, which is
  removed. Every neuron's ``match_source`` column records which rule matched it,
  so stricter subsets can be chosen later.

Outputs
-------
* ``data/std/<dataset>/canonical_types.parquet``: per neuron, ``id`` and ``canonical_type``.
* ``data/type_matches.csv``: one row per canonical type, with neuron counts per
  dataset and side.
* ``results/type_match_coverage.md``: how many neurons and types are matched,
  plus the neuron groups the Shiu experiments need (sugar, water, bitter, Ir94e
  GRNs, MN9, JO neurons, grooming DNs).

Usage: python src/match_types.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
STD = ROOT / "data/std"

# groups needed by Shiu's experiments, as FlyWire (canonical) types
KEY_GROUPS = {
    "sugar GRNs (LB3b, LB3c)": ["LB3b", "LB3c"],
    "water GRNs (LB3a)": ["LB3a"],
    "bitter GRNs (LB1a-d)": ["LB1a", "LB1b", "LB1c", "LB1d"],
    "Ir94e-type GRNs (LB1e)": ["LB1e"],
    "MN9 (CB0701)": ["CB0701"],
    "JO-C/E neurons": None,   # filled from FlyWire types by prefix below
    "JO-F neurons": None,
    "grooming DNs of Shiu Fig.5 (DNg62, DNge078)": ["DNg62", "DNge078"],
}


def main() -> int:
    fw = pd.read_parquet(STD / "flywire/neurons.parquet")
    bc = pd.read_parquet(STD / "banc/neurons.parquet")
    mc = pd.read_parquet(STD / "male_cns/neurons.parquet")
    fw_types = set(fw["type"].dropna())

    # male CNS type -> FlyWire type translation table (only unique translations)
    tr = mc.dropna(subset=["type", "flywire_type"]).groupby("type")["flywire_type"].agg(lambda s: set(s))
    tr = {k: next(iter(v)) for k, v in tr.items() if len(v) == 1}

    canon, source, notes = {}, {}, {}
    canon["flywire"] = fw["type"]
    source["flywire"] = pd.Series(np.where(fw["type"].notna(), "own", None), index=fw.index)

    def resolve(candidates: list[tuple[str, pd.Series]], index) -> tuple[pd.Series, pd.Series]:
        """Take the first candidate label (in order) that is a FlyWire type name."""
        out = pd.Series(pd.NA, index=index, dtype="string")
        src = pd.Series(pd.NA, index=index, dtype="string")
        for label, cand in candidates:
            ok = out.isna() & cand.isin(fw_types)
            out[ok] = cand[ok]
            src[ok] = label
        return out, src

    # BANC: 1) fafb_cell_type, 2) same with the 'auto:' prefix of automatic optic-lobe typing removed,
    # 3) BANC's own cell_type if it is a FlyWire name, 4) translation of fafb_cell_type via male CNS names.
    b_fafb = bc["flywire_type"].astype("string")
    canon["banc"], source["banc"] = resolve([
        ("fafb_cell_type", b_fafb),
        ("fafb_cell_type_auto", b_fafb.str.removeprefix("auto:")),
        ("banc_type_name", bc["type"].astype("string")),
        ("via_malecns_name", b_fafb.map(tr).astype("string")),
    ], bc.index)
    # male CNS: the male CNS type name if it is a FlyWire type name *and* refines flywireType
    # (one of its comma-separated parts, or a more specific name such as 'LB3c' for 'LB3');
    # otherwise flywireType; otherwise the male CNS type name if it is a FlyWire name.
    ft = mc["flywire_type"].astype("string")
    t = mc["type"].astype("string")
    consistent = pd.Series([
        True if pd.isna(b) else (pd.notna(a) and ((str(a) in str(b).split(",")) or str(a).startswith(str(b))))
        for a, b in zip(t, ft)], index=mc.index)
    # the more specific male CNS name wins when it refines flywireType (e.g. LB3c vs LB3,
    # since 'LB3' also exists as a coarse FlyWire label)
    refines = consistent & ft.notna() & (t != ft)
    canon["male_cns"], source["male_cns"] = resolve([
        ("malecns_type_refines_flywireType", t.where(refines)),
        ("flywireType", ft),
        ("malecns_type_name", t.where(consistent)),
    ], mc.index)
    n_bc_translated = int((source["banc"] == "via_malecns_name").sum())
    n_bc_dropped = int((bc["flywire_type"].notna() & canon["banc"].isna()).sum())
    n_mc_dropped = int((mc["flywire_type"].notna() & canon["male_cns"].isna()).sum())

    tables = dict(flywire=fw, banc=bc, male_cns=mc)
    for name, df in tables.items():
        df = df.assign(canonical_type=canon[name].to_numpy(), match_source=source[name].to_numpy())
        df[["id", "canonical_type", "match_source"]].to_parquet(STD / name / "canonical_types.parquet", index=False)
        tables[name] = df

    # counts per canonical type, per dataset and side
    rows = []
    for name, df in tables.items():
        d = df.dropna(subset=["canonical_type"])
        c = d.groupby("canonical_type").size().rename(f"n_{name}")
        cl = d[d.side == "left"].groupby("canonical_type").size().rename(f"n_{name}_left")
        cr = d[d.side == "right"].groupby("canonical_type").size().rename(f"n_{name}_right")
        rows += [c, cl, cr]
    tm = pd.concat(rows, axis=1).fillna(0).astype(int)
    sc = fw.dropna(subset=["type"]).groupby("type")["superclass"].agg(lambda s: s.mode().iat[0] if s.notna().any() else pd.NA)
    tm.insert(0, "flywire_superclass", sc.reindex(tm.index))
    tm["in_all_three"] = (tm["n_flywire"] > 0) & (tm["n_banc"] > 0) & (tm["n_male_cns"] > 0)
    tm.index.name = "flywire_type"
    tm.sort_index().to_csv(ROOT / "data/type_matches.csv")

    # ---- coverage report ----
    groups = dict(KEY_GROUPS)
    groups["JO-C/E neurons"] = sorted(t for t in fw_types if t.startswith(("JO-C", "JO-E")))
    groups["JO-F neurons"] = sorted(t for t in fw_types if t.startswith("JO-F"))
    L = ["# Cell-type matching coverage (T3.1)", "",
         "Generated by `src/match_types.py`. Canonical type = FlyWire v783 cell type (Schlegel et al. 2024).", "",
         "## Neurons with a canonical type", "",
         "| dataset | neurons | with canonical type | fraction | brain+optic neurons | brain+optic with type |",
         "|---|---|---|---|---|---|"]
    for name, df in tables.items():
        br = df["region"].isin(["brain", "optic"])
        L.append(f"| {name} | {len(df)} | {int(df.canonical_type.notna().sum())} | "
                 f"{df.canonical_type.notna().mean():.3f} | {int(br.sum())} | {df.loc[br, 'canonical_type'].notna().mean():.3f} |")
    n_types = len(fw_types)
    L += ["", f"FlyWire cell types: {n_types}. Present in BANC: {int((tm.n_flywire.gt(0) & tm.n_banc.gt(0)).sum())}. "
          f"Present in male CNS: {int((tm.n_flywire.gt(0) & tm.n_male_cns.gt(0)).sum())}. "
          f"In all three: {int(tm.in_all_three.sum())}.", "",
          f"BANC neurons matched only via a male CNS name translation: {n_bc_translated}. BANC neurons that have a "
          f"`fafb_cell_type` label but still no canonical type: {n_bc_dropped}. Male CNS neurons with a `flywireType` "
          f"label but no canonical type: {n_mc_dropped}.", "",
          "How each neuron got its canonical type (`match_source`):", ""]
    for name, df in tables.items():
        L.append(f"- {name}: " + ", ".join(f"{k} {v}" for k, v in df["match_source"].value_counts().items()))
    L += ["",
          "## Neuron groups needed for Shiu's experiments", "",
          "| group | types | FlyWire L/R | BANC L/R | male CNS L/R |", "|---|---|---|---|---|"]
    for g, types in groups.items():
        sub = tm.reindex(types).fillna(0)
        def lr(ds):
            return f"{int(sub[f'n_{ds}_left'].sum())}/{int(sub[f'n_{ds}_right'].sum())} (total {int(sub[f'n_{ds}'].sum())})"
        tshow = ", ".join(types) if len(types) <= 6 else f"{len(types)} types ({types[0]} … {types[-1]})"
        L.append(f"| {g} | {tshow} | {lr('flywire')} | {lr('banc')} | {lr('male_cns')} |")
    # Group-level matching for Johnston's organ neurons. FlyWire v783 types them in fine subtypes
    # (JO-EV1, JO-FV, ...), BANC mostly in coarse classes (JO-E, JO-F) or older hemibrain-era names
    # (JO-EDM, JO-EVL, ...). For Shiu's grooming experiment, the groups JO-C/E and JO-F are what matters,
    # so we match on the label prefix of any of the dataset's own labels.
    L += ["", "### Group-level (label prefix) matching for Johnston's organ neurons", "",
          "A neuron is in a group if its own type, its FlyWire-match label or its canonical type starts with the prefix "
          "(`JO-C`/`JO-E` for JO-C/E; `JO-F` for JO-F).", "",
          "| group | FlyWire L/R | BANC L/R | male CNS L/R |", "|---|---|---|---|"]
    for gname, prefixes in [("JO-C/E", ("JO-C", "JO-E")), ("JO-F", ("JO-F",))]:
        cells = []
        for name, df in tables.items():
            lab = pd.concat([df[c].astype("string") for c in ["type", "flywire_type", "canonical_type"]], axis=1)
            lab = lab.apply(lambda col: col.str.removeprefix("auto:"))
            hit = lab.apply(lambda col: col.str.startswith(prefixes).fillna(False)).any(axis=1).astype(bool)
            side = df["side"].astype("string").fillna("")
            df[f"group_{gname}"] = hit
            cells.append(f"{int((hit & (side == 'left')).sum())}/{int((hit & (side == 'right')).sum())} "
                         f"(total {int(hit.sum())})")
        L.append(f"| {gname} | " + " | ".join(cells) + " |")
    groups_out = {name: df.loc[df[[c for c in df.columns if c.startswith("group_")]].any(axis=1),
                               ["id"] + [c for c in df.columns if c.startswith("group_")]]
                  for name, df in tables.items()}
    for name, g in groups_out.items():
        g.to_parquet(STD / name / "jo_groups.parquet", index=False)
    L += ["", "Notes:",
          "- Side labels come from each dataset; FlyWire's side for Shiu's 'right' sugar GRNs is 'left' in the "
          "v783 annotations (see notes/methods_explained.md), so compare sides with care.",
          "- 'total' can exceed L+R when some neurons have no side label.", ""]
    (ROOT / "results/type_match_coverage.md").write_text("\n".join(L))
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
