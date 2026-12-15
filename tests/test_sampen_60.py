# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.sampen_60` -- sample entropy (Richman and Moorman 2000) of
60 log returns, m = 2, r = 0.2 * sd (issue #473). Numbers are reproduced by
`python docs/measure_sampen_60.py`; the receipt is `docs/Sampen60Measured.md`.

What these tests pin, in order of how much it would hurt to lose:

* GATE A, the formula itself, against two independent re-derivations that share no code with
  `_sampen_rows`: a hand-built alternating-return window whose template shapes collapse to
  exactly two values, so A == B and the result has the closed form 0
  (`test_hand_built_periodic_window_is_zero`), and a brute-force double-loop oracle run bar by
  bar over several bars of a real frame (`test_oracle_matches_the_module_over_several_bars`).
  Neither antropy nor nolds is installed in this worktree and web access is unavailable, so
  neither check is against either library's own source -- the weakest of the four Gate A kinds,
  per `docs/ImplementingAnIndicator.md` step 4.
* CAUSALITY by future-perturbation: rewriting bars `>= j` must never move a bar `< j`, over many
  offsets. A look-ahead mutant (`inspect.getsource`, the final write shifted one bar forward with
  `exec`'d source, never a hand-written copy) is proved live, then caught at every offset.
* SCALE-FREE: bit-identical under x8 and x64 (a close rescale leaves the log returns exactly
  unchanged under exact arithmetic), within tolerance under x10 and x3.7, matching NaN masks.
* A hand-built flat window (sd == 0, so tol == 0 and no pair's distance can be strictly below it)
  reads NaN -- the issue's own example of the A = 0 / B = 0 rule.
* REACHABILITY floor: produces more than one distinct value on the 1,500-bar probe.
* A clean, highly regular series (small noise on a sine-shaped return path) reads materially
  lower than gaussian-noise returns -- the issue's own direction ("low = regular, high =
  irregular").
* Wiring: `Category`, the accessor, and the column name `SAMPEN_60`.
"""
import importlib
import inspect
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.statistics.sampen_60 import sampen_60

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _structured(n=N, seed=0, period=15.0, amp=0.01, sigma=0.0002):
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    returns = amp * np.sin(2 * np.pi * t / period) + rng.normal(0.0, sigma, n)
    return pd.Series(100.0 * np.exp(np.cumsum(returns)), index=pd.RangeIndex(n))


# --------------------------------------------------------------------- basic shape


def test_it_returns_a_series():
    assert isinstance(sampen_60(_close()), pd.Series)


def test_nan_until_61_closes():
    out = sampen_60(_close())
    assert out.iloc[:60].isna().all()


def test_too_short_returns_none():
    assert sampen_60(_close(60)) is None  # needs 61 closes, has 60


def test_flat_window_is_nan():
    """sd == 0 over the 60-return window: tol == 0, and no pair's Chebyshev distance (always
    >= 0) can be strictly below it, so A == B == 0 -- the issue's own example of the A = 0 /
    B = 0 -> NaN rule."""
    close = Series([100.0] * 65)
    out = sampen_60(close)
    assert out.iloc[59:].isna().all()


# ------------------------------------------------------------------------- Gate A


def test_hand_built_periodic_window_is_zero():
    """A hand-derivable fixture, straight from the issue's own definition -- the weakest of the
    four Gate A kinds (no library oracle is available), stated as such in
    `docs/Sampen60Measured.md`.

    60 returns alternating 0, 0.01, 0, 0.01, .. . The 58 length-2 templates (i = 0 .. 57) are
    exactly (0, 0.01) at even i (29 of them) and (0.01, 0) at odd i (29 of them); the 58 length-3
    templates are exactly (0, 0.01, 0) at even i and (0.01, 0, 0.01) at odd i, same split. Within
    either group every pairwise Chebyshev distance is 0 (identical templates, so < tol as long as
    tol > 0); across the two groups it is 0.01 (> tol for any window this regular). So at BOTH
    lengths, B = A = 2 * C(29, 2) = 2 * 406 = 812, and SAMPEN_60 = -ln(A / B) = -ln(1) = 0 exactly.
    """
    returns = np.tile([0.0, 0.01], 30)  # 60 returns
    closes = Series(100.0 * np.exp(np.concatenate([[0.0], np.cumsum(returns)])))
    # 61 closes hold exactly one fired bar: r[0] (no earlier close) sits in the window ending at
    # bar 59, emptying it, so the first (and only) value is at bar 60.
    value = float(sampen_60(closes).iloc[60])
    assert value == pytest.approx(0.0, abs=1e-12)


def _oracle_sampen(window):
    """Independent brute-force reimplementation of the issue's formula -- an explicit double loop
    over template pairs, no `sliding_window_view`, no `np.triu_indices`. `window`: 60 log returns,
    oldest first."""
    w = [float(v) for v in window]
    n = len(w)
    mean = sum(w) / n
    sd = (sum((v - mean) ** 2 for v in w) / (n - 1)) ** 0.5
    tol = 0.2 * sd
    if tol == 0.0:
        return float("nan")

    m = 2
    t = n - m  # 58
    templates_m = [w[i:i + m] for i in range(t)]
    templates_m1 = [w[i:i + m + 1] for i in range(t)]

    def count_matches(templates):
        matches = 0
        for i in range(len(templates)):
            for j in range(i + 1, len(templates)):
                dist = max(abs(a - b) for a, b in zip(templates[i], templates[j]))
                if dist < tol:
                    matches += 1
        return matches

    b_count = count_matches(templates_m)
    a_count = count_matches(templates_m1)
    if a_count == 0 or b_count == 0:
        return float("nan")
    import math
    return -math.log(a_count / b_count)


def test_oracle_matches_the_module_over_several_bars():
    """The brute-force oracle above against the module, bar by bar, on several bars of
    real-shaped (non-degenerate) returns."""
    close = _close(250, seed=7)
    out = sampen_60(close)
    r = np.log(close.to_numpy()[1:] / close.to_numpy()[:-1])
    checked = 0
    for t in range(60, 250, 11):  # every 11th eligible bar
        window = r[t - 60:t]
        expected = _oracle_sampen(window)
        got = float(out.iloc[t])
        if np.isnan(expected):
            assert np.isnan(got)
        else:
            assert got == pytest.approx(expected, abs=1e-9)
        checked += 1
    assert checked == 18


# -------------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.statistics.sampen_60")


def _load_mutant():
    """The module with its result read THREE bars AHEAD of where it is written -- a real
    non-causal implementation, not a hand-written copy. A one-bar shift is already a genuine
    look-ahead, but SAMPEN_60's A = 0 / B = 0 -> NaN rule fires on about a fifth of windows (an
    iid-gaussian-return property, not a bug: docs/Sampen60Measured.md, Gate C), so the single
    bar a one-bar shift exposes per offset sometimes lands on a coincidental NaN in both the
    base and the mutant and the leak goes unseen at that offset. Measured: a one-bar shift is
    caught at 26 of 29 offsets below, two bars at 28 of 29, three bars at all 29 -- so three is
    what this test uses.
    """
    src = inspect.getsource(_REAL)
    line = '    result.name = "SAMPEN_60"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-3)\n" + line)
    mod = types.ModuleType("_sampen_60_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src, _REAL.__file__, "exec"), mod.__dict__)
    return mod.sampen_60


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
    assert _leaks(sampen_60) == 0


def test_mutant_is_caught():
    mutant = _load_mutant()
    close = _close()
    assert not mutant(close).equals(sampen_60(close))         # live
    assert _leaks(mutant) == len(OFFSETS)                      # caught, every offset


# ------------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _close()
    base, scaled = sampen_60(close), sampen_60(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _close()
    base, scaled = sampen_60(close), sampen_60(close * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base[base.notna()] - scaled[scaled.notna()]).abs().max() < 1e-9


def test_column_is_not_constant():
    out = sampen_60(_close(1500, seed=1)).dropna()
    assert len(out) > 0 and out.nunique() > 1


# ----------------------------------------------------------------------- shape


def test_structured_series_reads_lower_than_noise():
    """Issue #473's own direction: low = regular, high = irregular. Measured medians on this
    1,500-bar, seed-1 frame (docs/measure_sampen_60.py uses the same seed): noise 2.2513, clean
    sine-shaped structure 0.2136."""
    noise_med = sampen_60(_close(1500, seed=1)).dropna().median()
    structured_med = sampen_60(_structured(1500, seed=1)).dropna().median()
    assert structured_med < noise_med


# --------------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    import pandas_ta as ta
    close = _close(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "sampen_60" in ta.Category["statistics"]
    out = df.ta.sampen_60()
    assert out.name == "SAMPEN_60"
    pd.testing.assert_series_equal(out, sampen_60(close))
