# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.tsv` -- Time Segmented Volume (issue #460): a rolling-18-bar
sum of signed, volume-weighted one-bar close change, shipped as two scale-free ratios.
Source: Worden Brothers TSV, the math read in ta4j's `TimeSegmentedVolumeIndicator` (MIT).
Measurements and the open gates are in `docs/TsvMeasured.md`.

What these tests pin, in order of how much it would hurt to lose them:

* CAUSALITY by future-perturbation: rewrite both close and volume from bar `j` onward (x1.37),
  demand bars `[0:j]` of both output columns bit-identical with matching NaN masks, over 31
  offsets. Three one-bar look-ahead mutants (the TSV sum, the |diff|*volume sum, or the volume
  sum fed `.shift(-1)`) are each shown to change the output, then each caught at 31 of 31.
* CORRECTNESS against an independent loop written from the issue's definition (plain Python
  sums, so a NaN anywhere in a window propagates through the sum exactly as the module's
  `rolling(length, min_periods=length)` trick is meant to), a hand-computed 4-bar sequence, the
  length-18 warm-up (NaN until 19 closes exist), a flat window (TSVB NaN, not inf, when every
  diff is 0), and a non-positive close or zero volume sum (TSVM NaN).
* SCALE-FREE under close and volume scaled by the SAME factor together (the issue's invariant):
  x8/x64 bit-identical, x10/x3.7 within tolerance, NaN masks matching.
* Wiring: `Category`, the accessor, the column names `TSVB_18`/`TSVM_18`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.volume.tsv import tsv


def _close(n=600, seed=0):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))))


def _volume(n=600, seed=1):
    rng = np.random.default_rng(seed)
    return Series(np.round(rng.lognormal(10.0, 0.6, n)))


# ------------------------------------------------------------ correctness


def test_hand_computed():
    close = Series([10.0, 11.0, 9.0, 9.0, 12.0])
    volume = Series([100.0, 200.0, 300.0, 400.0, 500.0])
    out = tsv(close, volume, length=3)
    # diffs: nan, 1, -2, 0, 3 ; signed = diff*volume: nan, 200, -600, 0, 1500
    # bar3 window (diffs idx1-3): 200-600+0=-400 ; abs sum 200+600+0=800 ; vol sum 200+300+400=900
    # bar4 window (diffs idx2-4): -600+0+1500=900 ; abs sum 600+0+1500=2100 ; vol sum 300+400+500=1200
    assert out["TSVB_3"].isna().tolist() == [True, True, True, False, False]
    assert out["TSVB_3"].iloc[3:].tolist() == pytest.approx([-400 / 800, 900 / 2100])
    assert out["TSVM_3"].iloc[3:].tolist() == pytest.approx(
        [-400 / (900 * 9.0), 900 / (1200 * 12.0)]
    )


def test_matches_an_independent_loop():
    close, volume = _close().values, _volume().values
    n, length = len(close), 18
    diff = np.concatenate([[np.nan], np.diff(close)])
    ref_b = np.full(n, np.nan)
    ref_m = np.full(n, np.nan)
    for t in range(length, n):
        w = slice(t - length + 1, t + 1)
        tsv_t = sum(diff[w] * volume[w])        # plain sum: one NaN taints the whole window
        abs_t = sum(np.abs(diff[w]) * volume[w])
        vol_t = sum(volume[w])
        if not np.isnan(tsv_t):
            ref_b[t] = tsv_t / abs_t if abs_t > 0 else np.nan
            ref_m[t] = tsv_t / (vol_t * close[t]) if (vol_t > 0 and close[t] > 0) else np.nan
    out = tsv(Series(close), Series(volume), length=length)
    for col, ref in (("TSVB_18", ref_b), ("TSVM_18", ref_m)):
        got = out[col].values
        assert (np.isnan(ref) == np.isnan(got)).all(), col
        m = ~np.isnan(ref)
        np.testing.assert_allclose(got[m], ref[m], rtol=1e-12)


def test_one_nan_bar_blanks_the_window_not_just_itself():
    close, volume = _close(), _volume()
    c = close.copy()
    c.iloc[300] = np.nan
    out = tsv(c, volume)
    base = tsv(close, volume)
    # the NaN close kills diff[300] and diff[301]; every 18-bar window touching either is NaN
    assert out["TSVB_18"].iloc[300:319].isna().all()
    assert out["TSVB_18"].iloc[319:].notna().all()
    assert base["TSVB_18"].iloc[300:319].notna().all()  # unperturbed series has no such gap


def test_flat_window_gives_tsvb_nan_not_inf():
    close = Series([10.0] * 25)
    volume = Series(np.arange(1.0, 26.0))
    out = tsv(close, volume, length=18)
    # every diff is 0: TSV = 0, abs_sum = 0 -> TSVB is 0/0 masked to NaN, never inf
    assert out["TSVB_18"].iloc[17:].isna().all()
    assert (~np.isinf(out["TSVB_18"])).all()
    # TSVM's denominator (vol_sum * close) is still positive, so 0 / positive = 0, not NaN
    assert (out["TSVM_18"].iloc[18:] == 0.0).all()


def test_tsvm_nan_on_nonpositive_close_or_zero_volume():
    close = Series([1.0] * 18 + [-1.0])  # close_t <= 0 at the last (current) bar only
    volume = Series([10.0] * 19)
    out = tsv(close, volume, length=18)
    assert np.isnan(out["TSVM_18"].iloc[18])          # close_t <= 0 blanks TSVM...
    assert not np.isnan(out["TSVB_18"].iloc[18])      # ...but not TSVB, which ignores close_t

    zero_vol = Series([0.0] * 20)
    out2 = tsv(Series(range(1, 21)).astype(float), zero_vol, length=18)
    assert out2["TSVM_18"].isna().all()               # SUM(volume) == 0


def test_tsvm_gate_is_pointwise_on_close_t_not_the_window():
    # A negative close strictly INSIDE the window, not at the current bar, must NOT
    # blank TSVM: the issue's "close_t <= 0" gate reads only the current bar's close.
    close = Series([1.0] * 9 + [-1.0] + [1.0] * 9)
    volume = Series([10.0] * 19)
    out = tsv(close, volume, length=18)
    assert not np.isnan(out["TSVM_18"].iloc[18])
    assert not np.isnan(out["TSVB_18"].iloc[18])


def test_offset_and_fillna():
    close, volume = _close(200), _volume(200)
    base = tsv(close, volume)
    shifted = tsv(close, volume, offset=1)
    for col in base.columns:
        pd.testing.assert_series_equal(shifted[col], base[col].shift(1), check_names=False)
    filled = tsv(close, volume, fillna=0)
    assert int(filled.isna().sum().sum()) == 0


def test_warmup_is_length_plus_one_closes():
    out = tsv(_close(50), _volume(50), length=18)
    assert out["TSVB_18"].iloc[:18].isna().all()
    assert out["TSVB_18"].iloc[18:].notna().all()
    assert int(out["TSVB_18"].isna().sum()) == 18


def test_short_frame_returns_none():
    assert tsv(_close(18), _volume(18), length=18) is None


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.volume.tsv")


def _load_mutant(old, new, tag):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType(f"_tsv_mutant_{tag}")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANTS = {
    "tsv_raw": ("tsv_raw = signed.rolling(", "tsv_raw = signed.shift(-1).rolling("),
    "abs_sum": ("abs_sum = (diff.abs() * volume).rolling(",
                "abs_sum = (diff.abs() * volume).shift(-1).rolling("),
    "vol_sum": ("vol_sum = volume.rolling(", "vol_sum = volume.shift(-1).rolling("),
}

OFFSETS = range(60, 580, 17)  # 31 offsets, inside the 600-bar frame


def _moved(a, b):
    if not (a.isna() == b.isna()).all():
        return True
    m = a.notna()
    return bool((a[m] != b[m]).any())


def _leaks(fn):
    """Count offsets `j` at which rewriting bars >= j (close and volume, x1.37) moves bar < j."""
    close, volume = _close(), _volume()
    base = fn(close, volume)
    hits = 0
    for j in OFFSETS:
        pc, pv = close.copy(), volume.copy()
        pc.iloc[j:] = pc.iloc[j:] * 1.37
        pv.iloc[j:] = pv.iloc[j:] * 1.37
        moved_df = fn(pc, pv)
        if any(_moved(base[col].iloc[:j], moved_df[col].iloc[:j]) for col in base.columns):
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(tsv) == 0


@pytest.mark.parametrize("tag", sorted(MUTANTS))
def test_mutant_is_caught(tag):
    mod = _load_mutant(*MUTANTS[tag], tag)
    close, volume = _close(), _volume()
    assert not mod.tsv(close, volume).equals(tsv(close, volume))
    assert _leaks(mod.tsv) == len(OFFSETS)


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_price_and_volume_scale_is_bit_identical(k):
    close, volume = _close(), _volume()
    base, scaled = tsv(close, volume), tsv(close * k, volume * k)
    for col in base.columns:
        assert (base[col].isna() == scaled[col].isna()).all(), col
        m = base[col].notna()
        assert (base[col][m] == scaled[col][m]).all(), col


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_price_and_volume_scale_within_tolerance(k):
    close, volume = _close(), _volume()
    base, scaled = tsv(close, volume), tsv(close * k, volume * k)
    for col in base.columns:
        assert (base[col].isna() == scaled[col].isna()).all(), col
        m = base[col].notna()
        rel = ((scaled[col][m] - base[col][m]).abs() / base[col][m].abs().clip(lower=1e-12)).max()
        assert rel <= 1e-9, (col, rel)


def test_columns_are_not_constant():
    out = tsv(_close(), _volume())
    for col in out.columns:
        m = out[col].notna()
        assert int(m.sum()) > 0
        assert out[col][m].nunique() > 1


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close, volume = _close(200), _volume(200)
    df = DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": close, "volume": volume})
    assert "tsv" in ta.Category["volume"]
    out = df.ta.tsv()
    assert list(out.columns) == ["TSVB_18", "TSVM_18"]
    pd.testing.assert_frame_equal(out, tsv(close, volume))
    custom = df.ta.tsv(length=10)
    assert list(custom.columns) == ["TSVB_10", "TSVM_10"]
