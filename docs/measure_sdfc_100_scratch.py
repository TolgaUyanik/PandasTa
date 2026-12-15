# -*- coding: utf-8 -*-
"""Exploration/measurement script for `sdfc_100` (issue #437, SDFC-100). Not a
test: run by hand (`python docs/measure_sdfc_100_scratch.py`) to produce the
numbers quoted in docs/Sdfc100Measured.md and tests/test_sdfc_100.py.
Synthetic data only -- Gate E and the real-data parts of Gate C are
owner/launcher-run (private repo).
"""
import math
import time

import numpy as np
import pandas as pd

from pandas_ta.statistics.cusum import cusum
from pandas_ta.statistics.halflife import halflife
from pandas_ta.statistics.kpss import kpss
from pandas_ta.statistics.sdfc_100 import sdfc_100, _break_range, _sdfc_core


def walk(n=1200, seed=11):
    rng = np.random.default_rng(seed)
    return pd.Series(np.round(100 * np.exp(np.cumsum(rng.normal(0, 0.015, n))), 2))


def naive_dfc(x, k, length):
    """Independent, unoptimized reference: AFML 17.4.1's formula written
    literally -- builds z and dx directly, sums once -- a different code
    path from the vectorized production implementation (`_sdfc_core`),
    which reads sum(z^2)/sum(z*dx) off cumulative suffix sums."""
    dx = np.diff(x)
    z = np.array([x[m] if (m + 2) >= k else 0.0 for m in range(length - 1)])
    sz2 = float((z * z).sum())
    if sz2 == 0:
        return np.nan
    delta_hat = float((z * dx).sum()) / sz2
    rss = float(((dx - delta_hat * z) ** 2).sum())
    if rss <= 0:
        return np.nan
    se2 = (rss / (length - 2)) / sz2
    return delta_hat / math.sqrt(se2)


def naive_sdfc(close, t, length, trim):
    c = close.to_numpy(dtype=float)[t - length + 1: t + 1]
    x = np.log(c / c[0])
    k_lo, k_hi = _break_range(length, trim)
    vals = [v for k in range(k_lo, k_hi + 1) for v in [naive_dfc(x, k, length)] if np.isfinite(v)]
    return max(vals) if vals else np.nan


def section(title):
    print(f"\n=== {title} ===")


if __name__ == "__main__":
    close = walk(1200)

    section("Gate A: brute-force reference vs vectorized module, 3 bars, length=100 trim=0.15")
    out = sdfc_100(close, length=100, trim=0.15)
    max_abs_diff = 0.0
    for t in (150, 250, 1100):
        ref = naive_sdfc(close, t, 100, 0.15)
        got = out.iloc[t]
        d = abs(ref - got)
        max_abs_diff = max(max_abs_diff, d)
        print(f"t={t} ref={ref:.10f} mod={got:.10f} abs_diff={d:.3e}")
    print("max abs diff:", max_abs_diff)

    section("Singular window: flat closes")
    flat_close = pd.Series([50.0] * 150)
    flat_out = sdfc_100(flat_close, length=100, trim=0.15)
    print("all-NaN:", flat_out.isna().all())

    section("sum(z^2) = 0 WITHOUT a globally flat window (active range pinned, rest moves)")
    x20 = np.zeros((1, 20))
    x20[0, 0:8] = [0.0, 0.02, -0.01, 0.03, -0.02, 0.01, 0.04, -0.03]  # pre-break wiggle
    x20[0, 8:19] = 0.0                                                # active range (k=10) pinned to 0
    x20[0, 19] = 0.05                                                 # moves on the very last bar
    dx20 = np.diff(x20[0])
    print("total_dx2 (expect > 0, i.e. NOT flat):", float((dx20 * dx20).sum()))
    print("DFC at k=10 (expect NaN via 0/0 -> NaN * 0 = NaN, not flatness):", _sdfc_core(x20, 10, 10))

    section("Near-exact-fit break point (hand-built x row, bypassing the module's own anchor)")
    length = 30
    x = np.zeros((1, length))
    x[0, 0:14] = 1.0
    for m in range(14, length):
        x[0, m] = x[0, m - 1] * 1.1
    core_out = _sdfc_core(x, 15, 15)
    print("DFC at the engineered break point (expect NaN if rss<=0 branch fires):", core_out)
    # direct rss check at that break point
    dx = np.diff(x[0])
    reg = x[0, :-1]
    z = np.where(np.arange(length - 1) >= 13, reg, 0.0)
    sz2 = float((z * z).sum())
    delta_hat = float((z * dx).sum()) / sz2
    rss = float(((dx - delta_hat * z) ** 2).sum())
    print("sum(z^2):", sz2, "delta_hat:", delta_hat, "rss:", rss)

    section("Scale invariance x8/x64 bit-identical, x10/x3.7 tolerance")
    base = sdfc_100(close, length=100, trim=0.15)
    for f in (8.0, 64.0):
        scaled = sdfc_100(close * f, length=100, trim=0.15)
        same = base.fillna(-999).eq(scaled.fillna(-999)).all()
        print(f"factor {f}: bit-identical={same}")
    for f in (10.0, 3.7):
        scaled = sdfc_100(close * f, length=100, trim=0.15)
        diff = (scaled - base).abs()
        print(f"factor {f}: max abs diff={diff.max():.3e}")

    section("Reachability / non-constancy on synthetic walk, n=1200")
    big_out = sdfc_100(close)
    print("count non-nan:", int(big_out.notna().sum()))
    print("nunique:", big_out.nunique())
    print("range:", big_out.min(), big_out.max())

    section("rho against HLIFE_100 / KPSS_100 / CUSUM_100 (synthetic, persistence family ask)")
    hl = halflife(close, length=100)
    kp = kpss(close, length=100)
    cs = cusum(close, length=100)
    for name, other in (("HLIFE_100", hl), ("KPSS_100", kp), ("CUSUM_100", cs)):
        m = big_out.notna() & other.notna()
        if m.sum() > 2:
            rho = big_out[m].corr(other[m], method="spearman")
            print(f"SDFC_100_15 vs {name}: n={int(m.sum())} rho={rho:.4f}")

    section("Single bad close at index 200: which bars go fully NaN")
    close350 = walk(350, seed=11)
    base350 = sdfc_100(close350)
    bad = close350.copy()
    bad[200] = -1.0
    out_bad = sdfc_100(bad)
    nan_idx = out_bad.index[out_bad.isna()]
    print("fully-NaN bar indices (bad case) beyond warmup 99:", [i for i in nan_idx if i >= 99])
    print("bars[:199] identical to base (no look-ahead poisoning):", base350.iloc[:199].equals(out_bad.iloc[:199]))
    print("bars[300:] identical to base:", base350.iloc[300:].equals(out_bad.iloc[300:]))

    section("Timing: 1200-bar frame, default length/trim")
    t0 = time.perf_counter()
    sdfc_100(close)
    t1 = time.perf_counter()
    print(f"1200 bars: {t1 - t0:.4f}s")
