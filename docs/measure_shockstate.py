# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/ShockstateMeasured.md.

    python docs/measure_shockstate.py

Run from the repo root. Uses tests/test_shockstate.py's synthetic OHLC
generator; no real-data cache is available in this worktree, so Gate C here
is synthetic-only. The real-data reachability count comes from the
launcher's Gate E run (see docs/ShockstateMeasured.md).
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_shockstate as T  # noqa: E402

shockstate = T.shockstate
COLS = T.COLS


def gate_a():
    print("== Gate A: hand-derived fixtures ==")
    n = 150
    close = pd.Series([100.0 + 0.1 * np.sin(i) for i in range(n)])
    high = close + 0.05
    low = close - 0.05
    close.iloc[120] = close.iloc[119] + 50.0
    high.iloc[120] = close.iloc[120] + 0.05
    low.iloc[120] = close.iloc[120] - 5.0
    out = shockstate(high, low, close)
    print(f"  up-shock/hi-zone fixture, bar 120: {dict(out.iloc[120])}")

    close = pd.Series([100.0 + 0.1 * np.sin(i) for i in range(n)])
    high = close + 0.05
    low = close - 0.05
    close.iloc[120] = close.iloc[119] - 50.0
    low.iloc[120] = close.iloc[120] - 0.05
    high.iloc[120] = close.iloc[120] + 5.0
    out = shockstate(high, low, close)
    print(f"  down-shock/lo-zone fixture, bar 120: {dict(out.iloc[120])}")

    n = 201
    close = pd.Series([100.0] * n)
    high, low = close.copy(), close.copy()
    close.iloc[200] = 100.045
    high.iloc[200] = 100.05
    low.iloc[200] = 99.95
    prior_close = close.shift(1)
    tr = pd.Series(
        np.maximum(high.to_numpy(), prior_close.to_numpy())
        - np.minimum(low.to_numpy(), prior_close.to_numpy()),
        index=close.index,
    )
    atr_lagged_at_200 = tr.rolling(60).mean().shift(30).iloc[200]
    out = shockstate(high, low, close)
    print(f"  zero-ATR edge, bar 200 (ATR[170] = {atr_lagged_at_200}): {dict(out.iloc[200])}")

    n = 150
    close = pd.Series([100.0 + 0.1 * np.sin(i) for i in range(n)])
    high = close + 0.05
    low = close - 0.05
    close.iloc[120] = close.iloc[119] + 50.0
    high.iloc[120] = close.iloc[120]
    low.iloc[120] = close.iloc[120]
    out = shockstate(high, low, close)
    print(f"  high==low edge, bar 120: {dict(out.iloc[120])}")


def warmup():
    print("== warm-up boundary ==")
    high, low, close = T._frame(n=200, seed=2)
    out = shockstate(high, low, close)
    first_valid = int(out["SHOCKSTATE_UP_HI"].notna().to_numpy().argmax())
    last_nan = int(out["SHOCKSTATE_UP_HI"].isna().sum())
    print(f"  first non-NaN row index: {first_valid}; total NaN rows: {last_nan}")


def reachability():
    print("== Gate C: reachability on a 3,000-bar synthetic frame (seed 7, vol 0.02) ==")
    high, low, close = T._frame(n=3000, seed=7, vol=0.02)
    out = shockstate(high, low, close)
    n = len(close)
    for col in COLS:
        fires = int(out[col].sum())
        print(f"  {col}: {fires} of {n} bars")
    total = out[COLS].sum(axis=1, skipna=True)
    print(f"  max flags set on one bar: {total.max()}")

    print("== Gate C: across 10 independent 1,000-bar seeds (vol 0.02) ==")
    for seed in range(10):
        high, low, close = T._frame(n=1000, seed=seed + 100, vol=0.02)
        out = shockstate(high, low, close)
        counts = {col: int(out[col].sum()) for col in COLS}
        print(f"  seed {seed + 100}: {counts}")


def dictionary_probe():
    """Reproduce docs/IndicatorDictionary.md's own canonical probe frame
    (N=600, seed 7, docs/gen_indicator_dictionary.py's make_df) and report
    shockstate's fire counts on it directly -- that generator tags a column
    CONST when it never fires on this exact frame, and the dictionary row it
    wrote for shockstate must be explained here, not left unreconciled."""
    print("== Gate C: the dictionary generator's own 600-bar probe (N=600, seed 7) ==")
    sys.path.insert(0, os.path.join(os.getcwd(), "docs"))
    import gen_indicator_dictionary as gid  # noqa: E402
    out = shockstate(gid.df1["high"], gid.df1["low"], gid.df1["close"])
    for col in COLS:
        fires = int(out[col].sum())
        print(f"  {col}: {fires} of {len(gid.df1)} bars (CONST iff 0)")


def scale_tolerance():
    print("== Gate D: price-scale invariance (x8/x64/x10/x3.7) ==")
    high, low, close = T._frame(n=900, seed=6)
    base = shockstate(high, low, close)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = shockstate(high * k, low * k, close * k)
        for col in COLS:
            eq = np.array_equal(base[col].to_numpy(), scaled[col].to_numpy(), equal_nan=True)
            print(f"  x{k} {col}: bit-identical {eq}")


def causality_sweep():
    print("== Gate B: future-perturbation sweep, 600-bar frame, J in range(95, 596, 25) ==")
    mod = T._load_mutant()
    js = list(range(95, 596, 25))
    real_leaks, mutant_leaks = 0, 0
    for j in js:
        (ha, la, ca), (h, l, c) = T._spliced(600, j, seed_a=1, seed_b=2)
        base = shockstate(ha, la, ca).iloc[:j]
        perturbed = shockstate(h, l, c).iloc[:j]
        if not base.equals(perturbed):
            real_leaks += 1
        mut_a = mod.shockstate(ha, la, ca).iloc[:j]
        mut_b = mod.shockstate(h, l, c).iloc[:j]
        if not mut_a.equals(mut_b):
            mutant_leaks += 1
    print(f"  swept {len(js)} J values: real module leaked at {real_leaks}, "
          f"mutant leaked at {mutant_leaks}")


def module_sha1():
    import importlib.util
    spec = importlib.util.spec_from_file_location("gate_e_ledger", "docs/gate_e_ledger.py")
    gl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gl)
    path = gl.module_path("pandas_ta.candles.shockstate")
    print(f"== module_sha1 (LF-normalised, for docs/gate_e_ledger.csv) == {gl.lf_sha1(path)}")


if __name__ == "__main__":
    gate_a()
    warmup()
    reachability()
    dictionary_probe()
    scale_tolerance()
    causality_sweep()
    module_sha1()
    print("python", sys.version.split()[0], "pandas", pd.__version__, "numpy", np.__version__)
