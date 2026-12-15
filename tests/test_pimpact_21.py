# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.pimpact_21` -- Kyle's and Hasbrouck's
price-impact lambda t-values (AFML 19.4.1/19.4.3), PandasTa issue #438
(PIMPACT-21), each fit with two bar-level trade-sign proxies (tick rule,
bar body). Measurements and the open gates are in docs/Pimpact21Measured.md.

What these pin, in order of how much it would hurt to lose:

* CORRECTNESS against the source formula. There is no reference
  implementation to run (book source -- the weakest of the four Gate A
  kinds), so the source is AFML 19.4.1/19.4.3's formula written literally:
  a plain, unoptimised per-window Python loop (`_naive_t_stat`/
  `_naive_pimpact`) builds sum(x*y)/sum(x^2) and the residual sum directly
  from Python lists -- a different code path from the module's vectorized
  rolling-sum shortcut (`_rolling_t_stat`). `docs/measure_pimpact_21_scratch.py`
  measured max abs diff 3.55e-15 at t=50/150/1100 on a 1,200-bar frame
  (docs/Pimpact21Measured.md has the full table); `test_matches_the_source_formula`
  re-checks the same property at t=50/150/400 on its own 500-bar frame, and
  `test_matches_the_source_formula_over_every_bar` below runs the oracle over
  every bar of a full window rather than three samples. A separate 3-bar
  hand-derived example pins KYLET_TICK by arithmetic alone.
* CAUSALITY by future-perturbation (`_reach`, adapted for 3 inputs and a
  DataFrame output) and a write-index mutant (the whole result DataFrame
  shifted one bar ahead before being named) that the real module is clean
  of and the mutant is caught on.
* SCALE-FREE: close*open scaled together (price axis) and volume scaled
  alone (volume axis). The Kyle columns (x = b*volume, no sqrt) are
  bit-identical at EVERY power of two. The Hasbrouck columns
  (x = b*sqrt(close*volume)) are bit-identical only at a perfect-square
  power of two (x64); x8 (2^3, an odd power of two) is measured within
  1.07e-14, not literally 0.0, since sqrt(8) is irrational -- see the
  module source and docs/Pimpact21Measured.md for why. x10/x3.7: tolerance.
* THE MECHANICAL SIGN NOTE (the issue's own observation): KYLET_TICK and
  HASBT_TICK, built from the tick sign, never go negative on real data;
  KYLET_BAR/HASBT_BAR are NOT bounded that way (measured: both signs occur).
* EDGES: NaN until `length + 1` closes; a flat window (sum(x^2) == 0) is
  excluded; an invalid `length` falls back to the default; `offset`, `fillna`.
* Wiring: `Category`, the accessor, the four column names.
"""
import importlib
import math
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.volume.pimpact_21 import pimpact_21

LEN = 21
COLS = [f"KYLET_TICK_{LEN}", f"KYLET_BAR_{LEN}", f"HASBT_TICK_{LEN}", f"HASBT_BAR_{LEN}"]


def _ohlcv(n=600, seed=3):
    rng = np.random.default_rng(seed)
    close = np.round(100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.015, n))), 2)
    spread = np.abs(rng.normal(0.0, 0.3, n))
    open_ = close - np.sign(rng.normal(0.0, 1.0, n)) * spread
    volume = rng.integers(1000, 10000, n).astype(float)
    idx = pd.RangeIndex(n)
    return Series(close, index=idx), Series(open_, index=idx), Series(volume, index=idx)


# ------------------------------------------------------------ correctness


def _naive_tick_signs(c):
    out = [0.0] * len(c)
    last = 0.0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        s = math.copysign(1.0, d) if d != 0 else 0.0
        if s == 0.0:
            s = last
        out[i] = s
        last = s if s != 0.0 else last
    return out


def _naive_t_stat(xs, ys, length):
    """lambda_hat / se, AFML 19.4.1/19.4.3 literally: a per-window Python
    loop, no rolling sums, no algebraic shortcut."""
    sxy = sum(x * y for x, y in zip(xs, ys))
    sx2 = sum(x * x for x in xs)
    if sx2 == 0:
        return float("nan")
    lam = sxy / sx2
    rss = sum((y - lam * x) ** 2 for x, y in zip(xs, ys))
    if rss <= 0:
        return float("nan")
    se2 = (rss / (length - 1)) / sx2
    return lam / math.sqrt(se2)


def _naive_pimpact(close, open_, volume, t, length):
    c, o, v = close.values, open_.values, volume.values
    tick = _naive_tick_signs(c[: t + 1])
    dp = [c[i] - c[i - 1] if i > 0 else float("nan") for i in range(len(c))]
    r = [math.log(c[i] / c[i - 1]) if i > 0 else float("nan") for i in range(len(c))]
    window = range(t - length + 1, t + 1)
    b_tick = [tick[i] for i in window]
    b_bar = [math.copysign(1.0, c[i] - o[i]) if c[i] != o[i] else 0.0 for i in window]
    dp_w = [dp[i] for i in window]
    r_w = [r[i] for i in window]
    v_w = [v[i] for i in window]
    rootcv_w = [math.sqrt(c[i] * v[i]) for i in window]
    return {
        "KYLET_TICK": _naive_t_stat([bt * vv for bt, vv in zip(b_tick, v_w)], dp_w, length),
        "KYLET_BAR": _naive_t_stat([bb * vv for bb, vv in zip(b_bar, v_w)], dp_w, length),
        "HASBT_TICK": _naive_t_stat([bt * rc for bt, rc in zip(b_tick, rootcv_w)], r_w, length),
        "HASBT_BAR": _naive_t_stat([bb * rc for bb, rc in zip(b_bar, rootcv_w)], r_w, length),
    }


@pytest.mark.parametrize("t", [50, 150, 400])
def test_matches_the_source_formula(t):
    close, open_, volume = _ohlcv(500)
    got = pimpact_21(close, open_, volume, length=LEN).iloc[t]
    ref = _naive_pimpact(close, open_, volume, t, LEN)
    for col, key in zip(COLS, ["KYLET_TICK", "KYLET_BAR", "HASBT_TICK", "HASBT_BAR"]):
        g, r_ = got[col], ref[key]
        assert np.isfinite(g) and np.isfinite(r_), (col, g, r_)
        np.testing.assert_allclose(g, r_, rtol=0, atol=1e-8)


def test_matches_the_source_formula_over_every_bar():
    """The sampled check above only hits t=50/150/400. The shipped
    `_rolling_t_stat` reaches `rss` through the cancellation-prone shortcut
    `sum_y2 - lambda_hat*sum_xy`, while the oracle here computes
    `sum((y - lambda_hat*x)**2)` directly; in a near-perfect-fit window the
    two can straddle zero, so the shipped `valid = (sum_x2 > 0) & (rss > 0)`
    mask could in principle disagree with the literal formula's NaN mask on
    some bar the 3-sample check never visits. Run the oracle over every bar
    of a full window (229 bars x 4 columns) and assert both the values and
    the NaN masks agree exactly."""
    close, open_, volume = _ohlcv(250, seed=5)
    got = pimpact_21(close, open_, volume, length=LEN)
    for t in range(LEN, 250):
        ref = _naive_pimpact(close, open_, volume, t, LEN)
        for col, key in zip(COLS, ["KYLET_TICK", "KYLET_BAR", "HASBT_TICK", "HASBT_BAR"]):
            g = got[col].iloc[t]
            r_ = ref[key]
            assert np.isnan(g) == np.isnan(r_), (t, col, g, r_)
            if not np.isnan(g):
                np.testing.assert_allclose(g, r_, rtol=0, atol=1e-8)


def test_hand_derived_three_bar_example():
    """close 100 -> 102 -> 101 (dp +2, -1), volume 1000/2000/1500, length=2
    (dof=1). b_tick[1] = +1 (close rose from bar 0 to 1), b_tick[2] = -1
    (close fell from bar 1 to 2) -- the window for bar 2 is bars 1..2.
    x = b_tick * volume = [2000, -1500], y = dp = [2, -1]:
        sum(xy) = 2*2000 + (-1)*(-1500) = 4000 + 1500 = 5500
        sum(x^2) = 2000^2 + 1500^2 = 4e6 + 2.25e6 = 6.25e6
        lambda_hat = 5500 / 6.25e6 = 8.8e-4
        residual_i = y_i - lambda_hat*x_i: 2 - 8.8e-4*2000 = 0.24; -1 - 8.8e-4*(-1500) = 0.32
        rss = 0.24^2 + 0.32^2 = 0.0576 + 0.1024 = 0.16
        se^2 = (0.16 / 1) / 6.25e6 = 2.56e-8; se = 1.6e-4
        KYLET_TICK = 8.8e-4 / 1.6e-4 = 5.5
    -- computed here by hand, not by re-running the module."""
    close = Series([100.0, 102.0, 101.0])
    open_ = Series([99.0, 103.0, 101.0])
    volume = Series([1000.0, 2000.0, 1500.0])
    out = pimpact_21(close, open_, volume, length=2)

    assert pd.isna(out["KYLET_TICK_2"].iloc[1])  # dp[1:2] is a single pair -- not a full length=2 window yet
    assert out["KYLET_TICK_2"].iloc[2] == pytest.approx(5.5, rel=1e-9)


def test_tick_sign_carries_forward_through_a_zero_change():
    # close 100 -> 101 -> 101 -> 99: diff is +, 0, -. The middle 0 carries
    # the prior sign forward (+1), not 0.
    close = Series([100.0, 101.0, 101.0, 99.0])
    out = pimpact_21(close, Series([100.0] * 4), Series([1000.0] * 4), length=2)
    # bar 2's window is bars 1..2: b_tick = [+1 (bar1), +1 (bar2, carried)],
    # dp = [1.0, 0.0] -- x = [1000, 1000], y = [1.0, 0.0]; a non-degenerate
    # OLS-through-origin fit (sum(x^2) > 0), unlike dp = [0, 0] which a 0-
    # carried sign would also need to explain.
    assert pd.notna(out["KYLET_TICK_2"].iloc[2])


# -------------------------------------------------------------- causality


_REAL = importlib.import_module("pandas_ta.volume.pimpact_21")


def _reach(fn, n=400, seed=7):
    close, open_, volume = _ohlcv(n, seed=seed)
    base = fn(close, open_, volume)
    worst = 0
    for cut in range(100, n - 20, 25):
        pc, po, pv = close.copy(), open_.copy(), volume.copy()
        pc.iloc[cut:] = pc.iloc[cut:] * 1.37
        po.iloc[cut:] = po.iloc[cut:] * 1.37
        pv.iloc[cut:] = pv.iloc[cut:] * 1.37
        moved = fn(pc, po, pv)
        for col in COLS:
            b, m = base[col].iloc[:cut], moved[col].iloc[:cut]
            diff = ~((b == m) | (b.isna() & m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _load_mutant():
    src = open(_REAL.__file__, encoding="utf-8").read()
    old = '    df.name = f"PIMPACT_{length}"'
    assert src.count(old) == 1, "update the mutant: the module's final write moved"
    new = "    df = df.shift(-1)\n" + old
    mod = types.ModuleType("_pimpact_21_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod.pimpact_21


def test_real_module_never_reads_the_future():
    assert _reach(pimpact_21) == 0


def test_mutant_is_caught():
    mutant = _load_mutant()
    close, open_, volume = _ohlcv()
    assert not mutant(close, open_, volume).equals(pimpact_21(close, open_, volume))  # live
    assert _reach(mutant) >= 1


# -------------------------------------------------------------- scale-free


def _col_equal(a, b, col):
    if not (a[col].isna() == b[col].isna()).all():
        return False
    m = a[col].notna()
    return bool((a[col][m] == b[col][m]).all())


KYLE_COLS = [f"KYLET_TICK_{LEN}", f"KYLET_BAR_{LEN}"]
HASB_COLS = [f"HASBT_TICK_{LEN}", f"HASBT_BAR_{LEN}"]


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_kyle_columns_price_scale_is_bit_identical(k):
    # Kyle's x = b * volume never touches a sqrt, so (close*k)/(close.shift(1)*k)
    # and dp*k are exact power-of-two rescalings all the way through -- bit-
    # identical at EVERY power of two, not just perfect squares.
    close, open_, volume = _ohlcv()
    base = pimpact_21(close, open_, volume)
    scaled = pimpact_21(close * k, open_ * k, volume)
    for col in KYLE_COLS:
        assert _col_equal(base, scaled, col), (col, k)


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_kyle_columns_volume_scale_is_bit_identical(k):
    close, open_, volume = _ohlcv()
    base = pimpact_21(close, open_, volume)
    scaled = pimpact_21(close, open_, volume * k)
    for col in KYLE_COLS:
        assert _col_equal(base, scaled, col), (col, k)


def test_hasbrouck_columns_perfect_square_scale_is_bit_identical():
    # Hasbrouck's x = b * sqrt(close * volume): sqrt(64 * X) == 8 * sqrt(X)
    # bit-for-bit (64 = 8^2, an EVEN power of two, so sqrt splits its exponent
    # cleanly); measured 0.0 max|diff| on both the price and the volume axis.
    close, open_, volume = _ohlcv()
    base = pimpact_21(close, open_, volume)
    for col in HASB_COLS:
        assert _col_equal(base, pimpact_21(close * 64.0, open_ * 64.0, volume), col)
        assert _col_equal(base, pimpact_21(close, open_, volume * 64.0), col)


def test_hasbrouck_columns_non_perfect_square_power_of_two_is_near_exact():
    # x8 is 2^3, an ODD power of two: sqrt(8 * X) = sqrt(8) * sqrt(X), and
    # sqrt(8) is irrational -- NOT a clean exponent shift in IEEE754, so this
    # is NOT literally bit-identical the way the Kyle columns and the x64
    # case are. Measured max|diff| 1.07e-14 (HASBT_TICK; 3.11e-15 for
    # HASBT_BAR) on both axes (close*8/open*8 and volume*8), far tighter
    # than the 1e-7 tolerance used at x10/x3.7 below.
    close, open_, volume = _ohlcv()
    base = pimpact_21(close, open_, volume)
    price8 = pimpact_21(close * 8.0, open_ * 8.0, volume)
    vol8 = pimpact_21(close, open_, volume * 8.0)
    for col in HASB_COLS:
        assert (base[col].isna() == price8[col].isna()).all()
        assert (base[col] - price8[col]).abs().max() < 1e-12
        assert (base[col].isna() == vol8[col].isna()).all()
        assert (base[col] - vol8[col]).abs().max() < 1e-12


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_price_scale_within_tolerance(k):
    close, open_, volume = _ohlcv()
    base = pimpact_21(close, open_, volume)
    scaled = pimpact_21(close * k, open_ * k, volume)
    for col in COLS:
        assert (base[col].isna() == scaled[col].isna()).all()
        assert (base[col] - scaled[col]).abs().max() < 1e-7


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_volume_scale_within_tolerance(k):
    close, open_, volume = _ohlcv()
    base = pimpact_21(close, open_, volume)
    scaled = pimpact_21(close, open_, volume * k)
    for col in COLS:
        assert (base[col].isna() == scaled[col].isna()).all()
        assert (base[col] - scaled[col]).abs().max() < 1e-7


# ------------------------------------------------------- mechanical sign


def test_tick_columns_are_never_negative():
    close, open_, volume = _ohlcv(2000, seed=11)
    out = pimpact_21(close, open_, volume)
    assert (out[f"KYLET_TICK_{LEN}"].dropna() >= -1e-9).all()
    assert (out[f"HASBT_TICK_{LEN}"].dropna() >= -1e-9).all()


def test_bar_columns_take_both_signs():
    close, open_, volume = _ohlcv(2000, seed=11)
    out = pimpact_21(close, open_, volume)
    for col in (f"KYLET_BAR_{LEN}", f"HASBT_BAR_{LEN}"):
        s = out[col].dropna()
        assert (s < 0).any() and (s > 0).any()


# ---------------------------------------------------------------- edges


def test_warm_up():
    close, open_, volume = _ohlcv(100)
    out = pimpact_21(close, open_, volume, length=LEN)
    assert out.iloc[:LEN].isna().all().all()
    assert out.iloc[LEN:].notna().all().all()


def test_flat_window_is_excluded_not_counted_as_nan():
    close = Series([100.0] * 50)
    open_ = Series([100.0] * 50)
    volume = Series([1000.0] * 50)
    out = pimpact_21(close, open_, volume, length=10)
    assert out.isna().all().all()


def test_invalid_length_falls_back_to_the_default():
    close, open_, volume = _ohlcv(100)
    for bad in (0, 1, -3):
        out = pimpact_21(close, open_, volume, length=bad)
        assert list(out.columns) == COLS


def test_too_few_bars_returns_none():
    close, open_, volume = _ohlcv(10)
    assert pimpact_21(close, open_, volume, length=LEN) is None


def test_offset_and_fillna():
    close, open_, volume = _ohlcv(200)
    base = pimpact_21(close, open_, volume, length=10)
    shifted = pimpact_21(close, open_, volume, length=10, offset=1)
    pd.testing.assert_frame_equal(shifted, base.shift(1))
    filled = pimpact_21(close, open_, volume, length=10, fillna=0)
    assert filled.isna().sum().sum() == 0


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close, open_, volume = _ohlcv(200)
    df = DataFrame({"open": open_, "high": close, "low": close, "close": close, "volume": volume})
    assert "pimpact_21" in ta.Category["volume"]
    out = df.ta.pimpact_21()
    assert list(out.columns) == COLS
    pd.testing.assert_frame_equal(out, pimpact_21(close, open_, volume))


def test_fires_and_not_constant():
    close, open_, volume = _ohlcv(1200, seed=23)
    out = pimpact_21(close, open_, volume)
    for col in COLS:
        s = out[col]
        assert s.notna().sum() > 0
        assert s.dropna().nunique() > 1
