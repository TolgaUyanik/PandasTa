# -*- coding: utf-8 -*-
"""`eta_60` -- von Neumann's ratio on 60 log closes (issue #495).

Pinned, in order of how much it would hurt to lose:

1. **Gate B (causality) and the mutant.** `_reach` finds 0 leaked bars on a 600-bar walk for the
   real module and `test_no_look_ahead_and_the_mutant_is_caught` requires the one-bar-ahead mutant
   to leak at least 1 -- measured 542 of 600 bars disagree (not pinned exactly: this is a "moved
   bars" count, which this fork's CPU-variant rule says not to pin -- see `docs/Eta60Measured.md`).
2. **Gate A: a hand fixture**, computed in this file with no dependence on the module's own
   rolling spelling, against von Neumann's formula restated by issue #495:
   `eta = mean((x[i]-x[i-1])**2 over the N-1 diffs) / sample_var(x, ddof=1)`, `x = ln(close)`.
3. **The issue's own NaN rules**, each exact rather than a tolerance: a perfectly flat window
   (zero variance) is NaN; a single bad close empties exactly `length` windows (the ones it sits
   in); the first fired bar is `length - 1`.
4. **Gate D (scale-free), bit-identical at x8/x64, tolerance at x10/x3.7.** `x = ln(close /
   anchor)`, anchor = the series' own first good close, same device as `hjorthmob_60`: the
   rescale cancels exactly in the ratio BEFORE the log is taken, so x8/x64 are bit-identical
   (measured: 0 bars differ on a 1,500-bar walk, docs/Eta60Measured.md section E). x10/x3.7 are
   not exact powers of two over the anchor division and stay at ~1e-12 floating-point noise,
   far inside the `rtol=1e-9` this test uses.
"""
import inspect
import sys
import warnings

import numpy as np
import pandas as pd

from pandas_ta.statistics.eta_60 import eta_60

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
    src = inspect.getsource(sys.modules["pandas_ta.statistics.eta_60"])
    marker = '    eta.name = f"ETA_{length}"'
    assert src.count(marker) == 1, "update the mutant: the module's final write moved"
    src = src.replace(marker, "    eta = eta.shift(-1)\n" + marker)
    ns = {"__name__": "eta_60_mutant"}
    exec(compile(src, "eta_60_mutant", "exec"), ns)
    return ns["eta_60"]


def test_it_returns_a_series():
    assert isinstance(eta_60(_close()), pd.Series)


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(eta_60) == 0
    assert _reach(_mutant()) >= 1


def test_scale_free():
    """Bit-identical at x8/x64 (the anchor-ratio log cancels a power-of-two rescale exactly);
    tolerance at x10/x3.7, which do not cancel to the bit. See the module docstring."""
    close = _close()
    base = eta_60(close)
    for f in (8.0, 64.0):
        out = eta_60(close * f)
        assert out.isna().equals(base.isna()), f
        pd.testing.assert_series_equal(out.dropna(), base.dropna(), check_names=False)
    for f in (10.0, 3.7):
        out = eta_60(close * f)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=0)


def test_produces_values_and_is_not_constant():
    """A floor, not Gate C: some bars produce a value, and not all the same value."""
    out = eta_60(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1


def test_gate_a_hand_fixture():
    """von Neumann's formula, computed here from scratch, independent of the module's rolling
    spelling -- `x = ln(close)`, numerator = mean squared one-bar diff, denominator = sample
    variance (ddof=1)."""
    close = pd.Series([100.0, 101.0, 99.0, 103.0, 98.0])
    x = np.log(close.to_numpy())
    numerator = np.mean(np.diff(x) ** 2)
    denominator = np.var(x, ddof=1)
    expected = numerator / denominator
    got = eta_60(close, length=5)
    assert got.isna().sum() == 4  # only the last bar (index 4) has a full 5-close window
    np.testing.assert_allclose(got.iloc[-1], expected, rtol=1e-9)


def test_flat_window_is_nan():
    """A window of identical closes has EXACTLY zero sample variance -- the issue's own rule,
    with no tolerance band (unlike this fork's usual epsilon floor elsewhere)."""
    flat = pd.Series([100.0] * 120)
    out = eta_60(flat)
    assert out.notna().sum() == 0


def test_flat_window_divides_with_no_runtime_warning():
    """A flat window makes numerator AND denominator both exactly 0.0; the module masks the
    zero-denominator entries to NaN BEFORE dividing, so the division is NaN/x, never a literal
    0.0/0.0 at the numpy level -- this test wraps the flat-window call in
    `warnings.simplefilter("error", RuntimeWarning)` to confirm no such divide ever fires."""
    flat = pd.Series([100.0] * 120)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        out = eta_60(flat)
    assert out.notna().sum() == 0


def test_first_fired_bar_is_length_minus_one():
    out = eta_60(_close(), length=60)
    assert out.iloc[:59].isna().all()
    assert out.iloc[59:].notna().all()


def test_one_bad_close_empties_exactly_length_windows():
    """A single bad close sits in exactly `length` windows (the ones ending within `length - 1`
    bars after it), so it costs exactly `length` fired bars relative to a clean frame of the same
    shape -- measured 541 -> 481 (a drop of 60) on a 600-bar walk with one close set negative at
    bar 300 (docs/Eta60Measured.md, section F)."""
    clean = _close()
    bad = clean.copy()
    bad.iloc[300] = -5.0
    clean_fires = eta_60(clean).notna().sum()
    bad_fires = eta_60(bad).notna().sum()
    assert clean_fires - bad_fires == 60


def test_rolling_results_are_clipped_non_negative():
    """Guards the cross-platform defence added after the launcher's Gate E run failed with no
    further detail surfaced to this session (docs/Eta60Measured.md, 'Gate E'). `rolling.var` and
    `rolling.mean` accumulate ONLINE (added on window-entry, subtracted on exit -- the same
    mechanism `ts_ac1_60`'s own docstring flags for its accumulators), so a near-flat window can
    round to a TINY NEGATIVE value on some numpy/CPU dispatch path instead of exactly 0, even
    though a dedicated sweep over nine price levels and five sigmas found no such case on this
    machine's pandas 2.3.3. Reading the source (rather than trying to provoke the residue) pins
    that the module clips both rolling results to >= 0 before the zero-variance NaN test, so any
    such sign flip can only collapse to NaN, never surface as a spurious negative ETA."""
    src = inspect.getsource(sys.modules["pandas_ta.statistics.eta_60"])
    assert "rolling.var(ddof=1).clip(lower=0.0)" in src
    assert ".rolling(length - 1, min_periods=length - 1).mean().clip(lower=0.0)" in src


def test_nan_infinite_zero_negative_close_in_window_is_nan():
    base = _close(n=120)
    for bad_value in (np.nan, np.inf, 0.0, -1.0):
        s = base.copy()
        s.iloc[70] = bad_value
        out = eta_60(s)
        # Every window from bar 70 through bar 70 + length - 1 = 129 holds the bad close;
        # the frame is only 120 bars, so all of them (bars 70..119) are NaN.
        assert out.iloc[70:].isna().all(), bad_value
