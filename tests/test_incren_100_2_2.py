# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.incren_100_2_2` -- increment entropy
(Liu, Jiang, Xu and Xue 2016) of 99 increments (98 words) of 100 log closes,
m = 2, q = 2, delay 1 (issue #498). Numbers are reproduced by `python
docs/measure_incren_100_2_2.py`; the receipt is `docs/Incren10022Measured.md`.

What these tests pin, in order of how much it would hurt to lose:

* GATE A, the formula itself, against two independent re-derivations that
  share no code with `_incren_rows`: a hand-built two-value alternating
  increment window whose 98 consecutive-pair words collapse to exactly two
  shapes with a known 49/49 split (`test_hand_built_two_value_window_matches_the_closed_form`),
  and a brute-force oracle (plain Python loops, per-word sd from first
  principles, no `sliding_window_view`, no vectorised helper) run bar by bar
  over several bars of a real frame (`test_oracle_matches_the_module_over_several_bars`).
  Neither NeuroKit2 nor web access is available in this worktree, so neither
  check is against the library's own source -- the weakest of the four Gate
  A kinds, per `docs/ImplementingAnIndicator.md` step 4.
* CAUSALITY by future-perturbation: rewriting bars `>= j` must never move a
  bar `< j`, over many offsets. A look-ahead mutant (`inspect.getsource`, the
  final write shifted bars forward with `exec`'d source, never a hand-written
  copy) is proved live, then caught at every offset.
* SCALE-FREE: bit-identical under x8 and x64 (a close rescale leaves every
  increment exactly unchanged under exact arithmetic), within tolerance under
  x10 and x3.7, matching NaN masks.
* The LOCAL (per-word, not per-window) size class: a word whose two
  increments are equal (s_j = 0) reads the defined symbol (0, 0), and a
  window whose increments are all identical reads exactly 0, not NaN -- the
  issue's own contrast with `dispen_100_2_6`.
* BOUNDS: the column stays in [0, ln(25)] (a Shannon entropy over 25
  outcomes).
* REACHABILITY floor: produces more than one distinct value on a 1,500-bar
  probe.
* Wiring: `Category`, the accessor, and the column name `INCREN_100_2_2`.
"""
import importlib
import inspect
import math
import types
from collections import Counter

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.statistics.incren_100_2_2 import incren_100_2_2

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


# --------------------------------------------------------------------- basic shape


def test_it_returns_a_series():
    assert isinstance(incren_100_2_2(_close()), pd.Series)


def test_nan_until_100_closes():
    out = incren_100_2_2(_close())
    assert out.iloc[:99].isna().all()


def test_too_short_returns_none():
    assert incren_100_2_2(_close(99)) is None  # needs 100 closes, has 99


def test_constant_return_window_is_exactly_zero_not_nan():
    """Every increment identical: every word has s_j = 0, so every word's
    symbol is the defined (0, 0) -- the issue's own rule, in contrast to
    `dispen_100_2_6` (whose window-relative sd makes a flat window NaN).
    A single pattern at probability 1 has entropy exactly 0.

    Closes double every bar (a power-of-two ratio): `close[t+1] / close[t]`
    is exactly `2.0` in IEEE division for every `t` (no rounding), so
    `log(2.0)` is the SAME bit pattern at every increment -- unlike a
    per-bar `exp(0.001 * t)` construction, which would make increments only
    approximately equal and could leave a word's `s_j` a float hair above
    zero instead of exactly zero.
    """
    close = Series(100.0 * (2.0 ** np.arange(105)))
    out = incren_100_2_2(close)
    assert out.iloc[99:].eq(0.0).all()


# ------------------------------------------------------------------------- Gate A


def test_hand_built_two_value_window_matches_the_closed_form():
    """A hand-derivable fixture, straight from the issue's own definition --
    the weakest of the four Gate A kinds (no library oracle is available),
    stated as such in `docs/Incren10022Measured.md`.

    99 increments alternating LOW, HIGH, LOW, HIGH, ... (50 LOW, 49 HIGH).
    Each word w_j = (v_j, v_(j+1)) alternates (LOW, HIGH) at every even j
    (49 of them) and (HIGH, LOW) at every odd j (49 of them) over the 98
    words -- an exact 49/49 split over exactly 2 of the 25 possible
    (code, code) words, each sd s_j = |HIGH - LOW| / sqrt(2) identical.
    By construction |LOW| == |HIGH| == 0.01, so each element's own
    size class is identical regardless of sign, floored below `q = 2`.
    """
    low, high = -0.01, 0.01
    increments = np.array([low if i % 2 == 0 else high for i in range(99)])
    closes = Series(100.0 * np.exp(np.concatenate([[0.0], np.cumsum(increments)])))

    s = abs(high - low) / math.sqrt(2.0)
    size_low = min(2, math.floor(abs(low) * 2 / s))
    size_high = min(2, math.floor(abs(high) * 2 / s))
    assert size_low == 1 and size_high == 1, "fixture assumption moved -- recompute the closed form"

    p = 49 / 98  # == 0.5 exactly: two symbols, 49 words each
    expected = -(p * math.log(p) + p * math.log(p)) / 1  # divisor (m - 1) = 1
    assert expected == pytest.approx(math.log(2), abs=1e-12)

    # 100 closes hold exactly one fired bar: v[0] (no earlier close) sits in
    # the window ending at bar 98, emptying it, so the first (and only)
    # value is at bar 99.
    value = float(incren_100_2_2(closes).iloc[99])
    assert value == pytest.approx(expected, abs=1e-9)


def _oracle_incren(window):
    """Independent brute-force reimplementation of the issue's formula -- an
    explicit Python loop, no `sliding_window_view`, no vectorised helper, no
    shortcut for the per-word sample sd. `window`: 99 increments, oldest
    first."""
    w = [float(x) for x in window]
    n = len(w)
    patterns = []
    for j in range(n - 1):
        a, b = w[j], w[j + 1]
        mean = (a + b) / 2.0
        s = math.sqrt(((a - mean) ** 2 + (b - mean) ** 2) / 1)  # ddof=1, two values
        if s == 0.0:
            ca = cb = 0
        else:
            def code(x):
                sign = 0 if x == 0 else (1 if x > 0 else -1)
                size = min(2, math.floor(abs(x) * 2 / s))
                return sign * size
            ca, cb = code(a), code(b)
        patterns.append((ca, cb))
    counts = Counter(patterns)
    total = len(patterns)
    return -sum((c / total) * math.log(c / total) for c in counts.values()) / 1


def test_oracle_matches_the_module_over_several_bars():
    """The brute-force oracle above against the module, bar by bar, on
    several bars of real-shaped (non-degenerate) increments."""
    close = _close(350, seed=7)
    out = incren_100_2_2(close)
    r = np.log(close.to_numpy()[1:] / close.to_numpy()[:-1])
    checked = 0
    for t in range(99, 350, 13):  # every 13th eligible bar
        window = r[t - 99:t]
        expected = _oracle_incren(window)
        got = float(out.iloc[t])
        assert got == pytest.approx(expected, abs=1e-9)
        checked += 1
    assert checked == 20


# -------------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.statistics.incren_100_2_2")


def _load_mutant():
    """The module with its result read THREE bars AHEAD of where it is
    written -- a real non-causal implementation, not a hand-written copy.
    Measured (`docs/measure_incren_100_2_2.py`, "Mutant depth probe"): a
    one-bar shift is caught at 23 of 29 offsets below, two bars at 27, three
    bars at all 29 -- so three is what this test uses."""
    src = inspect.getsource(_REAL)
    line = '    result.name = "INCREN_100_2_2"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-3)\n" + line)
    mod = types.ModuleType("_incren_100_2_2_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src, _REAL.__file__, "exec"), mod.__dict__)
    return mod.incren_100_2_2


OFFSETS = range(150, 580, 15)  # 29 offsets


def _leaks(fn):
    """Count offsets `j` at which rewriting bars >= j moves any bar < j."""
    close = _close()
    base = fn(close)
    other = _close(seed=99)
    hits = 0
    for j in OFFSETS:
        pert = close.copy()
        pert.iloc[j:] = other.iloc[j:].values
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
    assert _leaks(incren_100_2_2) == 0


def test_mutant_is_caught():
    mutant = _load_mutant()
    close = _close()
    assert not mutant(close).equals(incren_100_2_2(close))     # live
    assert _leaks(mutant) == len(OFFSETS)                        # caught, every offset


# ------------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _close()
    base, scaled = incren_100_2_2(close), incren_100_2_2(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _close()
    base, scaled = incren_100_2_2(close), incren_100_2_2(close * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base[base.notna()] - scaled[scaled.notna()]).abs().max() < 1e-9


# ----------------------------------------------------------------- bounds / shape


def test_column_is_bounded_in_shannon_range():
    out = incren_100_2_2(_close(1500, seed=1)).dropna()
    assert len(out) > 0
    assert out.min() >= -1e-12
    assert out.max() <= math.log(25) + 1e-9


def test_column_is_not_constant():
    out = incren_100_2_2(_close(1500, seed=1)).dropna()
    assert len(out) > 0 and out.nunique() > 1


# --------------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    import pandas_ta as ta
    close = _close(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "incren_100_2_2" in ta.Category["statistics"]
    out = df.ta.incren_100_2_2()
    assert out.name == "INCREN_100_2_2"
    pd.testing.assert_series_equal(out, incren_100_2_2(close))
