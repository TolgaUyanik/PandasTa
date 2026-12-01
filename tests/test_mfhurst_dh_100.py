# -*- coding: utf-8 -*-
"""`mfhurst_dh_100` -- issue #448, multifractal width H(1) - H(3) of the
generalised Hurst exponent family (Barabasi & Vicsek 1991; Di Matteo, Aste
& Dacorogna 2003; nolds `mfhurst_b`). Numbers pinned here, in order of how
much it would hurt to lose:

1. **Gate A — correctness.** `nolds` is not installed in this worktree and
   web access is unavailable, so Gate A is the weakest of the four source
   kinds (math, per docs/ImplementingAnIndicator.md): a fixture computed BY
   HAND from the issue's own formula, not a diff against the library's
   code. `test_hand_fixture_one_lag_pair` works a single (lag, q) cell for
   an 18-close window with every number spelled out; `test_against_independent_python_reimplementation`
   re-derives the full 7-lag, two-q pipeline in plain Python/`math` (no
   numpy, no shared code with the module) and checks it against the
   vectorised module to float tolerance on a 150-bar synthetic window.
2. **Gate B — causality.** `_reach`/`_mutant` (CLAUDE.md's device): the real
   module moves 0 bars before a perturbation cut; a mutant whose result is
   read one bar ahead moves at least 1.
3. **The issue's own NaN rule.** `test_a_lag_with_no_nonzero_diff_blanks_the_whole_bar`:
   a period-2 price oscillation makes lag 2's (the only even lag in the
   grid) diffs all exactly zero inside the window, while every other lag
   still has real (odd-lag, alternating-ratio) diffs -- and the column is
   NaN at that bar, matching "NaN ... when any lag has no non-zero
   difference", not merely "NaN when every lag is degenerate".
4. **Gate D — scale-free.** Bit-identical under close x8/x64 (the diff is a
   logarithm of a price RATIO, exact under a binary rescale); `rtol=1e-9`
   under x10/x3.7.
5. **Bad data.** A NaN, zero or negative close inside the window blanks
   every bar whose window holds it.
"""
import inspect
import math
import sys

import numpy as np
import pandas as pd
import pytest

from pandas_ta.statistics.mfhurst_dh_100 import (LAGS, MIN_LENGTH, Q_HIGH, Q_LOW, _c_q,
                                                   mfhurst_dh_100)

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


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


def _mutant():
    """The module with its result read one bar AHEAD: a real non-causal implementation."""
    src = inspect.getsource(sys.modules["pandas_ta.statistics.mfhurst_dh_100"])
    line = "    result.name = "
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    ns = {"__name__": "mfhurst_dh_100_mutant"}
    exec(compile(src, "mfhurst_dh_100_mutant", "exec"), ns)
    return ns["mfhurst_dh_100"]


def test_it_returns_a_series():
    assert isinstance(mfhurst_dh_100(_close()), pd.Series)


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(mfhurst_dh_100) == 0
    assert _reach(_mutant()) >= 1


def test_scale_free():
    close = _close()
    base = mfhurst_dh_100(close)
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(mfhurst_dh_100(close * f), base), f
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = mfhurst_dh_100(close * f)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=0)


def test_produces_values_and_is_not_constant():
    """A floor, not Gate C: some bars produce a value, and not all the same value."""
    out = mfhurst_dh_100(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1


def test_first_valid_bar_is_length_plus_one_closes():
    length = 20
    close = _close(60)
    out = mfhurst_dh_100(close, length=length)
    assert out.iloc[:length].isna().all()
    assert np.isfinite(out.iloc[length])


def test_too_small_length_falls_back_to_default():
    close = _close(300)
    out = mfhurst_dh_100(close, length=5)       # below MIN_LENGTH = max(LAGS) = 17
    default = mfhurst_dh_100(close)
    assert _same(out, default)


def test_min_length_boundary_is_honored_not_defaulted():
    """`length == MIN_LENGTH` (17, the largest lag's one-pair floor) must be
    honored through the public entry point, not silently fall back to the
    length=100 default -- a boundary bug (off-by-one in the MIN_LENGTH
    comparison, or in the length-to-width slicing) would otherwise slip
    past `test_too_small_length_falls_back_to_default`, which only exercises
    a length well BELOW the floor."""
    close = _close(60)   # too short for the length=100 default (needs 101 closes)
    out = mfhurst_dh_100(close, length=MIN_LENGTH)
    default = mfhurst_dh_100(close)
    assert np.isfinite(out.iloc[MIN_LENGTH])  # first valid bar at MIN_LENGTH (18 closes), not 100
    assert default is None                    # the default needs 101 closes this frame doesn't have


def test_offset():
    close = _close(300)
    base = mfhurst_dh_100(close)
    fwd = mfhurst_dh_100(close, offset=2)
    back = mfhurst_dh_100(close, offset=-2)
    assert _same(fwd, base.shift(2))
    assert _same(back, base.shift(-2))


# --- Gate A: correctness, by hand -------------------------------------------------

def test_hand_fixture_one_lag_pair():
    """Lag d=1, on an 18-close window (length=17=MIN_LENGTH, so exactly one
    output row). Every diff at lag 1 is computed by hand from the issue's
    formula: diff(t, 1) = log(x[t+1] / x[t]) for t = 0..16, none of them
    zero -- checked against the module's own `_c_q` helper, not a second,
    separately-written re-derivation (that is `test_against_independent_python_reimplementation`,
    below)."""
    closes = [100.0, 101.0, 99.0, 102.0, 98.0, 103.0, 97.0, 104.0,
              96.0, 105.0, 95.0, 106.0, 94.0, 107.0, 93.0, 108.0, 92.0, 109.0]
    assert len(closes) == 18
    diffs_lag1 = [math.log(closes[t + 1] / closes[t]) for t in range(17)]
    assert all(d != 0 for d in diffs_lag1)
    c1_lag1 = sum(abs(d) for d in diffs_lag1) / len(diffs_lag1)
    c3_lag1 = sum(abs(d) ** 3 for d in diffs_lag1) / len(diffs_lag1)

    windows = np.array(closes, dtype=float).reshape(1, 18)
    assert _c_q(windows, 1, 1)[0] == pytest.approx(c1_lag1, rel=1e-12)
    assert _c_q(windows, 1, 3)[0] == pytest.approx(c3_lag1, rel=1e-12)


def test_against_independent_python_reimplementation():
    """The full 7-lag, two-q, OLS-slope pipeline, re-derived in plain
    Python/`math` with no numpy and no code shared with the module, on a
    150-close synthetic window (one output bar), checked to float tolerance."""
    rng = np.random.default_rng(7)
    full = (100 * np.exp(np.cumsum(rng.normal(0, 0.02, 150)))).tolist()
    close = pd.Series(full)
    window = full[-101:]  # default length=100 reads only the last 101 closes

    def h(q):
        log_c = []
        for d in LAGS:
            x = [math.log(v) for v in window]
            diffs = [x[t + d] - x[t] for t in range(len(x) - d)]
            nonzero = [abs(v) for v in diffs if v != 0]
            c_q = sum(v ** q for v in nonzero) / len(nonzero)
            log_c.append(math.log(c_q))
        log_d = [math.log(d) for d in LAGS]
        mean_x, mean_y = sum(log_d) / len(log_d), sum(log_c) / len(log_c)
        num = sum((x - mean_x) * (y - mean_y) for x, y in zip(log_d, log_c))
        den = sum((x - mean_x) ** 2 for x in log_d)
        return (num / den) / q

    expected = h(Q_LOW) - h(Q_HIGH)
    out = mfhurst_dh_100(close)
    assert np.isfinite(out.iloc[-1])
    np.testing.assert_allclose(out.iloc[-1], expected, rtol=1e-10, atol=0)


# --- the issue's own NaN rule ------------------------------------------------------

def test_a_lag_with_no_nonzero_diff_blanks_the_whole_bar():
    """A period-2 price oscillation: close[t+2] == close[t] for every t, so lag
    2 (the only even lag in the grid) has every diff exactly zero -- "no
    non-zero difference" at that lag -- while lags 1, 3, 5, 7, 11, 17 (odd)
    still alternate between two distinct nonzero diffs. The issue states the
    column is NaN "when any lag has no non-zero difference", not only when
    every lag is degenerate."""
    a, b = 100.0, 110.0
    closes = [a if i % 2 == 0 else b for i in range(200)]
    close = pd.Series(closes)
    out = mfhurst_dh_100(close)
    assert out.notna().sum() == 0

    # Sanity: a period-4 oscillation instead -- no lag in the grid is a
    # multiple of 4, so no lag is EVER all-zero (each still has at least one
    # surviving t with an unequal pair across the 4-cycle) -- leaves every
    # lag with real diffs and produces real, finite values.
    pattern = [a, b, b, a]
    closes4 = [pattern[i % 4] for i in range(200)]
    out4 = mfhurst_dh_100(pd.Series(closes4))
    assert out4.notna().sum() > 0


def test_bad_close_blanks_every_window_holding_it():
    """Bar T's window holds closes T - length .. T (length=100 here), so a bad
    close at index 150 reaches bars T = 150 .. 250 (101 bars) and no others."""
    close = _close(300)
    close.iloc[150] = np.nan
    out = mfhurst_dh_100(close)
    base = mfhurst_dh_100(_close(300))
    affected = range(150, 251)
    assert out.iloc[list(affected)].isna().all()
    untouched = [i for i in range(300) if i not in affected]
    assert _same(out.iloc[untouched].reset_index(drop=True),
                 base.iloc[untouched].reset_index(drop=True))


def test_accessor_is_wired():
    df = pd.DataFrame({"close": _close(200)})
    out = df.ta.mfhurst_dh_100()
    assert isinstance(out, pd.Series)
    assert out.name == "MFHURST_DH_100"
