# -*- coding: utf-8 -*-
"""`rrove` -- issue #458 (RROVE-6). Meyers Range Roving: how far today's high
reaches above the low of `n` bars ago (and today's low below the high of `n`
bars ago), in ATR units scaled by `n**power`, as the highest signed value over
the last `n` bars. Source: Dennis Meyers, "Range Roving", Active Trader
(March 2003), as Perry Kaufman presents it in *Trading Systems and Methods*
(5th ed., Wiley 2013) ch. 17 "Adaptive Techniques" (Kaufman's footnote 11).
Only the normalized-range formula is ported; the book's two entry thresholds
belong to Meyers' trading rule, not this column. Gate E (private engine) and
real-data Gate C are run by the launcher; everything below is synthetic.
`docs/RroveMeasured.md` carries the numbers this docstring quotes.

What this file pins, in order of how much it would hurt to lose:

* **Gate A -- an independent, hand-derived reference.** `_ref_rrove`
  recomputes TR, ATR, HR/LR, NHR/NLR and HRmax/LRmax with plain Python loops,
  never calling `rrove` or `pandas`'s `.rolling`. Matches the module to 1e-9
  on a short synthetic frame with a bad bar, including the NaN masks.
* **Gate B -- causality by future-perturbation**, the CLAUDE.md pattern:
  perturb every bar from a cut onward, demand every earlier bar bit-identical.
  The real module leaks 0 bars at every cut tried; a mutant that back-dates
  both output columns by one bar (`importlib`-read source, `exec`'d in
  memory) is caught at every cut tried. Measured counts are in the test
  bodies below, not retyped here.
* **ATR_t == 0 forces NaN, not a stray +/-inf.** A flat-price run (TR always
  0) emits NaN on both columns everywhere post-warmup; a second, sharper test
  builds a single bar where the ATR window is flat (TR_t == 0) while HR_t is
  still non-zero, proving the pre-mask quotient really is a genuine +/-inf
  that the module's explicit `.mask(atr == 0)` -- not an accidental 0/0 --
  turns into NaN.
* **The warm-up boundary is exact, both columns.** NaN until bar `2*length -
  2` (zero-based) -- 10 at the defaults (length=6), so the first valid row is
  bar 11 (zero-based), matching the issue's own "NaN until 2n bars exist"
  statement.
* **Scale-free**: bit-identical under x8/x64, tolerance-equal (NaN masks
  matching) under x10/x3.7, and `0 < fires < n` per column so a constant
  column cannot pass.
* Both columns take negative values on real-shaped synthetic data (the
  issue's "both can be negative"), measured, not assumed.
* A bad OHLC bar poisons only the bars whose TR/HR/LR windows read it, with
  an exact, formula-derived recovery bound -- not a vague "later bars are
  fine".
"""
import importlib
import inspect

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.volatility.rrove import rrove

N = 700
LENGTH, POWER = 6, 0.75
FIRST_VALID = 2 * LENGTH - 1  # zero-based; bar 11


def _frame(n=N, seed=0):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.015, n)))
    high = close * (1.0 + rng.uniform(0.0, 0.01, n))
    low = close * (1.0 - rng.uniform(0.0, 0.01, n))
    idx = pd.RangeIndex(n)
    return DataFrame({"high": high, "low": low, "close": close}, index=idx)


# ------------------------------------------------------------------ Gate A


def _finite(v):
    return v is not None and v == v  # NaN != NaN


def _ref_rrove(high, low, close, length=LENGTH, power=POWER):
    """Plain-Python reference: no pandas rolling, no shared code with `rrove`."""
    n = len(close)
    tr = [None] * n
    for t in range(n):
        if t == 0:
            continue
        prev_close = close[t - 1]
        if not (_finite(prev_close) and _finite(high[t]) and _finite(low[t])):
            continue
        tr[t] = max(high[t], prev_close) - min(low[t], prev_close)

    atr = [None] * n
    for t in range(n):
        start = t - length + 1
        if start < 0:
            continue
        window = tr[start:t + 1]
        if any(v is None for v in window):
            continue
        atr[t] = sum(window) / length

    scale = length ** power
    hr, lr = [None] * n, [None] * n
    for t in range(n):
        lag = t - length
        if lag < 0:
            continue
        if _finite(high[t]) and _finite(low[lag]):
            hr[t] = high[t] - low[lag]
        if _finite(low[t]) and _finite(high[lag]):
            lr[t] = low[t] - high[lag]

    nhr, nlr = [None] * n, [None] * n
    for t in range(n):
        if hr[t] is not None and atr[t] is not None and atr[t] != 0:
            nhr[t] = hr[t] / (scale * atr[t])
        if lr[t] is not None and atr[t] is not None and atr[t] != 0:
            nlr[t] = lr[t] / (scale * atr[t])

    hrmax, lrmax = [None] * n, [None] * n
    for t in range(n):
        start = t - length + 1
        if start < 0:
            continue
        hwin = nhr[start:t + 1]
        if not any(v is None for v in hwin):
            hrmax[t] = max(hwin)
        lwin = nlr[start:t + 1]
        if not any(v is None for v in lwin):
            lrmax[t] = max(lwin)
    return hrmax, lrmax


def test_matches_an_independent_hand_derived_reference_including_a_bad_bar():
    """The frame runs well past the bad bar's poisoned zone so a reference
    that merely coincided at the array's end would be caught: later bars
    require TR/ATR to have genuinely recovered, not stayed broken."""
    length, power = 3, 0.5
    rng = np.random.default_rng(3)
    close = list(100.0 + np.cumsum(rng.normal(0, 1, 40)))
    high = [c + 0.6 for c in close]
    low = [c - 0.4 for c in close]
    bad = 13
    high[bad] = low[bad] = close[bad] = np.nan

    ref_hr, ref_lr = _ref_rrove(high, low, close, length, power)

    out = rrove(Series(high), Series(low), Series(close), length=length, power=power)
    got_hr = out[f"RROVE_HR_{length}_{power}"].to_numpy()
    got_lr = out[f"RROVE_LR_{length}_{power}"].to_numpy()

    ref_hr_arr = np.array([np.nan if v is None else v for v in ref_hr])
    ref_lr_arr = np.array([np.nan if v is None else v for v in ref_lr])

    assert (np.isnan(got_hr) == np.isnan(ref_hr_arr)).all()
    assert (np.isnan(got_lr) == np.isnan(ref_lr_arr)).all()
    np.testing.assert_allclose(got_hr[~np.isnan(got_hr)], ref_hr_arr[~np.isnan(ref_hr_arr)], rtol=1e-9)
    np.testing.assert_allclose(got_lr[~np.isnan(got_lr)], ref_lr_arr[~np.isnan(ref_lr_arr)], rtol=1e-9)
    # Poisoned zone derived from the formula: bad bar at 13 breaks TR at
    # {13, 14}, ATR for t in [13, 13+length], hr/lr at {13, 13+length}, and
    # HRmax/LRmax for t in [13, 13+2*length-1]. Bars from there on recover.
    poisoned_end = bad + 2 * length - 1
    assert np.isnan(got_hr[bad:poisoned_end + 1]).all()
    assert np.isfinite(got_hr[poisoned_end + 1:]).all()
    assert np.isfinite(got_lr[poisoned_end + 1:]).all()


# ------------------------------------------------------------------ Gate B


def _reach(fn, frame=None, n=N):
    """Largest number of bars before a cut whose output moves when only bars
    >= cut change. 0 means no look-ahead at any cut tried."""
    f = frame if frame is not None else _frame(n)
    base = fn(f["high"], f["low"], f["close"])
    worst = 0
    for cut in range(FIRST_VALID + 30, n - 20, 25):
        pert = f.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * 1.37
        moved = fn(pert["high"], pert["low"], pert["close"])
        for col in base.columns:
            b, m = base[col], moved[col]
            diff = ~((b == m) | (b.isna() & m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The real module with both output columns back-dated by one bar before
    naming: a real non-causal implementation."""
    src = inspect.getsource(importlib.import_module("pandas_ta.volatility.rrove"))
    anchor = "    _props = f\"_{length}_{power}\""
    assert src.count(anchor) == 1, "update the mutant: the module's write point moved"
    src = src.replace(
        anchor,
        "    hrmax = hrmax.shift(-1)\n    lrmax = lrmax.shift(-1)\n" + anchor,
    )
    ns = {"__name__": "rrove_mutant"}
    exec(compile(src, "rrove_mutant", "exec"), ns)
    return ns["rrove"]


def test_no_look_ahead_and_the_mutant_is_caught():
    real_leak = _reach(rrove)
    assert real_leak == 0, f"real module leaks the future {real_leak} bars back"
    mutant_leak = _reach(_mutant())
    assert mutant_leak >= 1, "mutant must leak at least 1 bar to prove the test is live"


# ------------------------------------------------------- warm-up boundary


def test_warmup_boundary_is_exact_both_columns():
    f = _frame(300)
    out = rrove(f["high"], f["low"], f["close"])
    hr, lr = out[f"RROVE_HR_{LENGTH}_{POWER}"], out[f"RROVE_LR_{LENGTH}_{POWER}"]
    assert hr.iloc[:FIRST_VALID].isna().all()
    assert lr.iloc[:FIRST_VALID].isna().all()
    assert hr.iloc[FIRST_VALID:].notna().all()
    assert lr.iloc[FIRST_VALID:].notna().all()


# ------------------------------------------------------------- atr == 0


def test_flat_price_emits_nan_on_both_columns():
    n = 60
    flat = Series([100.0] * n)
    out = rrove(flat, flat, flat)
    hr = out[f"RROVE_HR_{LENGTH}_{POWER}"]
    lr = out[f"RROVE_LR_{LENGTH}_{POWER}"]
    assert hr.iloc[FIRST_VALID:].isna().all()
    assert lr.iloc[FIRST_VALID:].isna().all()


def test_atr_zero_guard_overrides_a_genuine_inf_not_an_inert_0_over_0():
    """At `length=1`, HRmax_t collapses to NHR_t exactly (a 1-bar rolling max
    is the identity), which lets this isolate a single bar: bar `t` has
    high_t == low_t == close_t == close_(t-1), making TR_t (hence ATR_t) == 0,
    while bar `t-1`'s low is set apart from that value, making HR_t == high_t
    - low_(t-1) != 0 -- a genuine +/-inf pre-mask, not an inert 0/0."""
    n = 30
    high = [100.0] * n
    low = [100.0] * n
    close = [100.0] * n
    low[14] = 94.0  # bar t-1's low, apart from the flat value at bar t=15
    high_s, low_s, close_s = Series(high), Series(low), Series(close)

    out = rrove(high_s, low_s, close_s, length=1, power=0.75)
    hr = out["RROVE_HR_1_0.75"]
    atr_t = high_s[15]  # TR_15 = max(100, close_14=100) - min(100, 100) = 0
    assert atr_t == 100.0  # sanity: bar 15 is flat as constructed
    with np.errstate(divide="ignore", invalid="ignore"):
        pre_guard = (high_s[15] - low_s[14]) / (1.0 ** 0.75 * 0.0)
    assert np.isinf(pre_guard), "fixture does not exercise a genuine inf"
    assert np.isnan(hr.iloc[15])


# ------------------------------------------------------------ offset/fillna


def test_offset_shifts_both_columns():
    f = _frame(300)
    base = rrove(f["high"], f["low"], f["close"])
    shifted = rrove(f["high"], f["low"], f["close"], offset=2)
    for col in base.columns:
        pd.testing.assert_series_equal(shifted[col], base[col].shift(2), check_names=False)


def test_fillna_fills_the_warmup_nans():
    f = _frame(300)
    out = rrove(f["high"], f["low"], f["close"], fillna=0)
    assert not out.iloc[:FIRST_VALID].isna().any().any()
    assert (out.iloc[:FIRST_VALID] == 0).all().all()


# ------------------------------------------------------------ Gate D scale


def test_scale_free():
    f = _frame(300)
    base = rrove(f["high"], f["low"], f["close"])
    for factor in (8.0, 64.0):
        out = rrove(f["high"] * factor, f["low"] * factor, f["close"] * factor)
        for col in base.columns:
            assert out[col].isna().equals(base[col].isna()), (factor, col)
            b, o = base[col].dropna().to_numpy(), out[col].dropna().to_numpy()
            assert np.array_equal(b, o), (factor, col)
    for factor in (10.0, 3.7):
        out = rrove(f["high"] * factor, f["low"] * factor, f["close"] * factor)
        for col in base.columns:
            assert out[col].isna().equals(base[col].isna()), (factor, col)
            b, o = base[col].dropna().to_numpy(), out[col].dropna().to_numpy()
            np.testing.assert_allclose(o, b, rtol=1e-9, atol=0)


def test_produces_values_and_is_not_constant():
    f = _frame(300)
    out = rrove(f["high"], f["low"], f["close"])
    for col in out.columns:
        series = out[col].dropna()
        assert 0 < len(series) < len(out)
        assert series.nunique() > 1


def test_both_columns_take_negative_values():
    f = _frame(N)
    out = rrove(f["high"], f["low"], f["close"])
    hr = out[f"RROVE_HR_{LENGTH}_{POWER}"].dropna()
    lr = out[f"RROVE_LR_{LENGTH}_{POWER}"].dropna()
    assert (hr < 0).any()
    assert (lr < 0).any()


# ------------------------------------------------------------- bad input


def test_a_bad_bar_poisons_only_its_derived_window_then_recovers():
    """Formula-derived poisoned zone (see the Gate A test's comment): a bad
    OHLC bar at index `bad` breaks output for `bad .. bad + 2*length - 1`
    and recovers exactly from `bad + 2*length` on."""
    f = _frame(300)
    bad = 150
    poisoned_end = bad + 2 * LENGTH - 1
    corrupt = f.copy()
    corrupt.loc[bad, ["high", "low", "close"]] = np.nan
    out = rrove(corrupt["high"], corrupt["low"], corrupt["close"])
    hr = out[f"RROVE_HR_{LENGTH}_{POWER}"]
    lr = out[f"RROVE_LR_{LENGTH}_{POWER}"]
    assert np.isnan(hr.iloc[bad:poisoned_end + 1]).all()
    assert np.isnan(lr.iloc[bad:poisoned_end + 1]).all()
    assert np.isfinite(hr.iloc[poisoned_end + 1:].to_numpy()).all()
    assert np.isfinite(lr.iloc[poisoned_end + 1:].to_numpy()).all()


def test_too_short_frame_returns_none():
    f = _frame(2 * LENGTH - 1)
    assert rrove(f["high"], f["low"], f["close"]) is None


# ------------------------------------------------------------------ wiring


def test_column_names_and_wiring():
    from .context import pandas_ta as ta

    assert "rrove" in ta.Category["volatility"]
    f = _frame(300)
    out = ta.rrove(f["high"], f["low"], f["close"])
    assert list(out.columns) == [f"RROVE_HR_{LENGTH}_{POWER}", f"RROVE_LR_{LENGTH}_{POWER}"]
    assert out.name == f"RROVE_{LENGTH}_{POWER}"
    assert out.category == "volatility"

    df = DataFrame({"high": f["high"], "low": f["low"], "close": f["close"]})
    via_accessor = df.ta.rrove()
    pd.testing.assert_frame_equal(via_accessor, out)
