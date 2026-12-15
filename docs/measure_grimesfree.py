# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/GrimesfreeMeasured.md.

    python docs/measure_grimesfree.py

Run from the repo root. Uses tests/test_grimesfree.py's synthetic generator;
no real-data cache is available in this worktree, so Gate C here is
synthetic-only -- the launcher's Gate E run adds the real-data figures.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_grimesfree as T  # noqa: E402

grimesfree = T.grimesfree


def gate_a():
    print("== Gate A: independent per-bar Python loop, 60 bars, default length/scalar ==")
    length, scalar = 20, 2.25
    high, low, close = T._ohlc(60, seed=3)
    h, l, c = high.tolist(), low.tolist(), close.tolist()
    n = len(c)

    tr = [float("nan")] * n
    for t in range(1, n):
        tr[t] = max(h[t], c[t - 1]) - min(l[t], c[t - 1])

    mid = [float("nan")] * n
    alpha = 2.0 / (length + 1)
    mid[length - 1] = sum(c[:length]) / length
    for t in range(length, n):
        mid[t] = alpha * c[t] + (1 - alpha) * mid[t - 1]

    atr = [float("nan")] * n
    for t in range(length, n):
        window = tr[t - length + 1: t + 1]
        if not any(np.isnan(x) for x in window):
            atr[t] = sum(window) / length

    expected = []
    for t in range(n):
        if np.isnan(mid[t]) or np.isnan(atr[t]):
            expected.append(float("nan"))
            continue
        band = scalar * atr[t]
        if l[t] > mid[t] + band:
            expected.append(1.0)
        elif h[t] < mid[t] - band:
            expected.append(-1.0)
        else:
            expected.append(0.0)

    got = grimesfree(high, low, close, length=length, scalar=scalar)
    exp = pd.Series(expected, index=close.index)
    match = exp.equals(got) or (exp.isna() == got.isna()).all() and (
        exp[exp.notna()] == got[got.notna()]).all()
    for t in (20, 25, 40, 59):
        print(f"  bar {t}: module {got.iloc[t]!r}, independent loop {expected[t]!r}")
    print(f"  full-series match (NaN masks + values): {match}")


def reachability():
    print("== Gate C: reachability on a 600-bar synthetic frame (seed 0) ==")
    high, low, close = T._ohlc()
    out = grimesfree(high, low, close)
    fired = out.dropna()
    print(f"  fires {len(fired)} of {len(close)} (warm-up {len(close) - len(fired)}); "
          f"distinct values {sorted(fired.unique())}")
    print(f"  +1 count {int((fired == 1.0).sum())}; -1 count {int((fired == -1.0).sum())}; "
          f"0 count {int((fired == 0.0).sum())}")

    print("== Gate C: reachability across 10 independent 600-bar seeds ==")
    for seed in range(10):
        high, low, close = T._ohlc(seed=seed + 100)
        out = grimesfree(high, low, close)
        fired = out.dropna()
        print(f"  seed {seed + 100}: {len(fired)} non-NaN, "
              f"+1 {int((fired == 1.0).sum())}, -1 {int((fired == -1.0).sum())}, "
              f"0 {int((fired == 0.0).sum())}")


def scale_tolerance():
    print("== Gate D: price-scale invariance, x8/x64/x10/x3.7 (high, low, close together) ==")
    high, low, close = T._ohlc()
    base = grimesfree(high, low, close)
    m = base.notna()
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = grimesfree(high * k, low * k, close * k)
        exact = int((base[m].to_numpy() == scaled[m].to_numpy()).sum())
        diff = (base[m] - scaled[m]).abs()
        print(f"  x{k}: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
              f"identical {exact} of {int(m.sum())}; max|diff| {diff.max():.3e}")


def causality_sweep():
    print("== Gate B: future-perturbation sweep (OHLC scaled from a cut onward) ==")
    real_leak = T._reach(grimesfree)
    mutant_leak = T._reach(T._mutant())
    print(f"  real module leaks {real_leak} bars; mutant leaks {mutant_leak} bars")


def environment():
    import platform
    print(f"Python {platform.python_version()}, pandas {pd.__version__}, numpy {np.__version__}")


if __name__ == "__main__":
    sections = {
        "env": environment,
        "A": gate_a,
        "C": reachability,
        "D": scale_tolerance,
        "B": causality_sweep,
    }
    args = sys.argv[1:] or list(dict.fromkeys(["A", "B", "C", "D"]))
    for name in args:
        sections[name]()
