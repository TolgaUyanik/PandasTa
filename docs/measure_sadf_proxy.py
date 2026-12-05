# -*- coding: utf-8 -*-
"""Exploration/measurement script for `sadf` (issue #435, SADF-100). Not a test:
run by hand (`python docs/measure_sadf_proxy.py`) to produce the numbers quoted
in docs/SadfMeasured.md and tests/test_sadf.py. Synthetic data only -- Gate E
and the real-data parts of Gate C are owner-only (private repo).
"""
import time

import numpy as np
import pandas as pd

from pandas_ta.statistics.cusum import cusum
from pandas_ta.statistics.halflife import halflife
from pandas_ta.statistics.kpss import kpss
from pandas_ta.statistics.sadf import sadf, _adf_t_stats


def walk(n=1200, seed=11):
    rng = np.random.default_rng(seed)
    return pd.Series(np.round(100 * np.exp(np.cumsum(rng.normal(0, 0.015, n))), 2))


def naive_adf(y, t0, t):
    """Independent, unoptimized reference: literal loops building X, Y per the
    issue's formula, solved with a plain np.linalg.solve -- a different code
    path from the vectorized production implementation."""
    rows = []
    dep = []
    for s in range(t0 + 2, t + 1):
        rows.append([1.0, y[s - 1], y[s - 1] - y[s - 2]])
        dep.append(y[s] - y[s - 1])
    X = np.array(rows)
    Y = np.array(dep)
    m = X.shape[0]
    xtx = X.T @ X
    xty = X.T @ Y
    det = np.linalg.det(xtx)
    if det == 0.0:
        return np.nan
    beta_hat = np.linalg.solve(xtx, xty)
    rss = float(Y @ Y - beta_hat @ xty)
    if rss <= 0:
        return np.nan
    inv_bb = np.linalg.inv(xtx)[1, 1]
    se2 = (rss / (m - 3)) * inv_bb
    if se2 <= 0:
        return np.nan
    return beta_hat[1] / np.sqrt(se2)


def naive_bar(y, t, length, min_length):
    vals = []
    for n_val in range(min_length, length + 1):
        t0 = t - n_val + 1
        if t0 < 0:
            continue
        v = naive_adf(y, t0, t)
        if np.isfinite(v):
            vals.append(v)
    return np.array(vals)


def section(title):
    print(f"\n=== {title} ===")


if __name__ == "__main__":
    close = walk(400)
    y = np.log(close.to_numpy(dtype=float))

    section("Gate A: brute-force reference vs vectorized module, 5 bars, length=100 min_length=20")
    out = sadf(close, length=100, min_length=20)
    max_abs_diff = {"SADF": 0.0, "QADF": 0.0, "QADFD": 0.0, "CADFZ": 0.0}
    for t in (150, 200, 250, 300, 399):
        ref_vals = naive_bar(y, t, 100, 20)
        ref_sadf = ref_vals.max()
        ref_qadf = np.quantile(ref_vals, 0.95)
        ref_qadfd = np.quantile(ref_vals, 0.975) - np.quantile(ref_vals, 0.925)
        tail = ref_vals[ref_vals >= ref_qadf]
        ref_cadfz = (ref_sadf - tail.mean()) / tail.std(ddof=0) if tail.std(ddof=0) > 0 else np.nan
        row = out.iloc[t]
        print(f"t={t} n_values={len(ref_vals)} SADF ref={ref_sadf:.6f} mod={row['SADF_100_20']:.6f} "
              f"QADF ref={ref_qadf:.6f} mod={row['QADF_100_20']:.6f} "
              f"QADFD ref={ref_qadfd:.6f} mod={row['QADFD_100_20']:.6f} "
              f"CADFZ ref={ref_cadfz:.6f} mod={row['CADFZ_100_20']:.6f}")
        max_abs_diff["SADF"] = max(max_abs_diff["SADF"], abs(ref_sadf - row["SADF_100_20"]))
        max_abs_diff["QADF"] = max(max_abs_diff["QADF"], abs(ref_qadf - row["QADF_100_20"]))
        max_abs_diff["QADFD"] = max(max_abs_diff["QADFD"], abs(ref_qadfd - row["QADFD_100_20"]))
        if np.isfinite(ref_cadfz):
            max_abs_diff["CADFZ"] = max(max_abs_diff["CADFZ"], abs(ref_cadfz - row["CADFZ_100_20"]))
    print("max abs diff:", max_abs_diff)

    section("Gate A: small length/min_length (6..7), 3 bars")
    small_out = sadf(close, length=7, min_length=6)
    small_max_diff = 0.0
    for t in (10, 50, 120):
        ref_vals = naive_bar(y, t, 7, 6)
        row = small_out.iloc[t]
        diff = abs(ref_vals.max() - row["SADF_7_6"]) if len(ref_vals) else np.nan
        small_max_diff = max(small_max_diff, diff)
        print(f"t={t} n_values={len(ref_vals)} ref_sadf={ref_vals.max() if len(ref_vals) else np.nan} "
              f"mod_sadf={row['SADF_7_6']} abs_diff={diff:.3e}")
    print("small-window max abs diff:", small_max_diff)

    section("Singular window: flat closes")
    flat_close = pd.Series([50.0] * 150)
    flat_out = sadf(flat_close, length=100, min_length=20)
    print("all-NaN:", flat_out.isna().all().all())

    section("Perfect-fit window (beta=0 exact recurrence, RSS should be 0)")
    yy = np.zeros(30)
    yy[0], yy[1] = 0.0, 2.0
    for s in range(2, 30):
        yy[s] = 1.5 * yy[s - 1] - 0.5 * yy[s - 2]
    adf_vals = _adf_t_stats(yy, 30)
    print("adf at full window (expect NaN if rss<=0 branch fires):", adf_vals)
    # direct rss check
    win = yy
    d = np.diff(win)
    dep = d[1:]
    x1 = win[1:-1]
    x2 = d[:-1]
    X = np.column_stack([np.ones_like(x1), x1, x2])
    beta_hat = np.linalg.lstsq(X, dep, rcond=None)[0]
    rss = float(dep @ dep - beta_hat @ (X.T @ dep))
    print("beta_hat:", beta_hat, "rss:", rss)

    section("Scale invariance x8/x64 bit-identical, x10/x3.7 tolerance")
    base = sadf(close, length=100, min_length=20)
    for f in (8.0, 64.0):
        scaled = sadf(close * f, length=100, min_length=20)
        same = base.fillna(-999).eq(scaled.fillna(-999)).all().all()
        print(f"factor {f}: bit-identical={same}")
    for f in (10.0, 3.7):
        scaled = sadf(close * f, length=100, min_length=20)
        diffs = (scaled - base).abs()
        print(f"factor {f}: max abs diff per column:\n{diffs.max()}")

    section("Reachability / non-constancy on synthetic walk, n=1200")
    big = walk(1200, seed=11)
    big_out = sadf(big)
    print("counts non-nan:\n", big_out.notna().sum())
    print("nunique:\n", big_out.nunique())
    print("ranges:\n", big_out.agg(["min", "max"]))

    section("rho against HLIFE_100 / KPSS_100 / CUSUM_100 (synthetic, persistence family ask)")
    hl = halflife(big, length=100)
    kp = kpss(big, length=100)
    cs = cusum(big, length=100)
    for col in big_out.columns:
        s = big_out[col]
        for name, other in (("HLIFE_100", hl), ("KPSS_100", kp), ("CUSUM_100", cs)):
            m = s.notna() & other.notna()
            if m.sum() > 2:
                rho = s[m].corr(other[m], method="spearman")
                print(f"{col} vs {name}: n={int(m.sum())} rho={rho:.4f}")

    section("Single bad close at index 200: which bars go fully NaN")
    close300 = walk(300, seed=11)
    base300 = sadf(close300)
    bad = close300.copy()
    bad[200] = -1.0
    out_bad = sadf(bad)
    diffmask = out_bad.isna().all(axis=1) & ~base300.isna().all(axis=1)
    nan_idx = out_bad.index[out_bad.isna().all(axis=1)]
    print("fully-NaN bar indices (bad case) beyond warmup 99:", [i for i in nan_idx if i >= 99])
    print("base fully-NaN beyond warmup:", [i for i in base300.index[base300.isna().all(axis=1)] if i >= 99])
    same_before_200 = base300.iloc[:199].equals(out_bad.iloc[:199])
    print("bars[:199] identical to base (no look-ahead poisoning):", same_before_200)
    same_after = base300.iloc[300:].equals(out_bad.iloc[300:]) if len(base300) > 300 else None
    print("bars[300:] identical to base:", same_after, "len=", len(base300))

    section("Timing: 1200-bar frame, default length/min_length")
    t0 = time.perf_counter()
    sadf(big)
    t1 = time.perf_counter()
    print(f"1200 bars: {t1 - t0:.4f}s")
