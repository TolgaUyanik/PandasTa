# -*- coding: utf-8 -*-
"""Measurement script for `pandas_ta.statistics.rachev` (issue #472, RACHEV-252).

Gate C (reachability) and Gate D (scale-free) numbers on synthetic data, plus a SYNTHETIC
proxy correlation against the three comparators the issue names (`IEASYM_260_2.0`,
`TS_Q05_60`, `TS_KURT_60`) and `RSI_14`, and a sanity check of Quantpedia's claim that
RR(0.5, 0.5) on 200 days tracks RSI(200) closely. None of this is Gate E: that needs the
private Backtesting engine and the 89-frame BIST cache, is run by the launcher after this
session, and is recorded in `docs/gate_e_ledger.csv` once it has.

Run: `python docs/measure_rachev.py`
"""
import time
import tracemalloc

import numpy as np
from pandas import Series
from scipy.stats import spearmanr

from pandas_ta.momentum.rsi import rsi
from pandas_ta.statistics.ie_asym import ie_asym
from pandas_ta.statistics.rachev import rachev
from pandas_ta.statistics.ts_kurt_60 import ts_kurt_60
from pandas_ta.statistics.ts_q05_60 import ts_q05_60


def _walk(n=1500, seed=11, sigma=0.02, tick=None):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return Series(c)


def _rho(a, b):
    both = a.notna() & b.notna()
    if both.sum() < 2:
        return float("nan"), int(both.sum())
    r, _ = spearmanr(a[both], b[both])
    return r, int(both.sum())


def main():
    import pandas, sys
    print(f"pandas {pandas.__version__}, numpy {np.__version__}, Python {sys.version.split()[0]}\n")
    close = _walk()
    out = rachev(close)
    fires = out.dropna()
    print("Gate C (seed=11, n=1500, length=252, alpha=beta=0.05, no tick rounding):")
    print(f"  non-NaN bars: {len(fires)} of {len(close)}")
    print(f"  distinct values: {out.nunique()}")
    print(f"  min / max: {fires.min():.6f} / {fires.max():.6f}")
    print(f"  bars with RR > 1 (heavier right tail): {int((fires > 1).sum())} of {len(fires)}")

    close_tick = _walk(tick=0.05)
    out_tick = rachev(close_tick)
    fires_tick = out_tick.dropna()
    print(f"\nGate C (same walk, tick=0.05):")
    print(f"  non-NaN bars: {len(fires_tick)} of {len(close_tick)}")

    print("\nGate D (scale-free, tick=0.05 walk):")
    base = out_tick
    for k in (8.0, 64.0):
        scaled = rachev(close_tick * k)
        same_nan = bool((base.isna() == scaled.isna()).all())
        m = base.notna()
        bit_eq = bool((base[m] == scaled[m]).all())
        print(f"  x{k}: nan masks match={same_nan}, bit-identical={bit_eq}")
    for k in (10.0, 3.7):
        scaled = rachev(close_tick * k)
        same_nan = bool((base.isna() == scaled.isna()).all())
        m = base.notna()
        max_abs = float((base[m] - scaled[m]).abs().max())
        print(f"  x{k}: nan masks match={same_nan}, max |difference|={max_abs:.3e}")

    print("\nProxy correlation (NOT Gate E -- one synthetic 1,500-bar GBM walk, seed=11):")
    comparators = {
        "IEASYM_260_2.0": ie_asym(close),
        "TS_Q05_60": ts_q05_60(close),
        "TS_KURT_60": ts_kurt_60(close),
        "RSI_14": rsi(close),
    }
    for name, series in comparators.items():
        r, n = _rho(out, series)
        print(f"  rho(RACHEV_252_0.05_0.05, {name}) = {r:.4f}  (n={n})")

    print("\nSanity check of Quantpedia's RR(0.5, 0.5)-vs-RSI(200) claim, on this walk:")
    rr_wide = rachev(close, length=200, alpha=0.5, beta=0.5)
    rsi200 = rsi(close, length=200)
    r, n = _rho(rr_wide, rsi200)
    print(f"  rho(RACHEV_200_0.5_0.5, RSI_200) = {r:.4f}  (n={n})")

    print("\nCost (n=400,000 bars, best of three):")
    big = _walk(n=400_000, seed=3)
    for _ in range(3):
        tracemalloc.start()
        t0 = time.perf_counter()
        rachev(big)
        dt = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        print(f"  {dt * 1000:.1f} ms, peak {peak / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
