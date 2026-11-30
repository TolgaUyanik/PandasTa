# -*- coding: utf-8 -*-
"""Print the Gate A/B/C/D numbers and the proxy-overlap table for
`docs/Macp21030Measured.md`.

    python docs/measure_macp2_10_30.py

Synthetic GBM walk with a fixed seed -- a PROXY, not Gate E, which needs the
parent repo's production column set and the 89-frame BIST universe.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta
from pandas_ta.trend.macp2_10_30 import macp2_10_30


def walk(n=1200, sigma=0.02, seed=11, tick=None):
    c = 100.0 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return pd.Series(c)


def rho(a, b):
    m = a.notna() & b.notna()
    return round(a[m].corr(b[m], method="spearman"), 4)


def comparators(c):
    return {
        "SMA_10": ta.sma(c, 10), "SMA_30": ta.sma(c, 30),
        "ROC_10": ta.roc(c, 10), "SLOPE_10": ta.slope(c, 10),
        "RSI_14": ta.rsi(c), "CMO_14": ta.cmo(c),
    }


def main():
    fast, slow = 10, 30
    print("== Gate A: independent loop over the issue's formula")
    close = walk(300, seed=3)
    c = close.to_numpy()
    ref = np.full(len(c), np.nan)
    for t in range(slow - 2, len(c)):
        a_t = c[t - fast + 2:t + 1].sum()
        b_t = c[t - slow + 2:t + 1].sum()
        p_t = (fast * b_t - slow * a_t) / (slow - fast)
        ref[t] = p_t / c[t] - 1
    out = macp2_10_30(close)
    print("  same NaN mask:", bool((np.isnan(ref) == out.isna().to_numpy()).all()))
    print("  max |abs| diff:", float(np.nanmax(np.abs(out.to_numpy() - ref))))

    print("== Gate B: future-perturbation sweep")
    base_close = walk(600, seed=0)
    other = walk(600, seed=99)
    base = macp2_10_30(base_close)
    leaks = 0
    offsets = range(40, 550, 35)
    for j in offsets:
        pert = base_close.copy()
        pert.iloc[j:] = other.iloc[j:].values
        moved = macp2_10_30(pert)
        head_b, head_m = base.iloc[:j], moved.iloc[:j]
        same_mask = (head_b.isna() == head_m.isna()).all()
        m = head_b.notna()
        same_vals = (head_b[m] == head_m[m]).all()
        if not (same_mask and same_vals):
            leaks += 1
    print(f"  offsets probed: {len(list(offsets))}, leaked: {leaks}")

    print("== Gate C: synthetic reachability (1,200 bars, seed 11)")
    close = walk(1200, seed=11)
    col = macp2_10_30(close).dropna()
    print(f"  fired: {len(col)} of 1200, nonzero: {int((col != 0).sum())}, "
          f"pos: {int((col > 0).sum())}, neg: {int((col < 0).sum())}, "
          f"distinct: {col.nunique()}")
    print(f"  min: {float(col.min()):.6f}, max: {float(col.max()):.6f}")
    print(f"  first fired index: {int(macp2_10_30(close).notna().to_numpy().argmax())}"
          f" (slow - 2 = {slow - 2})")

    print("== Gate D: scale-free")
    close = walk(1200, seed=11)
    base = macp2_10_30(close)
    for k in (8.0, 64.0):
        scaled = macp2_10_30(close * k)
        same_mask = (base.isna() == scaled.isna()).all()
        m = base.notna()
        bit_equal = (base[m] == scaled[m]).all()
        print(f"  x{k}: same NaN mask {bool(same_mask)}, bit-identical {bool(bit_equal)}")
    for k in (10.0, 3.7):
        scaled = macp2_10_30(close * k)
        same_mask = (base.isna() == scaled.isna()).all()
        m = base.notna()
        rel = float((base[m] - scaled[m]).abs().max())
        print(f"  x{k}: same NaN mask {bool(same_mask)}, max |abs diff| {rel:.3e}")

    print("== proxy overlap (NOT Gate E)")
    close = walk(2990, sigma=0.02, seed=1)
    col = macp2_10_30(close)
    print("n comparable", int(col.notna().sum()))
    for name, x in comparators(close).items():
        print(f"  MACP2_10_30 vs {name}: {rho(col, x)}")


if __name__ == "__main__":
    main()
