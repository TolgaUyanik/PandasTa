# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.hvbal` -- O'Neil's heavy-volume up/down day
balance (issue #469): over the last 25 bars, (count of up-closing days on
above-(50-bar-average) volume) minus (count of down-closing days on
above-average volume), divided by 25. Measurements in
`docs/HvbalMeasured.md`.

What these tests pin, in order of how much it would hurt to lose them:

* CAUSALITY by future-perturbation: rewrite every close/volume bar from a
  cut point onward, demand bars before the cut stay bit-identical, over many
  cut points. A one-bar look-ahead mutant (`inspect.getsource`, the final
  result shifted forward with `.shift(-1)`, `exec`'d in memory) is caught.
* SCALE-FREE: invariant to a positive rescale of `close` alone (the up/down
  read is a diff SIGN) and of `volume` alone (the heavy read is a strict
  comparison against a linear mean) -- bit-identical at x8/x64, within
  tolerance at x10/x3.7 for each factor applied independently. Not constant,
  `0 < fires < n`. A deliberately crafted near-tie (`volume_t` one ULP above
  a flat 50-bar window) shows the comparison is NOT bit-exact-guaranteed at
  a non-power-of-two factor -- it can flip a bar's contribution between
  `{+1, 0}` or `{-1, 0}`, but a volume rescale alone can never flip `+1` to
  `-1` directly, since direction comes only from `close`.
* CORRECTNESS against an independent per-bar loop built straight from the
  issue's formula, plus a hand-computed short window.
* NaN placement: NaN before bar index 74 (`adv + length - 1` at the
  defaults, the 75th bar), and NaN again wherever any of the last 25 daily
  contributions is itself NaN (a volume or close NaN propagated 25 bars
  forward through the rolling sum).
* Wiring: `Category`, the accessor forwards `volume` under its own name
  (not silently reusing `close`), and the column name `HVBAL_25_50`.
"""
import importlib
import inspect

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.volume.hvbal import hvbal

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _volume(n=N, seed=1):
    rng = np.random.default_rng(seed)
    return Series(np.round(rng.lognormal(10.0, 0.6, n)), index=pd.RangeIndex(n))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


# ------------------------------------------------------------ correctness


def test_hand_computed_window():
    # adv=3 (needs 3 prior volumes), length=4; 8 bars total so the window is tight.
    close = Series([10.0, 11.0, 10.5, 10.5, 12.0, 11.0, 13.0, 12.5])
    volume = Series([100.0, 100.0, 100.0, 300.0, 50.0, 400.0, 10.0, 500.0])
    out = hvbal(close, volume, length=4, adv=3)
    # avg_volume_t = mean(volume[t-3:t]); heavy_t = volume_t > avg_volume_t
    # bar 3: avg=mean(100,100,100)=100, vol=300>100 heavy; diff=10.5-10.5=0 -> 0
    # bar 4: avg=mean(100,100,300)=166.67, vol=50 not heavy -> 0
    # bar 5: avg=mean(100,300,50)=150, vol=400>150 heavy; diff=11-12<0 -> -1
    # bar 6: avg=mean(300,50,400)=250, vol=10 not heavy -> 0
    # bar 7: avg=mean(50,400,10)=153.33, vol=500>153.33 heavy; diff=12.5-13<0 -> -1
    # sum over bars 4..7 (length=4) = 0 + -1 + 0 + -1 = -2; /4 = -0.5
    assert out.iloc[7] == pytest.approx(-0.5, abs=1e-12)


def test_matches_an_independent_loop():
    close = _close(300).values
    volume = _volume(300).values
    length, adv = 25, 50
    n = len(close)
    contrib = np.full(n, np.nan)
    for t in range(n):
        if t < 1 or t - adv < 0:
            continue
        window = volume[t - adv:t]
        if np.isnan(window).any() or np.isnan(volume[t]) or np.isnan(close[t]) or np.isnan(close[t - 1]):
            continue
        avg = window.mean()
        heavy = volume[t] > avg
        d = close[t] - close[t - 1]
        if heavy and d > 0:
            contrib[t] = 1.0
        elif heavy and d < 0:
            contrib[t] = -1.0
        else:
            contrib[t] = 0.0
    ref = np.full(n, np.nan)
    for t in range(length - 1, n):
        window = contrib[t - length + 1:t + 1]
        if np.isnan(window).any():
            continue
        ref[t] = window.sum() / length
    out = hvbal(Series(close), Series(volume), length=length, adv=adv)
    assert (np.isnan(ref) == out.isna().values).all()
    m = ~np.isnan(ref)
    np.testing.assert_allclose(out.values[m], ref[m], rtol=1e-9)


def test_strict_comparison_and_unchanged_close_counts_for_nothing():
    close = Series([10.0] * 60)  # never moves: every diff is exactly 0
    volume = Series([100.0] * 55 + [1000.0] * 5)
    out = hvbal(close, volume, length=5, adv=50)
    assert (out.dropna() == 0.0).all()


def test_equal_to_average_is_not_heavy():
    close = Series([10.0, 11.0] * 30)
    volume = Series([100.0] * 60)  # constant volume: never strictly above its own mean
    out = hvbal(close, volume, length=5, adv=50)
    assert (out.dropna() == 0.0).all()


# ------------------------------------------------------------------ NaN


def test_first_valid_bar_is_index_74():
    close = _close(120)
    volume = _volume(120)
    out = hvbal(close, volume)  # defaults: length=25, adv=50
    assert out.iloc[:74].isna().all()
    assert out.iloc[74:].notna().all()


def test_nan_volume_propagates_through_the_rolling_sum():
    close = _close(160)
    volume = _volume(160)
    volume.iloc[90] = np.nan  # inside the heavy-volume window for several later bars
    out = hvbal(close, volume)
    clean = hvbal(close, _volume(160))
    moved_to_nan = out.isna() & clean.notna()
    assert moved_to_nan.any()


def test_bounded_in_minus_one_one():
    out = hvbal(_close(), _volume()).dropna()
    assert (out.to_numpy() >= -1.0 - 1e-9).all()
    assert (out.to_numpy() <= 1.0 + 1e-9).all()


def test_produces_values_and_is_not_constant():
    out = hvbal(_close(), _volume()).dropna()
    assert len(out) > 0 and out.nunique() > 1


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.volume.hvbal")


def _mutant():
    """The module with its final result shifted one bar AHEAD: a real non-causal implementation."""
    src = inspect.getsource(_REAL)
    line = '    result.name = f"HVBAL_{length}_{adv}"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    ns = {"__name__": "hvbal_mutant"}
    exec(compile(src, "hvbal_mutant", "exec"), ns)
    return ns["hvbal"]


def _moved(a, b):
    if not (a.isna() == b.isna()).all():
        return True
    m = a.notna()
    return bool(((a[m] != b[m]) & m).to_numpy().any())


def _leaks(fn, n=N):
    close = _close(n)
    volume = _volume(n)
    base = fn(close, volume)
    other_close = _close(n, seed=77)
    other_volume = _volume(n, seed=88)
    hits = 0
    for cut in range(100, n - 20, 35):
        pc, pv = close.copy(), volume.copy()
        pc.iloc[cut:] = other_close.iloc[cut:].values
        pv.iloc[cut:] = other_volume.iloc[cut:].values * 50.0
        moved = fn(pc, pv)
        if _moved(base.iloc[:cut], moved.iloc[:cut]):
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(hvbal) == 0


def test_mutant_is_caught():
    assert _leaks(_mutant()) >= 1


# -------------------------------------------------------------------- scale


def test_scale_free_price_only():
    close, volume = _close(), _volume()
    base = hvbal(close, volume)
    for f in (8.0, 64.0):
        assert _same(hvbal(close * f, volume), base), f
    for f in (10.0, 3.7):
        out = hvbal(close * f, volume)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=0)


def test_scale_free_volume_only():
    close, volume = _close(), _volume()
    base = hvbal(close, volume)
    for f in (8.0, 64.0):
        assert _same(hvbal(close, volume * f), base), f
    for f in (10.0, 3.7):
        out = hvbal(close, volume * f)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=0)


def test_near_tie_volume_rescale_is_not_bit_exact_by_guarantee():
    """`heavy_t = volume_t > mean(window)` is linear in REAL arithmetic under
    any positive volume rescale, but the 50-term sum behind the mean is NOT
    bit-associative with scaling the sum in FLOATING POINT -- the module
    docstring's SCALE-FREE paragraph documents this, it is not something this
    formula is exempt from (same rounding risk `rd_obv_dev5.py` carries for
    its own SMA-linearity claim). This constructs the sharpest possible
    near-tie -- a flat 50-bar window with `volume_t` exactly one ULP above
    its own mean -- directly, rather than relying on a random walk where such
    a tie would essentially never occur by chance.

    `docs/measure_hvbal.py`'s `near_tie_probe()` shows this near-tie actually
    DOES flip from heavy to not-heavy under several non-power-of-two factors
    (k=7.1, 1000.3, 0.37) on this machine -- not merely a theoretical risk.
    That exact set of flipping factors is a CPU/numpy-kernel artifact (sum
    order), not pinned here. What IS pinned, and holds regardless of which
    factors flip: a volume-rescale-induced change can only move a day's
    contribution between {+1, 0} or between {-1, 0} -- it can NEVER flip a
    day directly from +1 to -1, because the up/down direction comes from
    `close.diff()`'s sign alone and a volume rescale never touches `close`.
    """
    close = pd.Series([100.0] * 50 + [101.0])  # an up day at the final bar
    flat = 1234.0
    volume = pd.Series([flat] * 50 + [np.nextafter(flat, np.inf)])
    base = hvbal(close, volume, length=1, adv=50)
    assert base.iloc[-1] == pytest.approx(1.0)  # heavy + up day -> +1 / 1 = 1.0

    for k in (7.1, 1000.3, 0.37, 3.7, 10.0, 1.3, 2.5, 9.9, 1.1, 5.5):
        # length=1, so the ratio IS this single day's contribution -- not a claim about
        # the aggregate 25-bar HVBAL ratio.
        out = hvbal(close, volume * k, length=1, adv=50)
        assert out.iloc[-1] in (pytest.approx(1.0), pytest.approx(0.0)), \
            f"k={k}: a volume-only rescale must never flip an up day to -1.0"


# -------------------------------------------------------------------- wiring


def test_is_wired_into_category():
    assert "hvbal" in ta.Category["volume"]


def test_misaligned_index_raises():
    close = _close(80)
    volume = _volume(80)
    volume.index = volume.index + 1
    with pytest.raises(ValueError):
        hvbal(close, volume)


def test_accessor_forwards_volume_under_its_own_name(monkeypatch):
    """The `supertrend` failure mode: a keyword silently forwarded under
    the wrong name, which `hasattr` cannot see."""
    df = pd.DataFrame({
        "close": _close(120).values,
        "volume": _volume(120, seed=2).values,
        "high": _close(120).values,
        "low": _close(120).values,
        "open": _close(120).values,
    })
    seen = {}
    real = ta.volume.hvbal

    def spy(close, volume, length=None, adv=None, offset=None, **kwargs):
        seen["close_is_close"] = close.equals(df["close"])
        seen["volume_is_volume"] = volume.equals(df["volume"])
        return real(close, volume, length=length, adv=adv, offset=offset, **kwargs)

    monkeypatch.setattr("pandas_ta.core.hvbal", spy)
    df.ta.hvbal()
    assert seen["close_is_close"]
    assert seen["volume_is_volume"]
