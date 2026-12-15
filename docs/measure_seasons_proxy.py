# -*- coding: utf-8 -*-
"""Scratch measurements for `seasons` (issue #439), synthetic data only.

    python docs/measure_seasons_proxy.py

Prints: value counts, warm-up length, flat-bar / carry-over counts, and the
scale-invariance behaviour under x8/x64/x10/x3.7, so docs/SeasonsMeasured.md
states only numbers this produced.
"""
import sys

import numpy as np
import pandas as pd

from pandas_ta.momentum.macd import macd
from pandas_ta.momentum.seasons import seasons


def walk(n=1000, seed=0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))))


def main():
    print("Python", sys.version.split()[0], "pandas", pd.__version__, "numpy", np.__version__)
    close = walk()
    s = seasons(close)
    hist = macd(close)["MACDh_12_26_9"]

    print("n", len(close))
    print("season nan", int(s.isna().sum()), "valid", int(s.notna().sum()))
    print("season first_valid_index", s.first_valid_index())
    print("hist first_valid_index", hist.first_valid_index())
    print("value_counts\n", s.dropna().value_counts().sort_index())

    flat = (hist == hist.shift(1))
    flat = flat & hist.notna() & hist.shift(1).notna()
    print("flat bars (X_t == X_t-1)", int(flat.sum()))
    print("flat bars with a season assigned", int(flat[s.notna()].sum()))

    for f in (8.0, 64.0):
        same = s.equals(seasons(close * f))
        print(f"x{f} bit-identical to base:", same)

    for f in (10.0, 3.7):
        other = seasons(close * f)
        mask_match = s.isna().equals(other.isna())
        n_mismatch = int((s.dropna() != other.dropna()).sum()) if mask_match else None
        print(f"x{f} NaN masks match: {mask_match}; value mismatches: {n_mismatch}")

    # zero-crossing exactness: how many bars read X_t == 0 exactly
    exact_zero = int((hist == 0.0).sum())
    print("exact-zero histogram bars", exact_zero)

    # causality: how many of the 20 future-perturbation cuts (tests/test_seasons.py's
    # _reach) does the real module leak on, vs a one-bar-ahead mutant.
    import importlib
    import types

    def close_n(n=600, seed=0):
        rng = np.random.default_rng(seed)
        return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))

    def reach(fn, n=600):
        base_close = close_n(n)
        base = fn(base_close)
        cuts = list(range(100, n - 20, 25))
        leaked = 0
        for cut in cuts:
            pert = base_close.copy()
            pert.iloc[cut:] = pert.iloc[cut:] * 1.37
            moved = fn(pert)
            head_b, head_m = base.iloc[:cut], moved.iloc[:cut]
            diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
            if diff.any():
                leaked += 1
        return leaked, len(cuts)

    real_mod = importlib.import_module("pandas_ta.momentum.seasons")
    src = open(real_mod.__file__, encoding="utf-8").read()
    mutant_src = src.replace("    result.name = ", "    result = result.shift(-1)\n    result.name = ")
    mod = types.ModuleType("seasons_mutant_proxy")
    mod.__file__ = real_mod.__file__
    exec(compile(mutant_src, "seasons_mutant_proxy", "exec"), mod.__dict__)

    real_leak, total = reach(seasons)
    mutant_leak, _ = reach(mod.seasons)
    print(f"real module leaks at {real_leak}/{total} cuts")
    print(f"mutant (one bar ahead) leaks at {mutant_leak}/{total} cuts")


if __name__ == "__main__":
    main()
