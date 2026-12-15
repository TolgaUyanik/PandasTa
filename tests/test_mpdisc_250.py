# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.mpdisc_250` -- best earlier match of the last 10 log closes
within the last 250 bars (matrix-profile discord, issue #501, MPDISC-250). Measurements are in
`docs/MpDisc250Measured.md`; this run's numbers come from `docs/measure_mpdisc_250.py`.

Source kind "math": no Pine line, no TA-Lib C function (Yeh et al. 2016, "Matrix Profile I"; the
idea was found in hctsa's `CO_MatrixProfile` description, no hctsa code used). Gate A is checked
against an independent, module-free Python loop written directly from the issue's own formula
(`_loop` below -- per-bar, per-candidate, per-sample Python loops, no `sliding_window_view`, no
`einsum`), the same pattern used for `medbrp_60`, `hill_250` and `levcorr_250`.

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS: an independent triple-nested Python loop (`_loop`), plus a hand-built "exact motif"
  frame where the best match is an affine copy of the query and the correlation comes back exactly
  1.0, not just "close to it".
* CAUSALITY by future-perturbation and a write-index mutant (one bar early).
* SCALE-FREE: bit-identical under x8/x64, within tolerance under x10/x3.7.
* Edge cases: NaN until 250 closes; a flat query is NaN; a flat window (every close identical) is
  NaN everywhere; a bad close blanks exactly the windows that touch it.
* Wiring: `Category`, the accessor, and the column name.
"""
import importlib
import math
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.statistics.mpdisc_250 import FLAT_EPS, M, N_CAND, W, mpdisc_250

_REAL_MODULE = importlib.import_module("pandas_ta.statistics.mpdisc_250")

TOL = 1e-9


def _walk(n=600, seed=11, sigma=0.02, tick=None):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return Series(c)


def _allclose_with_nan(a, b, tol=TOL):
    if not a.isna().equals(b.isna()):
        return False
    m = a.notna()
    if not m.any():
        return True
    return bool((a[m] - b[m]).abs().max() <= tol)


# --------------------------------------------------------- loop-based oracle


def _loop(close, w=W, m=M, eps=FLAT_EPS):
    """Independent per-bar, per-candidate Python loop oracle, straight from the issue's own
    formula: no module code, no `sliding_window_view`, no `einsum`, no vectorised comparisons."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    n_cand = w - 2 * m + 1
    out = np.full(n, np.nan)
    for t in range(w - 1, n):
        window = c[t - w + 1:t + 1]
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        xw = [math.log(v) for v in window]  # xw[i] is the log close at original index t - w + 1 + i
        mean_w = sum(xw) / w
        sd_w = math.sqrt(sum((v - mean_w) ** 2 for v in xw) / w)
        thresh = eps * sd_w

        q = xw[w - m:]
        q_mean = sum(q) / m
        q_sd = math.sqrt(sum((v - q_mean) ** 2 for v in q) / m)
        if not (q_sd > 0.0 and q_sd >= thresh):
            continue
        zq = [(v - q_mean) / q_sd for v in q]

        best = None
        for j in range(n_cand):
            s = xw[j:j + m]
            s_mean = sum(s) / m
            s_sd = math.sqrt(sum((v - s_mean) ** 2 for v in s) / m)
            if not (s_sd > 0.0 and s_sd >= thresh):
                continue
            zs = [(v - s_mean) / s_sd for v in s]
            r = sum(a * b for a, b in zip(zq, zs)) / m
            if best is None or r > best:
                best = r
        if best is not None:
            out[t] = best
    return Series(out, index=close.index)


def _mutant():
    """The module with the window-to-bar write index moved one bar earlier -- a real non-causal
    implementation (window ending at index T's result lands on bar T - 1 instead of T), mirroring
    `medbrp_60`'s and `levcorr_250`'s mutants."""
    src = open(_REAL_MODULE.__file__, encoding="utf-8").read()
    old = "        full[W - 1:] = np.where(valid_q & has_candidate, best, np.nan)\n"
    new = "        full[W - 2:-1] = np.where(valid_q & has_candidate, best, np.nan)\n"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_mpdisc_250_mutant")
    mod.__file__ = _REAL_MODULE.__file__
    exec(compile(src.replace(old, new), _REAL_MODULE.__file__, "exec"), mod.__dict__)
    return mod.mpdisc_250


# ------------------------------------------------------------ correctness


def test_it_returns_a_series():
    out = mpdisc_250(_walk())
    assert isinstance(out, Series)
    assert out.name == "MPDISC_250_10"


def test_matches_an_independent_loop():
    close = _walk(400, seed=2)
    out = mpdisc_250(close)
    ref = _loop(close)
    a, b = out.to_numpy(), ref.to_numpy()
    both = ~np.isnan(a) & ~np.isnan(b)
    assert both.sum() > 0
    assert (np.isnan(a) == np.isnan(b)).all()
    np.testing.assert_allclose(a[both], b[both], rtol=0, atol=TOL)


def test_hand_built_exact_motif_gives_correlation_1():
    """A length-10 pattern is embedded, affine-transformed, at the start of a 250-bar window (a
    non-overlapping candidate) and again, affine-transformed differently, as the query (the last
    10 bars). z-normalisation cancels any affine transform exactly, so the best match's
    correlation comes back 1.0 to within float round-off, not just "close"."""
    rng = np.random.default_rng(3)
    pattern = rng.normal(0.0, 1.0, M)
    body = rng.normal(0.0, 1.0, W - 2 * M)  # the untouched middle of the window
    x = np.concatenate([2.0 * pattern + 1.0, body, 5.0 * pattern - 3.0])
    assert len(x) == W
    close = Series(np.exp(x))
    out = mpdisc_250(close)
    assert out.iloc[-1] == pytest.approx(1.0, abs=1e-9)


def test_columns_fire_and_are_not_constant():
    out = mpdisc_250(_walk())
    fires = out.dropna()
    assert len(fires) > 0
    assert fires.nunique() > 1
    assert fires.min() >= -1.0 - 1e-9
    assert fires.max() <= 1.0 + 1e-9


# -------------------------------------------------------------- causality


OFFSETS = range(260, 700, 40)


def _leaks(fn, tol=TOL):
    close = _walk(700)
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
    assert _leaks(mpdisc_250) == 0


def test_mutant_is_caught():
    mutant = _mutant()
    close = _walk(700)
    base, mut_out = mpdisc_250(close), mutant(close)
    assert not base.equals(mut_out)  # live
    assert _leaks(mutant) > 0


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _walk(600, tick=0.05)
    base, scaled = mpdisc_250(close), mpdisc_250(close * k)
    assert base.isna().equals(scaled.isna()), k
    m = base.notna()
    assert (base[m] == scaled[m]).all(), k


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _walk(600, tick=0.05)
    base, scaled = mpdisc_250(close), mpdisc_250(close * k)
    assert base.isna().equals(scaled.isna()), k
    m = base.notna()
    assert (base[m] - scaled[m]).abs().max() <= TOL, k


# ------------------------------------------------------------- edge cases


def test_nan_until_250_closes():
    close = _walk(300)
    out = mpdisc_250(close)
    assert out.iloc[:W - 1].isna().all()
    assert out.iloc[W - 1:].notna().any()


def test_flat_window_is_nan_everywhere():
    close = Series([100.0] * 300)
    out = mpdisc_250(close)
    assert out.isna().all()


def test_flat_query_is_nan():
    """The window's body has real shape (sd well above threshold) but the last 10 bars are flat,
    so the query itself has no shape -- NaN regardless of what the candidates look like."""
    rng = np.random.default_rng(4)
    body = rng.normal(0.0, 1.0, W - M)
    x = np.concatenate([body, np.zeros(M)])
    close = Series(np.exp(x))
    out = mpdisc_250(close)
    assert np.isnan(out.iloc[-1])


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_blanks_exactly_its_windows(bad):
    close = _walk(700, seed=1)
    p = 300  # > W - 1, so the affected range does not overlap the warm-up NaN floor
    base = mpdisc_250(close)
    c2 = close.copy()
    c2.iloc[p] = bad
    out = mpdisc_250(c2)
    # Windows ending at index `end` hold close index p iff end - W + 1 <= p <= end, i.e.
    # end in [p, p + W - 1] -- exactly W windows.
    assert out.iloc[p:p + W].isna().all()
    kept = list(range(0, p)) + list(range(p + W, 700))
    assert _allclose_with_nan(out.iloc[kept], base.iloc[kept])


# -------------------------------------------------------------------- wiring


def test_wired_into_category_and_the_accessor():
    close = _walk(300)
    df = pd.DataFrame({"open": close, "high": close, "low": close,
                        "close": close, "volume": 1.0})
    assert "mpdisc_250" in ta.Category["statistics"]
    out = df.ta.mpdisc_250()
    assert out.name == "MPDISC_250_10"
    assert _allclose_with_nan(out, mpdisc_250(close))


def test_n_cand_matches_the_issues_231():
    assert N_CAND == 231
