# -*- coding: utf-8 -*-
"""Print the Gate A / C / D numbers and the issue's two named comparator
rhos for docs/Burst250Measured.md.

    python docs/measure_burst_250.py

All frames are synthetic: this repo carries no real price data
(`data/SPY_D.csv` is gitignored), so this is NOT Gate E.
"""
import math
import os
import sys
import time

import numpy as np
from pandas import Series

import pandas_ta as ta
from pandas_ta.statistics.burst_250 import K_SIGMA, MIN_GAPS, burst_250

sys.path.insert(0, os.getcwd())
import tests.test_burst_250 as T  # noqa: E402


def walk(n=3000, sigma=0.02, seed=1):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


# ------------------------------------------------- independent loop oracle


def loop_oracle(close, length):
    c = close.to_numpy(dtype=float)
    r = np.full(c.size, np.nan)
    r[1:] = np.log(c[1:] / c[:-1])
    out = np.full(c.size, np.nan)
    for t in range(length - 1, c.size):
        window = r[t - length + 1:t + 1]
        if np.isnan(window).any():
            continue
        mu = float(np.mean(window))
        sigma = float(np.std(window, ddof=1))
        if sigma == 0.0:
            continue
        events = [i for i, v in enumerate(window) if abs(v - mu) >= K_SIGMA * sigma]
        gaps = [events[i + 1] - events[i] for i in range(len(events) - 1)]
        if len(gaps) < MIN_GAPS:
            continue
        m = sum(gaps) / len(gaps)
        s = math.sqrt(sum((g - m) ** 2 for g in gaps) / len(gaps))
        if s + m == 0:
            continue
        out[t] = (s - m) / (s + m)
    return out


def gate_a():
    print("== Gate A: against the module-free Python-loop oracle")
    for seed, n, length in ((1, 400, 60), (2, 400, 60)):
        c = walk(n, seed=seed)
        out = burst_250(c, length=length).to_numpy()
        ref = loop_oracle(c, length)
        both = ~np.isnan(out) & ~np.isnan(ref)
        diff = np.nanmax(np.abs(out[both] - ref[both])) if both.any() else float("nan")
        print(f"  seed={seed} n={n} length={length}: max|diff| vs loop = {diff:.3e}, "
              f"both_valid={int(both.sum())}, "
              f"nan masks equal = {bool((np.isnan(out) == np.isnan(ref)).all())}")


def gate_c():
    print("== Gate C (synthetic only; real-data counts owed)")
    c = walk(3000, seed=11)
    out = burst_250(c).dropna()
    print(f"  n=3000 default length=250: finite {len(out)}, "
          f"min {out.min():.4f}, max {out.max():.4f}, nunique {out.nunique()}")
    print(f"  share < 0 (toward regular): {(out < 0).mean():.4f}, "
          f"share > 0 (toward bursty): {(out > 0).mean():.4f}")


def gate_d():
    print("== Gate D: scale-free under a price rescale")
    c = walk(3000, seed=4)
    base = burst_250(c)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = burst_250(c * k)
        same_mask = bool(base.isna().equals(scaled.isna()))
        equal = bool(base.dropna().equals(scaled.dropna())) if same_mask else False
        close_enough = bool(np.allclose(base.dropna(), scaled.dropna(), rtol=1e-9)) if same_mask else False
        print(f"  x{k}: nan masks equal = {same_mask}, bit-identical = {equal}, "
              f"tolerance 1e-9 = {close_enough}")


def comparator_rho():
    print("== Rho against the issue's two named comparators (synthetic)")
    for seed in (1, 2, 3):
        c = walk(3000, seed=seed)
        a = ta.burst_250(c)
        comparators = {
            "C22OUTLIERTIMINGPOS_100": ta.c22_outlier_timing_pos(c),
            "TS_PEAKS_20_2": ta.ts_peaks_20(c),
        }
        for name, x in comparators.items():
            both = a.notna() & x.notna()
            print(f"  seed={seed} BURST_250 vs {name}: rho={rho(a[both], x[both])}, "
                  f"n={int(both.sum())}")


def gate_b():
    print("== Gate B: future-splice sweep, real module vs the write-index mutant")
    length = 60
    real_hits = T._leaks(burst_250, length=length)
    print(f"  real module: leaked at {real_hits} of {len(T.OFFSETS)} offsets")
    mutant = T._mutant()
    close = T._walk(seed=11)
    live = not mutant(close, length=length).equals(burst_250(close, length=length))
    mutant_hits = T._leaks(mutant, length=length)
    print(f"  mutant: live={live}, leaked at {mutant_hits} of {len(T.OFFSETS)} offsets")


def cost():
    print("== Cost")
    c = walk(5000, seed=9)
    times = []
    for _ in range(5):
        t0 = time.perf_counter()
        burst_250(c)
        times.append(time.perf_counter() - t0)
    print(f"  5000 bars, default length=250: best of 5 = {min(times) * 1000:.1f} ms")


if __name__ == "__main__":
    import pandas
    import platform
    print(f"python {platform.python_version()}, pandas {pandas.__version__}, "
          f"numpy {np.__version__}")
    gate_a()
    gate_b()
    gate_c()
    gate_d()
    comparator_rho()
    cost()
