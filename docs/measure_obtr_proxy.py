# -*- coding: utf-8 -*-
"""Print every number in docs/ObtrMeasured.md: warm-up, scale tolerance, Gate C
(synthetic) and a proxy correlation against this package's own scale-free
momentum/volatility columns.

    python docs/measure_obtr_proxy.py

Synthetic GBM walks with fixed seeds -- a PROXY, not Gate E, which needs the
parent repo's production column set and the 89 BIST frames (owner-only).
"""
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta

COL = "OBTR_9_14"


def walk(n=600, sigma=0.02, seed=0, start=100.0):
    rng = np.random.default_rng(seed)
    c = start * np.exp(np.cumsum(rng.normal(0, sigma, n)))
    h = c * (1.0 + np.abs(rng.normal(0, 0.006, n)))
    l = c * (1.0 - np.abs(rng.normal(0, 0.006, n)))
    return pd.Series(h), pd.Series(l), pd.Series(c)


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


def comparators(h, l, c):
    return {
        "MOM_10": ta.mom(c, 10),
        "ROC_10": ta.roc(c, 10),
        "CCI_14": ta.cci(h, l, c, 14),
        "WILLR_14": ta.willr(h, l, c, 14),
        "ADX_14": ta.adx(h, l, c, 14).iloc[:, 0],
    }


def main():
    print("== environment", platform.python_version(), "pandas", pd.__version__, "numpy", np.__version__)

    print("== warm-up (first non-NaN index) at defaults, 600-bar walk, seed 0")
    h, l, c = walk(600, seed=0)
    out = ta.obtr(h, l, c)
    print(f"  {out.name}: first valid at {out.first_valid_index()}, "
          f"NaN count {out.isna().sum()}, non-NaN count {out.notna().sum()}")

    print("== scale: max |diff| vs x1 (same walk)")
    base = out
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = ta.obtr(h * k, l * k, c * k)
        mask_match = (base.isna() == scaled.isna()).all()
        diff = (base - scaled).abs().max()
        print(f"  x{k}: mask_match={mask_match} max|diff|={diff:.3e}")

    print("== Gate C (synthetic, not real data): range / distinct / fires")
    x = out.dropna()
    print(f"  {out.name}: min {x.min():.4f} max {x.max():.4f} n {len(x)} of {len(out)} "
          f"nunique {x.nunique()} zero {int((x == 0).sum())} "
          f"pos {int((x > 0).sum())} neg {int((x < 0).sum())}")

    print("== proxy correlation (sigma 0.02, seed 1, n=1200)")
    h2, l2, c2 = walk(1200, seed=1)
    full = ta.obtr(h2, l2, c2)
    n = int(full.notna().sum())
    print("  n comparable", n)
    for name, s in comparators(h2, l2, c2).items():
        print(f"  {name:10s} {rho(full, s):8.4f}")


if __name__ == "__main__":
    main()
