"""Amendment 4, before any simulation: check that the freshly downloaded and standardised connectomes are the
same data that produced the committed results.

Checks (all must pass, otherwise the run stops):
  1. results/dataset_summary.csv rebuilt by src/standardise.py equals the committed version (given with
     --committed_summary; integers exactly, fractions to 1e-9).
  2. Screen types: for every dataset and every type in config/screen_types.json, the number of brain-like
     neurons with that canonical type equals the n_stim logged by the screen (results/screen/sim_log.jsonl).
  3. R1 reference set sizes equal notes/calibration.md (FlyWire 146, BANC 153, male CNS 188).
  4. The frozen stimulus sets have the sizes logged by the first sweep
     (results/sweep/count_thr1_noise0_seed0/info.json, n_stim per dataset x condition).
Output: results/sweep_a4/data_check.json
Usage:  python src/a4_verify_data.py --committed_summary /path/to/committed_dataset_summary.csv
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t32_run import CONDITIONS, stim_masks  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STD = ROOT / "data/std"
R1_SIZES = {"flywire": 146, "banc": 153, "male_cns": 188}


def neurons(ds):
    neu = pd.read_parquet(STD / ds / "neurons.parquet").merge(
        pd.read_parquet(STD / ds / "canonical_types.parquet"), on="id", how="left")
    return neu[neu["region"].isin(["brain", "optic", "neck"])].reset_index(drop=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--committed_summary", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=ROOT / "results/sweep_a4/data_check.json")
    a = ap.parse_args()
    res, ok = {}, True

    new = pd.read_csv(ROOT / "results/dataset_summary.csv").set_index("dataset").sort_index()
    old = pd.read_csv(a.committed_summary).set_index("dataset").sort_index()
    bad = []
    for c in old.columns:
        for ds in old.index:
            x, y = old.at[ds, c], new.at[ds, c] if (ds in new.index and c in new.columns) else np.nan
            same = (x == y) if isinstance(x, (int, np.integer)) else bool(np.isclose(x, y, rtol=1e-9, atol=0))
            if not same:
                bad.append(f"{ds}.{c}: committed {x}, rebuilt {y}")
    res["1 dataset_summary.csv equals committed"] = "PASS" if not bad else bad
    ok &= not bad

    types = json.loads((ROOT / "config/screen_types.json").read_text())
    log = pd.read_json(ROOT / "results/screen/sim_log.jsonl", lines=True).drop_duplicates(
        ["dataset", "type"], keep="last").set_index(["dataset", "type"])["n_stim"]
    neu = {ds: neurons(ds) for ds in R1_SIZES}
    bad = []
    for ds, n in neu.items():
        cnt = n["canonical_type"].value_counts()
        for t in types:
            if int(cnt.get(t, 0)) != int(log.get((ds, t), -1)):
                bad.append(f"{ds} {t}: rebuilt {int(cnt.get(t, 0))}, screen {int(log.get((ds, t), -1))}")
    res["2 screen type counts equal the screen's n_stim"] = (
        f"PASS ({len(types)} types x 3 datasets)" if not bad else bad)
    ok &= not bad

    bad = []
    for ds, n in neu.items():
        k = int(n["canonical_type"].isin(["ORN_DM6", "ORN_VA1v"]).sum())
        if k != R1_SIZES[ds]:
            bad.append(f"{ds}: R1 set {k}, frozen {R1_SIZES[ds]}")
    res["3 R1 reference set sizes"] = "PASS" if not bad else bad
    ok &= not bad

    runs = json.loads((ROOT / "results/sweep/count_thr1_noise0_seed0/info.json").read_text())["runs"]
    bad = []
    for ds, n in neu.items():
        m = stim_masks(ds, n, neu["flywire"], "exact" if ds == "flywire" else "lfl")
        for cond, (s1, _, _, _) in CONDITIONS.items():
            k = int(m[s1].sum())
            ref = runs[f"{ds}|{cond}"]["n_stim"]
            if k != ref:
                bad.append(f"{ds} {cond}: {k} vs first sweep {ref}")
    res["4 frozen stimulus set sizes equal the first sweep"] = "PASS" if not bad else bad
    ok &= not bad

    res["overall"] = "PASS" if ok else "FAIL"
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
