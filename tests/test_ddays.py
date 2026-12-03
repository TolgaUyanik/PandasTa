# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.ddays` -- O'Neil Distribution Days, issue #466
(DDAYS-25): the fraction of the last 25 bars that closed down by more than
0.2% on volume higher than the previous bar's. Gate A derivation, the
causality argument and the scale-free argument are in the module docstring;
measured numbers are in docs/DdaysMeasured.md.

What these pin, in order of how much it would hurt to lose:

* CORRECTNESS against an independent, hand-derived 8-bar fixture (computed
  on paper from the issue's own formula, not from the module's own output)
  and against an independent per-bar numpy loop at the shipped default.
* CAUSALITY by future-perturbation (one bar `j` is forced, deterministically,
  to flip `dday[j]` to the opposite of its natural value -- not a
  whole-tail splice against an unrelated frame, which would collide on
  `dday`'s binary value roughly half the time; bars before `j` must stay
  bit-identical, swept at several offsets past the warm-up) and a mutant
  (`.shift(-1)` inserted on the raw result before naming, `importlib`-read
  and `exec`'d in memory): the real module leaks 0 bars at every offset;
  the mutant is live and leaks at every one.
* The NaN rules, read literally from the issue's "Definition" section: the
  first bar, a single NaN close or volume poisoning exactly the bars whose
  comparison or window touches it, and the 26-bar warm-up (`length + 1`).
* SCALE-FREE: bit-identical under an exactly-representable PRICE rescale
  (x8/x64) and under an exactly-representable VOLUME rescale (x8/x64)
  applied separately, within a tight tolerance under the non-dyadic x10/x3.7
  rescale of either.
* Reachability (non-constant, both 0 and 1 reached) and the wiring
  (`Category`, the accessor, the column name `DDAYS_25`, the `loss`
  parameter, offset, fillna).
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.volume.ddays import ddays


def _walk(n=900, seed=11, start=100.0, sigma=0.015):
    rng = np.random.default_rng(seed)
    close = start * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    return Series(close)


def _volume(n=900, seed=97, lo=1e4, hi=1e6):
    rng = np.random.default_rng(seed)
    return Series(rng.uniform(lo, hi, n))


# ------------------------------------------------------------ correctness


def test_hand_derived_eight_bars():
    """length=4, loss=0.002 (the shipped default `loss`):

    close  = [100, 110, 100, 98, 130, 97, 110, 108]
    volume = [1000, 1500, 1200, 2000, 500, 2500, 400, 900]

    ret   = [NaN, 0.10, -0.090909..., -0.02, 0.326530..., -0.253846..., 0.134020..., -0.018182...]
    vdiff = [NaN,  500,   -300,         800,  -1500,        2000,       -2100,        500]
    ret < -0.002:  --, F, T, T, F, T, F, T
    vdiff > 0:     --, T, F, T, F, T, F, T
    dday:           NaN, 0, 0, 1, 0, 1, 0, 1

    The rolling window ending at bar `t` covers indices `[t-3, t]`. Bar 3's
    window is `[0, 1, 2, 3] = [NaN, 0, 0, 1]` -- 3 non-null values, short of
    the 4 `min_periods` needs -- so bar 3 is NaN too, even though bar 3's
    own `dday` is defined; bar 4's window `[1, 2, 3, 4] = [0, 0, 1, 0]` is
    the first with 4 non-null values, mean 0.25.
    """
    close = Series([100.0, 110.0, 100.0, 98.0, 130.0, 97.0, 110.0, 108.0])
    volume = Series([1000.0, 1500.0, 1200.0, 2000.0, 500.0, 2500.0, 400.0, 900.0])
    out = ddays(close, volume, length=4)

    assert out.iloc[:4].isna().all()
    assert out.iloc[4] == pytest.approx(1 / 4, abs=1e-9)   # dday[1..4] = [0,0,1,0]
    assert out.iloc[5] == pytest.approx(1 / 2, abs=1e-9)   # dday[2..5] = [0,1,0,1]
    assert out.iloc[6] == pytest.approx(1 / 2, abs=1e-9)   # dday[3..6] = [1,0,1,0]
    assert out.iloc[7] == pytest.approx(1 / 2, abs=1e-9)   # dday[4..7] = [0,1,0,1]


def test_matches_an_independent_loop_at_defaults():
    """Spot-checks the shipped default (length=25, loss=0.002) against an
    independent per-bar computation using plain numpy, not the module's
    own `.pct_change()`/`.diff()`/`.rolling()` calls."""
    close = _walk(400, seed=3)
    volume = _volume(400, seed=23)
    out = ddays(close, volume)
    c = close.to_numpy(dtype=float)
    v = volume.to_numpy(dtype=float)
    length, loss = 25, 0.002

    def dday_at(t):
        ret = c[t] / c[t - 1] - 1.0
        return 1.0 if (ret < -loss and v[t] > v[t - 1]) else 0.0

    def expected_at(t):
        return np.mean([dday_at(i) for i in range(t - length + 1, t + 1)])

    for t in (100, 250, 399):
        assert out.iloc[t] == pytest.approx(expected_at(t), abs=1e-9)


def test_strict_comparisons_at_the_boundary():
    """A fall of EXACTLY `loss` or EQUAL volume is not a distribution day --
    the issue's own words, "both comparisons are strict."""
    close = Series([100.0, 100.0 * (1 - 0.002), 100.0, 100.0 * (1 - 0.002001)])
    volume = Series([1000.0, 1000.0, 1000.0, 1000.0])  # never increases: no dday regardless
    out = ddays(close, volume, length=1)
    assert out.iloc[1] == 0.0  # ret == -loss exactly, and volume did not rise either
    assert out.iloc[3] == 0.0  # volume tie blocks it even though ret < -loss


def test_equal_volume_blocks_a_dday_even_with_a_big_drop():
    close = Series([100.0, 90.0])  # a 10% drop, well past -0.002
    volume = Series([1000.0, 1000.0])  # equal, not higher
    out = ddays(close, volume, length=1)
    assert out.iloc[1] == 0.0


# -------------------------------------------------------------- NaN rules


def test_first_bar_is_nan():
    close = _walk(50)
    volume = _volume(50)
    out = ddays(close, volume, length=5)
    assert pd.isna(out.iloc[0])


def test_a_nan_close_poisons_exactly_the_bars_that_read_it():
    """A single NaN close at bar `t` makes `ret[t]` and `ret[t+1]` NaN (the
    comparison at `t` needs `close[t-1]`; at `t+1` it needs `close[t]`), so
    `dday[t]` and `dday[t+1]` go NaN, and every `DDAYS` window touching
    either of those two bars -- `[t, t+length]` -- goes NaN too. No bar
    becomes newly defined, and bars outside that span are bit-identical
    (the NaN never reaches their rolling window)."""
    close = _walk(300, seed=7)
    volume = _volume(300, seed=19)
    clean = ddays(close, volume)

    holed = close.copy()
    holed.iloc[150] = np.nan
    out = ddays(holed, volume)

    length = 25
    newly_nan = [int(i) for i in out.index[out.isna() & clean.notna()]]
    assert newly_nan == list(range(150, 150 + length + 1))
    assert int((out.notna() & clean.isna()).sum()) == 0
    unaffected = clean.notna() & out.notna()
    pd.testing.assert_series_equal(out[unaffected], clean[unaffected])


def test_a_nan_volume_poisons_exactly_the_bars_that_read_it():
    close = _walk(300, seed=7)
    volume = _volume(300, seed=19)
    clean = ddays(close, volume)

    holed = volume.copy()
    holed.iloc[150] = np.nan
    out = ddays(close, holed)

    length = 25
    newly_nan = [int(i) for i in out.index[out.isna() & clean.notna()]]
    assert newly_nan == list(range(150, 150 + length + 1))
    assert int((out.notna() & clean.isna()).sum()) == 0


def test_insufficient_history_returns_none():
    close = _walk(25)  # defaults need length + 1 = 26 bars
    volume = _volume(25)
    assert ddays(close, volume) is None


def test_exact_min_length_fires_at_the_warmup_boundary():
    close = _walk(26)  # exactly length + 1 = 26 bars
    volume = _volume(26)
    out = ddays(close, volume)
    assert out is not None
    assert out.iloc[:25].isna().all()
    assert pd.notna(out.iloc[25])


# -------------------------------------------------------------- causality


_REAL = importlib.import_module("pandas_ta.volume.ddays")


def _load_mutant(old, new):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_ddays_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


WRITE_SHIFT_MUTANT = (
    "result = dday.rolling(length, min_periods=length).mean()",
    "result = dday.rolling(length, min_periods=length).mean().shift(-1)",  # a 1-bar look-ahead
)

OFFSETS = range(50, 900, 25)  # past the 26-bar warm-up


def _dday_at(close, volume, j, loss=0.002):
    ret = close.iloc[j] / close.iloc[j - 1] - 1.0
    vdiff = volume.iloc[j] - volume.iloc[j - 1]
    return 1.0 if (ret < -loss and vdiff > 0) else 0.0


def _flip_bar(close, volume, j, flip_to):
    """Copies of `close`/`volume` with ONLY bar `j` changed, forced so
    `dday[j] == flip_to` -- deterministically, not by chance. `dday` is
    binary, so a whole-tail splice against an unrelated random frame
    collides at a bar roughly as often as it differs (both land on 0, the
    common case); forcing the bar directly makes every offset a genuine
    probe instead of a coin flip."""
    pc, pv = close.copy(), volume.copy()
    if flip_to == 1.0:
        pc.iloc[j] = pc.iloc[j - 1] * 0.95   # ret = -0.05, well past -loss
        pv.iloc[j] = pv.iloc[j - 1] + 1.0    # strictly higher volume
    else:
        pc.iloc[j] = pc.iloc[j - 1] * 1.05   # ret = +0.05: fails regardless of volume
        pv.iloc[j] = pv.iloc[j - 1]          # equal volume: fails too, belt and suspenders
    return pc, pv


def _leaks(fn):
    close = _walk(900)
    volume = _volume(900)
    base = fn(close, volume)
    hits = 0
    for j in OFFSETS:
        flip_to = 0.0 if _dday_at(close, volume, j) == 1.0 else 1.0
        pc, pv = _flip_bar(close, volume, j, flip_to)
        out = fn(pc, pv)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(ddays) == 0


def test_write_shift_mutant_is_caught():
    mod = _load_mutant(*WRITE_SHIFT_MUTANT)
    close = _walk(900)
    volume = _volume(900)
    assert not mod.ddays(close, volume).equals(ddays(close, volume))  # live
    assert _leaks(mod.ddays) == len(list(OFFSETS))  # caught, every offset


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_price_scale_is_bit_identical(k):
    close = _walk()
    volume = _volume()
    base = ddays(close, volume)
    scaled = ddays(close * k, volume)
    pd.testing.assert_series_equal(scaled, base)


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_volume_scale_is_bit_identical(k):
    close = _walk()
    volume = _volume()
    base = ddays(close, volume)
    scaled = ddays(close, volume * k)
    pd.testing.assert_series_equal(scaled, base)


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_non_dyadic_price_scale_stays_within_a_tiny_tolerance(k):
    close = _walk()
    volume = _volume()
    base = ddays(close, volume)
    scaled = ddays(close * k, volume)
    assert scaled.isna().equals(base.isna())
    np.testing.assert_allclose(scaled.dropna(), base.dropna(), rtol=0, atol=1e-9)


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_non_dyadic_volume_scale_stays_within_a_tiny_tolerance(k):
    close = _walk()
    volume = _volume()
    base = ddays(close, volume)
    scaled = ddays(close, volume * k)
    assert scaled.isna().equals(base.isna())
    np.testing.assert_allclose(scaled.dropna(), base.dropna(), rtol=0, atol=1e-9)


# -------------------------------------------------------------- reachability / bounds


def test_fires_and_is_not_constant():
    """Not Gate C's real-data count -- just the floor: some bars produce a
    value, not all the same one, and every value stays inside [0, 1]. On
    this particular 900-bar frame neither literal extreme (0.0 or 1.0) is
    reached (docs/DdaysMeasured.md Gate C); `test_both_extremes_are_reachable`
    below shows they ARE reachable, on a frame built to reach them."""
    close = _walk(900)
    volume = _volume(900)
    out = ddays(close, volume).dropna()
    assert len(out) == 900 - 25
    assert out.nunique() > 1
    assert ((out >= 0.0) & (out <= 1.0)).all()


def test_both_extremes_are_reachable():
    """At length=1, DDAYS collapses to a single dday value, so 0.0 and 1.0
    are both directly reachable -- `test_strict_comparisons_at_the_boundary`
    and `test_equal_volume_blocks_a_dday_even_with_a_big_drop` already pin
    0.0; this pins 1.0 too, closing the loop on the fraction's full range."""
    close = Series([100.0, 90.0])  # a 10% drop, past -0.002
    volume = Series([1000.0, 2000.0])  # strictly higher
    out = ddays(close, volume, length=1)
    assert out.iloc[1] == 1.0


# -------------------------------------------------------------- wiring


def test_default_name():
    close = _walk()
    volume = _volume()
    out = ddays(close, volume)
    assert out.name == "DDAYS_25"


def test_distinct_lengths_produce_distinct_names_and_values():
    close = _walk(300)
    volume = _volume(300)
    out1 = ddays(close, volume, length=10)
    out2 = ddays(close, volume, length=20)
    assert out1.name != out2.name
    assert out1.name == "DDAYS_10"
    assert out2.name == "DDAYS_20"
    m = out1.notna() & out2.notna()
    assert (out1[m] != out2[m]).any()


def test_default_loss_keeps_the_issues_literal_output_name():
    """The issue's own stated `Output: DDAYS_25` names only `length` at the
    DEFAULT `loss` (0.002) -- matched literally here, the same convention
    `fve.py`'s `cutoff` uses (`FVE_{length}` at its own default, `FVE_{length}_{cutoff}`
    otherwise)."""
    close = _walk(300)
    volume = _volume(300)
    out = ddays(close, volume, loss=0.002)
    assert out.name == "DDAYS_25"


def test_non_default_loss_is_appended_so_two_thresholds_never_collide():
    close = _walk(300)
    volume = _volume(300)
    tight = ddays(close, volume, loss=0.0001)
    loose = ddays(close, volume, loss=0.05)
    assert tight.name == "DDAYS_25_0.0001"
    assert loose.name == "DDAYS_25_0.05"
    assert tight.name != loose.name
    m = tight.notna() & loose.notna()
    assert (tight[m] != loose[m]).any()


def test_loss_zero_is_honored_not_silently_replaced_by_the_default():
    """`loss=0.0` is a valid, meaningful threshold (count every down bar on
    higher volume, however small the decline) -- it must not be treated as
    falsy and silently swapped for the 0.002 default."""
    close = _walk(300)
    volume = _volume(300)
    out = ddays(close, volume, loss=0.0)
    assert out.name == "DDAYS_25_0.0"
    default = ddays(close, volume)
    m = out.notna() & default.notna()
    assert (out[m] != default[m]).any()


def test_offset_shifts_the_series():
    close = _walk(200)
    volume = _volume(200)
    base = ddays(close, volume)
    shifted = ddays(close, volume, offset=1)
    pd.testing.assert_series_equal(shifted, base.shift(1), check_names=False)


def test_category_is_volume():
    close = _walk()
    volume = _volume()
    out = ddays(close, volume)
    assert out.category == "volume"
    assert "ddays" in ta.Category["volume"]


def test_accessor_matches_the_standalone_call():
    close = _walk(200)
    volume = _volume(200)
    df = pd.DataFrame({"close": close, "volume": volume})
    direct = ddays(close, volume)
    accessed = df.ta.ddays()
    pd.testing.assert_series_equal(accessed, direct, check_names=False)
