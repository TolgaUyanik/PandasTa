# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.trmv` -- Kaufman's True-Range-scaled
Momentum-Volume (issue #457): an n-bar price change divided by a p-bar
simple average of true range, weighted by an n-bar average volume over a
longer m-bar average volume. Measurements are in docs/TrmvMeasured.md.

What these pin, in order of how much it would hurt to lose:

* CAUSALITY by future-perturbation: rewrite every bar from `j` onward,
  demand bars `[0:j]` bit-identical, over 30 offsets. Two look-ahead
  mutants (TR shifted ahead, and the volume-n window shifted ahead), each
  `importlib`-read and `exec`'d in memory, are proved live, then caught at
  every offset.
* CORRECTNESS: a hand-derived 4-bar value (n=1, p=2, m=2, no wicks so
  TR == |close.diff()|) and an independent per-bar loop at the defaults.
* The explicit NaN-on-zero-denominator rule, in the one regime where it is
  not just pandas' ordinary 0/0: with `n` outside `[1, min(p, m)]`, the
  momentum window is no longer a subset of the ATR/volume windows, so a
  zero ATR or a zero average volume can coincide with a NONZERO numerator
  -- which would otherwise be a real `+-inf`, not a harmless `0/0`.
* NaN propagation: a single NaN inside any rolling window NaNs every bar
  that window reaches, and nothing else.
* SCALE-FREE on both axes independently -- price (high/low/close) and
  volume: bit-identical under x8/x64, within 1e-10 under x10/x3.7.
* Gate C (synthetic): fires on most bars, not a constant.
* Wiring: `Category`, the accessor, and the column name `TRMV_10_20_60`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.volume.trmv import trmv


def _walk(n=1200, seed=7, sigma=0.02, tick=0.01):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    spread = np.abs(rng.normal(0.0, 0.3, n))
    high, low = close + spread, close - spread
    if tick:
        close = np.round(close / tick) * tick
        high = np.round(high / tick) * tick
        low = np.round(low / tick) * tick
    volume = rng.integers(1e5, 1e6, n).astype(float)
    return Series(high), Series(low), Series(close), Series(volume)


# ------------------------------------------------------------ correctness


def test_hand_derived_value():
    """No wicks (high == low == close), so TR == |close.diff()|, isolating
    the SMA/volume-ratio arithmetic. n=1, p=2, m=2.

    closes = [100, 103, 101, 108]; TR = [NaN, 3, 2, 7].
    atr_sma[2] = mean(3, 2) = 2.5; atr_sma[3] = mean(2, 7) = 4.5.
    mom = close.diff(1) = [NaN, 3, -2, 7].
    volumes = [1000, 2000, 1500, 3000]; vol_n (n=1) = volume itself;
    vol_m (m=2) = [NaN, 1500, 1750, 2250].
    TRMV[2] = (-2/2.5) * (1500/1750) = (-4/5)*(6/7) = -24/35.
    TRMV[3] = (7/4.5) * (3000/2250) = (14/9)*(4/3) = 56/27.
    """
    close = Series([100.0, 103.0, 101.0, 108.0])
    volume = Series([1000.0, 2000.0, 1500.0, 3000.0])
    out = trmv(close, close, close, volume, n=1, p=2, m=2)
    assert out.iloc[0:2].isna().all()
    assert out.iloc[2] == pytest.approx(-24.0 / 35.0, abs=1e-12)
    assert out.iloc[3] == pytest.approx(56.0 / 27.0, abs=1e-12)


def test_matches_an_independent_per_bar_loop():
    high, low, close, volume = _walk(400, seed=3)
    n, p, m = 10, 20, 60
    out = trmv(high, low, close, volume, n=n, p=p, m=m)
    h, l, c, v = high.values, low.values, close.values, volume.values
    pc = np.r_[np.nan, c[:-1]]
    tr = np.maximum(h, pc) - np.minimum(l, pc)
    for t in (100, 200, 300, 399):
        atr = np.mean(tr[t - p + 1: t + 1])
        vn = np.mean(v[t - n + 1: t + 1])
        vm = np.mean(v[t - m + 1: t + 1])
        expected = (c[t] - c[t - n]) / atr * (vn / vm)
        assert out.iloc[t] == pytest.approx(expected, rel=1e-9)


def test_atr_zero_with_nonzero_momentum_is_nan_not_inf():
    """n=5 > p=2: the momentum window is no longer a subset of the ATR
    window, so a flat last two bars (ATR == 0) coincides with a nonzero
    5-bar momentum. Without the explicit guard this divides a nonzero
    numerator by exactly 0 -- a real +-inf, not pandas' usual 0/0 NaN."""
    close = Series([100.0, 102.0, 104.0, 106.0, 108.0, 108.0, 108.0])
    volume = Series([1000.0] * 7)
    out = trmv(close, close, close, volume, n=5, p=2, m=2)
    assert pd.isna(out.iloc[6])
    assert not np.isinf(out.dropna().to_numpy()).any()


def test_volume_zero_with_nonzero_ratio_is_nan_not_inf():
    """n=5 > m=2: the n-bar volume window is no longer a subset of the
    m-bar one, so two trailing zero-volume bars (VOL_M == 0) coincide with
    a nonzero 5-bar average volume. Without the guard this is a real
    +-inf, not 0/0."""
    close = Series([100.0, 103.0, 99.0, 108.0, 101.0, 115.0])
    volume = Series([1000.0, 1000.0, 1000.0, 0.0, 0.0, 0.0])
    out = trmv(close, close, close, volume, n=5, p=1, m=2)
    assert pd.isna(out.iloc[5])
    assert not np.isinf(out.dropna().to_numpy()).any()


def test_nan_input_inside_any_window_gives_nan():
    """A single NaN in `volume` NaNs every bar whose VOL_M (m=60, the
    widest window) window reaches it, and nothing else."""
    high, low, close, volume = _walk(800)
    base = trmv(high, low, close, volume)
    j = 400
    bad = volume.copy()
    bad.iloc[j] = np.nan
    out = trmv(high, low, close, bad)
    affected = range(j, j + 60)
    for t in range(len(close)):
        if t in affected:
            assert pd.isna(out.iloc[t]), t
        elif pd.isna(base.iloc[t]):
            assert pd.isna(out.iloc[t]), t
        else:
            assert out.iloc[t] == base.iloc[t], t


# -------------------------------------------------------------- causality


_REAL = importlib.import_module("pandas_ta.volume.trmv")


def _load_mutant(old, new, tag):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType(f"_trmv_mutant_{tag}")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANTS = {
    "tr": ("tr = maximum(high, prev_close) - minimum(low, prev_close)",
           "tr = (maximum(high, prev_close) - minimum(low, prev_close)).shift(-1)"),
    "vol_n": ("vol_n = volume.rolling(n).mean()",
              "vol_n = volume.rolling(n).mean().shift(-1)"),
}

OFFSETS = range(70, 1100, 35)  # 30 offsets, clear of the 59-bar warm-up


def _leaks(fn):
    high, low, close, volume = _walk()
    base = fn(high, low, close, volume)
    oh, ol, oc, ov = _walk(seed=99)
    hits = 0
    for j in OFFSETS:
        ph, pl, pc, pv = high.copy(), low.copy(), close.copy(), volume.copy()
        ph.iloc[j:], pl.iloc[j:] = oh.iloc[j:].values, ol.iloc[j:].values
        pc.iloc[j:], pv.iloc[j:] = oc.iloc[j:].values, ov.iloc[j:].values
        out = fn(ph, pl, pc, pv)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(trmv) == 0


@pytest.mark.parametrize("tag", sorted(MUTANTS))
def test_mutant_is_caught(tag):
    mod = _load_mutant(*MUTANTS[tag], tag)
    high, low, close, volume = _walk()
    assert not mod.trmv(high, low, close, volume).equals(trmv(high, low, close, volume))  # live
    assert _leaks(mod.trmv) == len(OFFSETS)  # caught, every offset


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_price_scale_is_bit_identical(k):
    high, low, close, volume = _walk()
    base = trmv(high, low, close, volume)
    scaled = trmv(high * k, low * k, close * k, volume)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_volume_scale_is_bit_identical(k):
    high, low, close, volume = _walk()
    base = trmv(high, low, close, volume)
    scaled = trmv(high, low, close, volume * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    high, low, close, volume = _walk()
    base = trmv(high, low, close, volume)
    price_scaled = trmv(high * k, low * k, close * k, volume)
    vol_scaled = trmv(high, low, close, volume * k)
    for scaled in (price_scaled, vol_scaled):
        assert (base.isna() == scaled.isna()).all()
        assert (base - scaled).abs().max() < 1e-10


def test_fires_and_is_not_constant():
    high, low, close, volume = _walk()
    out = trmv(high, low, close, volume)
    assert out.notna().sum() > 1000
    assert out.isna().any()  # the upper half of "0 < fires < n": the warm-up must not vanish
    assert out.dropna().nunique() > 100


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    high, low, close, volume = _walk(200)
    df = pd.DataFrame({"open": close, "high": high, "low": low,
                       "close": close, "volume": volume})
    assert "trmv" in ta.Category["volume"]
    out = df.ta.trmv()
    assert out.name == "TRMV_10_20_60"
    pd.testing.assert_series_equal(out, trmv(high, low, close, volume))
    assert df.ta.trmv(n=5, p=10, m=20).name == "TRMV_5_10_20"
