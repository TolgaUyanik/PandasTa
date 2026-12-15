# -*- coding: utf-8 -*-
"""Print every number in docs/SmtMeasured.md: warm-up, Gate C (synthetic),
Gate D scale tolerance, Gate B reach, and a proxy correlation against a few
already-shipped statistics columns.

    python docs/measure_smt_proxy.py

Synthetic GBM walks with fixed seeds -- a PROXY, not Gate E, which needs the
parent repo's production column set and BIST frames.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta

COLS = ("SMT_POLY1_100_20", "SMT_POLY2_100_20", "SMT_EXP_100_20", "SMT_POW_100_20")


def walk(n=1200, sigma=0.02, seed=1):
    return pd.Series(100.0 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0, sigma, n))))


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


def reach(fn, n=1200, seed=11):
    close = walk(n, seed=seed)
    base = fn(close)
    worst = 0
    for cut in range(100, n - 20, 25):
        pert = close.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * 1.37
        moved = fn(pert)
        for c in base.columns:
            hb, hm = base[c].iloc[:cut], moved[c].iloc[:cut]
            diff = ~((hb == hm) | (hb.isna() & hm.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def main():
    print(f"== environment: python {sys.version.split()[0]}, pandas {pd.__version__}, numpy {np.__version__}")
    print("== Gate C synthetic (seed 11, 1200 bars): first valid bar, finite, distinct, min/max")
    c = walk(1200, seed=11)
    out = ta.smt(c)
    for col in COLS:
        x = out[col]
        first = x.first_valid_index()
        v = x.dropna()
        print(f"  {col}: first_valid {first}  finite {len(v)}  distinct {v.nunique()}"
              f"  min {v.min():.4f}  max {v.max():.4f}")

    print("== Gate D scale: max |diff| vs x1")
    base = out
    for k in (8.0, 64.0):
        scaled = ta.smt(c * k)
        for col in COLS:
            d = (base[col] - scaled[col]).abs().max()
            print(f"  x{k} {col}: {d:.3e}")
    for k in (10.0, 3.7):
        scaled = ta.smt(c * k)
        for col in COLS:
            rel = ((base[col] - scaled[col]).abs() / base[col].abs().clip(lower=1e-12)).max()
            print(f"  x{k} {col}: max rel diff {rel:.3e}")

    print("== Gate B: bars of look-ahead (perturb-the-tail reach)")
    print(" ", reach(ta.smt))

    print("== proxy correlation (sigma 0.02, seed 1, 1200 bars) vs a few shipped SF statistics columns")
    c2 = walk(1200, sigma=0.02, seed=1)
    out2 = ta.smt(c2).dropna()
    comparators = {
        "TSCAN_T_5-10-20-40-60": ta.trend_scan(c2).iloc[:, 0],
        "STABILITY_100": ta.stability(c2),
        "KPSS_100": ta.kpss(c2) if hasattr(ta, "kpss") else None,
    }
    comparators = {k: v for k, v in comparators.items() if v is not None}
    idx = out2.index
    for col in COLS:
        for name, comp in comparators.items():
            common = idx.intersection(comp.dropna().index)
            if len(common) < 30:
                continue
            print(f"  {col} vs {name}: rho {rho(out2.loc[common, col], comp.loc[common]):.4f} (n={len(common)})")


if __name__ == "__main__":
    main()
