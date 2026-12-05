# -*- coding: utf-8 -*-
"""Print the Gate A / C / D numbers and the issue's two named comparator
rhos for docs/BubbleenMeasured.md.

    python docs/measure_bubbleen_100.py

All frames are synthetic: this repo carries no real price data
(`data/SPY_D.csv` is gitignored), so this is NOT Gate E.
"""
import math
import time
from collections import Counter

import numpy as np
from pandas import Series

import pandas_ta as ta
from pandas_ta.statistics.bubbleen_100 import bubbleen_100

M = 6
LN_RATIO = math.log((M + 1) / (M - 1))


def walk(n=3000, sigma=0.02, seed=1):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


# ------------------------------------------------- independent loop oracle


def _bubble_swaps(vec):
    """Literal bubble sort on a copy of `vec`, counting adjacent swaps --
    the paper's own named algorithm, not merely the inversion-count formula
    (a standard fact equates the two, re-proven here by simulation rather
    than assumed)."""
    v = list(vec)
    n = len(v)
    swaps = 0
    for i in range(n):
        for j in range(n - 1 - i):
            if v[j] > v[j + 1]:
                v[j], v[j + 1] = v[j + 1], v[j]
                swaps += 1
    return swaps


def _h2(swap_counts):
    counts = Counter(swap_counts)
    total = len(swap_counts)
    sumsq = sum((cnt / total) ** 2 for cnt in counts.values())
    return -math.log(sumsq)


def loop_oracle(close, length):
    c = close.to_numpy(dtype=float)
    r = np.log(c[1:] / c[:-1])
    out = np.full(c.size, np.nan)
    for t in range(length - 1, r.size):
        window = r[t - length + 1:t + 1]
        if np.isnan(window).any():
            continue
        if window.max() == window.min():
            continue  # flat window: NaN per the issue's own override
        h2 = {}
        for d in (M, M + 1):
            num_vec = length - d + 1
            swaps = [_bubble_swaps(window[j:j + d]) for j in range(num_vec)]
            h2[d] = _h2(swaps)
        out[t + 1] = (h2[M + 1] - h2[M]) / LN_RATIO
    return out


def gate_a():
    print("== Gate A: against the module-free Python bubble-sort-loop oracle")
    for seed, n in ((1, 250), (2, 250)):
        c = walk(n, seed=seed)
        out = bubbleen_100(c).to_numpy()
        ref = loop_oracle(c, 100)
        both = ~np.isnan(out) & ~np.isnan(ref)
        diff = np.nanmax(np.abs(out[both] - ref[both])) if both.any() else float("nan")
        print(f"  seed={seed} n={n}: max|diff| vs loop = {diff:.3e}, "
              f"nan masks equal = {bool((np.isnan(out) == np.isnan(ref)).all())}, "
              f"compared={int(both.sum())}")


def gate_c():
    print("== Gate C (synthetic only; real-data counts owed)")
    c = walk(1500, seed=11)
    out = bubbleen_100(c).dropna()
    hi = LN_RATIO and (math.log(22) / LN_RATIO)
    lo = -math.log(16) / LN_RATIO
    print(f"  n=1500 default length: finite {len(out)}, "
          f"min {out.min():.4f}, max {out.max():.4f}, nunique {out.nunique()}, "
          f"theoretical bound [{lo:.4f}, {hi:.4f}]")


def gate_d():
    print("== Gate D: price rescale")
    c = walk(1500, seed=4)
    base = bubbleen_100(c)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = bubbleen_100(c * k)
        same_mask = bool(base.isna().equals(scaled.isna()))
        equal = bool(base.dropna().equals(scaled.dropna())) if same_mask else False
        print(f"  x{k}: nan masks equal = {same_mask}, values bit-identical = {equal}")
    print(f"  fires = {int(base.notna().sum())}/{len(base)}, "
          f"nunique = {int(base.dropna().nunique())}")


def comparator_rho():
    print("== Rho against the issue's two named comparators (synthetic)")
    for seed in (1, 2, 3):
        c = walk(1500, seed=seed)
        a = ta.bubbleen_100(c)
        comparators = {
            "TS_PERMENT_20_3": ta.ts_perment_20(c),
            "ENTLZ_20": ta.entlz(c),
        }
        for name, x in comparators.items():
            both = a.notna() & x.notna()
            print(f"  seed={seed} BUBBLEEN_100_6 vs {name}: "
                  f"rho={rho(a[both], x[both])}, n={int(both.sum())}")


def cost():
    print("== Cost")
    c = walk(5000, seed=9)
    times = []
    for _ in range(5):
        t0 = time.perf_counter()
        bubbleen_100(c)
        times.append(time.perf_counter() - t0)
    print(f"  5000 bars, default length=100: best of 5 = {min(times) * 1000:.1f} ms")


if __name__ == "__main__":
    import pandas
    import platform
    print(f"python {platform.python_version()}, pandas {pandas.__version__}, "
          f"numpy {np.__version__}")
    gate_a()
    gate_c()
    gate_d()
    comparator_rho()
    cost()
