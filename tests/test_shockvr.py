# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volatility.shockvr` -- Kaufman's price-shock ratio
(issue #446, SHOCKVR-60): today's true range over a plain-mean average true
range measured `lag` bars earlier. Source: Perry Kaufman, *Trading Systems
and Methods* (5th ed., Wiley 2013), ch. 14. Measurements are in
docs/ShockvrMeasured.md.

What these pin, in order of how much it would hurt to lose:

* CORRECTNESS against an independent per-window loop built straight from the
  issue's own formula (plain python loop over TR, not the module's
  `.rolling`/`.shift`), plus a hand-derived fixture whose ratio is known
  before the module ever ran.
* CAUSALITY by future-splice: bars before a perturbation point J stay
  bit-identical whether or not the frame's tail is an unrelated series, at
  every swept J, and a mutant (one bar of look-ahead spliced into the final
  ratio) is proved live and caught at every J.
* SCALE-FREE: TR is a difference of two same-sign-scaled max/min picks, so it
  scales exactly under an exactly-representable price rescale (x8/x64,
  bit-identical) and within a tight tolerance under the non-power-of-two
  x10/x3.7.
* The zero-denominator rule (a lagged ATR of exactly 0 reads 0, not NaN or
  inf -- the book's own program) and that a NaN inside either window reads
  NaN, never 0.
* Reachability (a non-constant, non-negative output on a random synthetic
  frame) and the wiring (`Category`, the accessor, warm-up, column name).
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta

_REAL = importlib.import_module("pandas_ta.volatility.shockvr")
shockvr = _REAL.shockvr


# ---------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------
def _walk(n=1200, seed=11, start=100.0, sigma=0.012):
    rng = np.random.default_rng(seed)
    c = start * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    spread = c * np.abs(rng.normal(0.0, 0.006, n))
    h = c + spread
    l = c - spread
    return Series(h), Series(l), Series(c)


# ---------------------------------------------------------------------
# Gate A -- correctness
# ---------------------------------------------------------------------
def _oracle(h, l, c, length, lag):
    """Independent loop, straight from the issue's own formula: plain python
    over TR, then a hand-rolled window mean -- never the module's
    `.rolling`/`.shift`."""
    hv, lv, cv = h.to_numpy(float), l.to_numpy(float), c.to_numpy(float)
    n = len(hv)
    tr = np.full(n, np.nan)
    for t in range(1, n):
        tr[t] = max(hv[t], cv[t - 1]) - min(lv[t], cv[t - 1])
    out = np.full(n, np.nan)
    for t in range(n):
        s = t - lag
        if s - length + 1 < 0 or s < 0:
            continue
        window = tr[s - length + 1: s + 1]
        if np.isnan(window).any() or np.isnan(tr[t]):
            continue
        denom = window.mean()
        out[t] = 0.0 if denom == 0 else tr[t] / denom
    return out


def test_matches_an_independent_loop():
    h, l, c = _walk(n=300, seed=7)
    out = shockvr(h, l, c, length=20, lag=10)
    ref = _oracle(h, l, c, 20, 10)
    assert (np.isnan(ref) == out.isna().values).all()
    m = ~np.isnan(ref)
    np.testing.assert_allclose(out.values[m], ref[m], rtol=1e-12, atol=1e-12)


def test_hand_derived_value():
    """length=2, lag=1: TR is a known constant 2 for bars 1..4 (flat
    high=11/low=9/close=10), then a known 12 from bar 5 onward (high jumps
    to 21). TR series (0-indexed): [nan,2,2,2,2,12,12,12]. ATR(2) at s=5 is
    mean(TR[4],TR[5]) = mean(2,12) = 7; SHOCKVR at t=6 (lag=1 -> s=5) is
    TR[6]/7 = 12/7."""
    high = Series([11.0] * 5 + [21.0] * 3)
    low = Series([9.0] * 5 + [9.0] * 3)
    close = Series([10.0] * 5 + [20.0] * 3)
    out = shockvr(high, low, close, length=2, lag=1)
    assert out.iloc[6] == pytest.approx(12.0 / 7.0, abs=1e-9)


def test_zero_lagged_average_reads_zero_not_inf_or_nan():
    """A perfectly flat high/low/close gives TR == 0 everywhere, so the
    lagged average is exactly 0 and the book's program sets the ratio to 0
    (today's TR is also 0 here, so 0/0 -> 0 by the same rule, not NaN)."""
    high = Series([10.0] * 80)
    low = Series([10.0] * 80)
    close = Series([10.0] * 80)
    out = shockvr(high, low, close, length=5, lag=3)
    fired = out.dropna()
    assert len(fired) > 0
    assert (fired == 0.0).all()


def test_nan_input_inside_the_window_gives_nan_not_zero():
    """close[40] = NaN poisons TR_41 only (TR_t reads close_{t-1}); TR_40
    reads close_39, untouched."""
    h, l, c = _walk(n=150, seed=2)
    c.iloc[40] = np.nan
    out = shockvr(h, l, c, length=10, lag=5)
    assert out.iloc[41:].isna().iloc[0]  # TR_41 itself is NaN
    assert not pd.isna(out.iloc[40])     # TR_40 is unaffected
    # the lagged denominator window (s = t - lag) is poisoned for every t
    # whose window s-length+1..s includes s=41
    poisoned_t = [t for t in range(len(h)) if (t - 5 - 10 + 1) <= 41 <= (t - 5)]
    assert out.iloc[poisoned_t].isna().all()


def test_nan_in_high_alone_gives_nan_not_a_silent_fallback():
    """`DataFrame.max(axis=1)` skips NaN by default: with `low`/`close`
    untouched, a bare `max(high_t, close_{t-1})` on a NaN `high_t` would
    silently fall back to `close_{t-1}` and produce a wrong, finite TR
    instead of NaN. The module must guard this explicitly, not rely on
    `prev_close.isna()` alone."""
    h, l, c = _walk(n=150, seed=3)
    h.iloc[60] = np.nan
    out = shockvr(h, l, c, length=10, lag=5)
    assert pd.isna(out.iloc[60])
    poisoned_t = [t for t in range(len(h)) if (t - 5 - 10 + 1) <= 60 <= (t - 5)]
    assert out.iloc[poisoned_t].isna().all()


def test_nan_in_low_alone_gives_nan_not_a_silent_fallback():
    """Same gap as the `high`-alone case, on the `min(low_t, close_{t-1})`
    side."""
    h, l, c = _walk(n=150, seed=3)
    l.iloc[60] = np.nan
    out = shockvr(h, l, c, length=10, lag=5)
    assert pd.isna(out.iloc[60])
    poisoned_t = [t for t in range(len(h)) if (t - 5 - 10 + 1) <= 60 <= (t - 5)]
    assert out.iloc[poisoned_t].isna().all()


def test_nan_tr_wins_over_a_coincident_zero_denominator():
    """The two final `.mask()` calls must run in the order zero-denominator
    then NaN-TR, else a bar whose own TR is NaN *and* whose lagged ATR
    window is all-zero would be wrongly stamped 0.0 instead of NaN. Built
    by hand: a flat (TR == 0) stretch old enough to be the lagged ATR
    window at bar 10 (length=2, lag=5 -> window is TR_4..TR_5), with
    close[9] = NaN so TR_10 itself is undefined."""
    high = Series([10.0] * 20)
    low = Series([10.0] * 20)
    close = Series([10.0] * 20)
    close.iloc[9] = np.nan
    out = shockvr(high, low, close, length=2, lag=5)
    assert pd.isna(out.iloc[10])


def test_short_input_returns_none():
    h, l, c = _walk(n=20, seed=1)
    assert shockvr(h, l, c, length=60, lag=30) is None


# ---------------------------------------------------------------------
# Gate B -- causality
# ---------------------------------------------------------------------
def _load_mutant():
    old = "    result = result.mask(tr.isna(), np.nan)     # today's TR undefined -> NaN, never 0"
    new = old + "\n    result = result.shift(-1)"
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_shockvr_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


OFFSETS = range(150, 1100, 40)  # past the 91-bar default warm-up


def _leaks(fn, base_h, base_l, base_c, other_h, other_l, other_c):
    base = fn(base_h, base_l, base_c)
    hits = 0
    for j in OFFSETS:
        sh, sl, sc = base_h.copy(), base_l.copy(), base_c.copy()
        sh.iloc[j:] = other_h.iloc[j:].to_numpy()
        sl.iloc[j:] = other_l.iloc[j:].to_numpy()
        sc.iloc[j:] = other_c.iloc[j:].to_numpy()
        out = fn(sh, sl, sc)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    ah, al, ac = _walk(1200, seed=1)
    bh, bl, bc = _walk(1200, seed=2)
    assert _leaks(shockvr, ah, al, ac, bh, bl, bc) == 0


def test_lookahead_mutant_is_caught():
    mod = _load_mutant()
    ah, al, ac = _walk(1200, seed=1)
    bh, bl, bc = _walk(1200, seed=2)
    real_out = shockvr(ah, al, ac)
    mut_out = mod.shockvr(ah, al, ac)
    assert not mut_out.equals(real_out)  # live

    hits = _leaks(mod.shockvr, ah, al, ac, bh, bl, bc)
    assert hits == len(OFFSETS), f"mutant caught at only {hits} of {len(OFFSETS)} J"


# ---------------------------------------------------------------------
# Gate D -- scale-free
# ---------------------------------------------------------------------
@pytest.mark.parametrize("k", [8.0, 64.0])
def test_price_scale_is_bit_identical(k):
    """TR is `max(h,c_prev) - min(l,c_prev)`: scaling h, l and close by an
    exact power-of-two k scales every operand of the max/min picks by that
    same exact factor (no rounding), so TR' = k*TR exactly; the rolling mean
    of TR terms then scales by the same exact k, and the final division of
    two operands both scaled by the same exact k returns a bit-identical
    quotient. Measured (docs/measure_shockvr_cpu.py): max absolute
    difference 0.0 on every co-finite cell, for both x8 and x64."""
    h, l, c = _walk(seed=4)
    base = shockvr(h, l, c)
    scaled = shockvr(h * k, l * k, c * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m].to_numpy() == scaled[m].to_numpy()).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_scale_stays_within_a_tiny_tolerance(k):
    """At a non-power-of-two rescale the max/min picks and the division are
    no longer exact bit-for-bit, so this stays a tiny-tolerance claim --
    measured (docs/measure_shockvr_cpu.py): max absolute difference far
    below 1e-9 for both x10 and x3.7."""
    h, l, c = _walk(seed=4)
    base = shockvr(h, l, c)
    scaled = shockvr(h * k, l * k, c * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    np.testing.assert_allclose(base[m].to_numpy(), scaled[m].to_numpy(), rtol=1e-9, atol=1e-9)


# ---------------------------------------------------------------------
# Gate C -- reachability
# ---------------------------------------------------------------------
def test_fires_and_is_not_constant():
    h, l, c = _walk(n=1200, seed=4)
    out = shockvr(h, l, c)
    fired = out.dropna()
    assert 0 < len(fired) < len(out)
    assert fired.nunique() > 1
    assert np.isfinite(fired.to_numpy()).all()
    assert (fired >= 0).all()


# ---------------------------------------------------------------------
# wiring
# ---------------------------------------------------------------------
def test_default_params_in_name():
    h, l, c = _walk(n=1200, seed=5)
    out = shockvr(h, l, c)
    assert out.name == "SHOCKVR_60_30"


def test_custom_params_in_name():
    h, l, c = _walk(n=300, seed=5)
    out = shockvr(h, l, c, length=20, lag=10)
    assert out.name == "SHOCKVR_20_10"


def test_warmup_is_length_plus_lag_plus_one_bars():
    h, l, c = _walk(n=1200, seed=2)
    out = shockvr(h, l, c, length=60, lag=30)
    assert out.iloc[:90].isna().all()
    assert out.iloc[90:].notna().all()


def test_offset_shifts_the_series():
    h, l, c = _walk(n=300, seed=6)
    base = shockvr(h, l, c, length=20, lag=10)
    shifted = shockvr(h, l, c, length=20, lag=10, offset=1)
    pd.testing.assert_series_equal(shifted, base.shift(1), check_names=False)


def test_fillna_fills_the_warmup_nans():
    h, l, c = _walk(n=300, seed=6)
    out = shockvr(h, l, c, length=20, lag=10, fillna=0)
    assert not out.isna().any()


def test_fill_method_bfill_and_bad_value():
    h, l, c = _walk(n=300, seed=6)
    out = shockvr(h, l, c, length=20, lag=10, fill_method="bfill")
    assert not out.isna().any()
    with pytest.raises(ValueError):
        shockvr(h, l, c, length=20, lag=10, fill_method="nope")


def test_column_name_and_category():
    h, l, c = _walk(n=300, seed=1)
    out = shockvr(h, l, c, length=5, lag=3)
    assert out.name == "SHOCKVR_5_3"
    assert out.category == "volatility"


def test_registered_in_category():
    assert "shockvr" in ta.Category["volatility"]


def test_accessor_matches_module_level():
    h, l, c = _walk(n=300, seed=9)
    via_module = shockvr(h, l, c, length=20, lag=10)
    df = DataFrame({"high": h, "low": l, "close": c})
    via_accessor = df.ta.shockvr(length=20, lag=10)
    pd.testing.assert_series_equal(via_module, via_accessor, check_exact=True)
    assert df.ta.shockvr().name == "SHOCKVR_60_30"
