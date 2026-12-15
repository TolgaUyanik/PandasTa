# -*- coding: utf-8 -*-
"""`hurstrs_100` -- issue #468, the corrected rescaled-range (R/S) Hurst
exponent of log returns over a trailing window (Hurst 1956; the
Anis-Lloyd-Peters expected-R/S correction per Weron 2002; nolds `hurst_rs`,
`corrected=True, unbiased=True`). Numbers pinned here, in order of how much
it would hurt to lose:

1. **Gate A -- correctness.** `nolds` is not installed in this worktree and
   web access is unavailable, so Gate A is the weakest of the four source
   kinds (math, per docs/ImplementingAnIndicator.md), the same situation
   MFHURST_DH_100 documents: a fixture computed BY HAND for one grid length
   on a small window (`test_hand_fixture_one_grid_length`, checking the
   module's own `_rs_n` helper, mirroring MFHURST_DH_100's `_c_q` check),
   and an independent plain-Python/`math` re-derivation of the FULL
   11-length, OLS-slope pipeline with no numpy and no code shared with the
   module (`test_against_independent_python_reimplementation`), checked to
   float tolerance on a 150-close synthetic window.
2. **Gate B -- causality.** `_reach`/`_mutant` (CLAUDE.md's device): the real
   module moves 0 bars before a perturbation cut; a mutant whose result is
   read one bar ahead moves at least 1.
3. **The issue's own "fewer than 2 grid lengths" NaN rule.**
   `test_all_equal_window_is_nan` is the issue's own example (an all-equal
   window: every sub-series at every grid length is constant, so every
   `RS_n` is missing and 0 of 11 grid lengths remain).
   `test_ols_slope_masked_boundary` isolates the ">= 2" threshold itself by
   calling the module's own masked-OLS helper directly with exactly 1 and
   exactly 2 valid grid lengths, independent of how a real window happens
   to produce that count (floating-point reconstruction of "identical"
   returns from multiplied closes makes a *controlled* partial-degenerate
   window impractical to construct bar-for-bar -- see the helper test
   instead).
4. **Gate D -- scale-free.** Bit-identical under close x8/x64 (every
   quantity is built from log returns, i.e. log price RATIOS); `rtol=1e-9`
   under x10/x3.7.
5. **Bad data.** A NaN close inside the window blanks every bar whose
   window holds it -- `length + 1` closes wide, so 101 bars for the
   default length=100, confirmed by `test_bad_close_blanks_every_window_holding_it`.
"""
import inspect
import math
import sys

import numpy as np
import pandas as pd
import pytest

from pandas_ta.statistics.hurstrs_100 import (GRID, LOG_GRID, MIN_LENGTH,
                                               _expected_rs, _ols_slope_masked,
                                               _rs_n, hurstrs_100)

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
    src = inspect.getsource(sys.modules["pandas_ta.statistics.hurstrs_100"])
    line = "    result.name = "
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    ns = {"__name__": "hurstrs_100_mutant"}
    exec(compile(src, "hurstrs_100_mutant", "exec"), ns)
    return ns["hurstrs_100"]


def test_it_returns_a_series():
    assert isinstance(hurstrs_100(_close()), pd.Series)


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(hurstrs_100) == 0
    assert _reach(_mutant()) >= 1


def test_scale_free():
    close = _close()
    base = hurstrs_100(close)
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(hurstrs_100(close * f), base), f
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = hurstrs_100(close * f)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=0)


def test_produces_values_and_is_not_constant():
    """A floor, not Gate C: some bars produce a value, and not all the same value."""
    out = hurstrs_100(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1


def test_first_valid_bar_is_length_plus_one_closes():
    length = MIN_LENGTH
    close = _close(60)
    out = hurstrs_100(close, length=length)
    assert out.iloc[:length].isna().all()
    assert np.isfinite(out.iloc[length])


def test_too_small_length_falls_back_to_default():
    close = _close(300)
    out = hurstrs_100(close, length=5)       # below MIN_LENGTH = max(GRID) = 16
    default = hurstrs_100(close)
    assert _same(out, default)


def test_min_length_boundary_is_honored_not_defaulted():
    """`length == MIN_LENGTH` (16, the largest grid length's one-sub-series
    floor) must be honored through the public entry point, not silently fall
    back to the length=100 default -- a boundary bug (off-by-one in the
    MIN_LENGTH comparison, or in the length-to-width slicing) would
    otherwise slip past `test_too_small_length_falls_back_to_default`, which
    only exercises a length well BELOW the floor."""
    close = _close(60)   # too short for the length=100 default (needs 101 closes)
    out = hurstrs_100(close, length=MIN_LENGTH)
    assert np.isfinite(out.iloc[MIN_LENGTH])  # first valid bar at MIN_LENGTH (17 closes), not 100
    assert hurstrs_100(close) is None         # the default needs 101 closes this frame doesn't have


def test_offset():
    close = _close(300)
    base = hurstrs_100(close)
    fwd = hurstrs_100(close, offset=2)
    back = hurstrs_100(close, offset=-2)
    assert _same(fwd, base.shift(2))
    assert _same(back, base.shift(-2))


# --- Gate A: correctness, by hand -------------------------------------------------

def test_hand_fixture_one_grid_length():
    """Grid length n=6, on a 17-close window (length=16=MIN_LENGTH, so exactly
    one output row and every grid length gets at least one sub-series).
    `m = 16 // 6 = 2` sub-series of 6 returns each (the last 4 returns
    dropped), each one's R/S worked by hand from the issue's formula and
    checked against the module's own `_rs_n` helper, not a second,
    separately-written re-derivation (that is
    `test_against_independent_python_reimplementation`, below)."""
    rng = np.random.default_rng(42)
    closes = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 17)))
    c = np.asarray(closes, dtype=float)
    returns = np.log(c[1:] / c[:-1])
    assert len(returns) == 16

    n = 6
    ratios = []
    for b in range(2):  # m = 16 // 6 = 2
        block = returns[b * n:(b + 1) * n]
        dev = block - block.mean()
        cum = np.cumsum(dev)
        r = cum.max() - cum.min()
        s = block.std(ddof=1)
        assert r != 0
        ratios.append(r / s)
    expected_rs6 = sum(ratios) / len(ratios)

    windows = returns.reshape(1, 16)
    rs, count = _rs_n(windows, n)
    assert count[0] == 2
    assert rs[0] == pytest.approx(expected_rs6, rel=1e-12)


def test_against_independent_python_reimplementation():
    """The full 11-grid-length, OLS-slope pipeline, re-derived in plain
    Python/`math` with no numpy and no code shared with the module (beyond
    `_expected_rs`, the Weron 2002 formula itself, which is not an
    independent thing to re-derive -- it IS the cited formula), on a
    150-close synthetic window (one output bar), checked to float
    tolerance."""
    rng = np.random.default_rng(7)
    full = (100 * np.exp(np.cumsum(rng.normal(0, 0.02, 150)))).tolist()
    close = pd.Series(full)
    window = full[-101:]  # default length=100 reads only the last 101 closes
    length = 100

    x = [math.log(v) for v in window]
    returns = [x[t + 1] - x[t] for t in range(len(x) - 1)]
    assert len(returns) == length

    ys, lns = [], []
    for n in GRID:
        m = length // n
        ratios = []
        for b in range(m):
            block = returns[b * n:(b + 1) * n]
            mean = sum(block) / n
            dev = [v - mean for v in block]
            cum, running = [], 0.0
            for d in dev:
                running += d
                cum.append(running)
            r = max(cum) - min(cum)
            if r == 0:
                continue
            s = math.sqrt(sum((v - mean) ** 2 for v in block) / (n - 1))
            ratios.append(r / s)
        if not ratios:
            continue
        rs = sum(ratios) / len(ratios)
        ys.append(math.log(rs) - math.log(_expected_rs(n)))
        lns.append(math.log(n))

    assert len(lns) == len(GRID)  # every grid length survives on this frame
    mean_x, mean_y = sum(lns) / len(lns), sum(ys) / len(ys)
    num = sum((a - mean_x) * (b - mean_y) for a, b in zip(lns, ys))
    den = sum((a - mean_x) ** 2 for a in lns)
    expected = 0.5 + num / den

    out = hurstrs_100(close)
    assert np.isfinite(out.iloc[-1])
    np.testing.assert_allclose(out.iloc[-1], expected, rtol=1e-9, atol=0)


# --- the issue's own "fewer than 2 grid lengths" NaN rule --------------------------

def test_all_equal_window_is_nan():
    """The issue's own example: an all-equal window. Every sub-series at
    every one of the 11 grid lengths is literally constant (bit-identical
    closes), so every `RS_n` is dropped entirely (`R == 0` for every
    sub-series) and 0 of 11 grid lengths remain -- fewer than 2, so NaN."""
    close = pd.Series([100.0] * 120)
    out = hurstrs_100(close)
    assert out.notna().sum() == 0


def test_ols_slope_masked_boundary():
    """`_ols_slope_masked` directly: exactly 1 valid grid length is NaN
    (fewer than 2); exactly 2 is the slope of the line through those two
    points alone, matching a hand calculation. Isolates the ">= 2"
    threshold from how a real window happens to produce that count, which
    floating-point reconstruction of "identical" returns from multiplied
    closes makes impractical to engineer bar-for-bar (verified in
    developing this port: a two-constant-regime window still leaves every
    grid length with at least one surviving sub-series, because the
    "constant" halves are only equal to float rounding, not bit-for-bit,
    once rebuilt through `exp`/`log`)."""
    y1 = np.full((1, len(GRID)), np.nan)
    valid1 = np.zeros((1, len(GRID)), dtype=bool)
    valid1[0, 0] = True
    y1[0, 0] = 1.23
    assert np.isnan(_ols_slope_masked(y1, valid1)[0])

    y2 = np.full((1, len(GRID)), np.nan)
    valid2 = np.zeros((1, len(GRID)), dtype=bool)
    valid2[0, 0], valid2[0, 5] = True, True
    y2[0, 0], y2[0, 5] = 1.0, 2.0
    expected_slope = (2.0 - 1.0) / (LOG_GRID[5] - LOG_GRID[0])
    np.testing.assert_allclose(_ols_slope_masked(y2, valid2)[0], expected_slope, rtol=1e-12)


def test_bad_close_blanks_every_window_holding_it():
    """Bar T's window holds closes T - length .. T (length=100 here), so a bad
    close at index 150 reaches bars T = 150 .. 250 (101 bars) and no others."""
    close = _close(300)
    close.iloc[150] = np.nan
    out = hurstrs_100(close)
    base = hurstrs_100(_close(300))
    affected = range(150, 251)
    assert out.iloc[list(affected)].isna().all()
    untouched = [i for i in range(300) if i not in affected]
    assert _same(out.iloc[untouched].reset_index(drop=True),
                 base.iloc[untouched].reset_index(drop=True))


def test_accessor_is_wired():
    df = pd.DataFrame({"close": _close(200)})
    out = df.ta.hurstrs_100()
    assert isinstance(out, pd.Series)
    assert out.name == "HURSTRS_100"
