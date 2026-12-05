# -*- coding: utf-8 -*-
"""Print the Gate A / C / D numbers and the issue's three named comparator
rhos for docs/AttenMeasured.md.

    python docs/measure_atten_100.py

All frames are synthetic: this repo carries no real price data
(`data/SPY_D.csv` is gitignored), so this is NOT Gate E.
"""
import math
import time
from collections import Counter

import numpy as np
from pandas import Series

import pandas_ta as ta
from pandas_ta.statistics.atten_100 import atten_100


def walk(n=3000, sigma=0.02, seed=1):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


# ------------------------------------------------- independent loop oracle


def _loop_runs(y):
    n = len(y)
    runs = []
    i = 0
    while i < n:
        j = i
        while j + 1 < n and y[j + 1] == y[i]:
            j += 1
        runs.append((i, j))
        i = j + 1
    return runs


def _loop_extrema(y):
    n = len(y)
    out = []
    for a, b in _loop_runs(y):
        if a > 0 and b < n - 1 and y[a - 1] < y[a] and y[b + 1] < y[b]:
            out.append(a + (b - a) // 2)
    return out


def _gaps_consecutive(p):
    return [p[k + 1] - p[k] for k in range(len(p) - 1)]


def _gaps_to_next(a_pos, b_pos):
    gaps = []
    for a in a_pos:
        later = [b for b in b_pos if b > a]
        if later:
            gaps.append(min(later) - a)
    return gaps


def _entropy(gaps):
    if not gaps:
        return float("nan")
    counts = Counter(gaps)
    total = len(gaps)
    h = 0.0
    for cnt in counts.values():
        p = cnt / total
        h -= p * math.log(p)
    return h


def _loop_atten_of_window(y):
    maxima = _loop_extrema(y)
    minima = _loop_extrema([-v for v in y])
    hs = [
        _entropy(_gaps_consecutive(maxima)),
        _entropy(_gaps_consecutive(minima)),
        _entropy(_gaps_to_next(maxima, minima)),
        _entropy(_gaps_to_next(minima, maxima)),
    ]
    if any(math.isnan(h) for h in hs):
        return float("nan")
    return sum(hs) / 4.0


def loop_oracle(close, length):
    c = close.to_numpy(dtype=float)
    y = np.log(c)
    out = np.full(c.size, np.nan)
    for t in range(length - 1, c.size):
        window = y[t - length + 1:t + 1]
        if np.isnan(window).any():
            continue
        out[t] = _loop_atten_of_window(list(window))
    return out


def gate_a():
    print("== Gate A: against the module-free Python-loop oracle")
    for seed, n in ((1, 400), (2, 400)):
        c = walk(n, seed=seed)
        out = atten_100(c).to_numpy()
        ref = loop_oracle(c, 100)
        both = ~np.isnan(out) & ~np.isnan(ref)
        diff = np.nanmax(np.abs(out[both] - ref[both]))
        print(f"  seed={seed} n={n}: max|diff| vs loop = {diff:.3e}, "
              f"nan masks equal = {bool((np.isnan(out) == np.isnan(ref)).all())}")


def gate_c():
    print("== Gate C (synthetic only; real-data counts owed)")
    c = walk(1500, seed=11)
    out = atten_100(c).dropna()
    hist = out.round(4).value_counts().head(5).to_dict()
    print(f"  n=1500 default length: finite {len(out)}, "
          f"min {out.min():.4f}, max {out.max():.4f}, "
          f"nunique {out.nunique()}, bound ln(99)={math.log(99):.4f}")
    print(f"  top-5 value counts (rounded): {hist}")


def gate_d():
    print("== Gate D: bit-identical under a price rescale")
    c = walk(1500, seed=4)
    base = atten_100(c)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = atten_100(c * k)
        same_mask = bool(base.isna().equals(scaled.isna()))
        equal = bool(base.dropna().equals(scaled.dropna())) if same_mask else False
        print(f"  x{k}: nan masks equal = {same_mask}, values bit-identical = {equal}")


def comparator_rho():
    print("== Rho against the issue's three named comparators (synthetic)")
    for seed in (1, 2, 3):
        c = walk(1500, seed=seed)
        a = ta.atten_100(c)
        comparators = {
            "TFZEROCROSS_20": ta.tf_zero_cross_20(c),
            "TS_PEAKS_20_2": ta.ts_peaks_20(c),
            "ENTLZ_20": ta.entlz(c),
        }
        for name, x in comparators.items():
            both = a.notna() & x.notna()
            print(f"  seed={seed} ATTEN_100 vs {name}: rho={rho(a[both], x[both])}, "
                  f"n={int(both.sum())}")


def cost():
    print("== Cost")
    c = walk(5000, seed=9)
    times = []
    for _ in range(5):
        t0 = time.perf_counter()
        atten_100(c)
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
