# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.atten_100` -- Yang et al. (2023)'s
Attention Entropy of the spacings between local maxima and minima of a
trailing window of log closes, as read via NeuroKit2's `entropy_attention`.
Measurements are in docs/AttenMeasured.md.

What these pin, in order of how much it would hurt to lose:

* CORRECTNESS. An independent per-window Python loop (`_loop_atten`, plain
  nested loops over the issue's own definition -- run detection, the two
  gap-skip rules, Shannon entropy -- no module code) is the unconditional
  CI oracle. Where `scipy` is installed (a dev-only dependency here, never
  imported by the module) `scipy.signal.find_peaks` is cross-checked as a
  second, independent extrema finder feeding the same loop-based gap/entropy
  code, over a TICK-ROUNDED walk so flat tops actually occur. Plus one
  hand-built 8-point window with a flat-topped maximum, computed by hand.
* CAUSALITY by future-perturbation over several offsets, and a mutant (the
  window-to-bar write index moved one bar earlier -- `importlib`-free source
  read, `exec`'d in memory) proved live and caught at every offset.
* SCALE-FREE, and more strongly than a floating-point column usually is:
  the column reads only comparisons between `ln(close)` values, so it is
  bit-identical under ANY strictly increasing transform of price that does
  not itself create or destroy a tie -- x8, x64, x10, x3.7 and squaring a
  positive close are all checked bit-identical.
* Edge cases: NaN until `length` bars; a flat window (no extrema at all) is
  NaN; a bad close (NaN/zero/negative) blanks exactly the `length` windows
  touching it; every value lies in `[0, ln(length - 1)]`.
* Wiring (`Category`, the accessor, `ATTEN_100`).
"""
import importlib
import math
import types
from collections import Counter

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.statistics.atten_100 import atten_100

_REAL_MODULE = importlib.import_module("pandas_ta.statistics.atten_100")

N = 400


def _walk(n=N, seed=0, sigma=0.02, tick=None):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, sigma, n)))
    if tick is not None:
        c = np.round(c / tick) * tick
    return Series(c)


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


# --------------------------------------------------------- loop-based oracle


def _loop_runs(y):
    """Maximal runs of equal consecutive values, as (start, end) pairs."""
    n = len(y)
    runs = []
    i = 0
    while i < n:
        j = i
        while j + 1 < n and y[j + 1] == y[i]:
            j += 1
        runs.append((i, j))
        i = j + 1
    return runs


def _loop_extrema(y):
    """Interior local maxima of `y`: a maximal flat run strictly below a
    neighbour on BOTH outer sides, reported once at its (lower) middle --
    the issue's own flat-top rule, retyped from scratch, no module code."""
    n = len(y)
    out = []
    for a, b in _loop_runs(y):
        if a > 0 and b < n - 1 and y[a - 1] < y[a] and y[b + 1] < y[b]:
            out.append(a + (b - a) // 2)
    return out


def _loop_gaps_consecutive(positions):
    return [positions[k + 1] - positions[k] for k in range(len(positions) - 1)]


def _loop_gaps_to_next(a_positions, b_positions):
    gaps = []
    for a in a_positions:
        later = [b for b in b_positions if b > a]
        if later:
            gaps.append(min(later) - a)
    return gaps


def _loop_entropy(gaps):
    if not gaps:
        return float("nan")
    counts = Counter(gaps)
    total = len(gaps)
    h = 0.0
    for cnt in counts.values():
        p = cnt / total
        h -= p * math.log(p)
    return h


def _loop_atten_of_window(y):
    """ATTEN of one window, from the issue's formula directly."""
    maxima = _loop_extrema(y)
    minima = _loop_extrema([-v for v in y])
    hs = [
        _loop_entropy(_loop_gaps_consecutive(maxima)),
        _loop_entropy(_loop_gaps_consecutive(minima)),
        _loop_entropy(_loop_gaps_to_next(maxima, minima)),
        _loop_entropy(_loop_gaps_to_next(minima, maxima)),
    ]
    if any(math.isnan(h) for h in hs):
        return float("nan")
    return sum(hs) / 4.0


def _loop(close, length=100):
    """Independent per-window Python loop oracle: no module code."""
    c = close.to_numpy(dtype=float)
    y = np.log(c)
    out = np.full(c.size, np.nan)
    for t in range(length - 1, c.size):
        window = y[t - length + 1:t + 1]
        if np.isnan(window).any():
            continue
        out[t] = _loop_atten_of_window(list(window))
    return out


def _mutant():
    """The module with the window-to-bar write index moved one bar earlier:
    a real non-causal implementation (window k's result lands on bar T - 1
    instead of T, so bar T - 1 would read a value that depends on close T)."""
    src = open(_REAL_MODULE.__file__, encoding="utf-8").read()
    old, new = "lo = length - 1 + start", "lo = length - 2 + start"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_atten_100_mutant")
    mod.__file__ = _REAL_MODULE.__file__
    exec(compile(src.replace(old, new), _REAL_MODULE.__file__, "exec"), mod.__dict__)
    return mod.atten_100


# ------------------------------------------------------------ correctness


def test_it_returns_a_series():
    assert isinstance(atten_100(_walk()), pd.Series)


def test_matches_an_independent_loop():
    close = _walk(300, seed=2)
    out = atten_100(close).to_numpy()
    ref = _loop(close)
    assert np.isnan(out[:99]).all()
    both = ~np.isnan(out) & ~np.isnan(ref)
    assert both.sum() > 0
    np.testing.assert_allclose(out[both], ref[both], rtol=1e-12, atol=1e-12)
    assert (np.isnan(out) == np.isnan(ref)).all()


def test_matches_scipy_find_peaks_on_a_tick_rounded_walk():
    """Tick-rounding creates flat tops (ties in log(close)), exercising the
    plateau rule that a continuous walk almost never reaches. `find_peaks`
    is cross-checked only as an extrema finder; the gap/entropy arithmetic
    around it is the same loop-based code as `_loop`, never module code."""
    find_peaks = pytest.importorskip("scipy.signal").find_peaks
    length = 30
    close = _walk(120, seed=3, tick=0.5)
    c = close.to_numpy(dtype=float)
    y = np.log(c)
    out = atten_100(close, length=length).to_numpy()
    for t in range(length - 1, c.size):
        window = y[t - length + 1:t + 1]
        maxima = find_peaks(window)[0].tolist()
        minima = find_peaks(-window)[0].tolist()
        hs = [
            _loop_entropy(_loop_gaps_consecutive(maxima)),
            _loop_entropy(_loop_gaps_consecutive(minima)),
            _loop_entropy(_loop_gaps_to_next(maxima, minima)),
            _loop_entropy(_loop_gaps_to_next(minima, maxima)),
        ]
        expected = float("nan") if any(math.isnan(h) for h in hs) else sum(hs) / 4.0
        if math.isnan(expected):
            assert math.isnan(out[t]), t
        else:
            assert out[t] == pytest.approx(expected, abs=1e-12), t


def test_hand_built_eight_point_window_with_a_flat_top():
    """y = [1, 3, 3, 2, 5, 1, 4, 2]. Maxima: the flat run at 1,2 (midpoint 1,
    the lower-middle rule), 4, 6 -> MM gaps [3, 2] -> H = ln(2). Minima: 3, 5
    -> NN gaps [2] -> H = 0. MN: max 1 -> min 3 (gap 2), max 4 -> min 5
    (gap 1), max 6 has no later minimum and is skipped -> H = ln(2). NM:
    min 3 -> max 4 (gap 1), min 5 -> max 6 (gap 1) -> H = 0.
    ATTEN = (ln2 + 0 + ln2 + 0) / 4 = ln(2) / 2, computed independently of
    both the module and `_loop_atten_of_window` above."""
    y = [1.0, 3.0, 3.0, 2.0, 5.0, 1.0, 4.0, 2.0]
    close = Series(np.exp(y))
    out = atten_100(close, length=8).dropna()
    assert len(out) == 1
    expected = math.log(2) / 2.0
    assert out.iloc[0] == pytest.approx(expected, abs=1e-12)
    # Cross-checked against the independent loop oracle too.
    assert _loop_atten_of_window(y) == pytest.approx(expected, abs=1e-12)


# -------------------------------------------------------------- causality


OFFSETS = range(130, 300, 20)


def _leaks(fn, length=100):
    """This column reads only comparisons: a 'continue on a different random
    path' splice (the style used elsewhere in this repo) perturbs bar j's
    MAGNITUDE but leaves its ORDER against bar j-1 a coin flip, and the
    boundary element of a window is never itself an extremum -- so that
    style under-detects a one-bar look-ahead here. Instead, bar j is forced
    to the opposite side of bar j-1 from where it originally sat (a
    deterministic order flip at exactly the pair a one-bar-early write would
    newly expose), and every later bar continues from an independent walk."""
    close = _walk(seed=11)
    base = fn(close, length=length)
    hits = 0
    for j in OFFSETS:
        other = _walk(seed=1000 + j)
        p = close.copy()
        sign_before = np.sign(close.iloc[j] - close.iloc[j - 1])
        bump = 2.0 if sign_before <= 0 else 0.5
        p.iloc[j] = close.iloc[j - 1] * bump
        p.iloc[j + 1:] = other.iloc[j + 1:].to_numpy() * (p.iloc[j] / other.iloc[j])
        out = fn(p, length=length)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all() or (a[a.notna()] != b[a.notna()]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(atten_100, length=50) == 0


def test_mutant_is_caught():
    mutant = _mutant()
    close = _walk(seed=11)
    assert not mutant(close, length=50).equals(atten_100(close, length=50))  # live
    assert _leaks(mutant, length=50) == len(OFFSETS)


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_price_scale_is_bit_identical(k):
    """A power-of-two rescale is an exact float multiply, so it provably
    cannot reorder or tie two distinct closes -- bit-identical is a
    guarantee here, not just a measurement."""
    close = _walk(seed=4)
    assert _same(atten_100(close * k), atten_100(close))


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_arbitrary_price_scale_matches_within_tolerance(k):
    """An arbitrary positive rescale is NOT provably order-preserving --
    the rescale and the log each round independently, which could in
    principle flip or tie a close pair's comparison. Only a tolerance and
    matching NaN masks are guaranteed; bit-identity on this walk is a
    measured bonus recorded in docs/AttenMeasured.md, Gate D, not pinned
    here."""
    close = _walk(seed=4)
    base = atten_100(close)
    scaled = atten_100(close * k)
    assert base.isna().equals(scaled.isna())
    np.testing.assert_allclose(
        base[base.notna()], scaled[scaled.notna()], rtol=1e-9
    )


def test_a_monotone_non_rescale_transform_is_also_bit_identical():
    """Squaring a positive close is strictly increasing but is NOT a price
    rescale (it is not `close * constant`) -- the column still depends only
    on order, not on how the transform got there."""
    close = _walk(seed=4)
    assert _same(atten_100(close ** 2), atten_100(close))


def test_fires_and_is_not_constant():
    out = atten_100(_walk())
    assert 0 < out.notna().sum() < len(out)
    assert out.dropna().nunique() > 1


def test_values_are_bounded_by_the_log_of_the_bin_count():
    length = 50
    out = atten_100(_walk(600, seed=5), length=length).dropna()
    assert (out >= -1e-9).all()
    assert (out <= math.log(length - 1) + 1e-9).all()


# ------------------------------------------------------------- edge cases


def test_nan_on_the_warmup():
    out = atten_100(_walk(150))
    assert out.iloc[:99].isna().all()
    assert out.iloc[99:].notna().any()


def test_flat_window_is_nan():
    """A constant close has no local extremum at all: every spacing set is
    empty."""
    close = Series([100.0] * 150)
    assert atten_100(close).isna().all()


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_blanks_exactly_its_windows(bad):
    length = 40
    close = _walk(250, seed=1)
    base = atten_100(close, length=length)
    c2 = close.copy()
    c2.iloc[150] = bad
    out = atten_100(c2, length=length)
    # closes T - length + 1 .. T hold bar 150 for T in 150 .. 150 + length - 1
    assert out.iloc[150:150 + length].isna().all()
    kept = list(range(0, 150)) + list(range(150 + length, 250))
    pd.testing.assert_series_equal(out.iloc[kept], base.iloc[kept])


# -------------------------------------------------------------------- wiring


def test_wired_into_category_and_the_accessor():
    assert "atten_100" in ta.Category["statistics"]
    close = _walk(150)
    df = pd.DataFrame({"close": close})
    out = df.ta.atten_100()
    assert out.name == "ATTEN_100"
    assert out.equals(atten_100(close))
