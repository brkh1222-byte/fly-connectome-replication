"""T2.2  Batched leaky integrate-and-fire (LIF) brain model in PyTorch.

Reimplemented from the equations and parameters of Shiu et al. (2024, Nature
634:210, doi:10.1038/s41586-024-07763-9) and their MIT-licensed Brian2 code
(github.com/philshiu/Drosophila_brain_model, model.py). No code from any GPL
project is used.

The model in plain language
---------------------------
Every neuron i has two numbers that change over time:

* v_i, its membrane voltage. At rest it sits at v_0 = -52 mV.
* g_i, the synaptic input it is currently receiving (in mV). It is a
  "conductance-like" current that jumps up or down when a presynaptic neuron
  fires and then fades away.

Between spikes they follow two simple differential equations:

    dv/dt = (v_0 - v + g) / t_mbr      (t_mbr = 20 ms: v relaxes towards v_0 + g)
    dg/dt = -g / tau                    (tau   =  5 ms: input fades away)

When v goes above the threshold v_th = -45 mV the neuron "spikes". Then v is
reset to -52 mV, g is set to 0, and the neuron is frozen ("refractory") for
2.2 ms.

A spike from neuron j reaches every postsynaptic neuron i after a delay of
1.8 ms and adds  w_ij = (signed synapse count j->i) * 0.275 mV  to g_i. The sign
is + for excitatory (acetylcholine) presynaptic neurons and - for inhibitory
(GABA, glutamate) ones. That one number, 0.275 mV per synapse, is the model's
only free parameter.

"Stimulating" a neuron (e.g. sugar-sensing neurons) means giving it random
Poisson input at rate r_poi (e.g. 150 Hz). Each Poisson event adds
250 * 0.275 = 68.75 mV to v, which is always enough to make it spike on the
next time step. Stimulated neurons have no refractory period.

How the simulation is computed
------------------------------
Time is cut into steps of dt = 0.1 ms. Within a step we do exactly what Brian2
does, in the same order, so the two simulators compute the same model:

1. **Update** v and g of every non-refractory neuron over one dt. The two
   equations are linear, so they can be solved exactly (Brian2 'linear' method):
       g(t+dt) = g e^{-dt/tau}
       v(t+dt) = v_0 + (v - v_0) e^{-dt/t_mbr} + g k (e^{-dt/tau} - e^{-dt/t_mbr}),
       with k = tau / (tau - t_mbr).
2. **Threshold:** neurons with v > v_th that are not refractory spike.
3. **Synapses:** spikes emitted 1.8 ms (18 steps) ago are delivered: g_post += w.
   Poisson stimulation is applied: v += 68.75 mV with probability r_poi * dt.
   Important detail copied from Brian2: v and g are declared "(unless
   refractory)", and Brian2 then *ignores every write* to them while the
   neuron is refractory, including on the step it spikes. So input arriving
   during the 2.2 ms refractory period is simply lost. (We found this with
   src/validate_exact.py. Without it, results differed from Brian2.)
4. **Reset:** spiking neurons get v = v_rst and g = 0, and their refractory
   clock starts.

Many trials run *in parallel* as columns of the state matrices (shape
[neurons, trials]). Spike delivery is "event-driven": only the outgoing
synapses of neurons that actually spiked are touched. This is what makes the
GPU (and even the CPU) fast. Each trial has its own random Poisson input, so
trials differ only through that randomness, as in Brian2.

Because the random numbers are different from Brian2's, single trials cannot
match spike-for-spike. Validation (src/validate_lif.py) therefore compares
**mean firing rates over many trials** and checks that differences are within
trial-to-trial (seed) noise.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import torch

DEFAULT_PARAMS = dict(
    v_0=-52.0, v_rst=-52.0, v_th=-45.0,  # mV
    t_mbr=20.0, tau=5.0, t_rfc=2.2, t_dly=1.8,  # ms
    w_syn=0.275,  # mV per synapse
    r_poi=150.0, r_poi2=0.0,  # Hz
    f_poi=250.0,
    dt=0.1,  # ms
)


def params_from_config(cfg: dict) -> dict:
    l = cfg["lif"]
    return dict(
        v_0=l["v_0_mV"], v_rst=l["v_rst_mV"], v_th=l["v_th_mV"],
        t_mbr=l["t_mbr_ms"], tau=l["tau_ms"], t_rfc=l["t_rfc_ms"], t_dly=l["t_dly_ms"],
        w_syn=l["w_syn_mV"], r_poi=l["r_poi_Hz"], r_poi2=0.0, f_poi=float(l["f_poi"]), dt=l["dt_ms"],
    )


@dataclass
class Connectome:
    """Weights stored by presynaptic neuron (CSR): for neuron j, its outgoing
    synapses are post[rowptr[j]:rowptr[j+1]] with weights w[...] (signed counts)."""
    n: int
    rowptr: torch.Tensor  # int64 [n+1]
    post: torch.Tensor    # int64 [nnz]
    w: torch.Tensor       # float32 [nnz], signed synapse counts (not yet x w_syn)

    @classmethod
    def from_edges(cls, n: int, pre: np.ndarray, post: np.ndarray, signed_count: np.ndarray,
                   device: str = "cpu") -> "Connectome":
        order = np.argsort(pre, kind="stable")
        pre, post, signed_count = pre[order], post[order], signed_count[order]
        rowptr = np.zeros(n + 1, dtype=np.int64)
        np.add.at(rowptr, pre + 1, 1)
        rowptr = np.cumsum(rowptr)
        return cls(n,
                   torch.as_tensor(rowptr, device=device),
                   torch.as_tensor(post.astype(np.int64), device=device),
                   torch.as_tensor(signed_count.astype(np.float32), device=device))

    def to(self, device):
        return Connectome(self.n, self.rowptr.to(device), self.post.to(device), self.w.to(device))


def _gather_out_edges(conn: Connectome, pre_idx: torch.Tensor):
    """For a list of spiking presynaptic neurons, return (edge index, which entry
    of pre_idx it came from). Vectorised CSR row gather."""
    starts = conn.rowptr[pre_idx]
    counts = conn.rowptr[pre_idx + 1] - starts
    total = int(counts.sum())
    if total == 0:
        e = torch.empty(0, dtype=torch.long, device=pre_idx.device)
        return e, e
    owner = torch.repeat_interleave(torch.arange(len(pre_idx), device=pre_idx.device), counts)
    # position within each row = global position - start offset of that row's block
    block_start = torch.cumsum(counts, 0) - counts
    pos = torch.arange(total, device=pre_idx.device) - block_start[owner]
    return starts[owner] + pos, owner


@torch.no_grad()
def simulate(conn: Connectome, exc: list[int], n_trials: int, t_run_ms: float = 1000.0,
             params: dict | None = None, exc2: list[int] | None = None, silence: list[int] | None = None,
             seed: int = 0, device: str = "cpu", record_spikes: bool = False,
             dtype: torch.dtype = torch.float32, probe: list[int] | None = None):
    """Run ``n_trials`` independent trials in parallel.

    exc / exc2: indices of neurons given Poisson input at r_poi / r_poi2.
    silence: indices of neurons whose outgoing synapses are set to 0.
    Returns spike counts per neuron and trial, shape [n, n_trials] (int32), and
    optionally the list of (step, neuron, trial) spikes.

    dtype: float32 (default, fast, what the GPU sweeps use) or float64 (what
    Brian2 uses). Tiny rounding differences can shift a spike by a time step
    when a neuron creeps slowly up to threshold; they do not change rates.
    """
    p = dict(DEFAULT_PARAMS, **(params or {}))
    dev = torch.device(device)
    conn = conn.to(dev)
    gen = torch.Generator(device=dev).manual_seed(seed)
    n, B, dt = conn.n, n_trials, p["dt"]
    n_steps = int(round(t_run_ms / dt))
    d_steps = int(round(p["t_dly"] / dt))
    rfc_steps = int(round(p["t_rfc"] / dt))

    w = conn.w.to(dtype) * p["w_syn"]
    if silence:
        sil = torch.zeros(n, dtype=torch.bool, device=dev)
        sil[torch.as_tensor(silence, device=dev)] = True
        # zero every outgoing synapse of silenced neurons
        owner = torch.repeat_interleave(torch.arange(n, device=dev), conn.rowptr[1:] - conn.rowptr[:-1])
        w = torch.where(sil[owner], torch.zeros_like(w), w)

    # exact one-step propagators for the linear ODEs (see module docstring)
    em, es = math.exp(-dt / p["t_mbr"]), math.exp(-dt / p["tau"])
    k = p["tau"] / (p["tau"] - p["t_mbr"])
    c_vg = k * (es - em)

    v = torch.full((n, B), p["v_0"], device=dev, dtype=dtype)
    g = torch.zeros((n, B), device=dev, dtype=dtype)
    # step index of last spike; large negative = never
    last = torch.full((n, B), -10**9, dtype=torch.int64, device=dev)
    rfc = torch.full((n,), rfc_steps, dtype=torch.int64, device=dev)
    poi_amp = p["w_syn"] * p["f_poi"]
    poi_groups = []
    for idx, rate in ((exc, p["r_poi"]), (exc2 or [], p["r_poi2"])):
        if len(idx):
            t = torch.as_tensor(sorted(set(idx)), device=dev)
            rfc[t] = 0  # stimulated neurons have no refractory period (as in Shiu)
            poi_groups.append((t, rate * dt / 1000.0))
    counts = torch.zeros((n, B), dtype=torch.int32, device=dev)
    # ring buffer of spike index lists for the synaptic delay
    queue: list[tuple[torch.Tensor, torch.Tensor] | None] = [None] * (d_steps + 1)
    spikes_out = [] if record_spikes else None
    flat_g = g.view(-1)

    trace = [] if probe else None
    for step in range(n_steps):
        if probe:  # record v, g of probe neurons (trial 0) at the start of the step, like Brian2's StateMonitor
            trace.append((v[probe, 0].cpu().numpy().copy(), g[probe, 0].cpu().numpy().copy()))
        # 1) state update for non-refractory neurons
        not_rfc = (step - last) >= rfc[:, None]
        v_new = p["v_0"] + (v - p["v_0"]) * em + g * c_vg
        g_new = g * es
        v = torch.where(not_rfc, v_new, v)
        g.copy_(torch.where(not_rfc, g_new, g))
        # 2) threshold
        spk = (v > p["v_th"]) & not_rfc
        nz = spk.nonzero(as_tuple=False)
        si, sb = nz[:, 0], nz[:, 1]
        if len(si):
            last[si, sb] = step
            counts[si, sb] += 1
            if record_spikes:
                spikes_out.append((step, si.cpu(), sb.cpu()))
        queue[step % (d_steps + 1)] = (si, sb)
        # Brian2 rule for "(unless refractory)" variables: while a neuron is
        # refractory (including the step on which it just spiked) *any* write to
        # v or g is ignored, so synaptic and Poisson input arriving then is lost.
        accept = not_rfc & ~spk
        # 3a) deliver spikes from d_steps ago
        old = queue[(step - d_steps) % (d_steps + 1)] if step >= d_steps else None
        if old is not None and len(old[0]):
            e, owner = _gather_out_edges(conn, old[0])
            if len(e):
                tgt = conn.post[e] * B + old[1][owner]
                ok = accept.view(-1)[tgt]
                flat_g.index_add_(0, tgt[ok], w[e][ok])
        # 3b) Poisson stimulation
        for t_idx, prob in poi_groups:
            hit = (torch.rand((len(t_idx), B), generator=gen, device=dev) < prob) & accept[t_idx]
            v[t_idx] += hit.to(dtype) * poi_amp
        # 4) reset spiking neurons
        if len(si):
            v[si, sb] = p["v_rst"]
            g[si, sb] = 0.0
    if probe:
        return counts.cpu(), spikes_out, trace
    return (counts.cpu(), spikes_out) if record_spikes else counts.cpu()


def rates_hz(counts: torch.Tensor, t_run_ms: float) -> np.ndarray:
    """Spike counts [n, trials] -> firing rate per trial in Hz."""
    return counts.numpy().astype(np.float64) / (t_run_ms / 1000.0)


def load_shiu_connectome(path_comp, path_con, device="cpu"):
    """Build a Connectome from Shiu's Completeness_783.csv + Connectivity_783.parquet
    (the exact inputs the Brian2 model uses). Returns (conn, flywire_ids)."""
    import pandas as pd
    comp = pd.read_csv(path_comp, index_col=0)
    con = pd.read_parquet(path_con)
    conn = Connectome.from_edges(len(comp), con["Presynaptic_Index"].to_numpy(),
                                 con["Postsynaptic_Index"].to_numpy(),
                                 con["Excitatory x Connectivity"].to_numpy(), device)
    return conn, comp.index.to_numpy()


if __name__ == "__main__":
    import argparse
    import time
    from pathlib import Path

    ap = argparse.ArgumentParser(description="Quick smoke test on Shiu's FlyWire inputs")
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument("--trials", type=int, default=2)
    ap.add_argument("--t_run", type=float, default=100.0)
    a = ap.parse_args()
    root = Path(__file__).resolve().parents[1] / "data/raw/flywire/shiu"
    conn, ids = load_shiu_connectome(root / "Completeness_783.csv", root / "Connectivity_783.parquet", a.device)
    t0 = time.time()
    c = simulate(conn, exc=list(range(20)), n_trials=a.trials, t_run_ms=a.t_run, device=a.device)
    print(f"{conn.n} neurons, {len(conn.w)} edges, {int(c.sum())} spikes, {time.time()-t0:.1f}s")
