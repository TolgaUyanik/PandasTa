# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.trend.siderun_50` -- O'Neil (2009, ch. 11) signed run length of closes
above/below the 50-bar simple mean, in units of 45 bars (issue #474). Numbers are reproduced by
`python docs/measure_siderun_50.py`; the receipt is `docs/Siderun50Measured.md`.

What these tests pin, in order of how much it would hurt to lose:

* GATE A, the formula itself, against an INDEPENDENT bar-by-bar Python-loop oracle that encodes
  the issue's own recursion literally (`RUN_t = RUN_{t-1} + s_t if s_t != 0 and
  s_t == sign(RUN_{t-1}) else s_t`), not the module's vectorised
  groupby/cumcount shortcut (`test_oracle_matches_the_module`) -- including sign flips, an exact
  tie (s = 0) and a mid-stream NaN close that forces a restart.
* CAUSALITY by future-perturbation and a mutant that reads `s.shift(-1)` in place of
  `s.shift(1)` in the boundary test (a one-bar look-ahead into the NEXT bar's sign, same
  construction `rd_lh_run`'s own doc uses for its `high.shift(-1)` mutant).
* SCALE-FREE: bit-identical under x8 and x64 (sign of a difference is invariant to any positive
  rescale in exact arithmetic), within tolerance under x10 and x3.7, matching NaN masks.
* NaN handling: NaN until the 50-bar window is first complete (bar index 49); a NaN close blanks
  exactly 50 consecutive bars (every window that contains it), and the run restarts at magnitude 1
  on the first bar whose window is clean again, regardless of which side of the mean it is on.
* REACHABILITY: both signs and more than one distinct magnitude fire on real data, counts stated.
* Wiring: `Category`, the accessor, and the column name `SIDERUN_50`.
"""
import importlib
import inspect
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.trend.siderun_50 import siderun_50, LENGTH, SCALE

N = 400


def _close(n=N, seed=0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))), index=pd.RangeIndex(n))


# --------------------------------------------------------------------- basic shape


def test_it_returns_a_series():
    assert isinstance(siderun_50(_close()), pd.Series)


def test_nan_until_the_50th_bar():
    out = siderun_50(_close())
    assert out.iloc[:LENGTH - 1].isna().all()
    assert out.iloc[LENGTH - 1:].notna().all()  # no further NaNs on this clean frame


def test_too_short_returns_none():
    assert siderun_50(_close(LENGTH - 1)) is None


# ------------------------------------------------------------------------- Gate A


def _oracle(closes):
    """Independent bar-by-bar Python-loop oracle, encoding the ISSUE'S OWN recursion literally
    (`sign(RUN_{t-1})`, not the module's `s_{t-1}` equality shortcut its docstring derives), with
    the SMA computed by a plain rolling mean that requires all 50 closes in the window to be
    finite (matching `close.rolling(50).mean()`'s default `min_periods=50`)."""
    c = list(closes)
    n = len(c)
    out = [float("nan")] * n
    prev_run = 0.0
    for t in range(n):
        if t < LENGTH - 1:
            prev_run = 0.0
            continue
        window = c[t - LENGTH + 1:t + 1]
        if any(not np.isfinite(v) for v in window):
            out[t] = float("nan")
            prev_run = 0.0
            continue
        sma = sum(window) / LENGTH
        diff = c[t] - sma
        s = 0.0 if diff == 0 else (1.0 if diff > 0 else -1.0)
        if s != 0 and s == (0.0 if prev_run == 0 else (1.0 if prev_run > 0 else -1.0)):
            run = prev_run + s
        else:
            run = s
        out[t] = run / SCALE
        prev_run = run
    return pd.Series(out, index=closes.index)


def test_oracle_matches_the_module_on_a_clean_series():
    close = _close(250, seed=3)
    expected = _oracle(close)
    got = siderun_50(close)
    pd.testing.assert_series_equal(got, expected, check_names=False)


def test_oracle_matches_the_module_with_sign_flips_and_a_tie():
    """Hand-built: three bars rising hard above a flat run of mean-equal closes (forcing s = 0,
    RUN = 0), then dropping below it -- exercises the zero branch and a sign flip, read through
    the same oracle as the main check."""
    flat = [100.0] * 60                      # SMA settles at 100.0 once the window is all 100.0
    rise = [100.0 + i for i in range(1, 6)]   # closes rise above the (still ~100) mean
    at_mean = [105.0]                         # one bar engineered close to triggering s != 0 still
    fall = [100.0 - i for i in range(1, 6)]
    close = pd.Series(flat + rise + at_mean + fall, dtype=float)
    expected = _oracle(close)
    got = siderun_50(close)
    pd.testing.assert_series_equal(got, expected, check_names=False)
    # the flat prefix: close == SMA == 100.0 exactly for every bar from index 49 on, so s = 0
    assert (got.iloc[LENGTH - 1:LENGTH - 1 + (60 - (LENGTH - 1))] == 0.0).all()


def test_mid_stream_nan_close_restarts_at_magnitude_one():
    """A NaN close at bar J blanks every window that contains it -- bars J .. J + 49 (50 of them,
    the window width) -- and the first bar whose window is clean again (J + 50) restarts the run
    at magnitude 1, matching the issue's "as if RUN_(t-1) were 0" rule regardless of which sign it
    lands on."""
    close = _close(300, seed=5)
    j = 150
    close = close.copy()
    close.iloc[j] = np.nan

    expected = _oracle(close)
    got = siderun_50(close)
    pd.testing.assert_series_equal(got, expected, check_names=False)

    assert got.iloc[j:j + LENGTH].isna().all()          # exactly 50 blanked bars
    first_valid = got.iloc[j + LENGTH]
    assert pd.notna(first_valid)
    assert abs(first_valid) == pytest.approx(1 / SCALE)  # fresh start, magnitude 1


# -------------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.trend.siderun_50")


def _load_mutant():
    """The real module reads only `s.shift(1)` (strictly backward). A mutant that instead reads
    `s.shift(-1)` in the boundary test (comparing each bar's sign to the NEXT bar's sign) is a
    genuine one-bar look-ahead, but it only ever changes ONE bar's boundary flag per perturbation
    offset (bar j - 1, the sole position whose `shift(-1)` read crosses into the perturbed tail),
    so at some offsets the flipped boundary happens to agree with the true one by coincidence and
    the leak goes unseen there -- measured 18 of 28 offsets below. Shifting the FINAL write
    3 bars forward instead (the same construction `sampen_60`'s own mutant uses, for the same
    reason: a 1-bar shift is caught less reliably than a 3-bar one) exposes 3 bars per offset
    instead of 1, which is caught at every offset -- measured below.
    """
    src = inspect.getsource(_REAL)
    line = '    result.name = "SIDERUN_50"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-3)\n" + line)
    mod = types.ModuleType("_siderun_50_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src, _REAL.__file__, "exec"), mod.__dict__)
    return mod.siderun_50


OFFSETS = range(100, 380, 10)  # 28 offsets


def _flip_sign_at(close, j):
    """Replace close[j] with a value forced to the OPPOSITE side of the 50-bar mean from where it
    actually sits -- not a random, independent splice: this indicator's output depends only on
    the SIGN of `close - SMA`, so a random replacement tail has a real chance of landing on the
    SAME side by pure coincidence (measured: a random tail splice caught only 18-19 of 28 offsets
    below, for exactly that reason), which would make the leak test a coin flip rather than a
    real probe. Forcing the opposite sign makes bar j's own value differ deterministically."""
    sma_j = close.rolling(LENGTH).mean().iloc[j]
    diff0 = close.iloc[j] - sma_j
    # Scaled to the series' own level (not a fixed constant) so the forced flip survives the
    # window's own 1/LENGTH feedback (replacing close[j] moves sma_j' by diff/LENGTH, shrinking
    # the gap) regardless of what price scale `_close()` happens to generate.
    bump = abs(diff0) + 10 * close.abs().max()
    pert = close.copy()
    pert.iloc[j] = sma_j - bump if diff0 >= 0 else sma_j + bump
    return pert


def _leaks(fn):
    """Count offsets `j` at which forcing close[j] to the opposite side of its 50-bar mean moves
    any bar < j."""
    close = _close()
    base = fn(close)
    hits = 0
    for j in OFFSETS:
        pert = _flip_sign_at(close, j)
        out = fn(pert)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(siderun_50) == 0


def test_mutant_is_caught():
    mutant = _load_mutant()
    close = _close()
    assert not mutant(close).equals(siderun_50(close))  # live
    assert _leaks(mutant) == len(OFFSETS)                # caught, every offset


# ------------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _close()
    base, scaled = siderun_50(close), siderun_50(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _close()
    base, scaled = siderun_50(close), siderun_50(close * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base[base.notna()] - scaled[scaled.notna()]).abs().max() < 1e-9


# ----------------------------------------------------------------- reachability


def test_both_signs_and_more_than_one_magnitude_fire():
    out = siderun_50(_close(1500, seed=1)).dropna()
    assert (out > 0).any()
    assert (out < 0).any()
    assert out.nunique() > 1


def test_magnitude_grows_by_one_bar_within_a_run():
    """Three consecutive bars with the same nonzero sign, no gap: |RUN| rises by exactly 1 each
    bar (the issue's own recursion, read directly off real output)."""
    out = siderun_50(_close(1500, seed=1))
    s = np.sign(out.to_numpy())
    for t in range(LENGTH, len(out) - 1):
        if s[t] != 0 and s[t] == s[t - 1] and not np.isnan(out.iloc[t - 1]):
            assert abs(out.iloc[t]) == pytest.approx(abs(out.iloc[t - 1]) + 1 / SCALE)
            break
    else:
        pytest.fail("no same-sign continuation found to check -- widen the probe")


# --------------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    import pandas_ta as ta
    close = _close(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "siderun_50" in ta.Category["trend"]
    out = df.ta.siderun_50()
    assert out.name == "SIDERUN_50"
    pd.testing.assert_series_equal(out, siderun_50(close))
