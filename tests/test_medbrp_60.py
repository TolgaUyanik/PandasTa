# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.medbrp_60` -- share of the last 60 log closes sitting within a
tenth of the window's own high-low range of the window's median (issue #500, MEDBRP-60).
Measurements are in `docs/MedBrp60Measured.md`; this run's numbers come from
`docs/measure_medbrp_60.py`.

Source kind "math": no Pine line, no TA-Lib C function (feets `MedianBRP` / cesium
`percent_close_to_median`, D'Isanto et al. 2016). Gate A is checked against an independent,
module-free Python loop written directly from the issue's own formula (`_loop` below, median and
counting done with plain Python, not `np.median`/vectorised comparisons), the same pattern used
for `hill_250`, `pfe` and `levcorr_250`.

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS: an independent per-window Python loop (`_loop`), plus a hand-built straight-line
  ladder where the exact fraction (0.2) is known analytically, not just "about".
* CAUSALITY by future-perturbation and a write-index mutant (one bar early).
* SCALE-FREE: invariant under any positive rescale of price (the column depends on price only
  through differences of `ln(close)`), measured within tolerance under x8/x64/x10/x3.7.
* Edge cases: NaN until 60 closes; a flat window (constant close) is NaN everywhere; a bad close
  blanks exactly the 60 windows that touch it.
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
from pandas_ta.statistics.medbrp_60 import F, N, medbrp_60

_REAL_MODULE = importlib.import_module("pandas_ta.statistics.medbrp_60")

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


def _loop(close, n=N, f=F):
    """Independent per-window Python loop oracle, straight from the issue's own formula: no
    module code, no numpy median/max/min, no vectorised comparisons."""
    c = close.to_numpy(dtype=float)
    out = np.full(len(c), np.nan)
    for end in range(n - 1, len(c)):
        window = c[end - n + 1:end + 1]
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        xs = [math.log(v) for v in window]
        xs_sorted = sorted(xs)
        mid = n // 2
        m = xs_sorted[mid] if n % 2 else (xs_sorted[mid - 1] + xs_sorted[mid]) / 2.0
        h = f * (max(xs) - min(xs))
        if h <= 0.0:
            continue
        cnt = sum(1 for v in xs if abs(v - m) < h)
        out[end] = cnt / n
    return Series(out, index=close.index)


def _mutant():
    """The module with the window-to-bar write index moved one bar earlier -- a real non-causal
    implementation (window ending at index T's result lands on bar T - 1 instead of T), mirroring
    `levcorr_250`'s mutant."""
    src = open(_REAL_MODULE.__file__, encoding="utf-8").read()
    old = "        full[N - 1:] = np.where(valid, count / N, np.nan)\n"
    new = "        full[N - 2:-1] = np.where(valid, count / N, np.nan)\n"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_medbrp_60_mutant")
    mod.__file__ = _REAL_MODULE.__file__
    exec(compile(src.replace(old, new), _REAL_MODULE.__file__, "exec"), mod.__dict__)
    return mod.medbrp_60


# ------------------------------------------------------------ correctness


def test_it_returns_a_series():
    out = medbrp_60(_walk())
    assert isinstance(out, Series)
    assert out.name == "MEDBRP_60"


def test_matches_an_independent_loop():
    close = _walk(400, seed=2)
    out = medbrp_60(close)
    ref = _loop(close)
    a, b = out.to_numpy(), ref.to_numpy()
    both = ~np.isnan(a) & ~np.isnan(b)
    assert both.sum() > 0
    assert (np.isnan(a) == np.isnan(b)).all()
    np.testing.assert_allclose(a[both], b[both], rtol=0, atol=TOL)


def test_hand_built_straight_line_ladder_gives_exactly_0_2():
    """x = 0, 1, .., 59 exactly (close = e^x): median = 29.5, h = 0.1 * 59 = 5.9, and the integers
    strictly within 5.9 of 29.5 are 24..35 inclusive -- 12 of 60, i.e. exactly 0.2, matching the
    issue's "about 0.2" claim for a straight line with an exact, non-"about" construction."""
    close = Series(np.exp(np.arange(float(N))))
    out = medbrp_60(close)
    assert out.iloc[-1] == pytest.approx(0.2, abs=1e-12)


def test_columns_fire_and_are_not_constant():
    out = medbrp_60(_walk())
    fires = out.dropna()
    assert len(fires) > 0
    assert fires.nunique() > 1
    assert fires.min() >= 0.0
    assert fires.max() <= 1.0


# -------------------------------------------------------------- causality


OFFSETS = range(150, 600, 35)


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
    assert _leaks(medbrp_60) == 0


def test_mutant_is_caught():
    mutant = _mutant()
    close = _walk()
    base, mut_out = medbrp_60(close), mutant(close)
    assert not base.equals(mut_out)  # live
    assert _leaks(mutant) > 0


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0, 10.0, 3.7])
def test_scale_invariant_within_tolerance(k):
    close = _walk(tick=0.05)
    base, scaled = medbrp_60(close), medbrp_60(close * k)
    assert base.isna().equals(scaled.isna()), k
    m = base.notna()
    # MEDBRP_60 depends on price only through differences of ln(close) (m, h and each |x_i - m|
    # are all differences of logs), so a positive rescale leaves it invariant in exact arithmetic;
    # in floating point `ln(k*c)` is not exactly `ln(c) + ln(k)`, so this is a tight tolerance, not
    # a bit-identical claim -- see docs/MedBrp60Measured.md Section D for the measured ceiling.
    assert (base[m] - scaled[m]).abs().max() <= 1.0 / N + 1e-9, k


# ------------------------------------------------------------- edge cases


def test_nan_until_60_closes():
    close = _walk(150)
    out = medbrp_60(close)
    assert out.iloc[:N - 1].isna().all()
    assert out.iloc[N - 1:].notna().any()


def test_flat_window_is_nan_everywhere():
    close = Series([100.0] * 120)
    out = medbrp_60(close)
    assert out.isna().all()


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_blanks_exactly_its_windows(bad):
    close = _walk(400, seed=1)
    p = 150
    base = medbrp_60(close)
    c2 = close.copy()
    c2.iloc[p] = bad
    out = medbrp_60(c2)
    # Windows ending at index `end` hold close index p iff end - N + 1 <= p <= end, i.e.
    # end in [p, p + N - 1] -- exactly N windows.
    assert out.iloc[p:p + N].isna().all()
    kept = list(range(0, p)) + list(range(p + N, 400))
    assert _allclose_with_nan(out.iloc[kept], base.iloc[kept])


# -------------------------------------------------------------------- wiring


def test_wired_into_category_and_the_accessor():
    close = _walk(150)
    df = pd.DataFrame({"open": close, "high": close, "low": close,
                        "close": close, "volume": 1.0})
    assert "medbrp_60" in ta.Category["statistics"]
    out = df.ta.medbrp_60()
    assert out.name == "MEDBRP_60"
    assert _allclose_with_nan(out, medbrp_60(close))
