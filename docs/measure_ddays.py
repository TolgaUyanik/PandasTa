# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/DdaysMeasured.md.

    python docs/measure_ddays.py

Run from the repo root. Uses tests/test_ddays.py's synthetic generators; no
real-data cache is available in this worktree, so Gate C here is
synthetic-only -- the receipt session (and the launcher's Gate E run) add
the real-data figures.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_ddays as T  # noqa: E402

ddays = T.ddays


def gate_a():
    print("== Gate A: independent per-bar numpy loop, 400 bars, default length/loss ==")
    close = T._walk(400, seed=3)
    volume = T._volume(400, seed=23)
    out = ddays(close, volume)
    c = close.to_numpy(dtype=float)
    v = volume.to_numpy(dtype=float)
    length, loss = 25, 0.002

    def dday_at(t):
        ret = c[t] / c[t - 1] - 1.0
        return 1.0 if (ret < -loss and v[t] > v[t - 1]) else 0.0

    def expected_at(t):
        return np.mean([dday_at(i) for i in range(t - length + 1, t + 1)])

    for t in (100, 250, 399):
        print(f"  bar {t}: module {out.iloc[t]!r}, independent loop {expected_at(t)!r}")

    print("== Gate A: hand-derived fixture (length=4) ==")
    close2 = pd.Series([100.0, 110.0, 100.0, 98.0, 130.0, 97.0, 110.0, 108.0])
    volume2 = pd.Series([1000.0, 1500.0, 1200.0, 2000.0, 500.0, 2500.0, 400.0, 900.0])
    out2 = ddays(close2, volume2, length=4)
    print(f"  DDAYS_4 = {out2.tolist()!r}")


def reachability():
    print("== Gate C: reachability on a 900-bar synthetic frame (seed 11) ==")
    close = T._walk(900)
    volume = T._volume(900)
    out = ddays(close, volume)
    fired = out.dropna()
    print(f"  fires {len(fired)} of {len(close)} (warm-up {len(close) - len(fired)}); "
          f"distinct values {fired.nunique()}; min {fired.min():.6f}; max {fired.max():.6f}; "
          f"mean {fired.mean():.6f}")
    print(f"  exactly 0.0: {int((fired == 0.0).sum())}; exactly 1.0: {int((fired == 1.0).sum())}")

    print("== Gate C: reachability across 10 independent 900-bar seeds ==")
    for seed in range(10):
        close = T._walk(900, seed=seed + 100)
        volume = T._volume(900, seed=seed + 200)
        out = ddays(close, volume)
        fired = out.dropna()
        print(f"  seed {seed + 100}: {len(fired)} non-NaN, {fired.nunique()} distinct, "
              f"min {fired.min():.6f}, max {fired.max():.6f}")


def scale_tolerance():
    print("== Gate D: price-scale invariance, x8/x64/x10/x3.7 ==")
    close = T._walk()
    volume = T._volume()
    base = ddays(close, volume)
    m = base.notna()
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = ddays(close * k, volume)
        exact = int((base[m].to_numpy() == scaled[m].to_numpy()).sum())
        diff = (base[m] - scaled[m]).abs()
        print(f"  x{k} price: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
              f"bit-identical {exact} of {int(m.sum())}; max|diff| {diff.max():.3e}")

    print("== Gate D: volume-scale invariance, x8/x64/x10/x3.7 ==")
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = ddays(close, volume * k)
        exact = int((base[m].to_numpy() == scaled[m].to_numpy()).sum())
        diff = (base[m] - scaled[m]).abs()
        print(f"  x{k} volume: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
              f"bit-identical {exact} of {int(m.sum())}; max|diff| {diff.max():.3e}")


def causality_sweep():
    print("== Gate B: future-perturbation sweep (deterministic single-bar flip) ==")
    real_leaks = T._leaks(ddays)
    mod = T._load_mutant(*T.WRITE_SHIFT_MUTANT)
    mutant_leaks = T._leaks(mod.ddays)
    print(f"  real module leaked at {real_leaks} of {len(list(T.OFFSETS))}; "
          f"mutant leaked at {mutant_leaks} of {len(list(T.OFFSETS))}")


def non_redundancy_sanity_check():
    print("== Non-redundancy sanity check (NOT Gate E, synthetic only): "
          "Spearman rho vs G191_040_26 and VSUMD_20, seed=4, n=1200 ==")
    from pandas_ta.volume.g191_040 import g191_040
    from pandas_ta.volume.vsumd import vsumd
    close = T._walk(1200, seed=4)
    volume = T._volume(1200, seed=14)
    a = ddays(close, volume)
    b1 = g191_040(close, volume)
    b2 = vsumd(volume, lengths=(20,))["VSUMD_20"]
    for name, b in (("G191_040_26", b1), ("VSUMD_20", b2)):
        both = pd.concat([a, b], axis=1).dropna()
        rho = both.iloc[:, 0].corr(both.iloc[:, 1], method="spearman")
        print(f"  vs {name}: n={len(both)} co-defined bars, Spearman rho = {rho!r}")
    print("  NOTE: synthetic data, not the private BIST engine -- this is a sanity figure, "
          "NOT Gate E and not a substitute for it; the real Gate E run decides SHIP/DISCLOSE/STRUCK.")


def environment():
    import platform
    print(f"Python {platform.python_version()}, pandas {pd.__version__}, numpy {np.__version__}")


if __name__ == "__main__":
    sections = {
        "env": environment,
        "A1": gate_a, "A": gate_a,
        "C": reachability,
        "D": scale_tolerance,
        "B": causality_sweep,
        "E0": non_redundancy_sanity_check,
    }
    args = sys.argv[1:] or list(dict.fromkeys(["A", "B", "C", "D", "E0"]))
    for name in args:
        sections[name]()
