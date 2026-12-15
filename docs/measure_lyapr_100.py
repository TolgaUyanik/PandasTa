# -*- coding: utf-8 -*-
"""Measurements for `lyapr_100` (LYAPR-100, issue #449) -- every number in
`docs/Lyapr100Measured.md` comes from running this script:

    python docs/measure_lyapr_100.py

Sections:
  A1  Gate A -- agreement with an independent, unvectorized, nested-loop
      transcription of the issue's own formula (never imported by the
      module; this is the module's one and only oracle, since the issue
      explicitly rules out calling `nolds` itself -- its defaults are
      adaptive and RANSAC-random, so a call to it would not be this column).
  C1  Gate C -- reachability/firing counts on synthetic frames (no real BIST
      data in this worktree; the launcher's Gate E run is the real-data
      check).
  D1  Gate D -- scale invariance under x8/x64 (bit-identical) and x10/x3.7
      (tolerance).
  E0  Proxy correlation against TS_KURT_60 and TS_PERMENT_20_3, the two
      comparators the issue asks to be reported explicitly. NOT Gate E (the
      launcher's private-engine run against the full comparator set is).
  T1  Cost -- wall-clock on a longer synthetic frame.
"""
import time

import numpy as np
import pandas as pd

from pandas_ta.statistics.lyapr_100 import (
    lyapr_100, EMB_DIM, LAG, MIN_TSEP, TRAJ_LEN, LEGS, MIN_LENGTH,
)
from pandas_ta.statistics.ts_kurt_60 import ts_kurt_60
from pandas_ta.statistics.ts_perment_20 import ts_perment_20


def walk(n, seed=0, sigma=0.01, start=100.0):
    rng = np.random.default_rng(seed)
    return pd.Series(start * np.exp(np.cumsum(rng.normal(0, sigma, n))))


def brute_lyapr(close_vals, length):
    """Unvectorized, nested-loop transcription of the issue's own formula.
    Independent of `lyapr_100`'s sliding-window/batched implementation --
    this is the Gate A oracle, not a second copy of the shipped code."""
    n = len(close_vals)
    out = np.full(n, np.nan)
    m = length - LEGS
    starts = m - TRAJ_LEN + 1
    for T in range(length, n):
        window_closes = close_vals[T - length: T + 1]
        if any((not np.isfinite(x)) or x <= 0 for x in window_closes):
            continue
        r = [np.log(window_closes[i] / window_closes[i - 1])
             for i in range(1, len(window_closes))]
        y = [[r[i + d] for d in range(EMB_DIM)] for i in range(m)]

        def dist(a, b):
            return np.sqrt(sum((ya - yb) ** 2 for ya, yb in zip(y[a], y[b])))

        j_of = []
        for i in range(starts):
            best_j, best_d = None, np.inf
            for j in range(starts):
                if abs(i - j) <= MIN_TSEP:
                    continue
                d = dist(i, j)
                if d < best_d:
                    best_d, best_j = d, j
            j_of.append(best_j)

        ks, d_k = [], []
        for k in range(TRAJ_LEN):
            vals = []
            for i in range(starts):
                j = j_of[i]
                if j is None:   # every candidate was inside the Theiler window
                    continue
                dd = dist(i + k, j + k)
                if dd == 0:
                    continue
                vals.append(np.log(dd))
            if not vals:
                continue
            ks.append(k)
            d_k.append(np.mean(vals))

        if len(ks) < 2:
            continue
        slope, _intercept = np.polyfit(np.array(ks, dtype=float),
                                        np.array(d_k, dtype=float), 1)
        out[T] = slope
    return out


def section_a1():
    print("\n=== A1: Gate A -- module vs. independent brute-force oracle ===")
    for length, n, seed in [
        (23, 90, 0), (30, 160, 1), (50, 200, 2), (100, 260, 3),
        # n_windows = 500 - 100 + 1 = 401 > CHUNK_BARS (256): the module's
        # chunk loop runs a second iteration here, checked against the
        # oracle rather than only against itself on a different input.
        (100, 500, 9),
    ]:
        close = walk(n, seed=seed)
        fast = lyapr_100(close, length=length).to_numpy()
        slow = brute_lyapr(close.to_numpy(), length=length)
        both = ~np.isnan(fast) & ~np.isnan(slow)
        nan_mismatch = int((np.isnan(fast) != np.isnan(slow)).sum())
        max_abs = float(np.max(np.abs(fast[both] - slow[both]))) if both.any() else float("nan")
        print(f"length={length:>4} n={n:>4}: compared={int(both.sum())} "
              f"nan_mismatch={nan_mismatch} max|diff|={max_abs:.3e}")


def section_c1():
    print("\n=== C1: Gate C -- reachability on synthetic frames (no real data here) ===")
    t = np.arange(1500)
    periodic = pd.Series(100.0 * (1.0 + 0.02 * np.sin(t / 6.0)))
    for name, close in [
        ("gaussian walk, n=1500, seed=5", walk(1500, seed=5)),
        ("tick-rounded walk, n=1500, seed=6", (walk(1500, seed=6) * 20).round() / 20.0),
        ("high-vol walk, n=1500, seed=7, sigma=0.03", walk(1500, seed=7, sigma=0.03)),
        ("clean sine, n=1500, no noise", periodic),
    ]:
        out = lyapr_100(close)
        finite = out.dropna()
        pos = int((finite > 0).sum())
        neg = int((finite < 0).sum())
        zero = int((finite == 0).sum())
        print(f"{name}: n={len(close)} non-NaN={len(finite)} "
              f"positive={pos} negative={neg} exactly_zero={zero} "
              f"min={finite.min():.4f} max={finite.max():.4f}")


def section_d1():
    print("\n=== D1: Gate D -- scale invariance ===")
    close = walk(600, seed=9)
    base = lyapr_100(close)
    for f in (8.0, 64.0):
        out = lyapr_100(close * f)
        same_mask = base.isna().equals(out.isna())
        diffs = (out.dropna() - base.dropna()).to_numpy()
        max_abs = float(np.max(np.abs(diffs))) if diffs.size else float("nan")
        print(f"x{f:<5} NaN masks equal={same_mask} max|diff|={max_abs:.3e}")
    for f in (10.0, 3.7):
        out = lyapr_100(close * f)
        same_mask = base.isna().equals(out.isna())
        diffs = (out.dropna() - base.dropna()).to_numpy()
        max_abs = float(np.max(np.abs(diffs))) if diffs.size else float("nan")
        rho = float(pd.Series(out.dropna().to_numpy()).corr(
            pd.Series(base.dropna().to_numpy()), method="spearman"))
        print(f"x{f:<5} NaN masks equal={same_mask} max|diff|={max_abs:.3e} spearman={rho:.6f}")


def section_e0():
    print("\n=== E0: proxy correlation vs TS_KURT_60 and TS_PERMENT_20_3 (NOT Gate E) ===")
    close = walk(3000, seed=11)
    lyapr = lyapr_100(close)
    kurt = ts_kurt_60(close)
    perment = ts_perment_20(close)
    for name, other in [("TS_KURT_60", kurt), ("TS_PERMENT_20_3", perment)]:
        df = pd.concat([lyapr, other], axis=1).dropna()
        rho = float(df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman"))
        print(f"rho(LYAPR_100, {name}) = {rho:.6f}  (n={len(df)})")


def section_t1():
    print("\n=== T1: cost ===")
    close = walk(3000, seed=13)
    best = None
    for _ in range(3):
        t0 = time.perf_counter()
        out = lyapr_100(close)
        dt = time.perf_counter() - t0
        best = dt if best is None else min(best, dt)
    print(f"n=3000 best-of-3 wall time: {best * 1000:.1f} ms, "
          f"{int(out.notna().sum())} non-NaN bars")


if __name__ == "__main__":
    section_a1()
    section_c1()
    section_d1()
    section_e0()
    section_t1()
