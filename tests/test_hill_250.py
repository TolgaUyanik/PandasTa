# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.hill_250` -- Hill's (1975) tail-index estimator applied to the
distances of 250 log returns from their own window median, upper/lower/absolute tails separately
(issue #497, HILL-250). Measurements are in `docs/Hill250Measured.md`; this run's numbers come from
`docs/measure_hill_250.py`.

Source kind "math": no Pine line, no TA-Lib C function. Gate A is checked against an independent,
module-free Python loop written directly from the issue's own formula (`_loop` below), the same
pattern used for `pfe` and `burst_250`.

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS: an independent per-window Python loop (`_loop`), plus two hand-built windows -- one
  with an exact tie at the rank-13/14 threshold (NaN by the issue's own rule), one with too few
  tail values for k = 13 (NaN by the "fewer than k + 1" rule).
* CAUSALITY by future-perturbation and a write-index mutant (one bar early), matching
  `burst_250`'s pattern.
* A measured floating-point caveat, not a defect: the top-k mean-of-logs reduction this module
  vectorises over many windows at once is not provably bit-reproducible independent of numpy's own
  memory layout -- the SAME inputs can differ by about 1 ULP (4.44e-16 measured on a value near
  0.2) depending on which internal SIMD path a given call's temporary arrays land on. Every
  numeric comparison below (including causality) therefore uses a 1e-9 tolerance, which is still
  nine orders of magnitude tighter than anything a real look-ahead or scale defect could hide
  behind. `docs/Hill250Measured.md`, Gate B/D.
* SCALE-FREE: measured bit-identical under x8/x64 (an exact float multiply through the log-ratio
  in exact arithmetic) and within 1.5e-14 under x10/x3.7, NaN masks matching in both cases.
* Edge cases: NaN until 251 closes; a bad close blanks exactly the 251 windows that touch it; a
  flat (constant) close is NaN everywhere (no tails at all); the column fires and is not constant.
* Wiring: `Category`, the accessor, and the four column names.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.statistics.hill_250 import K, K_ABS, W, hill_250

_REAL_MODULE = importlib.import_module("pandas_ta.statistics.hill_250")

N = 1200
TOL = 1e-9  # see the module docstring on the vectorised mean-of-logs reduction


def _walk(n=N, seed=11, sigma=0.02, tick=None):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return Series(c)


def _warm_up():
    """Calling `hill_250` once before measuring anything avoids a one-time, first-call-only
    numpy ufunc-dispatch artifact (measured: the very first call in a fresh process can differ
    from every later call on the SAME input by about 1 ULP; every later call agrees with every
    other later call bit-for-bit). Not a causality or correctness issue -- see
    docs/Hill250Measured.md, Gate B -- but calling it here keeps these tests from depending on
    which test runs first."""
    hill_250(Series(np.linspace(100.0, 101.0, W + 2)))


def _closes_from_returns(r):
    """`r` holds every return of the window (unlike `burst_250`'s helper, whose `r[0]` is an
    unused predecessor placeholder): `len(r) + 1` closes, `close[0] = 100`."""
    c = np.empty(len(r) + 1)
    c[0] = 100.0
    c[1:] = 100.0 * np.exp(np.cumsum(r))
    return Series(c)


def _allclose_with_nan(a, b, tol=TOL):
    if not a.isna().equals(b.isna()):
        return False
    m = a.notna()
    if not m.any():
        return True
    return bool((a[m] - b[m]).abs().max() <= tol)


# --------------------------------------------------------- loop-based oracle


def _loop(close, k=K, k_abs=K_ABS, w=W):
    """Independent per-window Python loop oracle, straight from the issue's own formula: no
    module code, no sliding_window_view, no batched numpy sort."""
    c = close.to_numpy(dtype=float)
    r = np.log(c[1:] / c[:-1])
    out_up = np.full(len(c), np.nan)
    out_lo = np.full(len(c), np.nan)
    out_abs = np.full(len(c), np.nan)
    for end in range(w, len(r) + 1):  # window r[end-w:end] -> output close index `end`
        window = r[end - w:end]
        if not np.all(np.isfinite(window)):
            continue
        med = np.median(window)
        dev = window - med
        up_vals = sorted(dev[dev > 0], reverse=True)
        lo_vals = sorted((-dev[dev < 0]), reverse=True)
        abs_vals = sorted(np.abs(dev[dev != 0]), reverse=True)

        def xi(vals, kk):
            if len(vals) < kk + 1:
                return np.nan
            skp1 = vals[kk]
            if skp1 <= 0 or vals[kk - 1] == skp1:
                return np.nan
            return float(np.mean(np.log(vals[:kk])) - np.log(skp1))

        out_up[end] = xi(up_vals, k)
        out_lo[end] = xi(lo_vals, k)
        out_abs[end] = xi(abs_vals, k_abs)
    return out_up, out_lo, out_abs


def _mutant():
    """The module with the window-to-bar write index moved one bar earlier for the UP column
    only -- a real non-causal implementation (window j's result lands on bar T - 1 instead of
    T), mirroring `burst_250`'s mutant."""
    src = open(_REAL_MODULE.__file__, encoding="utf-8").read()
    old = "    full_up[W:] = xi_up\n"
    new = "    full_up[W - 1:-1] = xi_up\n"
    assert src.count(old) == 1, "update the mutant: the UP write-index line moved"
    mod = types.ModuleType("_hill_250_mutant")
    mod.__file__ = _REAL_MODULE.__file__
    exec(compile(src.replace(old, new), _REAL_MODULE.__file__, "exec"), mod.__dict__)
    return mod.hill_250


# ------------------------------------------------------------ correctness


def test_it_returns_a_dataframe_with_four_columns():
    _warm_up()
    out = hill_250(_walk())
    assert isinstance(out, DataFrame)
    assert list(out.columns) == ["HILL_250_UP", "HILL_250_LO", "HILL_250_ABS", "HILL_250_ASYM"]


def test_matches_an_independent_loop():
    _warm_up()
    close = _walk(600, seed=2)
    out = hill_250(close)
    ref_up, ref_lo, ref_abs = _loop(close)
    for col, ref in (("HILL_250_UP", ref_up), ("HILL_250_LO", ref_lo), ("HILL_250_ABS", ref_abs)):
        a = out[col].to_numpy()
        both = ~np.isnan(a) & ~np.isnan(ref)
        assert both.sum() > 0
        assert (np.isnan(a) == np.isnan(ref)).all()
        np.testing.assert_allclose(a[both], ref[both], rtol=0, atol=TOL)


def test_asym_is_up_minus_lo():
    _warm_up()
    out = hill_250(_walk())
    m = out["HILL_250_UP"].notna() & out["HILL_250_LO"].notna()
    diff = (out.loc[m, "HILL_250_ASYM"] - (out.loc[m, "HILL_250_UP"] - out.loc[m, "HILL_250_LO"])).abs()
    assert (diff < 1e-12).all()


def test_hand_built_tie_at_threshold_is_nan():
    """12 big positive deviations, then a tie between the 13th and 14th largest: the issue's own
    "s_k == s_(k+1)" NaN rule, for the upper tail's k = 13."""
    rng = np.random.default_rng(3)
    r = rng.normal(0, 0.001, W)
    r[0:12] = np.linspace(0.05, 0.02, 12)
    r[12] = 0.015
    r[13] = 0.015  # exact tie at rank 13/14
    close = _closes_from_returns(r)
    out = hill_250(close)
    assert np.isnan(out["HILL_250_UP"].iloc[-1])


def test_hand_built_short_tail_is_nan():
    """Mostly-flat returns with only 5 movers on each side of the median: fewer than k + 1 = 14
    values in either tail, so both HILL_250_UP and HILL_250_LO must be NaN regardless of their
    values."""
    r = np.zeros(W)
    r[[10, 40, 70, 100, 130]] = 0.01
    r[[20, 50, 80, 110, 140]] = -0.01
    close = _closes_from_returns(r)
    out = hill_250(close)
    assert np.isnan(out["HILL_250_UP"].iloc[-1])
    assert np.isnan(out["HILL_250_LO"].iloc[-1])


# -------------------------------------------------------------- causality


OFFSETS = range(300, N, 45)


def _leaks(fn, tol=TOL):
    """Count offsets `j` at which spiking bar `j` alone (x5) moves any bar `< j` by more than
    `tol`. See the module docstring on why this is a tolerance, not exact equality."""
    close = _walk()
    base = fn(close)
    hits = 0
    for j in OFFSETS:
        pert = close.copy()
        pert.iloc[j] = close.iloc[j] * 5.0
        out = fn(pert)
        leaked = False
        for col in base.columns:
            if not _allclose_with_nan(base[col].iloc[:j], out[col].iloc[:j], tol):
                leaked = True
                break
        if leaked:
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    _warm_up()
    assert _leaks(hill_250) == 0


def test_mutant_is_caught():
    _warm_up()
    mutant = _mutant()
    close = _walk()
    base, mut_out = hill_250(close), mutant(close)
    assert not base["HILL_250_UP"].equals(mut_out["HILL_250_UP"])  # live
    assert _leaks(mutant) > 0


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_matches_within_tight_tolerance(k):
    _warm_up()
    close = _walk(tick=0.05)
    base, scaled = hill_250(close), hill_250(close * k)
    for col in base.columns:
        assert _allclose_with_nan(base[col], scaled[col], tol=TOL), (k, col)


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    _warm_up()
    close = _walk(tick=0.05)
    base, scaled = hill_250(close), hill_250(close * k)
    for col in base.columns:
        assert _allclose_with_nan(base[col], scaled[col], tol=2e-13), (k, col)


def test_columns_fire_and_are_not_constant():
    _warm_up()
    out = hill_250(_walk())
    for col in out.columns:
        fires = out[col].dropna()
        assert len(fires) > 0
        assert fires.nunique() > 1


# ------------------------------------------------------------- edge cases


def test_nan_until_251_closes():
    _warm_up()
    close = _walk(400)
    out = hill_250(close)
    assert out.iloc[:W].isna().all().all()
    assert out.iloc[W:].notna().any().any()


def test_flat_window_is_nan_everywhere():
    close = Series([100.0] * 300)
    out = hill_250(close)
    assert out.isna().all().all()


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_blanks_exactly_its_windows(bad):
    _warm_up()
    close = _walk(1200, seed=1)
    p = 400
    base = hill_250(close)
    c2 = close.copy()
    c2.iloc[p] = bad
    out = hill_250(c2)
    # closes p - W .. p touch windows ending at close index p .. p + W (W + 1 of them).
    assert out.iloc[p:p + W + 1].isna().all().all()
    kept = list(range(0, p)) + list(range(p + W + 1, 1200))
    for col in out.columns:
        assert _allclose_with_nan(out[col].iloc[kept], base[col].iloc[kept])


# -------------------------------------------------------------------- wiring


def test_wired_into_category_and_the_accessor():
    _warm_up()
    close = _walk(400)
    df = pd.DataFrame({"open": close, "high": close, "low": close,
                        "close": close, "volume": 1.0})
    assert "hill_250" in ta.Category["statistics"]
    out = df.ta.hill_250()
    assert list(out.columns) == ["HILL_250_UP", "HILL_250_LO", "HILL_250_ABS", "HILL_250_ASYM"]
    for col in out.columns:
        assert _allclose_with_nan(out[col], hill_250(close)[col])
