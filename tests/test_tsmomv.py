# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.momentum.tsmomv` -- the time-series momentum vote (issue #475):
the equal-weighted average sign of the 63-, 126- and 252-bar returns, after Quantpedia's
trend-following posts (2022), attributed from memory to Moskowitz, Ooi and Pedersen. Gate A
disclosure (the ratio-vs-difference equivalence, `sign(0) = 0`) is in the module docstring
and `docs/TsmomvMeasured.md`. Gate E is pending (CLAUDE.md, "Owed, not failed").

What these pin, in order of how much it would hurt to lose:

* CAUSALITY by future-perturbation: rewrite every bar from `j` onward, TSMOMV bars `[0:j]`
  bit-identical, over offsets past the 252-bar warm-up. A look-ahead mutant (`importlib`
  source read, all three shifts negated into reading ahead instead of behind -- `exec`'d in
  memory) is proved live, then caught at 32 of the 33 offsets tested (not all 33: a
  quantized sign vote can coincidentally land on the same value under an unrelated future
  draw at one offset -- see `test_mutant_is_caught`'s docstring).
* CORRECTNESS: a hand-derived 10-bar example (length1=1, length2=2, length3=3, every term a
  plain shift) covering an exact zero-sign tie, an all-up and an all-down bar, two mixed
  +-1/3 bars, and a bar where two of the three signs are known but the third is still NaN
  (so the vote stays NaN -- all three horizons are required for every value).
* SCALE-FREE: bit-identical under x8/x64 (an exact power-of-two float multiply) and within
  1e-9 under x10/x3.7 (CLAUDE.md's own Gate D convention: tolerance, not bit-identical, for
  the non-power-of-two scales -- rounding each operand independently before the subtraction
  cannot reverse a sign, but could in principle round a genuine near-zero difference to a
  tie differently under one scale than another, so this is not claimed as a stronger,
  tolerance-free guarantee).
* Wiring: `Category`, the accessor, and the column name `TSMOMV_63_126_252`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.momentum.tsmomv import tsmomv


def _walk(n=900, seed=17, sigma=0.015):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    return Series(close)


# ------------------------------------------------------------ correctness


def test_hand_derived_ten_bars():
    """length1=1, length2=2, length3=3 -- every term is a plain shift, no rolling window.

    close = [100, 105, 95, 100, 100, 120, 80, 100, 110, 90]

    idx2: s1=sign(95-105)=-1, s2=sign(95-100)=-1, s3=sign(95-close[-1])=NaN -> NaN
          (two of the three signs are known; the third is NaN from insufficient
          history, so the vote is NaN, not a two-of-three average)
    idx3: s1=sign(100-95)=+1, s2=sign(100-105)=-1, s3=sign(100-100)=0  -> 0/3 = 0.0
    idx4: s1=sign(100-100)=0, s2=sign(100-95)=+1, s3=sign(100-105)=-1 -> 0/3 = 0.0
    idx5: s1=sign(120-100)=+1, s2=sign(120-100)=+1, s3=sign(120-95)=+1 -> 3/3 = 1.0
    idx6: s1=sign(80-120)=-1, s2=sign(80-100)=-1, s3=sign(80-100)=-1  -> -3/3 = -1.0
    idx7: s1=sign(100-80)=+1, s2=sign(100-120)=-1, s3=sign(100-100)=0 -> 0/3 = 0.0
    idx8: s1=sign(110-100)=+1, s2=sign(110-80)=+1, s3=sign(110-120)=-1 -> 1/3
    idx9: s1=sign(90-110)=-1, s2=sign(90-100)=-1, s3=sign(90-80)=+1  -> -1/3
    Derived by hand, not by re-running the module.
    """
    close = Series([100.0, 105.0, 95.0, 100.0, 100.0, 120.0, 80.0, 100.0, 110.0, 90.0])
    out = tsmomv(close, length1=1, length2=2, length3=3)
    assert pd.isna(out.iloc[0])
    assert pd.isna(out.iloc[1])
    assert pd.isna(out.iloc[2])  # two signs known, third NaN -> whole vote NaN
    assert out.iloc[3] == pytest.approx(0.0, abs=1e-12)
    assert out.iloc[4] == pytest.approx(0.0, abs=1e-12)
    assert out.iloc[5] == pytest.approx(1.0, abs=1e-12)
    assert out.iloc[6] == pytest.approx(-1.0, abs=1e-12)
    assert out.iloc[7] == pytest.approx(0.0, abs=1e-12)
    assert out.iloc[8] == pytest.approx(1.0 / 3.0, abs=1e-12)
    assert out.iloc[9] == pytest.approx(-1.0 / 3.0, abs=1e-12)


def test_matches_an_independent_per_bar_loop_at_defaults():
    close = _walk(900, seed=5)
    length1, length2, length3 = 63, 126, 252
    out = tsmomv(close, length1=length1, length2=length2, length3=length3)

    c = close.values
    for t in (300, 500, 700, 899):
        s1 = np.sign(c[t] - c[t - length1])
        s2 = np.sign(c[t] - c[t - length2])
        s3 = np.sign(c[t] - c[t - length3])
        expected = (s1 + s2 + s3) / 3
        assert out.iloc[t] == pytest.approx(expected, abs=1e-12)


def test_insufficient_history_returns_none():
    close = _walk(200)  # length3 default 252 needs 253 bars
    assert tsmomv(close) is None


def test_offset_shifts_the_series():
    close = _walk(900)
    base = tsmomv(close)
    shifted = tsmomv(close, offset=1)
    pd.testing.assert_series_equal(shifted, base.shift(1), check_names=False)


def test_fillna_fills_the_warmup_nans():
    close = _walk(900)
    out = tsmomv(close, fillna=0)
    assert not out.isna().any()
    assert (out.iloc[:252] == 0).all()


# -------------------------------------------------------------- causality


_REAL = importlib.import_module("pandas_ta.momentum.tsmomv")


def _load_mutant(old, new):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_tsmomv_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANT = (
    "s1 = np.sign(close - close.shift(length1))\n"
    "    s2 = np.sign(close - close.shift(length2))\n"
    "    s3 = np.sign(close - close.shift(length3))",
    "s1 = np.sign(close - close.shift(-length1))\n"
    "    s2 = np.sign(close - close.shift(-length2))\n"
    "    s3 = np.sign(close - close.shift(-length3))",  # all three read ahead instead of behind
)

OFFSETS = range(400, 1225, 25)  # 33 offsets, all past the 252-bar warm-up


def _leaks(fn):
    close = _walk(1600)
    base = fn(close)
    other = _walk(1600, seed=99)
    hits = 0
    for j in OFFSETS:
        pc = close.copy()
        pc.iloc[j:] = other.iloc[j:].values
        out = fn(pc)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(tsmomv) == 0


def test_mutant_is_caught():
    """A sign vote is quantized to {-1, -2/3, ..., 1}, so a perturbed future bar does not
    guarantee a *detectable* flip at every sampled offset the way a continuous ratio would
    (two independent price walks can coincidentally land on the same side of a comparison).
    Measured on this fixed-seed setup: 32 of 33 offsets caught, not 33 -- pinned to the
    measured count rather than idealised to "every offset"."""
    mod = _load_mutant(*MUTANT)
    close = _walk(1600)
    assert not mod.tsmomv(close).equals(tsmomv(close))  # live
    assert _leaks(mod.tsmomv) == 32  # measured; see docstring -- not len(OFFSETS)


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_price_scale_is_bit_identical(k):
    """x8/x64 are exact float multiplies (a pure exponent shift, no rounding), so the
    rescaled difference is bit-for-bit k times the original and `np.sign` is bit-identical."""
    close = _walk(900)
    base = tsmomv(close)
    scaled = tsmomv(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    """x10/x3.7 round close and close.shift(h) independently before the subtraction, per
    CLAUDE.md's own Gate D convention (tolerance, not bit-identical, for these two scales).
    IEEE-754 correctly-rounded multiplication never reverses a sign, so a flip from +1/-1 to
    the opposite is excluded -- but a genuine near-zero difference could in principle round
    to an exact tie under one scale and not the other, so this is a tolerance check, not the
    stronger bit-identical claim used for the power-of-two scales above."""
    close = _walk(900)
    base = tsmomv(close)
    scaled = tsmomv(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] - scaled[m]).abs().max() < 1e-9


def test_fires_and_is_not_constant():
    close = _walk(900)
    out = tsmomv(close)
    fires = int(out.notna().sum())
    assert 0 < fires < len(out)
    assert out.dropna().nunique() > 1


def test_only_seven_possible_values():
    close = _walk(900)
    out = tsmomv(close).dropna()
    allowed = {-1.0, -2.0 / 3.0, -1.0 / 3.0, 0.0, 1.0 / 3.0, 2.0 / 3.0, 1.0}
    for v in out.unique():
        assert any(abs(v - a) < 1e-12 for a in allowed), v


def test_sign_zero_on_an_exact_flat_horizon():
    close = Series([100.0] * 10)
    out = tsmomv(close, length1=1, length2=2, length3=3)
    assert out.iloc[9] == pytest.approx(0.0, abs=1e-12)  # flat throughout -> 0, not NaN


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _walk(900)
    df = pd.DataFrame({"open": close, "high": close, "low": close,
                       "close": close, "volume": close})
    assert "tsmomv" in ta.Category["momentum"]
    out = df.ta.tsmomv()
    assert out.name == "TSMOMV_63_126_252"
    pd.testing.assert_series_equal(out, tsmomv(close))
    assert df.ta.tsmomv(length1=1, length2=2, length3=3).name == "TSMOMV_1_2_3"
