# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.clmx` -- O'Neil Climax Records: today's
volume against the largest prior volume, over a trailing 120-bar window
(today excluded). Issue #465 (CLMX-120); O'Neil (2009) ch. 11, "Climax
Tops". Measurements in docs/ClmxMeasured.md.

The issue's companion columns, CLMX_UP and CLMX_DN (today's close-to-close
return against the largest prior up/down return), were ported and measured
alongside CLMX_VOL, but Gate E's real-data run STRUCK both (pooled |rho|
0.9808 / 0.9791 vs `log_return`) and they were removed from the module;
docs/ClmxMeasured.md keeps the full numbers and the reverted formula as
the receipt. This file now covers CLMX_VOL only.

What these pin, in order of how much it would hurt to lose:

* CORRECTNESS against an independent, literal loop built straight from the
  issue's own formula (scanning the trailing 120-bar window by hand for the
  max of `volume`), not from the module's vectorized
  `shift(1).rolling(length)` implementation, plus a hand-derived fixture
  whose value is known before the module ever ran.
* CAUSALITY by future-splice: bars before a perturbation point stay
  bit-identical whether or not the frame's tail is an unrelated series,
  swept at several offsets, and a mutant (`.shift(-1)` inserted on the
  result DataFrame before naming) is proved live and caught at every one.
* SCALE-FREE: bit-identical under a volume rescale (x8/x64), within a
  tight tolerance under the non-dyadic x10/x3.7 rescale.
* The NaN rules: warm-up (122 bars), a NaN anywhere in the relevant window,
  and a zero window-max volume.
* Reachability (non-constant on a random synthetic frame) and the wiring
  (Category, the accessor, warm-up length, column name, offset, fillna).
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

_REAL = importlib.import_module("pandas_ta.statistics.clmx")
clmx = _REAL.clmx

COLS = ["CLMX_VOL_120"]


# ---------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------
def _frame(n=600, seed=11, start=100.0, sigma=0.015):
    """A synthetic close/volume walk with both up and down days."""
    rng = np.random.default_rng(seed)
    close = start * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    volume = np.abs(rng.normal(1_000_000.0, 300_000.0, n)) + 1.0
    return Series(close), Series(volume)


# ---------------------------------------------------------------------
# Gate A -- correctness
# ---------------------------------------------------------------------
def _oracle(close, volume, length):
    """Literal scan straight from the issue's own formula: for every bar,
    recompute r (to gate the warm-up), then scan the trailing `length`
    prior volumes by hand for their max -- deliberately not the module's
    vectorized shift+rolling implementation."""
    c = close.to_numpy(dtype=float)
    v = volume.to_numpy(dtype=float)
    n = len(c)
    r = np.full(n, np.nan)
    for t in range(1, n):
        r[t] = c[t] / c[t - 1] - 1.0
    vol = np.full(n, np.nan)
    for t in range(length + 1, n):
        window_r = r[t - length:t]
        window_v = v[t - length:t]
        if np.any(np.isnan(window_r)) or np.isnan(r[t]):
            continue
        if np.any(np.isnan(window_v)) or np.isnan(v[t]):
            continue
        wmax_v = window_v.max()
        if wmax_v > 0:
            vol[t] = v[t] / wmax_v
    return vol


def test_matches_a_literal_scan_of_the_window():
    close, volume = _frame(n=400, seed=7)
    out = clmx(close, volume, length=120)
    ref_vol = _oracle(close, volume, 120)

    for col, ref in zip(COLS, (ref_vol,)):
        assert (np.isnan(ref) == out[col].isna().values).all(), col
        m = ~np.isnan(ref)
        assert m.sum() > 0, col
        np.testing.assert_allclose(out[col].values[m], ref[m], rtol=1e-12, atol=1e-12)


def test_hand_derived_value():
    """A hand-built fixture, length=4: the window's max volume is known
    before the module ever ran.

    close = [100, 110, 90, 100, 130, 120] -- only used to keep the shared
    return-based warm-up gate satisfied; volume is what CLMX_VOL reads.
    """
    close = Series([100.0, 110.0, 90.0, 100.0, 130.0, 120.0])
    volume = Series([1000.0, 2000.0, 1500.0, 3000.0, 500.0, 2500.0])
    out = clmx(close, volume, length=4)
    # window volume[1:5] = [2000, 1500, 3000, 500]; max = 3000
    # CLMX_VOL[5] = 2500/3000 = 0.8333333333333334
    assert out["CLMX_VOL_4"].iloc[5] == pytest.approx(0.8333333333333334, abs=1e-12)


def test_record_volume_day_reads_above_one():
    """A hand-built record: the final day's volume is bigger than any
    prior volume in the window -- CLMX_VOL must read above 1."""
    close = Series([100.0] * 5 + [101.0, 102.0, 103.0, 104.0] + [105.0])
    volume = Series([1000.0] * 9 + [5000.0])
    out = clmx(close, volume, length=4)
    # window for the last bar: volume[5:9] = [1000, 1000, 1000, 1000], max 1000
    # volume[9] = 5000 -- far bigger than the window max
    assert out["CLMX_VOL_4"].iloc[9] > 1.0


def test_short_input_returns_none():
    close, volume = _frame(n=50, seed=1)
    assert clmx(close, volume, length=120) is None


# ---------------------------------------------------------------------
# Gate B -- causality
# ---------------------------------------------------------------------
def _load_mutant():
    old = '    df.name = "CLMX"'
    new = '    df = df.shift(-1)\n    df.name = "CLMX"'
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_clmx_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


OFFSETS = range(200, 580, 60)  # past the 121-bar default warm-up


def _spliced(n, j, seed_a, seed_b):
    ca, va = _frame(n, seed_a)
    cb, vb = _frame(n, seed_b)
    c, v = ca.copy(), va.copy()
    c.iloc[j:] = cb.iloc[j:].to_numpy()
    v.iloc[j:] = vb.iloc[j:].to_numpy()
    return (ca, va), (c, v)


def _leaks(fn, n=600, seed_a=1, seed_b=2):
    hits = 0
    for j in OFFSETS:
        (ca, va), (c, v) = _spliced(n, j, seed_a, seed_b)
        base = fn(ca, va)
        out = fn(c, v)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna().values == b.isna().values).all():
            hits += 1
            continue
        m = a.notna().values
        if (a.values[m] != b.values[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(lambda c, v: clmx(c, v, length=120)) == 0


def test_lookahead_mutant_is_caught():
    mod = _load_mutant()
    mut = lambda c, v: mod.clmx(c, v, length=120)  # noqa: E731
    close, volume = _frame(600, seed=1)
    real_out = clmx(close, volume, length=120)
    mut_out = mut(close, volume)
    assert not mut_out.equals(real_out)  # live

    hits = _leaks(mut)
    assert hits == len(OFFSETS), f"mutant caught at only {hits} of {len(OFFSETS)} J"


# ---------------------------------------------------------------------
# Gate D -- scale-free
# ---------------------------------------------------------------------
@pytest.mark.parametrize("k", [8.0, 64.0, 10.0, 3.7])
def test_price_scale_is_bit_identical(k):
    """CLMX_VOL only reads `close` through a NaN/not-NaN warm-up mask
    (`prior_max_r.notna()`), never through `r`'s magnitude, so the mask --
    and therefore CLMX_VOL itself -- is exactly unchanged under ANY finite
    positive price rescale, not just a power of two."""
    close, volume = _frame(seed=4)
    base = clmx(close, volume, length=120)
    scaled = clmx(close * k, volume, length=120)
    pd.testing.assert_series_equal(base["CLMX_VOL_120"], scaled["CLMX_VOL_120"], check_names=False)


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_volume_scale_is_bit_identical(k):
    """CLMX_VOL is a ratio of two volume-scaled quantities -- bit-identical
    under an exact power-of-two volume rescale."""
    close, volume = _frame(seed=4)
    base = clmx(close, volume, length=120)
    scaled = clmx(close, volume * k, length=120)
    col = "CLMX_VOL_120"
    assert (base[col].isna() == scaled[col].isna()).all()
    m = base[col].notna()
    assert (base[col][m].to_numpy() == scaled[col][m].to_numpy()).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_volume_scale_stays_within_a_tiny_tolerance(k):
    close, volume = _frame(seed=4)
    base = clmx(close, volume, length=120)
    scaled = clmx(close, volume * k, length=120)
    col = "CLMX_VOL_120"
    assert (base[col].isna() == scaled[col].isna()).all()
    m = base[col].notna()
    np.testing.assert_allclose(
        base[col][m].to_numpy(), scaled[col][m].to_numpy(), rtol=1e-9, atol=1e-9
    )


# ---------------------------------------------------------------------
# NaN rules
# ---------------------------------------------------------------------
def test_nan_in_window_propagates_to_the_whole_window():
    close, volume = _frame(n=300, seed=3)
    volume.iloc[150] = np.nan
    out = clmx(close, volume, length=120)
    # bar 150's NaN poisons bar 150 itself and every window that contains
    # it -- bars 150..150+120 = 150..270.
    assert out["CLMX_VOL_120"].iloc[150:271].isna().all()
    assert out["CLMX_VOL_120"].iloc[271:].notna().all()


def test_window_max_volume_zero_gives_nan():
    close, _ = _frame(n=130, seed=6)
    volume = Series([0.0] * 130)
    out = clmx(close, volume, length=120)
    assert out["CLMX_VOL_120"].iloc[121:].isna().all()


# ---------------------------------------------------------------------
# Gate C -- reachability
# ---------------------------------------------------------------------
def test_fires_and_is_not_constant():
    close, volume = _frame(n=1200, seed=4)
    out = clmx(close, volume, length=120)
    for col in COLS:
        fired = out[col].dropna()
        assert 0 < len(fired) < len(out), col
        assert fired.nunique() > 1, col
        assert np.isfinite(fired.to_numpy()).all(), col
    assert (out["CLMX_VOL_120"].dropna() >= 0).all()


# ---------------------------------------------------------------------
# wiring
# ---------------------------------------------------------------------
def test_default_length_in_column_names():
    close, volume = _frame(seed=5)
    out = clmx(close, volume)
    assert list(out.columns) == ["CLMX_VOL_120"]


def test_custom_length_in_column_names():
    close, volume = _frame(seed=5)
    out = clmx(close, volume, length=10)
    assert list(out.columns) == ["CLMX_VOL_10"]


def test_warmup_is_length_plus_one_bars():
    close, volume = _frame(n=300, seed=2)
    out = clmx(close, volume, length=120)
    for col in COLS:
        assert out[col].iloc[:121].isna().all(), col
        assert out[col].iloc[121:].notna().all(), col


def test_offset_shifts_every_column():
    close, volume = _frame(n=300, seed=6)
    base = clmx(close, volume, length=120)
    shifted = clmx(close, volume, length=120, offset=1)
    pd.testing.assert_frame_equal(shifted, base.shift(1), check_names=False)


def test_fillna_fills_the_warmup_nans():
    close, volume = _frame(n=300, seed=6)
    out = clmx(close, volume, length=120, fillna=0)
    assert not out.isna().any().any()
    assert (out.iloc[:121] == 0).all().all()


def test_fill_method_bfill_and_bad_value_raises():
    close, volume = _frame(n=300, seed=6)
    out = clmx(close, volume, length=120, fill_method="bfill")
    assert not out.iloc[:121].isna().any().any()
    with pytest.raises(ValueError):
        clmx(close, volume, length=120, fill_method="nope")


def test_registered_in_category_and_has_an_accessor():
    import pandas_ta as ta
    assert "clmx" in ta.Category["statistics"]
    close, volume = _frame(n=300, seed=9)
    df = pd.DataFrame({"close": close, "volume": volume})
    out = df.ta.clmx()
    assert list(out.columns) == ["CLMX_VOL_120"]
