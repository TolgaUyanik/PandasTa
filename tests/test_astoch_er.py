# -*- coding: utf-8 -*-
"""`astoch_er` -- issue #441. Perry Kaufman, *Trading Systems and Methods* (5th ed.,
Wiley 2013), ch. 17, "Making Momentum Calculations Adaptive": a stochastic %K whose
look-back is set each bar by Kaufman's efficiency ratio (the same ER as KAMA), so it
shortens in efficient (trending) stretches and lengthens in noisy ones. The book gives
the fast/slow ends as "the same as KAMA" (2, 30); the issue reads the flat-path ER=0
rule as the issue writer's choice, not the book's.

What is pinned here, in order of how much it would hurt to lose:

1. Gate A: a bar-by-bar Python LOOP over the issue's own pseudocode -- the ER ratio,
   `per_t = int(slow - (slow - fast) * ER_t)`, and the HH/LL window it selects -- run
   independently of this module's vectorized per-window-size selection, over a fixture
   that includes a FLAT plateau long enough to force the ER denominator to exactly 0
   (the issue's unstated edge case) (`test_against_a_hand_fixture`).
2. Two bar-level checks that the adaptive look-back actually MOVES: a pure uptrend
   10-bar window drives ER to 1.0 and the look-back to `fast` (checked against a plain
   2-bar stochastic by hand); a long flat run drives ER to 0.0 and the look-back to
   `slow` (checked against a plain 30-bar stochastic by hand)
   (`test_trending_window_uses_the_fast_lookback`,
   `test_flat_window_uses_the_slow_lookback`).
3. Gate B: the module reads only bars <= t. `_reach` (perturb only the tail of
   high/low/close together) measures 0 bars of look-ahead for the real module and
   >= 1 for a mutant whose result is shifted one bar into the future
   (`test_no_look_ahead_and_the_mutant_is_caught`).
4. Gate D: bit-identical under close/high/low * 8 / * 64, within `rtol=1e-9` under
   * 10 / * 3.7 (`test_scale_free`), plus `0 < fires < n` and more than one distinct
   value so a constant column cannot pass
   (`test_produces_values_and_is_not_constant`).
5. The issue's explicit floor -- NaN until `slow` bars and `er_length` close changes
   both exist, THEN three more (the `smooth`-bar SMA) -- measured as the output's own
   first valid bar on a fixture where HH != LL throughout
   (`test_nan_floor_is_slow_plus_smooth_minus_one`).
6. `test_accessor_forwards_non_default_parameters_under_the_right_name` pins that
   `df.ta.astoch_er()` forwards `er_length`/`fast`/`slow`/`smooth`/`offset` under their
   own names, not swapped -- the `supertrend` failure mode CLAUDE.md names.
7. `test_per_truncation_never_needs_the_clip_guard` pins that the module's float-noise
   `np.clip` on `per_t` is a measured no-op, not a narrated one, across every fixture
   this file exercises.

Measured on synthetic frames only (this module); real-data Gate C/E numbers, once run,
live in `docs/AstochErMeasured.md`.
"""
import inspect
import sys

import numpy as np
import pandas as pd

from pandas_ta.momentum.astoch_er import astoch_er

N = 600
COL = "ASTOCH_10_2_30_3"


def _walk(n=N, seed=0, sigma=0.02, start=100.0):
    rng = np.random.default_rng(seed)
    c = start * np.exp(np.cumsum(rng.normal(0, sigma, n)))
    h = c * (1.0 + np.abs(rng.normal(0, 0.006, n)))
    l = c * (1.0 - np.abs(rng.normal(0, 0.006, n)))
    return (pd.Series(h, index=pd.RangeIndex(n)),
            pd.Series(l, index=pd.RangeIndex(n)),
            pd.Series(c, index=pd.RangeIndex(n)))


HI, LO, CL = _walk()


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _reach(fn, n=N):
    """Largest number of bars before a cut whose output moves when only bars
    >= cut of high/low/close change together."""
    h, l, c = _walk(n)
    base = fn(h, l, c)
    worst = 0
    for cut in range(100, n - 20, 25):
        ph, pl, pc = h.copy(), l.copy(), c.copy()
        ph.iloc[cut:] *= 1.37
        pl.iloc[cut:] *= 1.37
        pc.iloc[cut:] *= 1.37
        moved = fn(ph, pl, pc)
        head_b, head_m = base.iloc[:cut], moved.iloc[:cut]
        diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
        if diff.any():
            worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The module with its result read one bar AHEAD: a real non-causal implementation."""
    src = inspect.getsource(sys.modules["pandas_ta.momentum.astoch_er"])
    line = '    result.name = f"ASTOCH_{er_length}_{fast}_{slow}_{smooth}"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    ns = {"__name__": "astoch_er_mutant"}
    exec(compile(src, "astoch_er_mutant", "exec"), ns)
    return ns["astoch_er"]


def test_it_returns_a_series():
    out = astoch_er(HI, LO, CL)
    assert isinstance(out, pd.Series)
    assert out.name == COL


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(astoch_er) == 0
    assert _reach(_mutant()) >= 1


def test_scale_free():
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(astoch_er(HI * f, LO * f, CL * f), astoch_er(HI, LO, CL)), f
    base = astoch_er(HI, LO, CL)
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = astoch_er(HI * f, LO * f, CL * f)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=0)


def test_produces_values_and_is_not_constant():
    """A floor, not Gate C: some bars produce a value, not all of them, not
    all the same, and the whole thing stays in [0, 100] where defined."""
    out = astoch_er(HI, LO, CL)
    non_na = out.dropna()
    assert 0 < len(non_na) < len(out)
    assert non_na.nunique() > 1
    assert (non_na >= 0).all() and (non_na <= 100).all()


def test_nan_floor_is_slow_plus_smooth_minus_one():
    """On a fixture where HH != LL throughout (a continuous random walk), the
    first valid bar is exactly `slow - 1 + smooth - 1` (0-indexed): `slow`
    bars for the look-back floor, then `smooth - 1` more for the SMA."""
    out = astoch_er(HI, LO, CL)
    first_valid = out.first_valid_index()
    assert first_valid == 30 - 1 + 3 - 1
    assert out.iloc[:first_valid].isna().all()


def test_trending_window_uses_the_fast_lookback():
    """A strictly increasing close over the trailing `er_length` bars has no
    sign reversals, so net_change == sum(abs(diff)) exactly and ER_t = 1.0,
    truncating per_t to `fast` (2). The raw %K at that bar must then equal a
    plain 2-bar stochastic by hand -- HH/LL of the last 2 bars only."""
    n = 60
    c = np.concatenate([np.full(40, 100.0), 100.0 + 0.5 * np.arange(1, 21)])
    close = pd.Series(c)
    high = close + 0.3
    low = close - 0.3
    t = 55  # deep into the pure uptrend tail, trailing 10 bars all +0.5 steps
    out = astoch_er(high, low, close)
    hh2 = high.iloc[t - 1:t + 1].max()
    ll2 = low.iloc[t - 1:t + 1].min()
    expected_raw = 100 * (close.iloc[t] - ll2) / (hh2 - ll2)
    raws = [100 * (close.iloc[k] - low.iloc[k - 1:k + 1].min())
            / (high.iloc[k - 1:k + 1].max() - low.iloc[k - 1:k + 1].min())
            for k in (t - 2, t - 1, t)]
    expected_sma = float(np.mean(raws))
    assert raws[-1] == expected_raw
    assert out.iloc[t] == pytest_approx(expected_sma)


def pytest_approx(x):
    import pytest
    return pytest.approx(x, rel=1e-9)


def test_flat_window_uses_the_slow_lookback():
    """A long flat run (close unchanged) drives the ER denominator to exactly
    0, which the module reads as ER = 0 (the issue writer's choice), pushing
    per_t to `slow` (30). Confirmed against a plain 30-bar stochastic by hand
    at a bar deep into the flat run, then a sharp move off the plateau."""
    n = 80
    c = np.full(n, 100.0)
    c[60:] = 100.0 + np.arange(1, n - 60 + 1) * 2.0  # breaks the flat run
    close = pd.Series(c)
    high = close + 0.1
    low = close - 0.1
    t = 55  # deep in the flat plateau; trailing 30 bars (26..55) all flat
    out = astoch_er(high, low, close)
    hh30 = high.iloc[t - 29:t + 1].max()
    ll30 = low.iloc[t - 29:t + 1].min()
    raws = [100 * (close.iloc[k] - low.iloc[k - 29:k + 1].min())
            / (high.iloc[k - 29:k + 1].max() - low.iloc[k - 29:k + 1].min())
            for k in (t - 2, t - 1, t)]
    expected_sma = float(np.mean(raws))
    assert out.iloc[t] == pytest_approx(expected_sma)
    assert hh30 > ll30


def test_against_a_hand_fixture():
    """Gate A (book source, the weakest of the four per
    docs/ImplementingAnIndicator.md): an independent bar-by-bar Python LOOP
    over the issue's own pseudocode, including a FLAT plateau (indices 25..40)
    long enough to force a 0/0 efficiency-ratio denominator at some bars --
    the issue's unstated edge case -- compared against this module's
    vectorized per-window-size selection."""
    rng = np.random.default_rng(7)
    n = 70
    c = 100.0 + np.cumsum(rng.normal(0, 0.6, n))
    c[25:41] = c[25]                      # 16-bar flat plateau
    close = pd.Series(c)
    high = close + np.abs(rng.normal(0, 0.3, n))
    low = close - np.abs(rng.normal(0, 0.3, n))

    er_length, fast, slow, smooth = 10, 2, 30, 3
    cl = close.to_numpy()
    hi = high.to_numpy()
    lo = low.to_numpy()

    raw = [float("nan")] * n
    for t in range(n):
        if t < slow - 1:
            continue
        net_change = abs(cl[t] - cl[t - er_length]) if t >= er_length else float("nan")
        vol_sum = sum(abs(cl[k] - cl[k - 1]) for k in range(t - er_length + 1, t + 1))
        if vol_sum == 0:
            er = 0.0
        else:
            er = net_change / vol_sum
        per = int(np.trunc(slow - (slow - fast) * er))
        per = min(max(per, fast), slow)
        window_hi = hi[t - per + 1:t + 1]
        window_lo = lo[t - per + 1:t + 1]
        hh, ll = window_hi.max(), window_lo.min()
        if hh == ll:
            continue
        raw[t] = 100 * (cl[t] - ll) / (hh - ll)

    raw = pd.Series(raw)
    expected = raw.rolling(smooth, min_periods=smooth).mean()

    out = astoch_er(high, low, close, er_length=er_length, fast=fast, slow=slow, smooth=smooth)
    assert out.isna().equals(expected.isna())
    np.testing.assert_allclose(out.dropna(), expected.dropna(), rtol=1e-9, atol=0)


def _pre_clip_per(close, er_length=10, fast=2, slow=30):
    """The module's `per` BEFORE the float-noise clip, so the receipt's "the
    clip never fires on any fixture" claim is pinned rather than narrated."""
    net_change = close.diff(er_length).abs()
    vol_sum = close.diff(1).abs().rolling(er_length).sum()
    er = net_change / vol_sum
    er = er.where(vol_sum != 0, 0.0)
    per = slow - (slow - fast) * er
    return np.trunc(per.to_numpy())


def test_per_truncation_never_needs_the_clip_guard():
    """The exact-arithmetic bound `fast <= per_t <= slow` (triangle inequality
    on ER) is supposed to make the module's `np.clip` a no-op on real float
    data. Checked here on every fixture this file uses that exercises the
    adaptive look-back: the module-level walk and the flat/trend fixtures
    from the hand-fixture and bar-level tests above."""
    fixtures = [CL]
    fixtures.append(pd.Series(np.concatenate(
        [np.full(40, 100.0), 100.0 + 0.5 * np.arange(1, 21)])))  # trending
    flat = np.full(80, 100.0)
    flat[60:] = 100.0 + np.arange(1, 21) * 2.0
    fixtures.append(pd.Series(flat))  # flat-then-break
    rng = np.random.default_rng(7)
    plateau = 100.0 + np.cumsum(rng.normal(0, 0.6, 70))
    plateau[25:41] = plateau[25]
    fixtures.append(pd.Series(plateau))  # the hand-fixture's flat plateau

    for close in fixtures:
        per = _pre_clip_per(close)
        valid = per[~np.isnan(per)]
        assert valid.size > 0
        assert (valid >= 2).all() and (valid <= 30).all(), \
            "pre-clip per_t left [fast, slow] -- the clip is live, not a no-op"


def test_accessor_matches_the_direct_call():
    df = pd.DataFrame({"high": HI.to_numpy(), "low": LO.to_numpy(), "close": CL.to_numpy()})
    direct = astoch_er(HI, LO, CL)
    via_accessor = df.ta.astoch_er()
    pd.testing.assert_series_equal(via_accessor, direct, check_names=False)


def test_accessor_forwards_non_default_parameters_under_the_right_name():
    """All-default args can't catch a keyword mislabelled in core.py's
    accessor (the `supertrend` failure mode CLAUDE.md warns about): non-default
    er_length/fast/slow/smooth/offset together change the output and the name,
    so a swapped forward would show up as a mismatch against the direct call."""
    df = pd.DataFrame({"high": HI.to_numpy(), "low": LO.to_numpy(), "close": CL.to_numpy()})
    kwargs = dict(er_length=5, fast=3, slow=20, smooth=4, offset=2)
    direct = astoch_er(HI, LO, CL, **kwargs)
    via_accessor = df.ta.astoch_er(**kwargs)
    pd.testing.assert_series_equal(via_accessor, direct, check_names=False)
    assert direct.name == "ASTOCH_5_3_20_4"


def test_fast_slow_swapped_if_out_of_order():
    swapped = astoch_er(HI, LO, CL, fast=30, slow=2)
    direct = astoch_er(HI, LO, CL, fast=2, slow=30)
    pd.testing.assert_series_equal(swapped, direct)


def test_short_series_returns_none():
    assert astoch_er(HI.iloc[:5], LO.iloc[:5], CL.iloc[:5]) is None


def test_registered_in_the_momentum_category():
    import pandas_ta as ta
    assert "astoch_er" in ta.Category["momentum"]
    assert hasattr(ta, "astoch_er")
