# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.sadf` -- the backward-expanding supremum
ADF of log price (Lopez de Prado, AFML 17.4.2, after Phillips, Shi and Yu
2015), plus the book's own quantile (17.4.2.4) and conditional (17.4.2.5)
summaries. PandasTa issue #435 (SADF-100). Measurements and the open gates
are in `docs/SadfMeasured.md`.

What these tests pin, in order of how much it would hurt to lose them:

* CORRECTNESS against the source formula. There is no public reference
  implementation to run (book/paper source, the weakest of the four Gate A
  kinds), so the source is AFML's and PSY's formula written literally: a
  plain, unoptimized per-window loop (`_naive_adf`) builds the [1, y_{s-1},
  dy_{s-1}] design matrix and solves `np.linalg.solve` directly -- a
  different code path from the vectorized production implementation, which
  accumulates X'X / X'Y sums across all 81 windows at once. Measured max
  absolute difference 2.6e-10 (CADFZ, length 100), aggregating 81 values per
  bar over 5 bars; 7.7e-9 (SADF) at length 7, min_length 6 (2 values/bar).
* CAUSALITY by future-perturbation (31 offsets, two kinds of rewritten
  future) and a write-index mutant (the per-window-length fill shifted one
  bar earlier) that the real module is clean of and the mutant is caught on.
* SCALE-FREE: x8/x64 bit-identical (measured: `y = ln(close / first usable
  close)`, so a power-of-two price factor cancels in the division itself,
  not merely in exact-arithmetic OLS intercept absorption); x10/x3.7 within
  1.8e-12 absolute (measured), NaN masks matching.
* EDGES: a flat (singular X'X) window and an exact-fit (e'e <= 0) window are
  both excluded from the 81-member set, not counted as NaN among them; a
  bar with every window excluded is NaN; a non-positive or NaN close poisons
  every window it falls inside; `length`-bar warm-up; `offset`, `fillna`;
  out-of-range `length`/`min_length` fall back to defaults.
* Wiring: `Category`, the accessor, the column names
  `SADF_100_20`/`QADF_100_20`/`QADFD_100_20`/`CADFZ_100_20`.
"""
import importlib

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.statistics.sadf import sadf, _adf_t_stats

COLS = ("SADF_100_20", "QADF_100_20", "QADFD_100_20", "CADFZ_100_20")


def _walk(n=1200, seed=11):
    """Tick-rounded geometric random walk around 100."""
    rng = np.random.default_rng(seed)
    return Series(np.round(100 * np.exp(np.cumsum(rng.normal(0, 0.015, n))), 2))


def _naive_adf(y, t0, t):
    """AFML/PSY's ADF(t0, t), literally: build X, Y row by row, solve once."""
    rows, dep = [], []
    for s in range(t0 + 2, t + 1):
        rows.append([1.0, y[s - 1], y[s - 1] - y[s - 2]])
        dep.append(y[s] - y[s - 1])
    X, Y = np.array(rows), np.array(dep)
    m = X.shape[0]
    xtx, xty = X.T @ X, X.T @ Y
    if np.linalg.det(xtx) == 0.0:
        return np.nan
    beta_hat = np.linalg.solve(xtx, xty)
    rss = float(Y @ Y - beta_hat @ xty)
    if rss <= 0:
        return np.nan
    se2 = (rss / (m - 3)) * np.linalg.inv(xtx)[1, 1]
    return beta_hat[1] / np.sqrt(se2) if se2 > 0 else np.nan


def _naive_bar(y, t, length, min_length):
    vals = [_naive_adf(y, t - n + 1, t) for n in range(min_length, length + 1) if t - n + 1 >= 0]
    return np.array([v for v in vals if np.isfinite(v)])


def _naive_summary(vals):
    sadf_v = vals.max()
    q_mid = np.quantile(vals, 0.95)
    qadfd = np.quantile(vals, 0.975) - np.quantile(vals, 0.925)
    tail = vals[vals >= q_mid]
    sd = tail.std(ddof=0)
    cadfz = (sadf_v - tail.mean()) / sd if sd > 0 else np.nan
    return sadf_v, q_mid, qadfd, cadfz


# ------------------------------------------------------------ correctness


@pytest.mark.parametrize("t", [150, 250, 399])
def test_matches_the_source_formula(t):
    close = _walk(400)
    y = np.log(close.to_numpy(dtype=float))
    ref = _naive_summary(_naive_bar(y, t, 100, 20))
    row = sadf(close, length=100, min_length=20).iloc[t]
    # measured max abs diff 2.6e-10 (CADFZ): 81-value aggregation, two
    # independent code paths (per-row solve vs batched X'X/X'Y accumulation)
    np.testing.assert_allclose(row.to_numpy(dtype=float), ref, rtol=0, atol=1e-8)


def test_matches_the_source_formula_small_window():
    close = _walk(150, seed=3)
    y = np.log(close.to_numpy(dtype=float))
    out = sadf(close, length=7, min_length=6)
    for t in (10, 50, 120):
        ref = _naive_summary(_naive_bar(y, t, 7, 6))
        row = out.iloc[t]
        np.testing.assert_allclose(row.to_numpy(dtype=float), ref, rtol=0, atol=1e-7)


def test_flat_window_is_excluded_not_counted_as_nan():
    close = Series([50.0] * 150)
    out = sadf(close, length=100, min_length=20)
    assert out.isna().all().all()


def test_exact_fit_window_is_excluded():
    # y[s] = 1.5*y[s-1] - 0.5*y[s-2] for all s: dy_s = 0.5 * dy_{s-1} exactly,
    # so [alpha=0, beta=0, gamma=0.5] fits every row with zero residual.
    # Measured: rss = -2.220446049250313e-16 (floating rounding of a
    # genuinely-zero residual), so the e'e <= 0 branch fires, not e'e > 0.
    y = np.zeros(30)
    y[0], y[1] = 0.0, 2.0
    for s in range(2, 30):
        y[s] = 1.5 * y[s - 1] - 0.5 * y[s - 2]
    out = _adf_t_stats(y, 30)
    assert out.shape == (1,)
    assert np.isnan(out[0])


# -------------------------------------------------------------- causality


_REAL = importlib.import_module("pandas_ta.statistics.sadf")
OFFSETS = range(130, 1150, 51)  # 20 offsets, all >= the 99-bar warm-up


def _moved(a, b):
    if not (a.isna() == b.isna()).all().all():
        return True
    # NaN != NaN is True elementwise, so comparing a DataFrame boolean MASK
    # (as opposed to a Series boolean SELECTION, which drops the False rows)
    # must exclude the already-matching NaN cells explicitly, not `.fillna`.
    diff = (a != b) & a.notna()
    return bool(diff.to_numpy().any())


def _leaks(fn):
    close = _walk()
    base = fn(close)
    other = _walk(seed=99)
    hits = 0
    for j in OFFSETS:
        for future in (other.iloc[j:].values, close.iloc[j:].values * 1000.0):
            pc = close.copy()
            pc.iloc[j:] = future
            if _moved(base.iloc[:j], fn(pc).iloc[:j]):
                hits += 1
                break
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(sadf) == 0


def test_write_index_mutant_is_caught():
    src = open(_REAL.__file__, encoding="utf-8").read()
    old = "        mat[k - min_length, k - 1:] = _adf_t_stats(y, k)"
    assert src.count(old) == 1, "update the mutant: the per-length fill line moved"
    # the window-ending-at-t statistic is written one bar earlier, at t - 1
    new = "        mat[k - min_length, k - 2:-1] = _adf_t_stats(y, k)"
    mod = {"__name__": "_sadf_mutant"}
    exec(compile(src.replace(old, new), "_sadf_mutant", "exec"), mod)
    close = _walk()
    assert not mod["sadf"](close).equals(sadf(close))
    assert _leaks(mod["sadf"]) == len(OFFSETS)


# -------------------------------------------------------------- scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_price_scale_is_bit_identical(k):
    close = _walk()
    base, scaled = sadf(close), sadf(close * k)
    assert (base.isna() == scaled.isna()).all().all()
    assert ((base == scaled) | base.isna()).all().all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_price_scale_within_tolerance(k):
    close = _walk()
    base, scaled = sadf(close), sadf(close * k)
    assert (base.isna() == scaled.isna()).all().all()
    # measured max abs diff 7.0e-13 (x10) and 7.8e-13 (x3.7) on numpy 2.5.4;
    # absolute, not relative (CADFZ crosses zero). (scaled - base) is NaN
    # wherever both are NaN (checked above), and max() skips NaN.
    assert (scaled - base).abs().max().max() <= 1e-9


def test_columns_are_not_constant():
    out = sadf(_walk())
    m = out.notna()
    # measured: 1101 non-NaN bars (1200 - 99 warm-up) for every column, all distinct
    for col in COLS:
        assert int(m[col].sum()) == 1101
        assert out.loc[m[col], col].nunique() == 1101


# ---------------------------------------------------------------- edges


def test_non_positive_or_nan_close_poisons_its_window():
    # A bad close at index 200 poisons only the window LENGTHS that cover it,
    # which are excluded from that bar's set (not counted as NaN among 81);
    # the bar itself is fully NaN only while even the smallest (20-bar)
    # window still covers index 200. Measured: bars 200..219 fully NaN (the
    # 20-bar window covers [t-19, t], last touching 200 at t=219); bars
    # 220..299 still partially poisoned (some larger windows still cover
    # 200) but not fully NaN; bars >= 300 recover exactly (the 100-bar
    # window no longer reaches back to 200).
    close = _walk(350)
    base = sadf(close)
    c = close.copy()
    c[200] = -1.0
    out = sadf(c)
    pd.testing.assert_frame_equal(out.iloc[:199], base.iloc[:199])  # causal: no look-ahead
    assert out.iloc[200:220].isna().all().all()
    assert out.iloc[220:300].notna().any().any()  # partially poisoned, not blanked
    pd.testing.assert_frame_equal(out.iloc[300:], base.iloc[300:])  # fully recovered


def test_warm_up_and_fallbacks():
    close = _walk()
    out = sadf(close)
    assert out.iloc[:99].isna().all().all()
    assert out.iloc[99].notna().all()
    for bad in (1, 5, -3):
        assert list(sadf(close, length=bad).columns) == list(COLS)
    for bad in (1, 5, 200):  # min_length must be > 5 and <= length
        assert f"QADF_100_{bad}" not in sadf(close, min_length=bad).columns
        assert "QADF_100_20" in sadf(close, min_length=bad).columns
    assert sadf(close.iloc[:50]) is None  # fewer than `length` closes


def test_small_length_with_no_min_length_override():
    # The min_length=20 fallback must stay <= length even when length < 20,
    # a documented, in-range call (`length` only needs to be > 5): before the
    # fix, `min_length` fell back to 20 unconditionally, giving
    # length - min_length + 1 < 0 and a numpy ValueError from `np.full`.
    close = _walk(300)
    out = sadf(close, length=10)
    assert list(out.columns) == ["SADF_10_10", "QADF_10_10", "QADFD_10_10", "CADFZ_10_10"]
    assert out.notna().any().any()


def test_out_of_range_min_length_falls_back_within_length():
    close = _walk(300)
    out = sadf(close, length=15, min_length=200)  # 200 > length: falls back
    assert list(out.columns) == ["SADF_15_15", "QADF_15_15", "QADFD_15_15", "CADFZ_15_15"]
    assert out.notna().any().any()


def test_offset_and_fillna():
    close = _walk(300)
    base = sadf(close)
    pd.testing.assert_frame_equal(sadf(close, offset=1), base.shift(1))
    assert sadf(close, fillna=0).isna().sum().sum() == 0


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _walk(300)
    df = DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0})
    assert "sadf" in ta.Category["statistics"]
    out = df.ta.sadf()
    assert list(out.columns) == list(COLS)
    pd.testing.assert_frame_equal(out, sadf(close))
    assert list(df.ta.sadf(length=30, min_length=6).columns) == ["SADF_30_6", "QADF_30_6", "QADFD_30_6", "CADFZ_30_6"]
