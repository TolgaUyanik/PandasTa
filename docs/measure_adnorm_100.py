# -*- coding: utf-8 -*-
"""Print the Gate A / C / D numbers and the issue's three named comparator
rhos for docs/AdnormMeasured.md.

    python docs/measure_adnorm_100.py

`scipy` is a dev-only dependency here (never imported by the shipped
module); this script uses it as an independent Gate A oracle where it is
installed, and always runs the module-free Python-loop oracle too. All
frames are synthetic: this repo carries no real price data
(`data/SPY_D.csv` is gitignored), so this is NOT Gate E.
"""
import math
import time

import numpy as np
from pandas import Series

import pandas_ta as ta
from pandas_ta.statistics.adnorm_100 import adnorm_100


def walk(n=3000, sigma=0.02, seed=1, dist="normal"):
    rng = np.random.default_rng(seed)
    if dist == "normal":
        steps = rng.normal(0.0, sigma, n)
    elif dist == "t3":
        steps = sigma * rng.standard_t(3, n) / np.sqrt(3)
    else:
        raise ValueError(dist)
    return Series(100.0 * np.exp(np.cumsum(steps)))


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


def loop_oracle(close, length):
    """Independent per-window Python loop from the issue's own formula
    (no module code, no scipy)."""
    c = close.to_numpy(dtype=float)
    r = np.log(c[1:] / c[:-1])
    weights = [2 * i + 1 for i in range(length)]
    out = np.full(c.size, np.nan)
    for t in range(length, c.size):
        window = r[t - length:t]
        if np.isnan(window).any():
            continue
        mean = window.mean()
        sd = window.std(ddof=1)
        if sd == 0:
            continue
        z = sorted((window - mean) / sd)
        phi = [min(max(0.5 * (1.0 + math.erf(v / math.sqrt(2.0))), 1e-12), 1 - 1e-12)
               for v in z]
        s = sum(w * math.log(p) + (2 * (length - i) - 1) * math.log(1 - p)
                for i, (w, p) in enumerate(zip(weights, phi)))
        out[t] = (1 + 4 / length - 25 / length ** 2) * (-length - s / length)
    return out


def gate_a():
    print("== Gate A: against the module-free Python-loop oracle")
    for seed, n in ((1, 600), (2, 600)):
        c = walk(n, seed=seed)
        out = adnorm_100(c).to_numpy()
        ref = loop_oracle(c, 100)
        both = ~(np.isnan(out) & np.isnan(ref))
        diff = np.nanmax(np.abs(out[both] - ref[both]))
        print(f"  seed={seed} n={n}: max|diff| vs loop = {diff:.3e}, "
              f"nan masks equal = {bool((np.isnan(out) == np.isnan(ref)).all())}")

    try:
        from scipy import stats
    except ImportError:
        print("  scipy not installed -- skipping the scipy.stats.anderson cross-check")
        return
    print("== Gate A: against scipy.stats.anderson (factor-adjusted)")
    for length in (20, 100):
        c = walk(500, seed=1)
        out = adnorm_100(c, length=length).to_numpy()
        cc = c.to_numpy()
        r = np.log(cc[1:] / cc[:-1])
        small_sample = 1.0 + 4.0 / length - 25.0 / length ** 2
        worst = 0.0
        for t in range(length, cc.size):
            window = r[t - length:t]
            ref = stats.anderson(window, dist="norm").statistic * small_sample
            worst = max(worst, abs(out[t] - ref))
        print(f"  length={length}: max|diff| vs scipy*factor = {worst:.3e}")


def gate_c():
    print("== Gate C (synthetic only; real-data counts owed)")
    c = walk(1500, seed=11)
    out = adnorm_100(c).dropna()
    print(f"  n=1500 default length: finite {len(out)}, "
          f"min {out.min():.4f}, max {out.max():.4f}, "
          f"nunique {out.nunique()}")


def gate_d():
    print("== Gate D: scale-free tolerance under x10 / x3.7")
    c = walk(1500, seed=4)
    base = adnorm_100(c)
    for k in (10.0, 3.7):
        scaled = adnorm_100(c * k)
        diff = (base - scaled).abs().dropna()
        print(f"  x{k}: max|diff| = {diff.max():.3e}, "
              f"nan masks equal = {bool(base.isna().equals(scaled.isna()))}")


def comparator_rho():
    print("== Rho against the issue's three named comparators (synthetic)")
    for seed in (1, 2, 3):
        c = walk(1500, seed=seed)
        a = ta.adnorm_100(c)
        comparators = {
            "TS_KURT_60": ta.ts_kurt_60(c),
            "OSAP_RETSKEW_21": ta.osap_retskew_21(c),
            "TS_MEDSKEW_20": ta.ts_medskew_20(c),
        }
        for name, x in comparators.items():
            both = a.notna() & x.notna()
            print(f"  seed={seed} ADNORM_100 vs {name}: rho={rho(a[both], x[both])}, "
                  f"n={int(both.sum())}")


def cost():
    print("== Cost")
    c = walk(5000, seed=9)
    times = []
    for _ in range(5):
        t0 = time.perf_counter()
        adnorm_100(c)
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
