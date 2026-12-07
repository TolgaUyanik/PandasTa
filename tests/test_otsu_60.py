# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.otsu_60` -- Otsu two-level split of the last N log closes
(issue #502). Source kind "math" (Otsu 1979; feets is not installed and web access is
unavailable, so there is no library oracle -- the same situation as `mpdisc_250`, `medbrp_60`,
`hill_250`, `levcorr_250`): Gate A here is an independent, module-free Python loop written
directly from the issue's own formula (`_oracle` below), not a vectorised rewrite of the shipped
code and not a comparison against feets.

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS against the independent loop oracle, over several lengths and window positions,
  plus a hand-built exact tie (an arithmetic progression of 3 values gives B_1 == B_2 by
  symmetry, and the module must pick the smaller k).
* CAUSALITY by future-perturbation and a write-index mutant (the module's result shifted one bar
  early).
* GATE D (scale-free): bit-identical at x8/x64 (the anchor-ratio log cancels an exact
  power-of-two rescale), within tolerance at x10/x3.7.
* The issue's own NaN rules: warm-up, a flat window, a bad close poisoning exactly `length`
  windows.
* Wiring: `Category`, the accessor, and the three column names.
"""
import math

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.statistics.otsu_60 import otsu_60

N = 600
ETA2, GAP, LOW = "OTSU_ETA2_60", "OTSU_GAP_60", "OTSU_LOWSHARE_60"


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


# ------------------------------------------------------------------ Gate A


def _oracle(close, length=60):
    """Independent per-bar Python loop, straight from the issue's own formula: no module code,
    no `sliding_window_view`, no `np.sort`/`np.cumsum`."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    eta2 = np.full(n, np.nan)
    gap = np.full(n, np.nan)
    low = np.full(n, np.nan)
    for t in range(length - 1, n):
        window = c[t - length + 1:t + 1]
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        xw = sorted(math.log(v) for v in window)
        mean_all = sum(xw) / length
        var_pop = sum((v - mean_all) ** 2 for v in xw) / length
        if var_pop == 0.0:
            continue
        best_b = best_k = best_diff = None
        for k in range(1, length):
            if xw[k - 1] == xw[k]:
                continue
            lo, hi = xw[:k], xw[k:]
            mean_lo, mean_hi = sum(lo) / k, sum(hi) / (length - k)
            diff = mean_hi - mean_lo
            b = (k * (length - k) / (length * length)) * diff ** 2
            if best_b is None or b > best_b:  # strict: first (smallest) k keeps a tie
                best_b, best_k, best_diff = b, k, diff
        if best_b is None:
            continue
        sd_pop = math.sqrt(var_pop)
        eta2[t] = best_b / var_pop
        gap[t] = best_diff / sd_pop
        low[t] = best_k / length
    idx = close.index
    return Series(eta2, index=idx), Series(gap, index=idx), Series(low, index=idx)


@pytest.mark.parametrize("length", [3, 5, 10, 60])
def test_matches_an_independent_loop_oracle(length):
    close = _close(300, seed=2)
    out = otsu_60(close, length=length)
    ref_eta2, ref_gap, ref_low = _oracle(close, length=length)
    for col, ref in ((f"OTSU_ETA2_{length}", ref_eta2),
                     (f"OTSU_GAP_{length}", ref_gap),
                     (f"OTSU_LOWSHARE_{length}", ref_low)):
        mine = out[col]
        assert mine.isna().equals(ref.isna()), col
        m = mine.notna()
        np.testing.assert_allclose(mine[m].to_numpy(), ref[m].to_numpy(), rtol=1e-9, atol=1e-12)


def test_tie_break_takes_the_smallest_k():
    """For N=3 there are exactly two candidates, k=1 and k=2=N-1. An arithmetic progression of
    three values is symmetric under reflection, so B_1 == B_2 exactly -- a genuine tie, not a
    near-tie -- and the issue's rule says take the smaller k (lowshare = 1/3, not 2/3)."""
    # last 3 log closes: an arithmetic progression (ln(close) = -1, 0, 1)
    vals = [math.exp(-1.0), math.exp(0.0), math.exp(1.0)]
    close = Series([50.0] * 10 + vals)
    out = otsu_60(close, length=3)
    row = out.iloc[-1]
    assert row["OTSU_LOWSHARE_3"] == pytest.approx(1.0 / 3.0)
    # B_1 = B_2 = (1*2/9)*1.5**2 = 0.5; var_pop of (-1,0,1) = 2/3
    assert row["OTSU_ETA2_3"] == pytest.approx(0.5 / (2.0 / 3.0))
    assert row["OTSU_GAP_3"] == pytest.approx(1.5 / math.sqrt(2.0 / 3.0))


def test_gap_is_strictly_positive_and_eta2_is_bounded():
    """mean_hi > mean_lo always holds at a valid split (s_(k+1) > s_k, and both means sit on
    their own side of that boundary), and B_k* can be at most the window's own total variance."""
    out = otsu_60(_close(800, seed=7))
    assert (out[GAP].dropna() > 0.0).all()
    eta2 = out[ETA2].dropna()
    assert len(eta2) > 0
    assert (eta2 >= 0.0).all() and (eta2 <= 1.0 + 1e-9).all()


# ------------------------------------------------------------- causality


def _reach(close, fn=otsu_60, n=N):
    base = fn(close)
    worst = 0
    for cut in range(100, n - 20, 25):
        pert = close.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * 1.37
        moved = fn(pert)
        for col in base.columns:
            head_b, head_m = base[col].iloc[:cut], moved[col].iloc[:cut]
            diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The module with its result shifted one bar AHEAD: a real non-causal implementation."""
    import inspect
    import sys
    src = inspect.getsource(sys.modules["pandas_ta.statistics.otsu_60"])
    marker = '    df.name = f"OTSU_{length}"'
    assert src.count(marker) == 1, "update the mutant: the module's final write moved"
    src = src.replace(marker, "    df = df.shift(-1)\n" + marker)
    ns = {"__name__": "otsu_60_mutant"}
    exec(compile(src, "otsu_60_mutant", "exec"), ns)
    return ns["otsu_60"]


def test_no_look_ahead_and_the_mutant_is_caught():
    close = _close()
    assert _reach(close) == 0
    assert _reach(close, fn=_mutant()) >= 1


# ------------------------------------------------------------------ Gate D


@pytest.mark.parametrize("f", [8.0, 64.0])
def test_scale_free_bit_identical_at_powers_of_two(f):
    close = _close()
    base, scaled = otsu_60(close), otsu_60(close * f)
    for col in base.columns:
        assert _same(scaled[col], base[col]), (col, f)


@pytest.mark.parametrize("f", [10.0, 3.7])
def test_scale_free_within_tolerance_otherwise(f):
    close = _close()
    base, scaled = otsu_60(close), otsu_60(close * f)
    for col in base.columns:
        assert scaled[col].isna().equals(base[col].isna()), (col, f)
        m = base[col].notna()
        np.testing.assert_allclose(scaled[col][m].to_numpy(), base[col][m].to_numpy(),
                                    rtol=1e-9, atol=1e-9)


# ------------------------------------------------------------- edge cases


def test_nan_until_length_closes():
    out = otsu_60(_close(100), length=60)
    assert out.iloc[:59].isna().all().all()
    assert out.iloc[59:].notna().all().all()


def test_flat_window_is_nan():
    close = Series([100.0] * 60 + list(_close(60, seed=3).to_numpy()))
    out = otsu_60(close, length=60)
    assert out.iloc[59].isna().all()  # window = 60 identical closes
    assert out.iloc[-1].notna().all()  # window has since moved past the flat run


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_poisons_exactly_length_windows(bad, length=10):
    close = _close(200, seed=9)
    close.iloc[100] = bad
    out = otsu_60(close, length=length)
    assert out.iloc[100:100 + length].isna().all().all()
    assert out.iloc[length - 1:100].notna().all().all()
    assert out.iloc[100 + length:].notna().all().all()


def test_too_few_closes_returns_none():
    assert otsu_60(Series([100.0, 101.0]), length=60) is None


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _close(200, seed=11)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "otsu_60" in ta.Category["statistics"]
    out = df.ta.otsu_60()
    assert list(out.columns) == [ETA2, GAP, LOW]
    pd.testing.assert_frame_equal(out, otsu_60(close))
