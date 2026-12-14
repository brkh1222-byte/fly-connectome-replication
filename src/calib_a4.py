"""Amendment 4 (2026-12-15) weight calibration for the T4.1 sweep: rule D with validity checks, and the
frozen fallback to rule C. See notes/calibration.md, "Amendment 4", and notes/methods_explained.md.

Why a new procedure
-------------------
The first sweep re-scaled every network with a log-bisection that stopped as soon as the R1 response
(non-stimulated neurons > 1 Hz under the R1 reference stimulus) was within +-10% of FlyWire's 5,024.
Under input_fraction normalisation the R1 response does not rise smoothly with the weight scale: it
jumps from about 2,000-4,500 to about 6,000-12,000 active neurons within a 0.15% change of scale
(results/sweep/a4_calibration_diagnosis.csv). The +-10% band lies inside that jump, so no scale can hit
it (11/12 FlyWire and 10/12 male CNS input_fraction variants), and the few "matches" sit on the cliff.
The old code then silently used the closest scale, on either side of the cliff.

The frozen decision (notes/calibration.md, "Pre-specified decision") already says what to do when rule D
is not well defined: rule D needs (i) an R1 response that rises with s around the target and (ii) s_D
below the runaway onset s*; if D fails, use rule C (equal distance to runaway). The old sweep code never
checked (i)/(ii). This module does.

Procedure for one network (unscaled weights; `ev(s)` = R1 response at scale s, as in t32_run.r1_response:
ORN DM6+VA1v at 100 Hz, 4 trials x 500 ms, seed 7)
--------------------------------------------------------------------------------------------------
Step 1, rule-D search. Log-bisection in [0.05, 20]. Stop when ev(s) is within +-10% of the target
        (candidate s_D), or when hi/lo <= 1.002, or after 16 steps.
Step 2, rule-D validity (only if a candidate was found). Evaluate ev(s_D / 1.02) and ev(s_D * 1.02).
        D is valid if
          (i)  ev(s_D/1.02) < ev(s_D*1.02) and both lie within [0.75, 1.25] x target
               (the response rises, and a 2% change of scale changes it by at most 25%: no cliff);
          (ii) ev(s_D*1.02) <= 5% of the network's neurons (below runaway).
Step 3, runaway onset s* (only needed when rule C is used). s* is where the R1 response first exceeds
        5% of the network's neurons. Log-bisection on "ev(s) > 5%" between the largest visited scale
        below that level and the smallest visited scale above it (all earlier evaluations are reused),
        until hi/lo <= 1.002 (at most 16 steps). s* = sqrt(lo * hi). If no scale up to 20 exceeds 5%,
        s* is "not found".
Rule C: s_C = s* / s*_ref, where s*_ref is s* of the frozen FlyWire network (count, threshold 1, no noise)
        measured with the same Step 3. So the frozen FlyWire network gets s_C = 1 by construction, and
        every network sits at the same fraction of its own runaway onset as frozen FlyWire.
Rule A (last resort, flagged): s_A = 391.32 / (mean absolute input weight per neuron of this network),
        i.e. the frozen FlyWire mean input synapses per neuron divided by the network's.

Decision per variant (all three datasets together):
  * if rule D is valid for all three datasets, every dataset uses its s_D;
  * otherwise every dataset uses rule C (so the three networks are calibrated the same way);
    a dataset whose s* is not found uses rule A and is flagged.

Self-test (no data needed): python src/calib_a4.py --selftest
"""
from __future__ import annotations

import argparse
import math
import sys

TARGET = 5024          # FlyWire R1 response at s = 1 (frozen; results/calibration/scales.csv)
BAND = 0.10            # +-10%, as in Amendment 1
CHECK_STEP = 1.02      # +-2% scale for the validity check
CHECK_BAND = 0.25      # responses at +-2% must stay within +-25% of the target
RUNAWAY = 0.05         # frozen runaway criterion: > 5% of neurons active
LO, HI = 0.05, 20.0    # search range (as Amendment 1)
TOL = 1.002            # stop when hi/lo <= 1.002
MAX_STEPS = 16
FW_MEAN_IN_SYN = 391.32  # frozen FlyWire mean input synapses per neuron (brain-like subset)
S_STAR_FW_FROZEN = 1.2565  # frozen calibrate.py value (log-linear interpolation, coarse grid); reported only


class Evaluator:
    """Caches R1 evaluations so that no scale is simulated twice; keeps the full trace."""

    def __init__(self, fn, trace=None):
        self.fn = fn
        self.cache = {round(float(s), 6): int(n) for s, n in (trace or [])}
        self.trace = [(round(float(s), 6), int(n)) for s, n in (trace or [])]

    def __call__(self, s: float) -> int:
        k = round(float(s), 6)
        if k not in self.cache:
            n = int(self.fn(k))
            self.cache[k] = n
            self.trace.append((k, n))
        return self.cache[k]


def rule_d(ev: Evaluator, n_neurons: int, target: int = TARGET) -> dict:
    lo, hi, cand, steps = LO, HI, None, 0
    while steps < MAX_STEPS:
        mid = math.sqrt(lo * hi)
        n = ev(mid)
        steps += 1
        if abs(n - target) <= BAND * target:
            cand = mid
            break
        lo, hi = (mid, hi) if n < target else (lo, mid)
        if hi / lo <= TOL:
            break
    out = dict(s_D=cand, d_search_steps=steps, d_final_bracket=[round(lo, 6), round(hi, 6)])
    if cand is None:
        out.update(d_valid=False, d_reason="no scale within +-10% of the target (response jumps across the band)")
        return out
    n0, nm, npl = ev(cand), ev(cand / CHECK_STEP), ev(cand * CHECK_STEP)
    lo_b, hi_b = (1 - CHECK_BAND) * target, (1 + CHECK_BAND) * target
    ok_i = nm < npl and lo_b <= nm <= hi_b and lo_b <= npl <= hi_b
    ok_ii = npl <= RUNAWAY * n_neurons
    reason = []
    if not ok_i:
        reason.append(f"(i) failed: R1 at s_D/1.02, s_D, s_D*1.02 = {nm}, {n0}, {npl} (allowed {lo_b:.0f}-{hi_b:.0f}, rising)")
    if not ok_ii:
        reason.append(f"(ii) failed: R1 at s_D*1.02 = {npl} > 5% of {n_neurons}")
    out.update(d_valid=bool(ok_i and ok_ii), d_check=[nm, n0, npl], d_reason="; ".join(reason) or "valid")
    return out


def runaway_onset(ev: Evaluator, n_neurons: int) -> dict:
    thr = RUNAWAY * n_neurons
    above = sorted(s for s, n in ev.cache.items() if n > thr)
    if not above:
        if ev(HI) <= thr:
            return dict(s_star=None, s_star_steps=0, s_star_reason=f"R1 never exceeds 5% up to scale {HI}")
        above = [HI]
    hi = above[0]
    below = sorted(s for s, n in ev.cache.items() if n <= thr and s < hi)
    lo = below[-1] if below else LO
    if not below and ev(LO) > thr:
        return dict(s_star=None, s_star_steps=1, s_star_reason=f"already > 5% at scale {LO}")
    steps = 0
    while hi / lo > TOL and steps < MAX_STEPS:
        mid = math.sqrt(lo * hi)
        steps += 1
        if ev(mid) > thr:
            hi = mid
        else:
            lo = mid
    return dict(s_star=math.sqrt(lo * hi), s_star_steps=steps, s_star_bracket=[round(lo, 6), round(hi, 6)],
                s_star_reason="found")


def decide(per_ds: dict, s_star_ref: float | None) -> dict:
    """per_ds: dataset -> dict with s_D, d_valid, and (if computed) s_star, mean_abs_in_weight.
    Returns dataset -> (rule, scale, flag)."""
    if all(v.get("d_valid") for v in per_ds.values()):
        return {ds: dict(rule="D", scale=v["s_D"], flag="") for ds, v in per_ds.items()}
    out = {}
    for ds, v in per_ds.items():
        if v.get("s_star") and s_star_ref:
            out[ds] = dict(rule="C", scale=v["s_star"] / s_star_ref, flag="")
        else:
            out[ds] = dict(rule="A", scale=FW_MEAN_IN_SYN / v["mean_abs_in_weight"],
                           flag="FLAG: rule C undefined (no runaway onset found); rule A used")
    return out


# ----------------------------------------------------------------------------- self-test
def _selftest() -> int:
    n_neu = 140_000
    smooth = lambda s: int(5024 * s ** 1.8)  # noqa: E731  (count-like: smooth power law, D valid)
    cliff = lambda s: int(3800 * (s / 2.61) ** 1.5) if s < 2.61 else int(9000 * (s / 2.61) ** 1.5)  # noqa: E731
    knife = lambda s: 4958 if abs(s - 0.9390) < 1e-4 else (3000 if s < 0.939 else 8500)  # noqa: E731
    ok = True
    e = Evaluator(smooth)
    d = rule_d(e, n_neu)
    ok &= d["d_valid"] and abs(d["s_D"] - 1.0) < 0.06
    print("smooth:", d)
    e = Evaluator(cliff)
    d = rule_d(e, n_neu)
    r = runaway_onset(e, n_neu)
    print("cliff:", d, r)
    ok &= (not d["d_valid"]) and r["s_star"] is not None and abs(r["s_star"] - 2.61) < 0.01
    e = Evaluator(knife, trace=[(0.9390, 4958)])
    d = rule_d(e, n_neu)
    print("knife:", d)
    ok &= not d["d_valid"]
    # the frozen FlyWire network under rule C gets exactly 1
    e = Evaluator(smooth)
    r = runaway_onset(e, n_neu)
    dec = decide({"flywire": dict(d_valid=False, s_star=r["s_star"], mean_abs_in_weight=391.32),
                  "banc": dict(d_valid=True, s_D=0.75, s_star=2.0, mean_abs_in_weight=230.0)}, r["s_star"])
    print("decide:", dec)
    ok &= abs(dec["flywire"]["scale"] - 1.0) < 1e-9 and dec["banc"]["rule"] == "C"
    dec = decide({"x": dict(d_valid=False, s_star=None, mean_abs_in_weight=200.0)}, 1.25)
    ok &= dec["x"]["rule"] == "A" and abs(dec["x"]["scale"] - 391.32 / 200) < 1e-9
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    sys.exit(_selftest() if a.selftest else 0)
