# -*- coding: utf-8 -*-
"""Print the Gate C / Gate D / proxy-overlap numbers for `corrdim_100` that
`docs/Corrdim100Measured.md` quotes.

    python docs/measure_corrdim_100.py

Synthetic GBM walks with fixed seeds -- Gate E (the private engine's
production column set) is run by the launcher, not here.
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta  # noqa: E402


def walk(n=1500, sigma=0.02, seed=1, tick=None):
    c = 100.0 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return pd.Series(c)


def structured(n=1500, seed=1, period=15.0, amp=0.01, sigma=0.0002):
    """Returns = a clean sine (a 1-D limit cycle) plus small noise, so the
    delay-embedded vectors sit near a low-dimensional manifold -- `m` should
    read well below the noise case's."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    returns = amp * np.sin(2 * np.pi * t / period) + rng.normal(0.0, sigma, n)
    log_c = np.cumsum(returns)
    return pd.Series(100.0 * np.exp(log_c))


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


def report_gate_c(name, close):
    out = ta.corrdim_100(close)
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

    struct = structured(1500, seed=1)
    struct_out = report_gate_c("trending+periodic (structured)", struct)

    tick = walk(1500, sigma=0.02, seed=1, tick=0.05)
    report_gate_c("tick-rounded walk", tick)

    # Scale-free check, numeric (test module pins the formal version)
    base = noise_out
    for k in (8.0, 64.0):
        scaled = ta.corrdim_100(noise * k)
        m = base.notna()
        bit_eq = (base[m] == scaled[m]).all()
        print(f"\n  x{k}: bit-identical = {bit_eq}")
    for k in (10.0, 3.7):
        scaled = ta.corrdim_100(noise * k)
        m = base.notna()
        max_diff = (base[m] - scaled[m]).abs().max()
        print(f"  x{k}: max |diff| = {max_diff:.3e}")

    # Proxy overlap (NOT Gate E): rho against TS_KURT_60 and TS_PERMENT_20_3,
    # the two comparators the issue names explicitly.
    print("\n[Proxy overlap on the GBM walk, n = %d]" % len(noise))
    kurt60 = ta.ts_kurt_60(noise)
    perment = ta.ts_perment_20(noise)
    print(f"  rho vs TS_KURT_60     = {rho(noise_out, kurt60)}")
    print(f"  rho vs TS_PERMENT_20_3 = {rho(noise_out, perment)}")

    dt = time.perf_counter() - t0
    print(f"\nTotal wall time: {dt:.2f}s for 3 x 1,500-bar frames + 4 scale checks")


if __name__ == "__main__":
    main()
