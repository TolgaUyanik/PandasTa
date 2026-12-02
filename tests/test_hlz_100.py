# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.hlz_100` -- Chan's half-life mean-reversion
z-score, re-fit every bar (issue #453, HLZ-100). Numbers are reproduced by
`python docs/measure_hlz_100.py`; the receipt is `docs/Hlz100Measured.md`.

What these tests pin, in order of how much it would hurt to lose:

* GATE A, the formula itself -- a book source has no software oracle to
  compare against, so this is the weakest of the four Gate A kinds
  (`docs/ImplementingAnIndicator.md` step 4), and the receipt says so. Two
  independent checks, covering the two halves of the formula: an exact-fit
  geometric AR(1) fixture (`test_hand_built_geometric_path_matches_the_...`)
  for the regression -> half-life -> Lb mapping (rounding half up, clipping
  to [Lmin, Wh]), and a brute-force oracle
  (`test_oracle_matches_the_module_over_several_bars`) -- plain numpy array
  slicing, no pandas `.rolling`, no module code -- for the whole formula
  including the SMA/STD half, on real-shaped data. The geometric fixture
  cannot check the SMA/STD half itself: its exact zero-residual construction
  necessarily shrinks the tail window's spread far below pandas' incremental
  rolling precision (see that test's docstring).
* PRECISION under hostile input -- the defect class this package's `halflife`
  module (issue #4) measured and fixed first in both of its own rolling sums:
  a flat regression window that follows a move (`test_flat_after_history_is_nan`,
  a rolling variance's rounding residue, not trusted from `var > 0`) and a
  large mid-series price collapse (`test_large_collapse_matches_oracle`, an
  unblocked online rolling sum carrying the rounding of departed values).
  `_lookback` and `_window_stats` are both blocked the same way `halflife`'s
  `_slope` is, reimplemented independently rather than imported (the NaN
  rules differ between the two modules).
* CAUSALITY by future-perturbation: rewriting bars `>= j` must never move a
  bar `< j`, over several offsets. A look-ahead mutant (`importlib` source
  read, the final write shifted one bar forward with `exec`'d source, never a
  hand-written copy) is proved live, then caught at every offset.
* SCALE-FREE: bit-identical under x8 and x64 (both the regression slope and
  the z-score are ratios of same-power terms), within tolerance under x10 and
  x3.7 with matching NaN masks.
* The half-life -> lookback mapping: rounding (halves up), clipping to
  [Lmin, Wh], NaN on lam >= 0, NaN on a singular (flat) regression window.
* REACHABILITY floor: produces more than one distinct value on the 600-bar
  probe (`N`, below), and NaN only before `Wh` closes exist.
* Wiring: `Category`, the accessor, and the column name `HLZ_100`.
"""
import importlib
import inspect
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.statistics.hlz_100 import hlz_100, _lookback, WH, LMIN

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


# ------------------------------------------------------------ basic shape


def test_it_returns_a_series():
    assert isinstance(hlz_100(_close()), pd.Series)


def test_nan_until_100_closes():
    out = hlz_100(_close())
    assert out.iloc[:99].isna().all()


def test_too_short_returns_none():
    assert hlz_100(_close(WH - 1)) is None  # needs Wh=100 closes, has 99


# -------------------------------------------------------------------- Gate A


def _geometric_path(lam, n=WH, level=100.0, deviation0=1.0):
    """n closes y_s = level + deviation0 * (1 + lam) ** s. The one-bar change
    dy_s = y_s - y_(s-1) = lam * (y_(s-1) - level) = -lam*level + lam*y_(s-1)
    EXACTLY (zero residual), so the rolling OLS slope over any window inside
    the path is `lam` in closed form. The deviation term decays away from
    `level`, so every close stays within `deviation0` of it -- a bounded,
    realistic price range regardless of `lam`, unlike a pure
    `level * (1 + lam) ** s` path, which (for the |lam| this test uses)
    spans several orders of magnitude and starves pandas' incremental
    rolling mean/var of precision through catastrophic cancellation."""
    s = np.arange(n, dtype=float)
    return Series(level + deviation0 * (1.0 + lam) ** s)


@pytest.mark.parametrize("lam,expected_lb", [
    (-0.1, 7),     # HL = -ln2/-0.1 = 6.9315 -> round half up 7
    (-0.001, WH),  # HL = 693.15 -> clipped to Wh = 100
    (-0.99, LMIN), # HL = 0.7001 -> round 1 -> clipped to Lmin = 5
])
def test_hand_built_geometric_path_matches_the_rounding_and_clipping(lam, expected_lb):
    """A fixture straight from the issue's own definition -- the weakest of
    the four Gate A kinds (no software oracle for a book formula), stated as
    such in `docs/Hlz100Measured.md`. The geometric path's regression has
    zero residual, so lam is exactly the construction parameter and
    HL = -ln(2) / lam, round-half-up, clip to [Lmin, Wh] is a closed form,
    checked against `_lookback`. The SMA/STD half of the formula is checked
    separately, against the oracle below: this path's deviation term decays
    by `(1 + lam) ** 99` over the window, which for interesting (non-tiny)
    `lam` shrinks the LAST few closes' spread to a few parts in 1e10 of
    their ~100 level, too fine for pandas' incremental rolling mean/std to
    resolve against the O(1) values that left the window earlier -- not a
    module defect, a property of this specific exact-fit fixture."""
    close = _geometric_path(lam)
    assert _lookback(close).iloc[-1] == expected_lb


def _oracle_at(arr, t):
    """Independent re-derivation of the whole HLZ_100 formula at bar `t`
    (0-indexed) via plain numpy array slicing -- no pandas `.rolling`, no
    `pandas_ta.statistics.hlz_100` code. NaN before `WH` closes exist, on a
    singular (flat) regression window, on lam >= 0, or on a zero-std
    SMA/STD window, exactly as the issue specifies."""
    if t < WH - 1:
        return np.nan
    w = arr[t - WH + 1: t + 1]
    y_prev, dy = w[:-1], np.diff(w)
    var = np.var(y_prev, ddof=1)
    if var == 0:
        return np.nan
    lam = np.cov(y_prev, dy, ddof=1)[0, 1] / var
    if lam >= 0:
        return np.nan
    hl = -np.log(2.0) / lam
    lb = min(max(int(np.floor(hl + 0.5)), LMIN), WH)
    tail = arr[t - lb + 1: t + 1]
    std = tail.std(ddof=1)
    if std == 0:
        return np.nan
    return (arr[t] - tail.mean()) / std


def test_oracle_matches_the_module_over_several_bars():
    """The brute-force oracle above against the module, bar by bar, on a
    few hundred bars of real-shaped (non-degenerate) returns -- the data
    this port actually runs on, as opposed to the hand-built fixture's
    deliberately exact-fit, numerically-adversarial path."""
    close = _close(300, seed=7)
    arr = close.to_numpy()
    out = hlz_100(close)
    checked = 0
    for t in range(99, 300, 23):  # every 23rd eligible bar, 9 bars
        expected = _oracle_at(arr, t)
        got = float(out.iloc[t])
        if np.isnan(expected):
            assert np.isnan(got)
        else:
            assert got == pytest.approx(expected, rel=1e-9)
        checked += 1
    assert checked == 9


def test_flat_after_history_is_nan():
    """The regression window itself is exactly flat (every one of the
    trailing `Wh` closes bit-identical), even though earlier, now-departed
    history moved. This is the scenario `halflife`'s own regression test
    (`tests/test_halflife.py::test_flat_then_move_is_nan`) exists for: a
    rolling variance can leave a non-zero rounding residue in a flat window
    that follows a move on some pandas versions, turning a window that
    should read NaN into a spurious half-life -- a measured bug in that
    sibling module, fixed there by testing flatness exactly rather than
    trusting `var > 0`. `hlz_100._slope` carries the identical exact check."""
    moving = Series(100 + np.arange(50, dtype=float))
    flat = Series([200.0] * 150)
    close = pd.concat([moving, flat], ignore_index=True)
    out = hlz_100(close)
    # Bars >= 149 have a trailing 100-close window fully inside the flat run.
    assert out.iloc[149:].isna().all()


def test_large_collapse_matches_oracle():
    """A hostile input: price collapses by three orders of magnitude
    mid-series (an FX redenomination, not a realistic single-day equity
    move). `_lookback`'s and `_window_stats`'s blocked rolling sums must not
    drift far from a fresh, unblocked per-bar re-slice of the actual data --
    the carried-rounding hazard `halflife` measured and fixed first (a bug,
    not a design choice): an unblocked online rolling sum carries the
    rounding of every value that has left the window.

    `n1`/`n2` = 1200 bars on each side, several multiples of the largest
    block size (`4 * (Wh - 1)` = 396, `4 * Wh` = 400): short of that, the
    blocking loops (`range(0, n, block)`) degenerate to a single unblocked
    pass and this would measure the pre-fix failure mode instead of the fix
    (caught in review round 2 on an earlier, 300-bar version of this test).

    Measured here (`docs/Hlz100Measured.md`, "Hostile input"): at this
    x1000 magnitude, every bucket -- straddling the jump, clear of it but
    close enough that its block may still span it, and several
    block-widths past it -- agrees with the oracle to 5.29e-07 or better,
    well inside the `rel=1e-6` pinned below. A far more extreme x1e5
    collapse (`halflife`'s own hostile magnitude) matches to `halflife`'s
    own measured 7.8e-14 once several block-widths past the jump, but a bar
    clear of the jump yet close enough that its block may still span it
    degrades to 0.67% -- bounded to one block, not unbounded, the same
    shape as `halflife`'s own disclosed "2.1e-5 inside its block, 3.0e-14
    after" for a single bad tick. Not pinned at x1e5 here: disclosed in the
    receipt instead, since real OHLCV data does not present a
    5-order-of-magnitude mid-series jump."""
    rng = np.random.default_rng(11)
    n1, n2 = 1200, 1200
    leg1 = 100_000.0 * np.exp(np.cumsum(rng.normal(0, 0.01, n1)))
    leg2 = leg1[-1] * 1e-3 * np.exp(np.cumsum(rng.normal(0, 0.01, n2)))
    close = Series(np.concatenate([leg1, leg2]))
    arr = close.to_numpy()
    out = hlz_100(close)
    checked = 0
    for t in range(n1 - 500, n1 + 700, 23):  # straddles, then clears, the collapse boundary
        expected = _oracle_at(arr, t)
        got = float(out.iloc[t])
        if np.isnan(expected):
            assert np.isnan(got)
        else:
            assert got == pytest.approx(expected, rel=1e-6)
        checked += 1
    assert checked > 0


def test_extreme_collapse_bounded_near_recovers_far():
    """The x1e5 magnitude `halflife` uses for its own hostile-input test
    (3 orders of magnitude more extreme than the case pinned above): a bar
    several block-widths past the collapse recovers to near machine
    precision (matching `halflife`'s own disclosed 7.8e-14 for the same
    magnitude), while a bar clear of the collapse but landing in a block
    that may still span it is bounded, not unbounded -- the same shape as
    `halflife`'s own disclosed "2.1e-5 inside its block, 3.0e-14 after" for
    a single bad tick. Measured here (`docs/Hlz100Measured.md`): far
    1.97e-13 (~5000x headroom below the `1e-9` pinned here), near 6.67e-03
    (~7.5x headroom below the `0.05` pinned here) -- neither tolerance pins
    an exact float."""
    rng = np.random.default_rng(11)
    n1, n2 = 1200, 1200
    leg1 = 100_000.0 * np.exp(np.cumsum(rng.normal(0, 0.01, n1)))
    leg2 = leg1[-1] * 1e-5 * np.exp(np.cumsum(rng.normal(0, 0.01, n2)))
    close = Series(np.concatenate([leg1, leg2]))
    arr = close.to_numpy()
    out = hlz_100(close)

    t_far = n1 + 900   # several block-widths (4 * Wh = 400) past the jump
    exp_far = _oracle_at(arr, t_far)
    assert abs(float(out.iloc[t_far]) - exp_far) / abs(exp_far) < 1e-9

    t_near = n1 + 200  # clear of the jump, but close enough that its block may still span it
    exp_near = _oracle_at(arr, t_near)
    assert abs(float(out.iloc[t_near]) - exp_near) / abs(exp_near) < 0.05


def test_trending_window_is_nan():
    """lam >= 0 (price trending away from its own lag, not reverting) reads
    NaN, per the issue: 'If lam >= 0 ... the column is NaN.'"""
    close = _geometric_path(0.02)  # lam > 0: trending, not mean-reverting
    assert np.isnan(_lookback(close).iloc[-1])
    assert np.isnan(hlz_100(close).iloc[-1])


def test_flat_window_is_nan():
    """A singular (flat) regression window: Var(y_(s-1)) == 0 exactly."""
    close = Series([100.0] * 150)
    out = hlz_100(close)
    assert out.iloc[99:].isna().all()


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.statistics.hlz_100")


def _load_mutant():
    """The module with its result read one bar AHEAD of where it is written --
    a real non-causal implementation, not a hand-written copy."""
    src = inspect.getsource(_REAL)
    line = '    result.name = f"HLZ_{WH}"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    mod = types.ModuleType("_hlz_100_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src, _REAL.__file__, "exec"), mod.__dict__)
    return mod.hlz_100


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
    assert _leaks(hlz_100) == 0


def test_mutant_is_caught():
    mutant = _load_mutant()
    close = _close()
    assert not mutant(close).equals(hlz_100(close))           # live
    assert _leaks(mutant) == len(OFFSETS)                      # caught, every offset


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _close()
    base, scaled = hlz_100(close), hlz_100(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _close()
    base, scaled = hlz_100(close), hlz_100(close * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base[base.notna()] - scaled[scaled.notna()]).abs().max() < 1e-9


def test_column_is_not_constant():
    out = hlz_100(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1


# ---------------------------------------------------------- the lookback


def test_lookback_is_clipped_to_lmin_and_wh():
    close = _close(400, seed=3)
    lb = _lookback(close).dropna()
    assert len(lb) > 0
    assert lb.min() >= LMIN
    assert lb.max() <= WH


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    import pandas_ta as ta
    close = _close(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "hlz_100" in ta.Category["statistics"]
    out = df.ta.hlz_100()
    assert out.name == "HLZ_100"
    pd.testing.assert_series_equal(out, hlz_100(close))
