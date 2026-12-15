# -*- coding: utf-8 -*-
"""Print every number in docs/MacdhdivMeasured.md: warm-up, scale
tolerance, Gate C (synthetic) and a proxy correlation against this
package's own scale-free momentum columns.

    python docs/measure_macdhdiv_proxy.py

Synthetic GBM walks with fixed seeds -- a PROXY, not Gate E, which needs
the parent repo's production column set and the 89 BIST frames
(owner-only).
"""
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta

SIG = "MACDHDIV_12_26_9"
DEPTH = "MACDHDIV_DEPTH"
STRICT = "MACDHDIV_STRICT"


def walk(n=600, sigma=0.02, seed=0, start=100.0):
    rng = np.random.default_rng(seed)
    c = start * np.exp(np.cumsum(rng.normal(0, sigma, n)))
    h = c * (1.0 + np.abs(rng.normal(0, 0.006, n)))
    l = c * (1.0 - np.abs(rng.normal(0, 0.006, n)))
    return pd.Series(h), pd.Series(l), pd.Series(c)


def rho(a, b):
    m = a.notna() & b.notna()
    if m.sum() < 2:
        return float("nan")
    return round(a[m].corr(b[m], method="spearman"), 4)


def comparators(h, l, c):
    macd_df = ta.macd(c, 12, 26, 9)
    return {
        "MACDh_12_26_9": macd_df.iloc[:, 1],
        "MOM_10": ta.mom(c, 10),
        "ROC_10": ta.roc(c, 10),
        "CCI_14": ta.cci(h, l, c, 14),
        "WILLR_14": ta.willr(h, l, c, 14),
        "RSI_14": ta.rsi(c),
    }


def main():
    print("== environment", platform.python_version(), "pandas", pd.__version__, "numpy", np.__version__)

    print("== warm-up (first non-NaN index) at defaults, 600-bar walk, seed 0")
    h, l, c = walk(600, seed=0)
    out = ta.macdhdiv(h, l, c)
    print(f"  {SIG}: first valid at {out[SIG].first_valid_index()}, "
          f"NaN count {out[SIG].isna().sum()}, non-NaN count {out[SIG].notna().sum()}")

    print("== scale: NaN-aware flag equality, DEPTH max |diff|, vs x1 (same walk)")
    base = out
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = ta.macdhdiv(h * k, l * k, c * k)
        for col in (SIG, STRICT):
            a, b = base[col].to_numpy(), scaled[col].to_numpy()
            eq = ((a == b) | (np.isnan(a) & np.isnan(b))).all()
            print(f"  x{k} {col}: exactly_equal={eq}")
        a, b = base[DEPTH].to_numpy(), scaled[DEPTH].to_numpy()
        diff = np.nanmax(np.abs(a - b)) if np.isfinite(a).any() else float("nan")
        print(f"  x{k} {DEPTH}: max|diff|={diff:.3e}")

    print("== Gate C (synthetic, not real data): fires, over 8 long walks (n=3000)")
    pos = neg = spos = sneg = total_bars = 0
    for seed in range(8):
        h2, l2, c2 = walk(3000, seed=seed)
        o = ta.macdhdiv(h2, l2, c2)
        total_bars += len(o)
        pos += int((o[SIG] == 1).sum())
        neg += int((o[SIG] == -1).sum())
        spos += int((o[STRICT] == 1).sum())
        sneg += int((o[STRICT] == -1).sum())
    print(f"  pooled over 8 x 3000-bar walks ({total_bars} bars): "
          f"MAIN bullish={pos} bearish={neg}; STRICT bullish={spos} bearish={sneg}")

    print("== proxy correlation of DEPTH on signal bars (sigma 0.02, seed 1, n=3000)")
    h3, l3, c3 = walk(3000, seed=1)
    full = ta.macdhdiv(h3, l3, c3)
    depth_vals = full[DEPTH].dropna()
    print(f"  n signal bars {len(depth_vals)}")
    comp = comparators(h3, l3, c3)
    for name, s in comp.items():
        print(f"  DEPTH vs {name:14s} {rho(depth_vals, s.reindex(depth_vals.index)):8.4f}")


if __name__ == "__main__":
    main()
