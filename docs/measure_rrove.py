# -*- coding: utf-8 -*-
"""RROVE-6 receipt numbers. Every number in docs/RroveMeasured.md's "Gates"
section is printed by this script, run as `python docs/measure_rrove.py`.
Same synthetic frame construction as tests/test_rrove.py's `_frame`.
"""
import numpy as np
import pandas as pd

from pandas_ta.volatility.rrove import rrove

N = 700
LENGTH, POWER = 6, 0.75
FIRST_VALID = 2 * LENGTH - 1  # zero-based


def frame(n=N, seed=0):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.015, n)))
    high = close * (1.0 + rng.uniform(0.0, 0.01, n))
    low = close * (1.0 - rng.uniform(0.0, 0.01, n))
    idx = pd.RangeIndex(n)
    return pd.DataFrame({"high": high, "low": low, "close": close}, index=idx)


def main():
    import sys
    print(f"pandas {pd.__version__}, numpy {np.__version__}, Python {sys.version.split()[0]}")
    f = frame()
    out = rrove(f["high"], f["low"], f["close"])
    hr, lr = out[f"RROVE_HR_{LENGTH}_{POWER}"], out[f"RROVE_LR_{LENGTH}_{POWER}"]

    print(f"n bars: {N}, first valid (0-based): HR={hr.first_valid_index()} "
          f"LR={lr.first_valid_index()} (expected {FIRST_VALID})")
    print(f"HRmax: non-NaN {hr.notna().sum()}, distinct {hr.nunique()}, "
          f"min {hr.min():.6f}, max {hr.max():.6f}")
    print(f"LRmax: non-NaN {lr.notna().sum()}, distinct {lr.nunique()}, "
          f"min {lr.min():.6f}, max {lr.max():.6f}")
    print(f"HRmax negative bars: {int((hr.dropna() < 0).sum())} of {hr.notna().sum()}")
    print(f"LRmax negative bars: {int((lr.dropna() < 0).sum())} of {lr.notna().sum()}")

    # Gate D: scale-free, measured max abs diff
    for factor in (8.0, 64.0):
        o = rrove(f["high"] * factor, f["low"] * factor, f["close"] * factor)
        for col in out.columns:
            d = o[col].dropna().to_numpy() - out[col].dropna().to_numpy()
            print(f"scale x{factor} {col}: max abs diff {np.abs(d).max() if len(d) else 0.0}")
    for factor in (10.0, 3.7):
        o = rrove(f["high"] * factor, f["low"] * factor, f["close"] * factor)
        for col in out.columns:
            d = o[col].dropna().to_numpy() - out[col].dropna().to_numpy()
            print(f"scale x{factor} {col}: max abs diff {np.abs(d).max() if len(d) else 0.0}")

    # Gate B: future-perturbation, cuts tried, real module leak
    cuts = list(range(FIRST_VALID + 30, N - 20, 25))
    worst = 0
    base = out
    for cut in cuts:
        pert = f.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * 1.37
        moved = rrove(pert["high"], pert["low"], pert["close"])
        for col in base.columns:
            b, m = base[col], moved[col]
            diff = ~((b == m) | (b.isna() & m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    print(f"Gate B cuts tried: {len(cuts)} ({cuts[0]}..{cuts[-1]}), real module worst leak: {worst} bars")

    # ATR == 0 behaviour: flat price run
    flatn = 60
    flat = pd.Series([100.0] * flatn)
    fout = rrove(flat, flat, flat)
    fhr = fout[f"RROVE_HR_{LENGTH}_{POWER}"]
    flr = fout[f"RROVE_LR_{LENGTH}_{POWER}"]
    print(f"flat price ({flatn} bars): ATR_t == 0 everywhere post-warmup -> "
          f"HR non-NaN {fhr.notna().sum()}, LR non-NaN {flr.notna().sum()} (both must be 0)")


if __name__ == "__main__":
    main()
