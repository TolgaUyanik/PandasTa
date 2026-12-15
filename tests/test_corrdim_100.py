# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.corrdim_100` -- the Grassberger-Procaccia
correlation dimension of 100 delay-embedded return vectors (issue #450).
Numbers are reproduced by `python docs/measure_corrdim_100.py`; the receipt
is `docs/Corrdim100Measured.md`.

What these tests pin, in order of how much it would hurt to lose:

* GATE A, the formula itself, against two independent re-derivations that
  share no code with `_corrdim_slopes`: a hand-built arithmetic-return
  window whose pairwise distances and kept-radius counts have a closed
  form (`test_hand_built_trend_window_matches_closed_form`), and a
  brute-force double-loop oracle run bar by bar over 23 bars of a real
  frame (`test_oracle_matches_the_module_over_several_bars`). nolds is NOT
  installed in this worktree and web access is unavailable, so neither
  check is against the library itself -- the weakest of the four Gate A
  kinds, per `docs/ImplementingAnIndicator.md` step 4.
* CAUSALITY by future-perturbation: rewriting bars `>= j` must never move a
  bar `< j`, over 29 offsets. A look-ahead mutant (`importlib` source read,
  the final write shifted one bar forward with `exec`'d source, never a
  hand-written copy) is proved live, then caught at every offset.
* SCALE-FREE: bit-identical under x8 and x64 (radii are defined in units of
  the window's own standard deviation, so a power-of-two close rescale is
  exact), within 1e-12 under x10 and x3.7 with matching NaN masks.
* REACHABILITY floor: produces more than one distinct value on the 600-bar
  probe (`N`, below).
* A hand-built degenerate window (flat returns, sd == 0) reads NaN, and the
  first 100 bars are NaN regardless of input.
* A clean low-dimensional periodic series reads a materially lower value
  than pure gaussian noise -- the qualitative claim issue #450 makes
  ("near m for noise ... lower for structured series").
* Wiring: `Category`, the accessor, and the column name `CORRDIM_100`.
"""
import importlib
import inspect
import math
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.statistics.corrdim_100 import corrdim_100

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _periodic(n=N, seed=0, period=15.0, amp=0.01, sigma=0.0002):
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    returns = amp * np.sin(2 * np.pi * t / period) + rng.normal(0.0, sigma, n)
    return pd.Series(100.0 * np.exp(np.cumsum(returns)), index=pd.RangeIndex(n))


# ------------------------------------------------------------ basic shape


def test_it_returns_a_series():
    assert isinstance(corrdim_100(_close()), pd.Series)


def test_nan_until_101_closes():
    out = corrdim_100(_close())
    assert out.iloc[:100].isna().all()
    assert out.iloc[100:].notna().any()


def test_flat_window_is_nan():
    """sd == 0 over the 100-return window: every radius is 0, so NaN."""
    close = Series([100.0] * 150)
    out = corrdim_100(close)
    assert out.iloc[100:].isna().all()


def test_too_short_returns_none():
    assert corrdim_100(_close(100)) is None  # needs 101 closes, has 100


# -------------------------------------------------------------------- Gate A


def test_hand_built_trend_window_matches_closed_form():
    """A hand-derivable fixture, straight from the issue's own definition --
    the weakest of the four Gate A kinds (no library oracle is available),
    stated as such in `docs/Corrdim100Measured.md`.

    100 ARITHMETIC returns w_i = i * d, i = 0 .. 99. For an arithmetic
    sequence, every coordinate of y_i = [w_i, .., w_(i+3)] exceeds the
    matching coordinate of y_j by exactly (i - j) * d, so
    ||y_i - y_j|| = sqrt(4 * ((i - j) * d)^2) = 2 * d * |i - j|: the
    distance between two embedded vectors depends ONLY on their index gap
    g = |i - j|, not on where in the window they sit. Among the n = 97
    vectors, the number of unordered pairs with gap exactly g
    (1 <= g <= 96) is (97 - g) (index i ranges over 0 .. 96 - g), so the
    number of unordered pairs with distance <= r is the triangular sum
    sum_{g=1}^{floor(r / (2d))} (97 - g) -- computed below in closed form,
    not by looping over pairs.
    """
    d = 0.001
    returns = d * np.arange(100, dtype=float)
    closes = Series(100.0 * np.exp(np.cumsum(np.concatenate([[0.0], returns]))))
    value = float(corrdim_100(closes).iloc[100])

    n = 97
    sd = returns.std(ddof=1)
    radii = 0.1 * sd * 1.03 ** np.arange(55)
    max_gap = n - 1
    g = np.minimum(np.floor(radii / (2.0 * d)).astype(int), max_gap)
    unordered = n * g - g * (g + 1) // 2        # sum_{k=1}^{g} (n - k)
    c_r = 2.0 * unordered / (n * (n - 1))
    keep = c_r > 0
    assert keep.sum() >= 2             # fewer than 2 kept would read NaN
    assert len(np.unique(c_r[keep])) >= 2   # a genuine regression, not a flat line
    expected_slope, _ = np.polyfit(np.log(radii[keep]), np.log(c_r[keep]), 1)

    assert value == pytest.approx(expected_slope, abs=1e-9)


def _oracle_slope(window):
    """Independent brute-force reimplementation of the issue's formula --
    a double loop over the delay-embedded vectors, an explicit radius list,
    an explicit `np.polyfit` call. Shares no code with
    `pandas_ta.statistics.corrdim_100._corrdim_slopes`: no
    `sliding_window_view`, no `np.triu_indices`, no `np.searchsorted`."""
    w = [float(v) for v in window]
    sd = (sum((v - sum(w) / len(w)) ** 2 for v in w) / (len(w) - 1)) ** 0.5
    if sd == 0.0:
        return float("nan")
    n = len(w) - 3  # EMB_DIM - 1 = 3 -> 97 vectors for a 100-return window
    vecs = [w[i:i + 4] for i in range(n)]
    dists = []
    for i in range(n):
        for j in range(i + 1, n):
            dists.append(math.sqrt(sum((vecs[i][k] - vecs[j][k]) ** 2 for k in range(4))))
    radii = [0.1 * sd * 1.03 ** k for k in range(55)]
    denom = n * (n - 1)
    c_r = [2.0 * sum(1 for d in dists if d <= r) / denom for r in radii]
    kept_r = [r for r, c in zip(radii, c_r) if c > 0]
    kept_c = [c for c in c_r if c > 0]
    if len(kept_r) < 2:
        return float("nan")
    slope, _ = np.polyfit(np.log(kept_r), np.log(kept_c), 1)
    return slope


def test_oracle_matches_the_module_over_several_bars():
    """The brute-force oracle above against the module, bar by bar, on a
    few hundred bars of real-shaped (non-degenerate) returns."""
    close = _close(350, seed=7)
    out = corrdim_100(close)
    r = np.log(close.to_numpy()[1:] / close.to_numpy()[:-1])
    checked = 0
    for t in range(100, 350, 11):  # every 11th eligible bar, 23 bars
        window = r[t - 100:t]
        expected = _oracle_slope(window)
        got = float(out.iloc[t])
        if np.isnan(expected):
            assert np.isnan(got)
        else:
            assert got == pytest.approx(expected, abs=1e-12)
        checked += 1
    assert checked == 23


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.statistics.corrdim_100")


def _load_mutant():
    """The module with its result read one bar AHEAD of where it is written --
    a real non-causal implementation, not a hand-written copy."""
    src = inspect.getsource(_REAL)
    line = '    result.name = "CORRDIM_100"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    mod = types.ModuleType("_corrdim_100_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src, _REAL.__file__, "exec"), mod.__dict__)
    return mod.corrdim_100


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
    assert _leaks(corrdim_100) == 0


def test_mutant_is_caught():
    mutant = _load_mutant()
    close = _close()
    assert not mutant(close).equals(corrdim_100(close))      # live
    assert _leaks(mutant) == len(OFFSETS)                    # caught, every offset


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _close()
    base, scaled = corrdim_100(close), corrdim_100(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _close()
    base, scaled = corrdim_100(close), corrdim_100(close * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base[base.notna()] - scaled[scaled.notna()]).abs().max() < 1e-12


def test_column_is_not_constant():
    out = corrdim_100(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1


# ----------------------------------------------------------------- shape


def test_structured_series_reads_lower_than_noise():
    """Issue #450's qualitative claim: near m = 4 for noise that fills the
    space, lower for a structured series. Measured medians on this 1,500-bar,
    seed-1 frame (docs/measure_corrdim_100.py uses the same seed): noise
    3.2327, clean periodic 0.0711."""
    noise_med = corrdim_100(_close(1500, seed=1)).dropna().median()
    periodic_med = corrdim_100(_periodic(1500, seed=1)).dropna().median()
    assert periodic_med < noise_med


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    import pandas_ta as ta
    close = _close(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "corrdim_100" in ta.Category["statistics"]
    out = df.ta.corrdim_100()
    assert out.name == "CORRDIM_100"
    pd.testing.assert_series_equal(out, corrdim_100(close))
