# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.performance.basedepth` -- the largest decline from a
high to a later low, as a fraction of that high, inside the trailing 35-bar
window (issue #464, BASEDEPTH-35; O'Neil (2009) ch. 2 base-pattern depth).
Measurements are in docs/BasedepthMeasured.md.

What these pin, in order of how much it would hurt to lose:

* CORRECTNESS against an independent, literal double loop built straight
  from the issue's own formula (`max over i <= j of 1 - low_j/high_i`), not
  from the module's vectorized `sliding_window_view` + `np.maximum.accumulate`
  implementation -- a true Gate A oracle, plus a hand-derived fixture whose
  value is known before the module ever ran.
* A DOMAIN GUARD the running-max shortcut needs that the issue's own
  "equivalent form" wording glosses over: maximizing `high_i` to maximize
  `1 - low_j/high_i` only holds for `low_j >= 0` -- for a negative low the
  optimal `i` is the SMALLEST high in range, not the largest, and the
  shortcut would silently return the wrong number instead of NaN
  (`test_negative_low_is_nan_not_the_wrong_number`, a review-round-1 catch:
  a hand-built counterexample where the literal loop gives 1.5 and the
  unguarded shortcut would have given 1.05).
* CAUSALITY by future-splice: bars before a perturbation point J stay
  bit-identical whether or not the frame's tail is an unrelated series, at
  every swept J, and a mutant (`.shift(-1)` inserted on the raw result
  before naming, reading one bar into the future) is proved live and caught
  at every J. A second, magnitude-blind splice (bar J forced to NaN rather
  than merely rescaled) separately pins that the validity mask itself reads
  no bar >= J, which a magnitude-only perturbation cannot see.
* SCALE-FREE: bit-identical under an exact power-of-two rescale (x8/x64),
  within a tight tolerance under a non-power-of-two rescale (x10/x3.7).
* The NaN rules: warm-up (< 35 bars), a non-finite high/low anywhere in the
  window, a non-positive high anywhere in the window, and (per the domain
  guard above) a negative low anywhere in the window.
* Reachability (a non-constant output on a random synthetic frame) and the
  wiring (`Category`, the accessor, warm-up length, column name, offset,
  fillna).
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

_REAL = importlib.import_module("pandas_ta.performance.basedepth")
basedepth = _REAL.basedepth


# ---------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------
def _walk(n=600, seed=11, start=100.0, sigma=0.015):
    """A synthetic OHLC-consistent walk: low <= high per bar by construction."""
    rng = np.random.default_rng(seed)
    close = start * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    spread = close * np.abs(rng.normal(0.0, 0.008, n))
    high = close + spread * rng.uniform(0.2, 1.0, n)
    low = close - spread * rng.uniform(0.2, 1.0, n)
    return Series(high), Series(low)


# ---------------------------------------------------------------------
# Gate A -- correctness
# ---------------------------------------------------------------------
def _oracle(h, l, length):
    """Literal double loop straight from the issue's own formula: for every
    window, for every low bar j, scan every peak bar i <= j and take the
    best decline -- O(length^2) per bar, deliberately not the module's
    running-max shortcut."""
    hv, lv = h.to_numpy(dtype=float), l.to_numpy(dtype=float)
    n = len(hv)
    out = np.full(n, np.nan)
    for t in range(length - 1, n):
        wh = hv[t - length + 1: t + 1]
        wl = lv[t - length + 1: t + 1]
        if not (np.all(np.isfinite(wh)) and np.all(np.isfinite(wl)) and np.all(wh > 0)):
            continue
        best = -np.inf
        for j in range(length):
            for i in range(j + 1):
                best = max(best, 1.0 - wl[j] / wh[i])
        out[t] = best
    return out


def test_matches_a_literal_double_loop():
    h, l = _walk(n=150, seed=7)
    out = basedepth(h, l, length=35)
    ref = _oracle(h, l, 35)
    assert (np.isnan(ref) == out.isna().values).all()
    m = ~np.isnan(ref)
    assert m.sum() > 0
    np.testing.assert_allclose(out.values[m], ref[m], rtol=1e-12, atol=1e-12)


def test_hand_derived_value():
    """A hand-built 4-bar window (length=4): the peak and low are known
    before the module ever ran."""
    # bars: high = [10, 20, 12, 11], low = [9, 19, 6, 11]
    # window j=0: peak=10, decline=1-9/10=0.10
    # window j=1: peak=max(10,20)=20, decline=1-19/20=0.05
    # window j=2: peak=max(10,20,12)=20, decline=1-6/20=0.70  <- the max
    # window j=3: peak=max(10,20,12,11)=20, decline=1-11/20=0.45
    high = Series([10.0, 20.0, 12.0, 11.0])
    low = Series([9.0, 19.0, 6.0, 11.0])
    out = basedepth(high, low, length=4)
    assert out.iloc[3] == pytest.approx(0.70, abs=1e-12)


def test_peak_and_low_may_be_the_same_bar():
    """A single bar's own high-to-low range must be a candidate: a window
    where the biggest decline is bar 2's own high=20/low=2 (dropping
    immediately within the bar), not any cross-bar pair."""
    high = Series([10.0, 10.0, 20.0, 10.0])
    low = Series([9.0, 9.0, 2.0, 9.0])
    out = basedepth(high, low, length=4)
    # j=2 (i=j=2): peak=max(10,10,20)=20, decline=1-2/20=0.90 -- the max
    assert out.iloc[3] == pytest.approx(0.90, abs=1e-12)


def test_short_input_returns_none():
    h, l = _walk(n=20, seed=1)
    assert basedepth(h, l, length=35) is None


def test_negative_low_is_nan_not_the_wrong_number():
    """The running-max shortcut's optimality argument (maximize `high_i` to
    maximize `1 - low_j/high_i`) only holds for `low_j >= 0`: for a
    negative low, `low_j/high_i` is negative, and a LARGER `high_i` pushes
    that ratio TOWARD zero, which DECREASES `1 - low_j/high_i`. On
    high=[100,10,10], low=[-5,-5,-5] (length=3, low <= high throughout),
    the issue's own literal double loop picks i=1 (the SMALLEST high, not
    the largest): decline = 1-(-5)/10 = 1.5, bigger than i=0's
    1-(-5)/100 = 1.05 -- so the running-max shortcut (which always picks
    high_i=100) would silently return 1.05, the wrong number, instead of
    this real OHLC-impossible domain reading NaN."""
    high = Series([100.0, 10.0, 10.0])
    low = Series([-5.0, -5.0, -5.0])
    ref = _oracle(high, low, 3)
    assert not np.isnan(ref[2])  # the literal formula itself is defined (1.5)
    assert ref[2] == pytest.approx(1.5, abs=1e-12)
    out = basedepth(high, low, length=3)
    assert np.isnan(out.iloc[2])  # the module refuses the domain instead of answering 1.05


# ---------------------------------------------------------------------
# Gate B -- causality
# ---------------------------------------------------------------------
def _load_mutant():
    old = "    result = Series(out, index=high.index)"
    new = "    result = Series(out, index=high.index).shift(-1)"
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_basedepth_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


OFFSETS = range(100, 580, 40)  # past the 35-bar warm-up


def _leaks(fn, base_h, base_l):
    """A splice probe tuned to this indicator's own shape: it is a MAX over
    a window, so a splice that merely swaps in unrelated-but-similarly-scaled
    data at one bar often does not move the max at all (the window's
    argmax can live elsewhere) -- that would make a one-bar-ahead mutant
    statistically invisible, not absent. Forcing bar `j` to an EXTREME,
    unmissable decline (a tiny low under an inflated high) guarantees
    `basedepth` at bar `j` becomes the dominant candidate in every window
    that contains it, so any read of bar `j` from a bar < j is detectable
    with certainty, not just likelihood."""
    base = fn(base_h, base_l)
    hits = 0
    for j in OFFSETS:
        sh, sl = base_h.copy(), base_l.copy()
        sh.iloc[j] = sh.iloc[j] * 5.0
        sl.iloc[j] = sl.iloc[j] * 0.001
        out = fn(sh, sl)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def _leaks_validity(fn, base_h, base_l):
    """`_leaks` only perturbs MAGNITUDE at the splice point; it can't see a
    bug confined to the validity mask (e.g. an off-by-one between the slice
    checked for NaN/<=0/<0 and the slice reduced into the decline), since a
    magnitude-only perturbation never changes which bars are NaN or
    non-finite. This probe instead makes bar `j` itself NaN and checks that
    NaN never reaches an output position < j."""
    base = fn(base_h, base_l)
    hits = 0
    for j in OFFSETS:
        sh, sl = base_h.copy(), base_l.copy()
        sh.iloc[j] = np.nan
        out = fn(sh, sl)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    ah, al = _walk(600, seed=1)
    assert _leaks(lambda h, l: basedepth(h, l, length=35), ah, al) == 0


def test_real_module_never_reads_a_future_nan_either():
    ah, al = _walk(600, seed=1)
    assert _leaks_validity(lambda h, l: basedepth(h, l, length=35), ah, al) == 0


def test_lookahead_mutant_is_caught():
    mod = _load_mutant()
    ah, al = _walk(600, seed=1)
    mut = lambda h, l: mod.basedepth(h, l, length=35)  # noqa: E731
    real_out = basedepth(ah, al, length=35)
    mut_out = mut(ah, al)
    assert not mut_out.equals(real_out)  # live

    hits = _leaks(mut, ah, al)
    assert hits == len(OFFSETS), f"mutant caught at only {hits} of {len(OFFSETS)} J"


# ---------------------------------------------------------------------
# Gate D -- scale-free
# ---------------------------------------------------------------------
@pytest.mark.parametrize("k", [8.0, 64.0])
def test_price_scale_is_bit_identical(k):
    """Every window element scales to exactly k*value under slicing; the
    running max picks an existing, exactly k-scaled element; and IEEE-754
    division of two operands both scaled by the same exact power-of-two k
    returns a bit-identical quotient -- measured
    (docs/measure_basedepth_cpu.py): max absolute difference 0.0 on every
    co-finite cell, for both x8 and x64."""
    h, l = _walk(seed=4)
    base = basedepth(h, l, length=35)
    scaled = basedepth(h * k, l * k, length=35)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m].to_numpy() == scaled[m].to_numpy()).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_scale_stays_within_a_tiny_tolerance(k):
    """At a non-power-of-two rescale the division is no longer exact
    bit-for-bit, so this stays a tiny-tolerance claim -- measured
    (docs/measure_basedepth_cpu.py): max absolute difference far below
    1e-9 for both x10 and x3.7."""
    h, l = _walk(seed=4)
    base = basedepth(h, l, length=35)
    scaled = basedepth(h * k, l * k, length=35)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    np.testing.assert_allclose(base[m].to_numpy(), scaled[m].to_numpy(), rtol=1e-9, atol=1e-9)


# ---------------------------------------------------------------------
# NaN rules
# ---------------------------------------------------------------------
def test_nan_in_window_propagates_to_the_whole_window():
    h, l = _walk(n=100, seed=3)
    h.iloc[50] = np.nan
    out = basedepth(h, l, length=35)
    # bar 50's NaN poisons every window that contains index 50: bars 50..84
    assert out.iloc[50:85].isna().all()
    assert out.iloc[85:].notna().all()


def test_non_positive_high_in_window_is_nan():
    h, l = _walk(n=100, seed=3)
    h.iloc[60] = 0.0
    out = basedepth(h, l, length=35)
    assert out.iloc[60:95].isna().all()
    assert out.iloc[95:].notna().all()


# ---------------------------------------------------------------------
# Gate C -- reachability
# ---------------------------------------------------------------------
def test_fires_and_is_not_constant():
    h, l = _walk(seed=4)
    out = basedepth(h, l, length=35)
    fired = out.dropna()
    assert 0 < len(fired) < len(out)
    assert fired.nunique() > 1
    assert np.isfinite(fired.to_numpy()).all()
    assert (fired >= 0).all()  # valid OHLC: low <= high, so i=j alone gives >= 0
    assert (fired < 1).all()


# ---------------------------------------------------------------------
# wiring
# ---------------------------------------------------------------------
def test_default_length_in_name():
    h, l = _walk(seed=5)
    out = basedepth(h, l)
    assert out.name == "BASEDEPTH_35"


def test_custom_length_in_name():
    h, l = _walk(seed=5)
    out = basedepth(h, l, length=10)
    assert out.name == "BASEDEPTH_10"


def test_warmup_is_length_minus_1_bars():
    h, l = _walk(n=200, seed=2)
    out = basedepth(h, l, length=35)
    assert out.iloc[:34].isna().all()
    assert out.iloc[34:].notna().all()


def test_offset_shifts_the_series():
    h, l = _walk(n=200, seed=6)
    base = basedepth(h, l, length=35)
    shifted = basedepth(h, l, length=35, offset=1)
    pd.testing.assert_series_equal(shifted, base.shift(1), check_names=False)


def test_fillna_fills_the_warmup_nans():
    h, l = _walk(n=200, seed=6)
    out = basedepth(h, l, length=35, fillna=0)
    assert not out.isna().any()
    assert (out.iloc[:34] == 0).all()


def test_fill_method_bfill_and_bad_value_raises():
    h, l = _walk(n=200, seed=6)
    out = basedepth(h, l, length=35, fill_method="bfill")
    assert not out.iloc[:34].isna().any()
    with pytest.raises(ValueError):
        basedepth(h, l, length=35, fill_method="nope")


def test_registered_in_category_and_has_an_accessor():
    import pandas_ta as ta
    assert "basedepth" in ta.Category["performance"]
    df = pd.DataFrame({"high": _walk(n=200, seed=9)[0], "low": _walk(n=200, seed=9)[1]})
    out = df.ta.basedepth()
    assert out.name == "BASEDEPTH_35"
