# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.levcorr_250` -- leverage correlation: a return paired with a
later squared return, averaged over lags 1 to 5, over a trailing 250-return window (issue #499,
LEVCORR-250). Measurements are in `docs/Levcorr250Measured.md`; this run's numbers come from
`docs/measure_levcorr_250.py`.

Source kind "math": no Pine line, no TA-Lib C function (Bouchaud, Matacz and Potters 2001). Gate A
is checked against an independent, module-free Python loop written directly from the issue's own
formula (`_loop` below, the same pattern used for `hill_250` and `pfe`).

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS: an independent per-window, per-lag Python loop (`_loop`), plus hand-built windows --
  a constant-return window (every sd is 0, so NaN) and a tie-free ordinary window (fires, not
  constant).
* CAUSALITY by future-perturbation and a write-index mutant (one bar early), matching `hill_250`'s
  pattern.
* SCALE-FREE: bit-identical under x8/x64 (an exact float multiply through the log-ratio in exact
  arithmetic), within a tight tolerance under x10/x3.7.
* Edge cases: NaN until 251 closes; a bad close blanks exactly the 251 windows that touch it; a
  flat (constant) close is NaN everywhere (every tau's sd is 0).
* Wiring: `Category`, the accessor, and the column name.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.statistics.levcorr_250 import TAUS, W, levcorr_250

_REAL_MODULE = importlib.import_module("pandas_ta.statistics.levcorr_250")

N = 1200
TOL = 1e-9


def _walk(n=N, seed=11, sigma=0.02, tick=None):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return Series(c)


def _closes_from_returns(r):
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


def _loop(close, taus=TAUS, w=W):
    """Independent per-window, per-lag Python loop oracle, straight from the issue's own formula:
    no module code, no prefix sums, no batched numpy correlation."""
    c = close.to_numpy(dtype=float)
    r = np.log(c[1:] / c[:-1])
    nr = len(r)
    out = np.full(len(c), np.nan)
    for end in range(w, nr + 1):  # window r[end-w:end] -> output close index `end`
        window = r[end - w:end]
        if not np.all(np.isfinite(window)):
            continue
        ls = []
        for tau in taus:
            x = window[:w - tau]
            y = window[tau:] ** 2
            if x.std() == 0.0 or y.std() == 0.0:
                ls.append(np.nan)
            else:
                ls.append(float(np.corrcoef(x, y)[0, 1]))
        ls = np.array(ls)
        out[end] = ls.mean() if not np.isnan(ls).any() else np.nan
    return Series(out, index=close.index)


def _mutant():
    """The module with the window-to-bar write index moved one bar earlier -- a real non-causal
    implementation (window j's result lands on bar T - 1 instead of T), mirroring `hill_250`'s
    mutant."""
    src = open(_REAL_MODULE.__file__, encoding="utf-8").read()
    old = "        full[W:] = l_taus.mean(axis=0)\n"
    new = "        full[W - 1:-1] = l_taus.mean(axis=0)\n"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_levcorr_250_mutant")
    mod.__file__ = _REAL_MODULE.__file__
    exec(compile(src.replace(old, new), _REAL_MODULE.__file__, "exec"), mod.__dict__)
    return mod.levcorr_250


# ------------------------------------------------------------ correctness


def test_it_returns_a_series():
    out = levcorr_250(_walk())
    assert isinstance(out, Series)
    assert out.name == "LEVCORR_250"


def test_matches_an_independent_loop():
    close = _walk(600, seed=2)
    out = levcorr_250(close)
    ref = _loop(close)
    a, b = out.to_numpy(), ref.to_numpy()
    both = ~np.isnan(a) & ~np.isnan(b)
    assert both.sum() > 0
    assert (np.isnan(a) == np.isnan(b)).all()
    np.testing.assert_allclose(a[both], b[both], rtol=0, atol=TOL)


def test_hand_built_constant_return_window_is_nan():
    """Every return in the window identical: sd(r_t) == 0 for every tau, so every L(tau) is NaN
    and the (plain, not nanmean) mean of the five is NaN too."""
    r = np.full(W, 0.001)
    close = _closes_from_returns(r)
    out = levcorr_250(close)
    assert np.isnan(out.iloc[-1])


def test_columns_fire_and_are_not_constant():
    out = levcorr_250(_walk())
    fires = out.dropna()
    assert len(fires) > 0
    assert fires.nunique() > 1
    assert fires.abs().max() <= 1.0 + 1e-9  # a mean of Pearson correlations stays in [-1, 1]


# -------------------------------------------------------------- causality


OFFSETS = range(300, N, 45)


def _leaks(fn, tol=TOL):
    close = _walk()
    base = fn(close)
    hits = 0
    for j in OFFSETS:
        pert = close.copy()
        pert.iloc[j] = close.iloc[j] * 5.0
        out = fn(pert)
        if not _allclose_with_nan(base.iloc[:j], out.iloc[:j], tol):
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(levcorr_250) == 0


def test_mutant_is_caught():
    mutant = _mutant()
    close = _walk()
    base, mut_out = levcorr_250(close), mutant(close)
    assert not base.equals(mut_out)  # live
    assert _leaks(mutant) > 0


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_matches_within_tight_tolerance(k):
    close = _walk(tick=0.05)
    base, scaled = levcorr_250(close), levcorr_250(close * k)
    assert _allclose_with_nan(base, scaled, tol=TOL), k


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _walk(tick=0.05)
    base, scaled = levcorr_250(close), levcorr_250(close * k)
    assert _allclose_with_nan(base, scaled, tol=1e-9), k


# ------------------------------------------------------------- edge cases


def test_nan_until_251_closes():
    close = _walk(400)
    out = levcorr_250(close)
    assert out.iloc[:W].isna().all()
    assert out.iloc[W:].notna().any()


def test_flat_window_is_nan_everywhere():
    close = Series([100.0] * 300)
    out = levcorr_250(close)
    assert out.isna().all()


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_blanks_exactly_its_windows(bad):
    close = _walk(1200, seed=1)
    p = 400
    base = levcorr_250(close)
    c2 = close.copy()
    c2.iloc[p] = bad
    out = levcorr_250(c2)
    # closes p - W .. p touch windows ending at close index p .. p + W (W + 1 of them).
    assert out.iloc[p:p + W + 1].isna().all()
    kept = list(range(0, p)) + list(range(p + W + 1, 1200))
    assert _allclose_with_nan(out.iloc[kept], base.iloc[kept])


# -------------------------------------------------------------------- wiring


def test_wired_into_category_and_the_accessor():
    close = _walk(400)
    df = pd.DataFrame({"open": close, "high": close, "low": close,
                        "close": close, "volume": 1.0})
    assert "levcorr_250" in ta.Category["statistics"]
    out = df.ta.levcorr_250()
    assert out.name == "LEVCORR_250"
    assert _allclose_with_nan(out, levcorr_250(close))
