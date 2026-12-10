"""T2.2 validation: does src/lif_torch.py give the same firing rates as Shiu's Brian2 model?

How the comparison works (plain language)
-----------------------------------------
Both simulators use random Poisson input, so two runs never give identical
spikes, not even two Brian2 runs. The question is therefore: *are the
differences between PyTorch and Brian2 as small as the differences between two
independent Brian2 runs?* That size is the "seed noise".

For each experiment we run N trials (default 30) in each simulator, and we
compute each neuron's mean firing rate. Then:

1. **Noise floor.** Split the Brian2 trials into two halves (A, B) and compare
   them: RMS_bb = root-mean-square of (rate_A - rate_B) over all neurons that
   fired in any run.
2. **Simulator difference.** Split the PyTorch trials the same way and compare
   PyTorch half A with Brian2 half B: RMS_tb. If the simulators compute the same
   model, RMS_tb should be about RMS_bb. We require RMS_tb <= 1.25 x RMS_bb.
3. **Per-neuron z-test** on the full trial sets:
   z = (mean_torch - mean_brian) / sqrt(sd_t^2/N + sd_b^2/N).
   If the models agree, |z| > 4 should be very rare. We require < 1% of
   active neurons.
4. **Same neurons active.** The overlap (Jaccard index) of the top-50 most
   active neurons should be about as high as between the two Brian2 halves.
5. **Readout neuron.** Report the MN9 rates of both simulators side by side.

The thresholds (1.25x, 1%, |z| > 4) were chosen before looking at the results.
They are written in results/gpu_validation.md.

Usage:
    python src/validate_lif.py --n_run 30 --device cpu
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
from lif_torch import load_shiu_connectome, simulate  # noqa: E402
from run_brian2 import ROOT, SHIU, load_stimuli, run  # noqa: E402

EXPERIMENTS = [  # (name, stimulus set, rate Hz)
    ("sugar_150Hz", "sugarR_shiu", 150.0),
    ("sugar_50Hz", "sugarR_shiu", 50.0),
    ("bitter_150Hz", "bitter_shiu", 150.0),
]
RMS_FACTOR, Z_CUT, Z_FRAC = 1.25, 4.0, 0.01


def brian_counts(exp_name: str, ids: np.ndarray, n_run: int) -> np.ndarray:
    df = pd.read_parquet(ROOT / f"results/brian2/{exp_name}.parquet")
    idx = pd.Series(np.arange(len(ids)), index=ids)
    c = np.zeros((len(ids), n_run), dtype=np.int32)
    np.add.at(c, (idx.loc[df["flywire_id"].to_numpy()].to_numpy(), df["trial"].to_numpy().astype(int)), 1)
    return c


def rms(a, b, mask):
    return float(np.sqrt(np.mean((a[mask] - b[mask]) ** 2)))


def topk(r, k=50):
    return set(np.argsort(-r)[:k])


def jacc(a, b):
    return len(a & b) / len(a | b)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n_run", type=int, default=30)
    ap.add_argument("--n_proc", type=int, default=1)
    ap.add_argument("--t_run", type=float, default=1000.0)
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    stim = load_stimuli()
    conn, ids = load_shiu_connectome(SHIU / "Completeness_783.csv", SHIU / "Connectivity_783.parquet", a.device)
    id2i = {int(f): i for i, f in enumerate(ids)}
    mn9 = [id2i[i] for i in stim["mn9"]["ids"]]
    n, t_s, half = a.n_run, a.t_run / 1000, a.n_run // 2
    results = []
    for k, (label, sset, hz) in enumerate(EXPERIMENTS):
        meta = run(sset, n_run=n, t_run=a.t_run, r_poi=hz, n_proc=a.n_proc, tag=f"n{n}")
        cb = brian_counts(meta["exp"], ids, n) / t_s
        t0 = time.time()
        ct = simulate(conn, [id2i[i] for i in stim[sset]["ids"]], n_trials=n, t_run_ms=a.t_run,
                      params=dict(r_poi=hz), seed=a.seed + k, device=a.device).numpy() / t_s
        t_torch = time.time() - t0
        rb, rt = cb.mean(1), ct.mean(1)
        sb, st = cb.std(1), ct.std(1)
        stim_mask = np.zeros(len(ids), bool)
        stim_mask[[id2i[i] for i in stim[sset]["ids"]]] = True
        active = ((cb.sum(1) + ct.sum(1)) > 0) & ~stim_mask  # compare non-stimulated neurons
        rbA, rbB = cb[:, :half].mean(1), cb[:, half:].mean(1)
        rtA = ct[:, :half].mean(1)
        rms_bb, rms_tb = rms(rbA, rbB, active), rms(rtA, rbB, active)
        se = np.sqrt(sb ** 2 / n + st ** 2 / n)
        z = np.where(se > 0, (rt - rb) / np.where(se > 0, se, 1), 0.0)
        # neurons that fire in one simulator only and with zero variance in both get z=0;
        # count them separately
        only_one = active & (se == 0) & (rt != rb)
        frac_z = float(((np.abs(z) > Z_CUT) & active).sum() / max(active.sum(), 1))
        rr_b, rr_t = np.where(active, rb, -1), np.where(active, rt, -1)
        j_tb = jacc(topk(np.where(active, rtA, -1)), topk(np.where(active, rbB, -1)))
        j_bb = jacc(topk(np.where(active, rbA, -1)), topk(np.where(active, rbB, -1)))
        pear = float(np.corrcoef(rb[active], rt[active])[0, 1])
        ok = (rms_tb <= RMS_FACTOR * rms_bb) and (frac_z < Z_FRAC)
        res = dict(experiment=label, stim=sset, hz=hz, n_run=n, n_active=int(active.sum()),
                   rms_brian_vs_brian=round(rms_bb, 3), rms_torch_vs_brian=round(rms_tb, 3),
                   ratio=round(rms_tb / rms_bb, 3), frac_abs_z_gt4=round(frac_z, 5), n_only_one_sim=int(only_one.sum()),
                   jaccard_top50_tb=round(j_tb, 3), jaccard_top50_bb=round(j_bb, 3), pearson_mean_rates=round(pear, 5),
                   mn9_brian=[round(float(rb[i]), 2) for i in mn9], mn9_torch=[round(float(rt[i]), 2) for i in mn9],
                   mn9_sd_brian=[round(float(sb[i]), 2) for i in mn9], mn9_sd_torch=[round(float(st[i]), 2) for i in mn9],
                   brian_wall_s=meta["wall_s"], torch_wall_s=round(t_torch, 1), PASS=bool(ok))
        print(json.dumps(res))
        results.append(res)
        pd.DataFrame(dict(flywire_id=ids[active], rate_brian=rb[active], sd_brian=sb[active],
                          rate_torch=rt[active], sd_torch=st[active], z=z[active])).to_csv(
            ROOT / f"results/validation_{label}.csv", index=False)
    write_report(results, a)
    return 0 if all(r["PASS"] for r in results) else 1


def write_report(results, a):
    lines = [
        "# GPU port validation: PyTorch LIF vs Shiu's Brian2 model (T2.2)", "",
        f"Generated by `src/validate_lif.py` (device={a.device}, n_run={a.n_run} trials per simulator per "
        f"experiment, t_run={a.t_run} ms, FlyWire v783 inputs from Shiu's repo).", "",
        "Pass criteria (fixed before running): RMS rate difference torch-vs-Brian2 ≤ "
        f"{RMS_FACTOR}× the Brian2-vs-Brian2 seed-noise RMS (half-split, {a.n_run // 2} vs {a.n_run // 2} trials), "
        f"AND fewer than {Z_FRAC:.0%} of active non-stimulated neurons with |z| > {Z_CUT}.", "",
        "| experiment | active neurons | RMS B-B (Hz) | RMS T-B (Hz) | ratio | frac |z|>4 | top-50 Jaccard T-B / B-B | Pearson | MN9 Brian2 (Hz) | MN9 torch (Hz) | pass |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r['experiment']} | {r['n_active']} | {r['rms_brian_vs_brian']} | {r['rms_torch_vs_brian']} | "
            f"{r['ratio']} | {r['frac_abs_z_gt4']} | {r['jaccard_top50_tb']} / {r['jaccard_top50_bb']} | "
            f"{r['pearson_mean_rates']} | {r['mn9_brian']} ± {r['mn9_sd_brian']} | {r['mn9_torch']} ± {r['mn9_sd_torch']} | "
            f"{'PASS' if r['PASS'] else 'FAIL'} |")
    lines += ["", f"Overall: **{'PASS' if all(r['PASS'] for r in results) else 'FAIL'}**", "",
              "Wall time per experiment (CPU laptop): " + ", ".join(
                  f"{r['experiment']}: Brian2 {r['brian_wall_s']} s ({a.n_proc} processes), torch {r['torch_wall_s']} s"
                  for r in results), "",
              "A Brian2 wall time near 0 s means that identical Brian2 output (same stimulus, rate and trial "
              "count) already existed in results/brian2/ (e.g. from src/repro_sugar_mn9.py) and was reused.", "",
              "Per-neuron rates: `results/validation_<experiment>.csv`. MN9 = both CB0701 neurons.", "",
              "Complementary deterministic check: `src/validate_exact.py` (Poisson rate = 1/dt, so no randomness) "
              "gives spike-for-spike identical output between Brian2 and PyTorch (float64) on random networks; "
              "see notes/methods_explained.md section 2.", ""]
    (ROOT / "results/gpu_validation.md").write_text("\n".join(lines))


if __name__ == "__main__":
    sys.exit(main())
