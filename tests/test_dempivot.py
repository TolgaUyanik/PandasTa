# -*- coding: utf-8 -*-
"""`dempivot` -- DeMark pivot point (P), first resistance (R1) and first
support (S1) from the single prior bar, as distances to the current close
(issue #461). Measurements: `docs/DempivotMeasured.md`.

What this module pins, in order of how much it would hurt to lose:

* CORRECTNESS against the formula quoted in the issue body, hand-computed for
  all three branches of `X` (C < O, C > O, and the exact-equality tie C == O).
* CAUSALITY by future-perturbation: rewrite every bar from `j` onward with a
  materially different one, demand bars `[0:j]` bit-identical, over 22
  offsets. Four mutants, one per prior-bar input (`importlib`-read source,
  one `.shift(1)` flipped to `.shift(-1)`, `exec`'d in memory) are each proved
  live; three (close/high/low, which feed the X/P/R1/S1 arithmetic directly)
  are caught at every offset, and the fourth (`prior_open`, which only
  selects the C-vs-O branch) is caught at 11 of 22 -- measured, not assumed,
  and analogous to CLAUDE.md's `smc_sweep` 87/775. NaN masks are compared
  before values.
* NaN placement: the first bar (no prior bar), a prior bar with any NaN
  O/H/L/C, and a current close that is 0 or NaN.
* SCALE-FREE: bit-identical under x8/x64 (the ratio form is an exact price
  ratio, invariant to any positive scale in exact arithmetic), within 1e-12
  under x10/x3.7 with matching NaN masks, and each column takes > 1 distinct
  value with `fires < n` (the warm-up NaN on bar 0).
* Wiring: `Category`, the accessor, and the column names `DMP_P`/`DMP_R1`/`DMP_S1`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pandas.testing as pdt
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.overlap.dempivot import dempivot

N = 600


def _ohlc(n=N, seed=0):
    rng = np.random.default_rng(seed)
    close = Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))))
    open_ = close * (1 + rng.normal(0, 0.003, n))
    high = pd.concat([open_, close], axis=1).max(axis=1) * (1 + np.abs(rng.normal(0, 0.004, n)))
    low = pd.concat([open_, close], axis=1).min(axis=1) * (1 - np.abs(rng.normal(0, 0.004, n)))
    return open_, high, low, close


# ------------------------------------------------------------ correctness


def test_correctness_hand_computed_all_three_branches():
    # bar0 -> bar1: prior C(102) > O(100): X = 2H + L + C
    # bar1 -> bar2: prior C(106) < O(108): X = H + 2L + C
    # bar2 -> bar3: prior C(103) == O(103): X = H + L + 2C
    open_ = Series([100.0, 108.0, 103.0, 0.0])
    high = Series([105.0, 112.0, 107.0, 0.0])
    low = Series([95.0, 104.0, 99.0, 0.0])
    close = Series([102.0, 106.0, 103.0, 110.0])

    out = dempivot(open_, high, low, close)

    assert out.iloc[0].isna().all()  # no prior bar

    # bar1: C>O branch. X = 2*105+95+102 = 407; P=101.75; R1=108.5; S1=98.5; close=106
    assert out["DMP_P"].iloc[1] == pytest.approx((106.0 - 101.75) / 106.0)
    assert out["DMP_R1"].iloc[1] == pytest.approx((106.0 - 108.5) / 106.0)
    assert out["DMP_S1"].iloc[1] == pytest.approx((106.0 - 98.5) / 106.0)

    # bar2: C<O branch. X = 112+2*104+106 = 426; P=106.5; R1=109; S1=101; close=103
    assert out["DMP_P"].iloc[2] == pytest.approx((103.0 - 106.5) / 103.0)
    assert out["DMP_R1"].iloc[2] == pytest.approx((103.0 - 109.0) / 103.0)
    assert out["DMP_S1"].iloc[2] == pytest.approx((103.0 - 101.0) / 103.0)

    # bar3: exact tie C==O branch. X = 107+99+2*103 = 412; P=103; R1=107; S1=99; close=110
    assert out["DMP_P"].iloc[3] == pytest.approx((110.0 - 103.0) / 110.0)
    assert out["DMP_R1"].iloc[3] == pytest.approx((110.0 - 107.0) / 110.0)
    assert out["DMP_S1"].iloc[3] == pytest.approx((110.0 - 99.0) / 110.0)


def test_columns_present_and_named():
    o, h, l, c = _ohlc(50)
    out = dempivot(o, h, l, c)
    assert list(out.columns) == ["DMP_P", "DMP_R1", "DMP_S1"]


# -------------------------------------------------------------------- NaN


def test_nan_on_first_bar_prior_gap_and_bad_close():
    o, h, l, c = _ohlc(20)

    out = dempivot(o, h, l, c)
    assert out.iloc[0].isna().all()  # no prior bar

    o_gap = o.copy()
    o_gap.iloc[5] = np.nan  # bar 5's prior-bar inputs are incomplete
    out_gap = dempivot(o_gap, h, l, c)
    assert out_gap.iloc[6].isna().all()  # bar 6 reads bar 5 as its prior bar
    pdt.assert_frame_equal(out.iloc[:5], out_gap.iloc[:5])  # unaffected bars untouched

    c_zero = c.copy()
    c_zero.iloc[6] = 0.0
    out_zero = dempivot(o, h, l, c_zero)
    assert out_zero.iloc[6].isna().all()

    c_nan = c.copy()
    c_nan.iloc[6] = np.nan
    out_nan = dempivot(o, h, l, c_nan)
    assert out_nan.iloc[6].isna().all()


# -------------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.overlap.dempivot")


def _load_mutant(old, new, tag):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType(f"_dempivot_mutant_{tag}")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANTS = {
    "prior_close": ("prior_close = close.shift(1)", "prior_close = close.shift(-1)"),
    "prior_high": ("prior_high = high.shift(1)", "prior_high = high.shift(-1)"),
    "prior_low": ("prior_low = low.shift(1)", "prior_low = low.shift(-1)"),
    "prior_open": ("prior_open = open_.shift(1)", "prior_open = open_.shift(-1)"),
}

OFFSETS = range(30, 580, 25)  # 22 offsets


def _perturb(ohlc, j):
    o, h, l, c = (s.copy() for s in ohlc)
    m = np.arange(len(o)) >= j
    o[m] = o[m] * 0.8
    h[m] = h[m] * 1.7
    l[m] = l[m] * 0.5
    c[m] = c[m] * 1.3
    return o, h, l, c


def _leaks(fn, ohlc):
    base = fn(*ohlc)
    hits = 0
    for j in OFFSETS:
        out = fn(*_perturb(ohlc, j))
        moved = False
        for col in base.columns:
            a, b = base[col].iloc[:j], out[col].iloc[:j]
            if not (a.isna() == b.isna()).all():
                moved = True
                break
            m = a.notna()
            if (a[m] != b[m]).any():
                moved = True
                break
        if moved:
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    ohlc = _ohlc()
    assert _leaks(dempivot, ohlc) == 0


#: `prior_open` feeds only the C-vs-O branch SELECTOR, not a magnitude term, so
#: back-dating it is caught only at the offsets where the perturbation actually
#: flips which branch fires -- measured at 11 of 22, not every offset. The other
#: three feed the X/P/R1/S1 arithmetic directly and are caught at every offset.
#: Analogous to CLAUDE.md's `smc_sweep` 87/775: a weaker catch rate is a property
#: of the mutant's reach, not a reason to discard it as a causality proof.
PARTIAL_MUTANTS = {"prior_open"}


@pytest.mark.parametrize("tag", sorted(MUTANTS))
def test_mutant_is_caught(tag):
    ohlc = _ohlc()
    mod = _load_mutant(*MUTANTS[tag], tag)
    assert not mod.dempivot(*ohlc).equals(dempivot(*ohlc))  # live
    caught = _leaks(mod.dempivot, ohlc)
    if tag in PARTIAL_MUTANTS:
        assert 0 < caught < len(OFFSETS), (  # measured 11/22; see PARTIAL_MUTANTS
            f"{tag}: catch rate changed to {caught}/{len(OFFSETS)} -- update the comment above")
    else:
        assert caught == len(OFFSETS), f"{tag}: the mutant escaped at some offsets"


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    o, h, l, c = _ohlc()
    base = dempivot(o, h, l, c)
    scaled = dempivot(o * k, h * k, l * k, c * k)
    for col in base.columns:
        a, b = base[col], scaled[col]
        assert (a.isna() == b.isna()).all(), col
        m = a.notna()
        assert (a[m] == b[m]).all(), col


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    o, h, l, c = _ohlc()
    base = dempivot(o, h, l, c)
    scaled = dempivot(o * k, h * k, l * k, c * k)
    for col in base.columns:
        a, b = base[col], scaled[col]
        assert (a.isna() == b.isna()).all(), col
        assert (a - b).abs().max() < 1e-12, col


def test_columns_are_not_constant_and_warm_up_is_the_only_nan():
    o, h, l, c = _ohlc()
    out = dempivot(o, h, l, c)
    assert out.iloc[0].isna().all()
    assert out.iloc[1:].notna().all().all()
    for col in out.columns:
        fires = out[col].notna().sum()
        assert 0 < fires < len(out), col
        assert out[col].dropna().nunique() > 100, col


# ---------------------------------------------------------------- wiring


def test_reachability_via_accessor():
    o, h, l, c = _ohlc(100)
    df = DataFrame({
        "open": o, "high": h, "low": l, "close": c,
        "volume": Series(1000.0, index=c.index),
    })

    assert "dempivot" in ta.Category["overlap"]
    assert callable(getattr(df.ta, "dempivot"))

    module_result = dempivot(o, h, l, c)
    accessor_result = df.ta.dempivot()
    pdt.assert_frame_equal(module_result, accessor_result)
