# -*- coding: utf-8 -*-
"""`seasons` -- issue #439, Elder/Pring's four-phase read of the MACD
histogram (12, 26, 9): `docs/SeasonsMeasured.md` has the full receipt.

Source kind is "math" (a book formula, not Pine/TA-Lib/another library), the
weakest of Gate A's four kinds per `docs/ImplementingAnIndicator.md` -- there
is no independent oracle to diff against, so Gate A here is a fixture
computed by hand from the definition in the issue body:

    season_t = 1 if X rising and X <= 0 (spring) | 2 if X rising and X > 0 (summer)
             | 3 if X falling and X > 0 (autumn)  | 4 if X falling and X <= 0 (winter)
    X = MACD histogram(12, 26, 9); flat (X_t == X_(t-1)) carries the season over
    from t-1 (NaN if nothing to carry); X_t <= 0 counts as below.

What this file pins, in order of how much it would hurt to lose:

* **The seven hand-computed cases** (`test_hand_computed_*`) exercise
  `_season_codes` directly on crafted histogram arrays, independent of
  `macd`: one for each of the four phases, one flat-carry, one flat-with-
  nothing-to-carry (the issue's unassigned case), and one mid-series NaN
  gap. These are the fixture Gate A reduces to for a book/math source.
* **An independent reference loop** (`test_matches_an_independent_loop`)
  recomputes season from the real MACD histogram with a second, separately
  written loop and compares every bar and NaN mask on a 600-bar synthetic
  walk -- not just re-calling `_season_codes`. A second real-pipeline test
  drives a mid-series NaN through the actual `macd` call (not a hand-built
  array) and measures that it does NOT reach the histogram: `ema`'s `ewm`
  absorbs it, so `seasons`'s NaN mask is exactly the histogram's own 33-bar
  warm-up plus one bar (34), the same "needs both `X[t]` and `X[t-1]`" cost
  seen on the hand-built gap above, never a mid-series gap of its own.
* **CAUSALITY** by future-perturbation over 20 cuts on a 600-bar walk: the
  real module leaks 0 bars; a mutant built by `importlib`-reading the module
  source and shifting its final write one bar ahead (`exec`'d in memory) is
  proven live and leaks at 12 of the 20 cuts -- visible only where the
  perturbation flips the discrete code at that bar, so 12/20 is a floor, not
  a ceiling.
* **SCALE-FREE, exactly, not to a tolerance.** The output is a small integer
  code, not a continuum, so "scale-free" means the SAME code at every bar,
  not a close value: measured bit-identical (0 mismatches) under x8, x64,
  x10 and x3.7 on a 1,000-bar synthetic walk (seed 0) -- `docs/measure_seasons_proxy.py`.
* **The warm-up and value spread**, measured on the same 1,000-bar walk:
  34 NaN (macd histogram's own 33-bar warm-up, +1 bar for "X has two
  values"), 966 valid, split 230 / 259 / 226 / 251 across the four codes
  (no flat bars occurred on this continuous-float walk, so the carry-over
  rule is not exercised on it -- the hand-computed cases above are what
  pins it).
* Wiring: `Category`, the accessor, and the column name `SEASON_12_26_9`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest

from pandas_ta.momentum.macd import macd
from pandas_ta.momentum.seasons import _season_codes, seasons

N = 600


def _close(n=N, seed=0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))), index=pd.RangeIndex(n))


# --------------------------------------------------------------- correctness


def test_hand_computed_spring_rising_below_zero():
    out = _season_codes(np.array([-5.0, -3.0]))
    assert np.isnan(out[0])
    assert out[1] == 1.0


def test_hand_computed_summer_rising_above_zero():
    out = _season_codes(np.array([-1.0, 2.0]))
    assert out[1] == 2.0


def test_hand_computed_autumn_falling_above_zero():
    out = _season_codes(np.array([5.0, 3.0]))
    assert out[1] == 3.0


def test_hand_computed_winter_falling_below_zero():
    out = _season_codes(np.array([1.0, -2.0]))
    assert out[1] == 4.0


def test_hand_computed_flat_bar_carries_the_season_over():
    out = _season_codes(np.array([-5.0, -3.0, -3.0]))
    assert out[1] == 1.0  # spring, established by the rising move
    assert out[2] == 1.0  # flat: carried over, unchanged


def test_hand_computed_flat_bar_with_nothing_to_carry_is_nan():
    """The issue's explicitly unassigned case: the very first comparison is
    itself flat, so there is no earlier season to carry."""
    out = _season_codes(np.array([-5.0, -5.0]))
    assert np.isnan(out[1])


def test_hand_computed_nan_gap_resets_the_two_value_requirement():
    """NaN until X has two (consecutive) values: a gap after the warm-up
    must also read NaN on the bar right after it, since that bar only has
    ONE valid neighbour, not two."""
    out = _season_codes(np.array([-5.0, np.nan, -3.0]))
    assert np.isnan(out[1])
    assert np.isnan(out[2])


def test_a_nan_in_the_middle_of_close_is_absorbed_by_macds_ewm_leaving_only_the_warmup_gap():
    """Drives a mid-series NaN through the real `macd` pipeline rather than a
    hand-built `_season_codes` array. `ema` (pandas_ta/overlap/ema.py) is
    `close.ewm(span=length, adjust=False).mean()`, and pandas' `ewm`
    (`ignore_na=False`) carries the prior weighted mean through a NaN input
    instead of emitting NaN, so the histogram stays finite at bar 150: this
    input produces NO mid-series histogram gap. `seasons`'s NaN mask is
    therefore exactly the histogram's own 33-bar warm-up plus one more bar
    (34), because `season[t]` needs BOTH `X[t]` and `X[t-1]` -- the real gap
    case (a NaN actually inside the histogram) is pinned on a hand-built
    array by `test_hand_computed_nan_gap_resets_the_two_value_requirement`."""
    close = _close(n=200).copy()
    close.iloc[150] = np.nan
    hist = macd(close)["MACDh_12_26_9"]
    out = seasons(close)
    assert int(hist.isna().sum()) == 33  # warm-up only: the NaN at 150 is absorbed by ewm
    assert not hist.iloc[149:152].isna().any()
    expected_nan = hist.isna() | hist.isna().shift(1, fill_value=True)
    assert expected_nan.equals(out.isna())
    assert int(hist.isna().sum()) + 1 == int(out.isna().sum())


def test_matches_an_independent_loop():
    """A second loop, written straight from the issue's formula rather than
    by re-calling `_season_codes`, against the real MACD histogram."""
    close = _close()
    hist = macd(close)["MACDh_12_26_9"].to_numpy()
    ref = np.full(len(hist), np.nan)
    for t in range(1, len(hist)):
        p, c = hist[t - 1], hist[t]
        if np.isnan(p) or np.isnan(c):
            continue
        if c > p:
            ref[t] = 1.0 if c <= 0.0 else 2.0
        elif c < p:
            ref[t] = 3.0 if c > 0.0 else 4.0
        else:
            ref[t] = ref[t - 1]
    out = seasons(close)
    assert (np.isnan(ref) == out.isna().to_numpy()).all()
    valid = ~np.isnan(ref)
    assert (ref[valid] == out.to_numpy()[valid]).all()


def test_warmup_and_value_spread_measured_on_a_1000_bar_walk():
    rng = np.random.default_rng(0)
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 1000))))
    out = seasons(close)
    hist = macd(close)["MACDh_12_26_9"]
    assert out.isna().sum() == 34
    assert hist.first_valid_index() == 33
    assert out.first_valid_index() == 34
    counts = out.dropna().value_counts().sort_index()
    assert counts.to_dict() == {1.0: 230, 2.0: 259, 3.0: 226, 4.0: 251}


def test_it_returns_a_series():
    assert isinstance(seasons(_close()), pd.Series)


def test_produces_values_and_is_not_constant():
    out = seasons(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1
    assert set(out.unique()) <= {1.0, 2.0, 3.0, 4.0}


# -------------------------------------------------------------- causality


def _reach(fn, n=N):
    """Largest number of bars before a cut whose output moves when only bars >= cut change."""
    close = _close(n)
    base = fn(close)
    worst = 0
    for cut in range(100, n - 20, 25):
        pert = close.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * 1.37
        moved = fn(pert)
        head_b, head_m = base.iloc[:cut], moved.iloc[:cut]
        diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
        if diff.any():
            worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


_REAL = importlib.import_module("pandas_ta.momentum.seasons")


def _mutant():
    """The module with its result read one bar AHEAD: a real non-causal
    implementation. Leaks at 12 of the 20 cuts tried (`_reach`), visible
    only where the perturbation flips the discrete code at that bar, so
    12/20 is a floor, not a ceiling -- the other 8 cuts land where the
    season code did not flip, not where causality held."""
    src = open(_REAL.__file__, encoding="utf-8").read()
    line = "    result.name = "
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    mod = types.ModuleType("seasons_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src, "seasons_mutant", "exec"), mod.__dict__)
    return mod.seasons


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(seasons) == 0
    assert _reach(_mutant()) >= 1


# -------------------------------------------------------------- scale-free


def test_scale_free_exact():
    """The output is a small integer code, not a continuum: scale-free means
    the SAME code at every bar under a positive rescale, checked exactly
    (0 mismatches measured at every factor below), not to a tolerance."""
    close = _close(n=1000, seed=0)
    base = seasons(close)
    for f in (8.0, 64.0, 10.0, 3.7):
        out = seasons(close * f)
        assert out.isna().equals(base.isna()), f
        assert (out.dropna() == base.dropna()).all(), f


# ------------------------------------------------------------------ wiring


def test_wired_into_category():
    import pandas_ta as ta
    assert "seasons" in ta.Category["momentum"]


def test_wired_into_the_accessor():
    import pandas_ta as ta
    close = _close()
    df = pd.DataFrame({"close": close})
    out = df.ta.seasons()
    assert out.name == "SEASON_12_26_9"


def test_column_name_encodes_the_macd_parameters():
    out = seasons(_close(), fast=5, slow=35, signal=5)
    assert out.name == "SEASON_5_35_5"
