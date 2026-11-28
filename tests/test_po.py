# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.momentum.po` -- Mel Widner's Projection Oscillator,
"Signaling Change with Projection Bands", TASC July 1995 (#429), as transcribed on
ProRealCode:

    UPPER = max(high[k] + k * slope(high, n)),  LOWER = min(low[k] + k * slope(low, n))
    PO = 100 * (close - LOWER) / (UPPER - LOWER)

Before #429 the module computed `100 * (close - linreg) / epsilon` -- a different
indicator, scaled by `non_zero_range(lr, lr)`. The two places the module departs from
the transcription's code (an `n`-bar window, lows carried forward with `+ k * SL`) are
stated in its docstring. Measurements are in `docs/PoMeasured.md`.

What these tests pin, in order of how much it would hurt to lose them:

* CORRECTNESS against a loop that fits each window with `numpy.polyfit`, independent of
  `linreg`, at two lengths; and against a hand-computed 3-bar fixture.
* BOUNDED: 0 <= PO <= 100 by construction (UPPER >= high >= close >= low >= LOWER).
* CAUSALITY by future-perturbation, plus a mutant (`shift(k)` turned into
  `shift(-k)`) proved live and caught.
* SCALE-FREE under x8/x64 (bit-identical) and x10/x3.7 (tolerance), `0 < fires < n`.
* Wiring: the accessor reads high/low/close; column `PO_14`.
"""
import importlib
import types

import numpy as np
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.momentum.po import po


def _hlc(n=600, seed=3, sigma=0.015):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    h = c * (1.0 + np.abs(rng.normal(0, 0.006, n)))
    l = c * (1.0 - np.abs(rng.normal(0, 0.006, n)))
    return Series(h), Series(l), Series(c)


def _reference(h, l, c, n):
    h, l, c = (np.asarray(x, float) for x in (h, l, c))
    out = np.full(len(c), np.nan)
    x = np.arange(n, dtype=float)
    for t in range(n - 1, len(c)):
        sh = np.polyfit(x, h[t - n + 1:t + 1], 1)[0]
        sl = np.polyfit(x, l[t - n + 1:t + 1], 1)[0]
        up = max(h[t - k] + k * sh for k in range(n))
        lo = min(l[t - k] + k * sl for k in range(n))
        out[t] = 100.0 * (c[t] - lo) / (up - lo)
    return out


@pytest.mark.parametrize("length", [14, 5])
def test_matches_an_independent_polyfit_loop(length):
    h, l, c = _hlc()
    out = po(h, l, c, length=length)
    exp = _reference(h, l, c, length)
    assert (out.isna().values == np.isnan(exp)).all()
    m = ~np.isnan(exp)
    np.testing.assert_allclose(out.values[m], exp[m], rtol=1e-9, atol=1e-9)


def test_hand_computed_three_bar_fixture():
    # highs 10, 12, 11 -> slope 0.5; lows 8, 9, 10 -> slope 1.0; close 10.5
    # UPPER = max(11, 12 + 0.5, 10 + 1.0) = 12.5
    # LOWER = min(10, 9 + 1.0, 8 + 2.0) = 10
    # PO = 100 * (10.5 - 10) / (12.5 - 10) = 20
    h, l, c = Series([10.0, 12.0, 11.0]), Series([8.0, 9.0, 10.0]), Series([9.0, 10.0, 10.5])
    out = po(h, l, c, length=3)
    assert out.iloc[:2].isna().all()
    assert out.iloc[2] == pytest.approx(20.0, abs=1e-12)


def test_bounded_zero_to_hundred_and_default_name():
    h, l, c = _hlc(sigma=0.03)
    out = po(h, l, c)
    assert out.name == "PO_14"
    d = out.dropna()
    assert ((d >= -1e-9) & (d <= 100 + 1e-9)).all()


def test_flat_bars_give_nan():
    s = Series([5.0] * 30)
    assert po(s, s, s).dropna().empty


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.momentum.po")
OFFSETS = range(40, 580, 45)


def _leaks(fn):
    h, l, c = _hlc()
    base = fn(h, l, c)
    oh, ol, oc = _hlc(seed=99)
    hits = 0
    for j in OFFSETS:
        ph, pl, pc = h.copy(), l.copy(), c.copy()
        ph.iloc[j:], pl.iloc[j:], pc.iloc[j:] = oh.iloc[j:].values, ol.iloc[j:].values, oc.iloc[j:].values
        a, b = base.iloc[:j], fn(ph, pl, pc).iloc[:j]
        if not (a.isna() == b.isna()).all() or (a[a.notna()] != b[a.notna()]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(po) == 0


def test_lead_mutant_is_caught():
    src = open(_REAL.__file__, encoding="utf-8").read()
    old = "high.shift(k) + k * slope_high"
    assert src.count(old) == 1
    mod = types.ModuleType("po_mutant")
    exec(compile(src.replace(old, "high.shift(-k) + k * slope_high"), "po_mutant", "exec"), mod.__dict__)
    h, l, c = _hlc()
    assert not mod.po(h, l, c).equals(po(h, l, c))  # live
    # caught at most offsets, not all: a lead hides when the perturbed bar does not win the band's max/min (measured: 10 of 12 offsets)
    assert _leaks(mod.po) > len(OFFSETS) // 2


# ------------------------------------------------------------- scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_bit_identical_under_power_of_two_scaling(k):
    h, l, c = _hlc()
    assert po(h * k, l * k, c * k).equals(po(h, l, c))


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_invariant_under_other_scaling(k):
    h, l, c = _hlc()
    base, out = po(h, l, c), po(h * k, l * k, c * k)
    assert (out.isna() == base.isna()).all()
    np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=1e-9)
    assert 0 < base.notna().sum() < len(base)
    assert base.dropna().nunique() > 100


def test_accessor():
    h, l, c = _hlc(n=200)
    df = DataFrame({"open": c, "high": h, "low": l, "close": c})
    assert df.ta.po().equals(po(h, l, c))
    assert "po" in ta.Category["momentum"]
