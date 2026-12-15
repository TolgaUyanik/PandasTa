# -*- coding: utf-8 -*-
"""Print the Gate C / Gate D / proxy-overlap numbers for `rqa_100_3` that
`docs/RqaMeasured.md` quotes.

    python docs/measure_rqa_100_3.py

Synthetic frames only -- Gate E (the private engine's production column set) is run by the
launcher, not here. Also reports Spearman rho(RQADET_100_3, RQALAM_100_3) via the module's private
`_rqa_columns` (both columns, from the same code path that produces the shipped column) -- the
measurement that decided LAM does not ship (see `pandas_ta/statistics/rqa_100_3.py`'s docstring).
"""
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta  # noqa: E402
from pandas_ta.statistics.rqa_100_3 import _rqa_columns  # noqa: E402


def walk(n=1500, sigma=0.02, seed=1, tick=None):
    c = 100.0 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return pd.Series(c)


def periodic(n=1500, seed=1, period=15.0, amp=0.01, sigma=0.0002):
    """Returns = a clean sine (a low-dimensional limit cycle) plus small noise, so the window
    repeatedly revisits similar neighbourhoods -- DET should read higher than pure noise."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    returns = amp * np.sin(2 * np.pi * t / period) + rng.normal(0.0, sigma, n)
    return pd.Series(100.0 * np.exp(np.cumsum(returns)))


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


def report_gate_c(name, close):
    out = ta.rqa_100_3(close)
    finite = out.dropna()
    print(f"\n[{name}] n={len(close)}")
    print(f"  non-NaN: {len(finite)} / {len(out)}")
    if len(finite):
        print(f"  distinct values: {finite.nunique()}")
        print(f"  min={finite.min():.4f} max={finite.max():.4f} "
              f"mean={finite.mean():.4f} median={finite.median():.4f}")
    return out


def main():
    print(f"pandas {pd.__version__}, numpy {np.__version__}, python {sys.version.split()[0]}")
    t0 = time.perf_counter()

    noise = walk(1500, sigma=0.02, seed=1)
    noise_out = report_gate_c("GBM walk (noise)", noise)

    struct = periodic(1500, seed=1)
    report_gate_c("clean sine + small noise (structured)", struct)

    tick = walk(1500, sigma=0.02, seed=1, tick=0.05)
    report_gate_c("tick-rounded walk", tick)

    # Scale-free check, numeric (test module pins the formal version)
    base = noise_out
    for k in (8.0, 64.0):
        scaled = ta.rqa_100_3(noise * k)
        m = base.notna()
        print(f"\n  x{k}: bit-identical = {(base[m] == scaled[m]).all()}")
    for k in (10.0, 3.7):
        scaled = ta.rqa_100_3(noise * k)
        m = base.notna()
        print(f"  x{k}: max |diff| = {(base[m] - scaled[m]).abs().max():.3e}")

    # rho between the two columns (the issue's own ask: ship both only if mutual |rho| is below
    # the gate, else keep DET only). One seed is not enough to decide this -- rho(DET, LAM) via
    # the module's private `_rqa_columns`, across several independent GBM seeds plus the
    # structured frame.
    noise_both = _rqa_columns(noise)
    struct_both = _rqa_columns(periodic(1500, seed=1))
    print("\n[rho between the two columns, GBM walk, n=%d]" % len(noise))
    print(f"  rho(DET, LAM) = {rho(noise_both['RQADET_100_3'], noise_both['RQALAM_100_3'])}")
    print("[rho between the two columns, structured frame, n=1500]")
    print(f"  rho(DET, LAM) = {rho(struct_both['RQADET_100_3'], struct_both['RQALAM_100_3'])}")
    print("[rho between the two columns, 10 GBM seeds, n=1500 each]")
    seed_rhos = []
    for seed in range(1, 11):
        both = noise_both if seed == 1 else _rqa_columns(walk(1500, sigma=0.02, seed=seed))
        r = rho(both["RQADET_100_3"], both["RQALAM_100_3"])
        seed_rhos.append(r)
        print(f"  seed={seed}: rho(DET, LAM) = {r}")
    print(f"  min={min(seed_rhos)} max={max(seed_rhos)} "
          f"mean={round(sum(seed_rhos) / len(seed_rhos), 4)} "
          f"median={round(statistics.median(seed_rhos), 4)}")

    # Proxy overlap (NOT Gate E): rho against TFDFA_100, C22ENTROPYPAIRS_100 and TS_PERMENT_20_3,
    # the three comparators the issue names explicitly -- both columns (the issue asks for rho
    # "between the two columns" AND against the three comparators; LAM is reported here even
    # though it does not ship, so the report the issue asks for is complete).
    print("\n[Proxy overlap on the GBM walk, n = %d]" % len(noise))
    tfdfa = ta.tf_dfa_100(noise)
    c22ep = ta.c22_entropy_pairs(noise)
    perment = ta.ts_perment_20(noise)
    lam = noise_both["RQALAM_100_3"]
    print(f"  RQADET_100_3 rho vs TFDFA_100 = {rho(base, tfdfa)}")
    print(f"  RQADET_100_3 rho vs C22ENTROPYPAIRS_100 = {rho(base, c22ep)}")
    print(f"  RQADET_100_3 rho vs TS_PERMENT_20_3 = {rho(base, perment)}")
    print(f"  RQALAM_100_3 rho vs TFDFA_100 = {rho(lam, tfdfa)}")
    print(f"  RQALAM_100_3 rho vs C22ENTROPYPAIRS_100 = {rho(lam, c22ep)}")
    print(f"  RQALAM_100_3 rho vs TS_PERMENT_20_3 = {rho(lam, perment)}")

    dt = time.perf_counter() - t0
    print(f"\nTotal wall time: {dt:.2f}s for 3 x 1,500-bar frames + scale/rho checks")


if __name__ == "__main__":
    main()
