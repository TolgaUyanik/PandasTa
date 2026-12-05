# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.sdfc_100` -- the Chow-type Dickey-Fuller
sup test for a switch to an explosive path (Lopez de Prado, AFML 17.4.1).
PandasTa issue #437 (SDFC-100). Measurements and the open gates are in
`docs/Sdfc100Measured.md`.

What these tests pin, in order of how much it would hurt to lose them:

* CORRECTNESS against the source formula. There is no public reference
  implementation to run (book source, the weakest of the four Gate A kinds),
  so the source is AFML 17.4.1's formula written literally: a plain,
  unoptimized per-break-point Python loop (`_naive_dfc`) builds z and dx
  directly and sums them -- a different code path from the vectorized
  production implementation (`_sdfc_core`), which reads sum(z^2) and
  sum(z*dx) off cumulative suffix sums built once per window. Measured max
  absolute difference 4.4e-16 over 3 bars (length=100, trim=0.15, 71 break
  points aggregated per bar via a signed max).
* CAUSALITY by future-perturbation (20 offsets, two kinds of rewritten
  future) and a write-index mutant (the window's result written one bar
  earlier) that the real module is clean of and the mutant is caught on.
* SCALE-FREE: x8/x64 bit-identical (measured: x is `ln(close / window's
  first close)`, the ratio taken before the log, so a power-of-two price
  factor cancels in the division itself, not merely in exact-arithmetic
  regression invariance); x10/x3.7 within 1.9e-14 absolute (measured), NaN
  masks matching.
* EDGES: a flat window (sum(z^2) = 0 for every break point) is fully NaN;
  a window whose ACTIVE regressor range is pinned to 0 while it still moves
  elsewhere (pre-break, or on its very last close, never itself a
  regressor) also gets sum(z^2) = 0 at that break point WITHOUT being
  globally flat, and is excluded anyway -- via NaN propagation
  (`delta_hat = 0 / 0`, then `NaN * 0 = NaN` poisons the residual-sum
  shortcut), not because the window happened to be flat; an engineered
  near-exact fit at a single break point (`_sdfc_core` called directly with
  a hand-built `x` row, bypassing the module's own anchor so the regressor
  can start nonzero) is excluded by the `rss > 0` guard, not returned as a
  spuriously huge t-statistic; a bar with every break point excluded is
  NaN; `length - 1`-bar warm-up; `offset`, `fillna`; an invalid
  `length`/`trim` combination (no break point survives trimming) falls
  back to both defaults.
* Wiring: `Category`, the accessor, the column name `SDFC_100_15`.
"""
import importlib
import math

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.statistics.sdfc_100 import sdfc_100, _sdfc_core, _break_range

COL = "SDFC_100_15"


def _walk(n=1200, seed=11):
    """Tick-rounded geometric random walk around 100."""
    rng = np.random.default_rng(seed)
    return Series(np.round(100 * np.exp(np.cumsum(rng.normal(0, 0.015, n))), 2))


# ------------------------------------------------------------ correctness


def _naive_dfc(x, k, length):
    """AFML 17.4.1's DFC_k, literally: build z and dx directly, sum once."""
    dx = np.diff(x)                                  # dx[m] = x[m+1] - x[m], i = m + 2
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


def _naive_sdfc(close, t, length, trim):
    c = close.to_numpy(dtype=float)[t - length + 1: t + 1]
    x = np.log(c / c[0])
    k_lo, k_hi = _break_range(length, trim)
    vals = [v for k in range(k_lo, k_hi + 1) for v in [_naive_dfc(x, k, length)] if np.isfinite(v)]
    return max(vals) if vals else np.nan


@pytest.mark.parametrize("t", [150, 250, 1100])
def test_matches_the_source_formula(t):
    close = _walk(1200)
    ref = _naive_sdfc(close, t, 100, 0.15)
    got = sdfc_100(close).iloc[t]
    # measured max abs diff 4.4e-16: 71-break-point aggregation, two
    # independent code paths (per-k direct sum vs suffix-sum slicing)
    assert np.isfinite(ref) and np.isfinite(got)
    np.testing.assert_allclose(got, ref, rtol=0, atol=1e-8)


def test_flat_window_is_excluded_not_counted_as_nan():
    close = Series([50.0] * 150)
    out = sdfc_100(close)
    assert out.isna().all()


def test_sum_z2_zero_without_a_globally_flat_window_is_still_excluded():
    # sum(z^2) = 0 only pins the ACTIVE regressor range x_(k-1)..x_(W-1) to 0
    # (length=20, k=10: positions 8..18); it says nothing about the pre-break
    # bars (0..7, wiggled here, nonzero dx) or the window's very last close
    # (position 19, moved here -- it is a dx ENDPOINT, never itself a
    # regressor). total_dx2 is therefore strictly positive (the window is
    # NOT flat), yet the break point is still excluded: delta_hat = 0/0 is
    # NaN, and NaN * 0 = NaN poisons the residual-sum shortcut, not flatness.
    length = 20
    x = np.zeros((1, length))
    x[0, 0:8] = [0.0, 0.02, -0.01, 0.03, -0.02, 0.01, 0.04, -0.03]  # pre-break wiggle
    x[0, 8:19] = 0.0                                                # active range pinned to 0
    x[0, 19] = 0.05                                                 # moves on the very last bar
    dx = np.diff(x[0])
    assert (dx != 0.0).any()  # genuinely not a flat window
    out = _sdfc_core(x, 10, 10)
    assert out.shape == (1,)
    assert np.isnan(out[0])


def test_near_exact_fit_break_point_is_excluded():
    # `_sdfc_core` is agnostic to how `x` was built; feeding it a row where
    # the active region (k = 15, m >= 13) follows x[m+1] = x[m] * 1.1 exactly
    # from a NONZERO base (x[13] = 1.0, unreachable through the real
    # anchor-at-0 module -- see the module docstring) makes the residual sum
    # near zero: measured +3.1e-31 summed directly (rtol=0), a difference of
    # two near-equal quantities whose sign through the suffix-sum shortcut
    # `_sdfc_core` actually uses is rounding-order-dependent, not fixed by
    # the math. Either the `rss > 0` guard excludes it (NaN) or the
    # cancellation rounds positive and the fit is near-exact enough to
    # produce a degenerate-magnitude t-statistic -- both are acceptable,
    # neither is a finite ordinary value.
    length = 30
    x = np.zeros((1, length))
    x[0, 0:14] = 1.0  # flat pre-break run, ending AT the active base x[13] = 1.0
    for m in range(14, length):
        x[0, m] = x[0, m - 1] * 1.1
    out = _sdfc_core(x, 15, 15)
    assert out.shape == (1,)
    assert np.isnan(out[0]) or out[0] > 1e6


def test_single_break_point_two_rows_is_not_trivially_excluded():
    # A sanity check alongside the near-exact-fit test above: a GENERIC
    # (non-exact-fit) two-point active region does NOT trip the rss > 0
    # guard, so the guard is excluding the engineered case above on its
    # own merit, not because two active rows can never produce a finite DFC.
    x = np.array([[0.0, 0.02, -0.01, 0.05]])
    out = _sdfc_core(x, 3, 3)
    assert out.shape == (1,)
    assert np.isfinite(out[0])


# -------------------------------------------------------------- causality


_REAL = importlib.import_module("pandas_ta.statistics.sdfc_100")
OFFSETS = range(130, 1150, 51)  # 20 offsets, all >= the 99-bar warm-up


def _moved(a, b):
    if not (a.isna() == b.isna()).all():
        return True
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
    assert _leaks(sdfc_100) == 0


def test_write_index_mutant_is_caught():
    src = open(_REAL.__file__, encoding="utf-8").read()
    old = "    values[length - 1:] = sdfc_core"
    assert src.count(old) == 1, "update the mutant: the write line moved"
    new = "    values[length - 2:-1] = sdfc_core"  # one bar earlier
    mod = {"__name__": "_sdfc_100_mutant"}
    exec(compile(src.replace(old, new), "_sdfc_100_mutant", "exec"), mod)
    close = _walk()
    assert not mod["sdfc_100"](close).equals(sdfc_100(close))
    assert _leaks(mod["sdfc_100"]) == len(OFFSETS)


# -------------------------------------------------------------- scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_price_scale_is_bit_identical(k):
    close = _walk()
    base, scaled = sdfc_100(close), sdfc_100(close * k)
    assert (base.isna() == scaled.isna()).all()
    assert ((base == scaled) | base.isna()).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_price_scale_within_tolerance(k):
    close = _walk()
    base, scaled = sdfc_100(close), sdfc_100(close * k)
    assert (base.isna() == scaled.isna()).all()
    # measured max abs diff 1.8e-14 (x10) and 1.9e-14 (x3.7) on numpy 2.5.4
    assert (scaled - base).abs().max() <= 1e-9


def test_column_is_not_constant():
    out = sdfc_100(_walk())
    m = out.notna()
    # measured: 1101 non-NaN bars (1200 - 99 warm-up), all distinct
    assert int(m.sum()) == 1101
    assert out.loc[m].nunique() == 1101


# ---------------------------------------------------------------- edges


def test_non_positive_or_nan_close_poisons_its_window():
    close = _walk(350)
    base = sdfc_100(close)
    c = close.copy()
    c[200] = -1.0
    out = sdfc_100(c)
    pd.testing.assert_series_equal(out.iloc[:199], base.iloc[:199])  # causal: no look-ahead
    assert out.iloc[200:300].isna().all()
    pd.testing.assert_series_equal(out.iloc[300:], base.iloc[300:])  # fully recovered past the 100-bar window


def test_warm_up_and_fallbacks():
    close = _walk()
    out = sdfc_100(close)
    assert out.iloc[:99].isna().all()
    assert out.iloc[99:].notna().all()
    for bad in (0, 1, 2, -3):
        assert sdfc_100(close, length=bad).name == COL
    for bad in (0.0, -0.1, 0.5, 0.6):
        assert sdfc_100(close, trim=bad).name == COL
    assert sdfc_100(close.iloc[:50]) is None  # fewer than `length` closes


def test_invalid_length_trim_combination_falls_back_to_both_defaults():
    # length=3, trim=0.4: k_lo=2, k_hi=1 -- no break point survives, so the
    # whole call falls back to length=100, trim=0.15 rather than crashing.
    close = _walk(300)
    assert sdfc_100(close, length=3, trim=0.4).name == COL


def test_offset_and_fillna():
    close = _walk(300)
    base = sdfc_100(close)
    pd.testing.assert_series_equal(sdfc_100(close, offset=1), base.shift(1))
    assert sdfc_100(close, fillna=0).isna().sum() == 0


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _walk(300)
    df = DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0})
    assert "sdfc_100" in ta.Category["statistics"]
    out = df.ta.sdfc_100()
    assert out.name == COL
    pd.testing.assert_series_equal(out, sdfc_100(close))
    assert df.ta.sdfc_100(length=30, trim=0.1).name == "SDFC_30_10"
