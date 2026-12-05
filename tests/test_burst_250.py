# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.burst_250` -- Goh & Barabasi (2008)'s
burstiness statistic B = (s - m) / (s + m) of the gaps between 1.5-sigma
return moves in a 250-return window. Measurements are in
docs/Burst250Measured.md.

What these pin, in order of how much it would hurt to lose:

* CORRECTNESS. An independent per-window Python loop (`_loop`, plain nested
  loops over the issue's own definition -- window mean/sd, the event
  threshold, the gap mean/population-sd, the ratio -- no module code) is the
  unconditional CI oracle. One hand-built window (6 events at known
  positions, so exactly 5 gaps) is cross-checked against plain `numpy`
  calls (not the module's sort/diff trick) for an independent second
  opinion on the exact value, and a second hand-built window (4 events, 3
  gaps) pins the "too few gaps" NaN branch.
* CAUSALITY by future-perturbation (a splice onto an independent random
  path, the style this value-reading column -- unlike `atten_100`'s
  order-only one -- is expected to catch) and a mutant (the window-to-bar
  write index moved one bar earlier) proved live and caught at a measured,
  strictly positive subset of swept offsets (3 of 9) -- never all of them
  and never zero, per `_leaks`'s own docstring below.
* SCALE-FREE: bit-identical under x8/x64 (provably, an exact float
  multiply through the log-ratio); measured within tolerance under x10/x3.7.
* Edge cases: NaN until `length + 1` closes; a flat window (sigma == 0) is
  NaN; a bad close blanks exactly the windows touching it; fewer than
  `MIN_GAPS` gaps is NaN; the output is bounded to [-1, 1].
* Wiring (`Category`, the accessor, `BURST_250`).
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.statistics.burst_250 import K_SIGMA, MIN_GAPS, burst_250

_REAL_MODULE = importlib.import_module("pandas_ta.statistics.burst_250")

N = 600


def _walk(n=N, seed=0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _closes_from_returns(r):
    """`r[0]` is unused (no predecessor); `close[t] = close[t-1] * exp(r[t])`
    for `t = 1 .. len(r) - 1`, `close[0] = 100`."""
    c = np.empty(len(r))
    c[0] = 100.0
    c[1:] = 100.0 * np.exp(np.cumsum(r[1:]))
    return Series(c)


# --------------------------------------------------------- loop-based oracle


def _loop(close, length):
    """Independent per-window Python loop oracle: no module code."""
    c = close.to_numpy(dtype=float)
    r = np.full(c.size, np.nan)
    r[1:] = np.log(c[1:] / c[:-1])
    out = np.full(c.size, np.nan)
    for t in range(length - 1, c.size):
        window = r[t - length + 1:t + 1]
        if np.isnan(window).any():
            continue
        mu = float(np.mean(window))
        sigma = float(np.std(window, ddof=1))
        if sigma == 0.0:
            continue
        events = [i for i, v in enumerate(window) if abs(v - mu) >= K_SIGMA * sigma]
        gaps = [events[i + 1] - events[i] for i in range(len(events) - 1)]
        if len(gaps) < MIN_GAPS:
            continue
        m = sum(gaps) / len(gaps)
        s = (sum((g - m) ** 2 for g in gaps) / len(gaps)) ** 0.5
        if s + m == 0:
            continue
        out[t] = (s - m) / (s + m)
    return out


def _mutant():
    """The module with the window-to-bar write index moved one bar earlier:
    a real non-causal implementation (window i's result lands on bar T - 1
    instead of T, so bar T - 1 would read a value depending on close T)."""
    src = open(_REAL_MODULE.__file__, encoding="utf-8").read()
    old = "out[length - 1:length - 1 + n_windows] = burst"
    new = "out[length - 2:length - 2 + n_windows] = burst"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_burst_250_mutant")
    mod.__file__ = _REAL_MODULE.__file__
    exec(compile(src.replace(old, new), _REAL_MODULE.__file__, "exec"), mod.__dict__)
    return mod.burst_250


# ------------------------------------------------------------ correctness


def test_it_returns_a_series():
    assert isinstance(burst_250(_walk()), pd.Series)


def test_matches_an_independent_loop():
    close = _walk(400, seed=2)
    length = 60
    out = burst_250(close, length=length).to_numpy()
    ref = _loop(close, length)
    both = ~np.isnan(out) & ~np.isnan(ref)
    assert both.sum() > 0
    np.testing.assert_allclose(out[both], ref[both], rtol=1e-12, atol=1e-12)
    assert (np.isnan(out) == np.isnan(ref)).all()


def test_hand_built_window_with_six_events_matches_plain_numpy():
    """40 returns, all 0 except 5.0 at positions 3, 8, 14, 21, 29, 36
    (1-indexed into the return array -- window positions 2, 7, 13, 20, 28,
    35): mu and sigma are pulled enough by the six spikes that only they
    clear `k * sigma`, giving exactly 6 events, 5 gaps. The expected value
    is computed here with plain `numpy` calls directly on that known event
    list, independently of the module's sort/diff vectorisation."""
    length = 40
    r = np.zeros(length + 1)
    spikes = [3, 8, 14, 21, 29, 36]
    r[spikes] = 5.0
    close = _closes_from_returns(r)

    window = r[1:]
    mu, sigma = window.mean(), window.std(ddof=1)
    events = np.flatnonzero(np.abs(window - mu) >= K_SIGMA * sigma)
    assert events.tolist() == [s - 1 for s in spikes]  # exactly the six spikes
    gaps = np.diff(events)
    assert len(gaps) == 5
    m, s = gaps.mean(), gaps.std(ddof=0)
    expected = (s - m) / (s + m)

    out = burst_250(close, length=length)
    assert out.iloc[length] == pytest.approx(expected, abs=1e-12)


def test_hand_built_window_with_four_events_is_nan():
    """30 returns, all 0 except 5.0 at four positions: fewer than
    `MIN_GAPS` = 5 gaps (3 gaps from 4 events), so the window must be NaN
    regardless of the gap values themselves."""
    length = 30
    r = np.zeros(length + 1)
    spikes = [3, 8, 14, 21]
    r[spikes] = 5.0
    close = _closes_from_returns(r)

    window = r[1:]
    mu, sigma = window.mean(), window.std(ddof=1)
    events = np.flatnonzero(np.abs(window - mu) >= K_SIGMA * sigma)
    assert events.tolist() == [s - 1 for s in spikes]
    assert len(events) - 1 < MIN_GAPS

    out = burst_250(close, length=length)
    assert np.isnan(out.iloc[length])


# -------------------------------------------------------------- causality


OFFSETS = range(130, 300, 20)


def _leaks(fn, length=60):
    """A magnitude perturbation at bar j, spliced onto an independent random
    path. For a ONE-bar-early mutant, only the single row `j - 1` can ever
    differ (every earlier row's window ends before bar j and is untouched;
    `fn` is a pure per-window function with no state carried across bars) --
    so detection at any one offset hinges on that one row's value actually
    moving, which a discrete, gap-count-derived statistic can coincidentally
    fail to do (e.g. both sides NaN from too few events, or the same ratio
    by chance). Mirrors `nm_mmi_250`'s own finding: the real module leaks 0
    bars at every offset; the mutant leaks at a measured, strictly positive
    count, never all of them and never zero."""
    close = _walk(seed=11)
    base = fn(close, length=length)
    hits = 0
    for j in OFFSETS:
        other = _walk(seed=1000 + j)
        p = close.copy()
        p.iloc[j:] = other.iloc[j:].to_numpy() * (p.iloc[j - 1] / other.iloc[j - 1])
        out = fn(p, length=length)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all() or (a[a.notna()] != b[a.notna()]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(burst_250) == 0


def test_mutant_is_caught():
    mutant = _mutant()
    close = _walk(seed=11)
    assert not mutant(close, length=60).equals(burst_250(close, length=60))  # live
    hits = _leaks(mutant, length=60)
    # measured 3 of 9 (docs/Burst250Measured.md, Gate B); band kept narrow on
    # purpose per _leaks' docstring, not widened to "any nonzero count"
    assert hits == 3, hits


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_price_scale_is_bit_identical(k):
    """A power-of-two rescale is an exact float multiply, so the log-ratio
    return is bit-for-bit unchanged -- bit-identical is a guarantee here,
    not just a measurement."""
    close = _walk(seed=4)
    assert _same(burst_250(close * k), burst_250(close))


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_arbitrary_price_scale_matches_within_tolerance(k):
    """An arbitrary positive rescale is NOT provably order- or
    value-preserving at the k*sigma event boundary -- only a tolerance and
    matching NaN masks are guaranteed; bit-identity on this walk is a
    measured bonus recorded in docs/Burst250Measured.md, Gate D, not pinned
    here."""
    close = _walk(seed=4)
    base = burst_250(close)
    scaled = burst_250(close * k)
    assert base.isna().equals(scaled.isna())
    np.testing.assert_allclose(
        base[base.notna()], scaled[scaled.notna()], rtol=1e-9
    )


def test_fires_and_is_not_constant():
    out = burst_250(_walk())
    assert 0 < out.notna().sum() < len(out)
    assert out.dropna().nunique() > 1


def test_values_are_bounded_to_minus_one_and_one():
    out = burst_250(_walk(1500, seed=5)).dropna()
    assert (out >= -1 - 1e-9).all()
    assert (out <= 1 + 1e-9).all()


# ------------------------------------------------------------- edge cases


def test_nan_on_the_warmup():
    out = burst_250(_walk(400), length=100)
    assert out.iloc[:100].isna().all()
    assert out.iloc[100:].notna().any()


def test_flat_window_is_nan():
    """A constant close has zero-sd returns: sigma == 0, so no event can
    ever be defined."""
    close = Series([100.0] * 100)
    assert burst_250(close, length=60).isna().all()


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_blanks_exactly_its_windows(bad):
    length = 60
    close = _walk(300, seed=1)
    base = burst_250(close, length=length)
    c2 = close.copy()
    c2.iloc[150] = bad
    out = burst_250(c2, length=length)
    # closes T - length .. T hold bar 150 for T in 150 .. 150 + length
    assert out.iloc[150:150 + length + 1].isna().all()
    kept = list(range(0, 150)) + list(range(150 + length + 1, 300))
    pd.testing.assert_series_equal(out.iloc[kept], base.iloc[kept])


# -------------------------------------------------------------------- wiring


def test_wired_into_category_and_the_accessor():
    assert "burst_250" in ta.Category["statistics"]
    close = _walk(400)
    df = pd.DataFrame({"close": close})
    out = df.ta.burst_250()
    assert out.name == "BURST_250"
    assert out.equals(burst_250(close))
