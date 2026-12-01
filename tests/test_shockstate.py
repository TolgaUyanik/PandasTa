# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.candles.shockstate` -- Kaufman price-shock direction
with close-location state, issue #445 (Kaufman, *Trading Systems and
Methods*, 5th ed., ch. 14, "Conditional Analysis of Shocks"). Measurements in
docs/ShockstateMeasured.md.

Pinned here, in order of how much it would hurt to lose:

* CORRECTNESS against the issue's formula, hand-built fixtures: an up shock
  in the high zone, a down shock in the low zone, the zero-ATR edge (any
  nonzero move is a shock when the lagged ATR is exactly 0, no special
  case), the high==low edge (loc undefined, all four flags 0 even though the
  shock condition holds), and the exact warm-up boundary (91 bars, i.e. NaN
  through index 89, real from index 90).
* CAUSALITY: bars before a splice point J are bit-identical whether or not
  the frame's tail is replaced by an unrelated one, swept over several J,
  and a mutant (the whole result frame shifted one bar into the future
  before the name/category write) proved live and caught on every column.
* SCALE-FREE: bit-identical under a price rescale (x8/x64), and tolerant
  under non-dyadic scales (x10/x3.7) -- the output is discrete {0, 1, NaN},
  so these are exact too.
* Reachability on a random synthetic frame (not constant on any column), at
  most one flag per bar, and the wiring (accessor, offset, fixed column
  names regardless of parameters).
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest

from .context import pandas_ta

shockstate = pandas_ta.shockstate
COLS = ["SHOCKSTATE_UP_HI", "SHOCKSTATE_UP_LO", "SHOCKSTATE_DN_HI", "SHOCKSTATE_DN_LO"]
_REAL = importlib.import_module("pandas_ta.candles.shockstate")


def _frame(n=600, seed=1, vol=0.015):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, vol, n)))
    spread = close * np.abs(rng.normal(0, 0.008, n))
    open_ = close * (1 + rng.normal(0, 0.005, n))
    high = np.maximum.reduce([close + spread, open_, close])
    low = np.minimum.reduce([close - spread, open_, close])
    idx = pd.RangeIndex(n)
    return (pd.Series(high, index=idx), pd.Series(low, index=idx),
            pd.Series(close, index=idx))


def _spliced(n, j, seed_a, seed_b):
    """Frame A for its full length; frame B's tail (from `j` on) grafted on
    top of frame A's prefix -- an unrelated, independently drawn future."""
    ha, la, ca = _frame(n, seed_a)
    hb, lb, cb = _frame(n, seed_b)
    h, l, c = ha.copy(), la.copy(), ca.copy()
    h.iloc[j:] = hb.iloc[j:].to_numpy()
    l.iloc[j:] = lb.iloc[j:].to_numpy()
    c.iloc[j:] = cb.iloc[j:].to_numpy()
    return (ha, la, ca), (h, l, c)


# --------------------------------------------------------------- correctness
def test_up_shock_fires_in_the_high_zone_hand_built():
    """90 near-flat warm-up bars (tiny TR, so the lagged ATR is tiny), then a
    +50 jump on a bar whose close sits near its own top -- up shock, loc in
    the high zone."""
    n = 150
    close = pd.Series([100.0 + 0.1 * np.sin(i) for i in range(n)])
    high = close + 0.05
    low = close - 0.05
    close.iloc[120] = close.iloc[119] + 50.0
    high.iloc[120] = close.iloc[120] + 0.05
    low.iloc[120] = close.iloc[120] - 5.0   # loc = 5.0 / 5.05 = 0.990
    out = shockstate(high, low, close)
    assert out["SHOCKSTATE_UP_HI"].iloc[120] == 1.0
    assert out["SHOCKSTATE_UP_LO"].iloc[120] == 0.0
    assert out["SHOCKSTATE_DN_HI"].iloc[120] == 0.0
    assert out["SHOCKSTATE_DN_LO"].iloc[120] == 0.0


def test_down_shock_fires_in_the_low_zone_hand_built():
    n = 150
    close = pd.Series([100.0 + 0.1 * np.sin(i) for i in range(n)])
    high = close + 0.05
    low = close - 0.05
    close.iloc[120] = close.iloc[119] - 50.0
    low.iloc[120] = close.iloc[120] - 0.05
    high.iloc[120] = close.iloc[120] + 5.0   # loc = 0.05 / 5.05 = 0.0099
    out = shockstate(high, low, close)
    assert out["SHOCKSTATE_DN_LO"].iloc[120] == 1.0
    assert out["SHOCKSTATE_DN_HI"].iloc[120] == 0.0
    assert out["SHOCKSTATE_UP_HI"].iloc[120] == 0.0
    assert out["SHOCKSTATE_UP_LO"].iloc[120] == 0.0


def test_zero_atr_any_nonzero_move_is_a_shock():
    """200 perfectly flat bars (TR == 0 throughout, so the lagged ATR is
    exactly 0), then a tiny +0.045 close move -- the issue's explicit rule:
    no special case for ATR == 0, so a nonzero move in the right direction
    still fires as a shock."""
    n = 201
    close = pd.Series([100.0] * n)
    high = close.copy()
    low = close.copy()
    close.iloc[200] = 100.045
    high.iloc[200] = 100.05
    low.iloc[200] = 99.95   # loc = (100.045 - 99.95) / 0.10 = 0.95
    out = shockstate(high, low, close)
    assert out["SHOCKSTATE_UP_HI"].iloc[200] == 1.0


def test_high_equals_low_forces_all_four_flags_zero():
    """A shock-sized jump, but the jump bar itself is a flat candle (high ==
    low): loc is 0/0, undefined, so every flag must read 0 -- not NaN, and
    not inherited true from the shock condition."""
    n = 150
    close = pd.Series([100.0 + 0.1 * np.sin(i) for i in range(n)])
    high = close + 0.05
    low = close - 0.05
    close.iloc[120] = close.iloc[119] + 50.0
    high.iloc[120] = close.iloc[120]
    low.iloc[120] = close.iloc[120]
    out = shockstate(high, low, close)
    for col in COLS:
        assert out[col].iloc[120] == 0.0, col
        assert not pd.isna(out[col].iloc[120]), col


def test_warmup_is_exactly_ninety_bars():
    high, low, close = _frame(n=200, seed=2)
    out = shockstate(high, low, close)
    for col in COLS:
        assert out[col].iloc[:90].isna().all(), col
        assert out[col].iloc[90:].notna().all(), col


def test_at_most_one_flag_per_bar():
    high, low, close = _frame(n=600, seed=1)
    out = shockstate(high, low, close)
    total = out[COLS].sum(axis=1, skipna=True)
    assert (total <= 1.0).all()


# --------------------------------------------------------------- causality
@pytest.mark.parametrize("j", [95, 150, 300, 590])
def test_real_module_never_reads_the_future(j):
    (ha, la, ca), (h, l, c) = _spliced(600, j, seed_a=1, seed_b=2)
    base = shockstate(ha, la, ca).iloc[:j]
    perturbed = shockstate(h, l, c).iloc[:j]
    pd.testing.assert_frame_equal(base, perturbed, check_exact=True)


MUTANT_SITE = (
    '    df.name = "SHOCKSTATE"',
    '    df = df.shift(-1)\n    df.name = "SHOCKSTATE"',
)


def _load_mutant():
    src = open(_REAL.__file__, encoding="utf-8").read()
    old, new = MUTANT_SITE
    assert src.count(old) == 1, "mutation target not unique -- the module moved"
    mod = types.ModuleType("_shockstate_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


def test_mutant_backdating_is_caught_on_every_column():
    """All four columns share one derivation chain and one final write, so a
    single one-bar-lookahead mutant exercises all of them at once -- unlike
    e.g. `fvg`'s four independent per-bar writes, which each need their own
    mutant site."""
    mod = _load_mutant()
    high, low, close = _frame(n=700, seed=11)
    real = shockstate(high, low, close)
    mutant = mod.shockstate(high, low, close)
    for col in COLS:
        assert not real[col].equals(mutant[col]), (
            f"back-dating changed nothing in {col}"
        )


# --------------------------------------------------------------- scale-free
@pytest.mark.parametrize("scale", [8.0, 64.0])
def test_dyadic_scale_invariance(scale):
    high, low, close = _frame(n=900, seed=6)
    base = shockstate(high, low, close)
    scaled = shockstate(high * scale, low * scale, close * scale)
    for col in COLS:
        assert np.array_equal(base[col].to_numpy(), scaled[col].to_numpy(),
                               equal_nan=True), col


@pytest.mark.parametrize("scale", [10.0, 3.7])
def test_nondyadic_scale_invariance(scale):
    high, low, close = _frame(n=900, seed=6)
    base = shockstate(high, low, close)
    scaled = shockstate(high * scale, low * scale, close * scale)
    for col in COLS:
        assert base[col].isna().equals(scaled[col].isna()), col
        np.testing.assert_allclose(
            base[col].dropna().to_numpy(), scaled[col].dropna().to_numpy(),
            rtol=1e-9, atol=0,
        )


# --------------------------------------------------------- reachability / wiring
def test_each_column_fires_and_is_not_constant():
    high, low, close = _frame(n=3000, seed=7, vol=0.02)
    out = shockstate(high, low, close)
    n = len(close)
    for col in COLS:
        fires = int(out[col].sum())
        assert 0 < fires < n, f"{col} fired {fires} of {n} bars"


def test_offset_shifts_every_column():
    high, low, close = _frame(n=400, seed=12)
    base = shockstate(high, low, close)
    shifted = shockstate(high, low, close, offset=2)
    pd.testing.assert_frame_equal(shifted, base.shift(2), check_names=False)


def test_accessor_matches_the_standalone_call():
    high, low, close = _frame(n=400, seed=13)
    df = pd.DataFrame({"high": high, "low": low, "close": close})
    pd.testing.assert_frame_equal(
        df.ta.shockstate(), shockstate(high, low, close), check_names=False
    )


def test_column_names_are_fixed_not_parameterised():
    """The issue states these four names literally, with no parameter suffix
    -- unlike most of this fork's indicators ("Naming is API", CLAUDE.md),
    changing k/zone/atr_length/atr_lag must NOT rename the columns."""
    high, low, close = _frame(n=400, seed=14)
    out = shockstate(high, low, close, k=2.0, zone=0.3, atr_length=40, atr_lag=10)
    assert list(out.columns) == COLS
