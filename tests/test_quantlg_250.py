# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.quantlg_250` -- the Linton and Whang (2007) quantilogram, the
lag-1 autocorrelation of the 10%/90% quantile-hit process over a 250-return window (issue #504).
Source kind "math" (Journal of Econometrics 141(1): 250-282; hctsa's `CO_Quantilogram` description
read only, no hctsa code, no library installed in this worktree): Gate A here is an independent,
module-free Python loop written directly from the issue's own formula (`_oracle` below), not a
vectorised rewrite of the shipped code, plus two hand-built fixtures whose expected value is
derived by closed-form algebra in the test itself.

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS against the independent loop oracle over a 400-bar walk, plus two hand-built
  fixtures: a contiguous block of the K lowest/highest-share returns at the start of the window
  (closed-form, both alphas, exercises CLUSTERING -- the issue's "positive" case) and an
  alternating placement of the 25 lowest returns (closed-form, exercises ALTERNATION -- the
  issue's "negative" case), neither of which a random walk explores reliably.
* CAUSALITY by future-perturbation and a write-index mutant (the module's result shifted one bar
  early).
* GATE D (scale-free): bit-identical at x8/x64 (the close-ratio-before-log cancels an exact
  power-of-two rescale), within tolerance at x10/x3.7.
* The issue's own NaN rules: warm-up (251 closes), a flat window (all h equal -- denominator 0),
  a bad close poisoning a measured number of windows.
* Wiring: `Category`, the accessor, and the three column names.
"""
import math

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.statistics.quantlg_250 import quantlg_250, W, K_LO, K_HI, ALPHA_LO, ALPHA_HI

LO, HI, ASYM = "QUANTLG_250_10", "QUANTLG_250_90", "QUANTLG_250_ASYM"


def _close(n, seed=0):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _close_from_returns(r, start=100.0):
    """Build a close series whose consecutive log returns are exactly `r` (length m), i.e. a
    series of m + 1 closes."""
    x = np.concatenate([[0.0], np.cumsum(r)])
    return Series(start * np.exp(x))


# ------------------------------------------------------------------ Gate A


def _oracle(close):
    """Independent per-bar Python loop, straight from the issue's own formula: no module code, no
    `sliding_window_view`, no `np.sort` on a window batch."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    lo = np.full(n, np.nan)
    hi = np.full(n, np.nan)
    for t in range(W, n):
        window = c[t - W:t + 1]  # W + 1 = 251 closes
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        r = [math.log(window[i] / window[i - 1]) for i in range(1, W + 1)]  # W = 250 returns

        def quantlg(k):
            s = sorted(r)
            q = s[k - 1]
            h = [1.0 if v <= q else 0.0 for v in r]
            hbar = sum(h) / len(h)
            num = sum((h[i] - hbar) * (h[i + 1] - hbar) for i in range(len(h) - 1))
            den = sum((v - hbar) ** 2 for v in h)
            return num / den if den > 0.0 else math.nan

        lo[t] = quantlg(K_LO)
        hi[t] = quantlg(K_HI)
    idx = close.index
    return Series(lo, index=idx), Series(hi, index=idx)


def test_matches_an_independent_loop_oracle():
    close = _close(400, seed=2)
    out = quantlg_250(close)
    ref_lo, ref_hi = _oracle(close)
    for col, ref in ((LO, ref_lo), (HI, ref_hi)):
        mine = out[col]
        assert mine.isna().equals(ref.isna()), col
        m = mine.notna()
        np.testing.assert_allclose(mine[m].to_numpy(), ref[m].to_numpy(), rtol=1e-9, atol=1e-12)
    # ASYM is always exactly LO - HI, including where either is NaN
    both = out[LO].notna() & out[HI].notna()
    np.testing.assert_allclose(out[ASYM][both].to_numpy(),
                                (out[LO] - out[HI])[both].to_numpy(), rtol=1e-12)
    assert out[ASYM][~both].isna().all()


def test_hand_built_block_fixture_gives_the_same_clustered_value_at_both_alphas():
    """The window's 250 returns are already SORTED ascending (`r[i] = i - 225`), so the K lowest
    returns are exactly the first K positions of the window -- a contiguous block touching the
    OLDEST edge, at both K_LO=25 and K_HI=225. A single contiguous block of K ones touching one
    edge has exactly one 1/0 boundary pair, so the autocorrelation has the closed form
    `((K-1)*(1-hbar)**2 + (W-K-1)*hbar**2 - hbar*(1-hbar)) / (K*(1-hbar)**2 + (W-K)*hbar**2)`,
    `hbar = K/W` -- derived here independently of both the module and the oracle loop above. The
    formula is symmetric under K -> W-K, hbar -> 1-hbar, so K_LO=25 and K_HI=225 land on the SAME
    value here (not a general property of the column -- a coincidence of this one construction;
    the alternating fixture below gives LO and HI different values)."""
    def closed_form(k, w):
        hbar = k / w
        num = (k - 1) * (1 - hbar) ** 2 + (w - k - 1) * hbar ** 2 - hbar * (1 - hbar)
        den = k * (1 - hbar) ** 2 + (w - k) * hbar ** 2
        return num / den

    expected_lo = closed_form(K_LO, W)
    expected_hi = closed_form(K_HI, W)
    assert expected_lo == pytest.approx(expected_hi)  # the K <-> W-K symmetry noted above
    assert 0.9 < expected_lo < 1.0  # strongly positive: a textbook clustered case

    # Strictly increasing, so sorted order == positional order; scaled down so the cumulative sum
    # of 250 such "returns" stays well inside `exp`'s range when turned into a close series.
    r = (np.arange(W, dtype=float) - 225.0) / 10_000.0
    close = _close_from_returns(r)
    assert len(close) == W + 1
    out = quantlg_250(close)
    row = out.iloc[-1]
    assert row[LO] == pytest.approx(expected_lo)
    assert row[HI] == pytest.approx(expected_hi)
    assert row[ASYM] == pytest.approx(expected_lo - expected_hi, abs=1e-9)

    ref_lo, ref_hi = _oracle(close)
    assert row[LO] == pytest.approx(ref_lo.iloc[-1])
    assert row[HI] == pytest.approx(ref_hi.iloc[-1])


def test_hand_built_alternating_fixture_gives_a_negative_autocorrelation():
    """The 25 lowest returns (values 0..24) sit at every OTHER position among the window's first
    50 bars (0, 2, 4, ..., 48); 25 "not lowest" filler values (1000..1024) sit at the other half
    of those 50 positions; the remaining 200 bars hold even larger values (2000..2199), so
    `h_lo` ALTERNATES 1, 0, 1, 0, ... for 50 bars and then stays 0 -- the issue's own "alternate
    with other days" case, which a random walk explores only by chance. `h_lo` is derived directly
    from the construction (`r <= 24`, the block's own max), not from the module's quantile code,
    and `expected` is a plain Python sum over that `h`, independent of both the module and the
    `_oracle` sorting loop."""
    # Scaled down (order preserved, `h`'s threshold is `low.max()` itself so the comparison below
    # is unaffected) so the cumulative sum stays well inside `exp`'s range.
    scale = 100_000.0
    low = np.arange(25.0) / scale
    filler = (1000.0 + np.arange(25.0)) / scale
    tail = (2000.0 + np.arange(200.0)) / scale
    r = np.empty(W, dtype=float)
    r[0:50:2] = low
    r[1:50:2] = filler
    r[50:] = tail

    h = (r <= low.max()).astype(float)
    assert h.sum() == K_LO  # exactly the 25 lowest values, by construction
    hbar = h.mean()
    num = sum((h[t] - hbar) * (h[t + 1] - hbar) for t in range(W - 1))
    den = sum((v - hbar) ** 2 for v in h)
    expected = num / den
    assert expected < 0.0  # alternation => negative, the issue's own framing

    close = _close_from_returns(r)
    out = quantlg_250(close)
    assert out[LO].iloc[-1] == pytest.approx(expected)


# ------------------------------------------------------------- causality


def _reach(close, fn=quantlg_250, n=None):
    n = n or len(close)
    base = fn(close)
    worst = 0
    for cut in range(W + 10, n - 20, 25):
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
    src = inspect.getsource(sys.modules["pandas_ta.statistics.quantlg_250"])
    marker = '    df.name = "QUANTLG_250"'
    assert src.count(marker) == 1, "update the mutant: the module's final write moved"
    src = src.replace(marker, "    df = df.shift(-1)\n" + marker)
    ns = {"__name__": "quantlg_250_mutant"}
    exec(compile(src, "quantlg_250_mutant", "exec"), ns)
    return ns["quantlg_250"]


def test_no_look_ahead_and_the_mutant_is_caught():
    close = _close(700)
    assert _reach(close) == 0
    assert _reach(close, fn=_mutant()) >= 1


# ------------------------------------------------------------------ Gate D


@pytest.mark.parametrize("f", [8.0, 64.0])
def test_scale_free_bit_identical_at_powers_of_two(f):
    close = _close(700)
    base, scaled = quantlg_250(close), quantlg_250(close * f)
    for col in base.columns:
        assert scaled[col].isna().equals(base[col].isna()), (col, f)
        assert scaled[col].dropna().equals(base[col].dropna()), (col, f)


@pytest.mark.parametrize("f", [10.0, 3.7])
def test_scale_free_within_tolerance_otherwise(f):
    close = _close(700)
    base, scaled = quantlg_250(close), quantlg_250(close * f)
    for col in base.columns:
        assert scaled[col].isna().equals(base[col].isna()), (col, f)
        m = base[col].notna()
        np.testing.assert_allclose(scaled[col][m].to_numpy(), base[col][m].to_numpy(),
                                    rtol=1e-6, atol=1e-6)


# ------------------------------------------------------------- edge cases


def test_nan_until_window_closes():
    out = quantlg_250(_close(W + 50))
    assert out.iloc[:W].isna().all().all()
    assert out.iloc[W:].notna().all().all()


def test_flat_window_is_nan():
    close = Series([100.0] * (W + 1) + list(_close(50, seed=3).to_numpy()))
    out = quantlg_250(close)
    assert out.iloc[W].isna().all()  # every return in the window is 0 -> h all 1 -> denom 0
    assert out.iloc[-1].notna().all()  # window has since moved past the flat run


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_poisons_a_measured_number_of_windows(bad):
    close = _close(600, seed=9)
    clean_fires = quantlg_250(close)[LO].notna().sum()
    close.iloc[300] = bad
    out = quantlg_250(close)
    bad_fires = out[LO].notna().sum()
    # One bad close breaks the two returns straddling it, and every window containing EITHER
    # poisoned return is emptied -- measured, not assumed: W + 1 = 251 windows (two adjacent
    # poisoned returns span W + 1 windows, one more than a single poisoned return would).
    assert clean_fires - bad_fires == W + 1
    assert out.iloc[300:300 + W + 1].isna().all().all()


def test_too_few_closes_returns_none():
    assert quantlg_250(Series([100.0] * W)) is None  # W closes give only W - 1 returns


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _close(300, seed=11)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "quantlg_250" in ta.Category["statistics"]
    out = df.ta.quantlg_250()
    assert list(out.columns) == [LO, HI, ASYM]
    pd.testing.assert_frame_equal(out, quantlg_250(close))
