# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.stetsonj_pv_20` -- Stetson's (1996) light-curve
index, reapplied to one price series' own (log return, log volume change)
pairs over a 20-bar window (issue #506). Design decisions and the measured
numbers are in `docs/StetsonjPv20Measured.md` and the module docstring.

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS by hand: a window built from a 3-pair, exactly-proportional
  (b_k = 2*a_k) arithmetic sequence of log returns, where `d_b == d_a`
  follows algebraically from an affine transform of a z-score, so
  `P_k = d_a,k^2 >= 0`, `sign(P_k) in {0, 1}` and the window's J reduces to
  `mean(|d_a,k|)` -- computed by hand as `2*sqrt(1.5)/3`, independent of the
  module's own code path.
* CORRECTNESS against an independent per-window loop (plain Python/NumPy,
  never calling the module's vectorised helpers).
* NaN RULES, each from the issue's own list: the window needs 21 closes/21
  volumes; `sd(a) == 0` or `sd(b) == 0` inside the window; any non-positive
  or NaN close/volume anywhere in the 21-bar span (tested as a MIDDLE bar,
  not just an edge, since the mask must reach every pair that touches it).
* BOUND: `|STETSONJ_PV_20| <= 1`, from Cauchy-Schwarz on `sum(d^2) == N`.
* CAUSALITY by future-perturbation: rewrite `close` AND `volume` from bar
  `j` onward, demand bars `[0:j]` bit-identical, swept over several offsets.
  Two look-ahead mutants (`importlib`-read source, one write back-dated by
  one bar, `exec`'d in memory -- never a hand-written copy) are each shown
  live, then caught at every offset tried.
* SCALE-FREE: bit-identical under x8/x64 rescaling of `close` alone,
  `volume` alone, and both together (the reason both `a` and `b` are RATIOS
  of a series to itself one bar back, not differences). Within tolerance
  under x10/x3.7, NaN masks matching. `0 < fires < n`, non-constant.
* Wiring: `Category`, the accessor, and the column name `STETSONJ_PV_20`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.volume.stetsonj_pv_20 import stetsonj_pv_20


def _walk(n=1200, seed=11, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _vol(n=1200, seed=21, lo=100, hi=20000):
    rng = np.random.default_rng(seed)
    return Series(rng.integers(lo, hi, n).astype(float))


# ------------------------------------------------------------ correctness


def test_hand_computed_proportional_window():
    """length=3, b_k = 2*a_k exactly. Then d_b,k == d_a,k (an affine
    rescale of a z-score by a positive constant leaves it unchanged), so
    P_k = d_a,k^2 and J = mean(|d_a,k|). With a = [-0.01, 0, 0.01]
    (arithmetic, deviations [-h, 0, h]), sd(a, ddof=1) == h exactly and
    d_a = sqrt(3/2) * [-1, 0, 1], so J = (2*sqrt(1.5) + 0) / 3."""
    a = [-0.01, 0.0, 0.01]
    b = [2 * x for x in a]
    close = Series([100.0] + list(100.0 * np.exp(np.cumsum(a))))
    volume = Series([1000.0] + list(1000.0 * np.exp(np.cumsum(b))))
    out = stetsonj_pv_20(close, volume, length=3)
    assert out.iloc[:3].isna().all()
    expected = 2 * np.sqrt(1.5) / 3
    assert out.iloc[3] == pytest.approx(expected, abs=1e-9)


def test_matches_an_independent_loop():
    close = _walk(400)
    volume = _vol(400)
    n = 20
    c, v = close.values, volume.values
    ref = np.full(len(c), np.nan)
    scale = np.sqrt(n / (n - 1))
    for t in range(n, len(c)):
        a = [np.log(c[i] / c[i - 1]) for i in range(t - n + 1, t + 1)]
        b = [np.log(v[i] / v[i - 1]) for i in range(t - n + 1, t + 1)]
        ma, mb = np.mean(a), np.mean(b)
        sa, sb = np.std(a, ddof=1), np.std(b, ddof=1)
        da = [scale * (x - ma) / sa for x in a]
        db = [scale * (x - mb) / sb for x in b]
        p = [x * y for x, y in zip(da, db)]
        ref[t] = np.mean([np.sign(x) * np.sqrt(abs(x)) for x in p])
    out = stetsonj_pv_20(close, volume, length=n)
    assert (np.isnan(ref) == out.isna().values).all()
    assert np.nanmax(np.abs(out.values - ref)) < 1e-9


# --------------------------------------------------------------- NaN rules


def test_nan_until_21_bars_exist():
    close, volume = _walk(25), _vol(25)
    out = stetsonj_pv_20(close, volume, length=20)
    assert out.iloc[:20].isna().all()
    assert out.iloc[20:].notna().all()


def test_too_short_series_returns_none():
    """19 pairs needs 20 bars; `verify_series` refuses anything shorter
    than `length + 1`, same convention as every other port here."""
    close, volume = _walk(20), _vol(20)  # only 20 bars: 19 pairs, one short
    assert stetsonj_pv_20(close, volume, length=20) is None


def test_constant_a_window_is_nan():
    """sd(a) == 0 inside the window (a flat-return run) -> NaN, even though
    `b` varies and is otherwise well-formed."""
    flat_a = [0.0] * 20
    close = Series([100.0] + list(100.0 * np.exp(np.cumsum(flat_a))))
    rng = np.random.default_rng(3)
    b = rng.normal(0.0, 0.01, 20)
    volume = Series([1000.0] + list(1000.0 * np.exp(np.cumsum(b))))
    out = stetsonj_pv_20(close, volume, length=20)
    assert pd.isna(out.iloc[20])


def test_nonpositive_close_mid_span_poisons_the_window():
    close, volume = _walk(35), _vol(35)
    close.iloc[10] = 0.0  # a middle bar, not an edge
    out = stetsonj_pv_20(close, volume, length=20)
    # every window whose 21-bar span [t-20, t] includes bar 10 is poisoned
    for t in range(10, 31):
        assert pd.isna(out.iloc[t]), t
    assert out.iloc[31:].notna().all()  # bar 10 has fallen out of this window


def test_nan_volume_mid_span_poisons_the_window():
    close, volume = _walk(40), _vol(40)
    volume.iloc[15] = np.nan
    out = stetsonj_pv_20(close, volume, length=20)
    for t in range(15, 36):
        assert pd.isna(out.iloc[t]), t
    assert out.iloc[36:].notna().all()  # bar 15 has fallen out of this window


# ---------------------------------------------------------------- bound


def test_bounded_on_minus_one_to_one():
    out = stetsonj_pv_20(_walk(500), _vol(500)).dropna()
    assert len(out) > 0
    assert (out.abs() <= 1.0 + 1e-9).all()


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.volume.stetsonj_pv_20")


def _load_mutant(old, new, tag):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType(f"_stetsonj_pv_20_mutant_{tag}")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANTS = {
    "backdated_write": ("out[length:] = j", "out[length - 1:-1] = j"),
    "shifted_result": ("result = Series(out, index=close.index)",
                        "result = Series(out, index=close.index).shift(-1)"),
}

OFFSETS = range(60, 1100, 65)  # 16 offsets, all past the length=20 warm-up


def _leaks(fn):
    """Count offsets `j` at which rewriting both inputs from `j` onward
    moves any bar before `j`."""
    close, volume = _walk(), _vol()
    base = fn(close, volume)
    other_close, other_volume = _walk(seed=99), _vol(seed=199)
    hits = 0
    for j in OFFSETS:
        pc, pv = close.copy(), volume.copy()
        pc.iloc[j:] = other_close.iloc[j:].values
        pv.iloc[j:] = other_volume.iloc[j:].values
        out = fn(pc, pv)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(stetsonj_pv_20) == 0


@pytest.mark.parametrize("tag", sorted(MUTANTS))
def test_mutant_is_caught(tag):
    mod = _load_mutant(*MUTANTS[tag], tag)
    close, volume = _walk(), _vol()
    assert not mod.stetsonj_pv_20(close, volume).equals(stetsonj_pv_20(close, volume))  # live
    assert _leaks(mod.stetsonj_pv_20) == len(OFFSETS)  # caught at every offset tried


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_price_scale_is_bit_identical(k):
    close, volume = _walk(), _vol()
    base, scaled = stetsonj_pv_20(close, volume), stetsonj_pv_20(close * k, volume)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_volume_scale_is_bit_identical(k):
    close, volume = _walk(), _vol()
    base, scaled = stetsonj_pv_20(close, volume), stetsonj_pv_20(close, volume * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_both_scales_together_are_bit_identical(k):
    close, volume = _walk(), _vol()
    base, scaled = stetsonj_pv_20(close, volume), stetsonj_pv_20(close * k, volume * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_price_scale_within_tolerance(k):
    close, volume = _walk(), _vol()
    base, scaled = stetsonj_pv_20(close, volume), stetsonj_pv_20(close * k, volume)
    assert (base.isna() == scaled.isna()).all()
    assert (base - scaled).abs().max() < 1e-9


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_volume_scale_within_tolerance(k):
    close, volume = _walk(), _vol()
    base, scaled = stetsonj_pv_20(close, volume), stetsonj_pv_20(close, volume * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base - scaled).abs().max() < 1e-9


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_both_scales_within_tolerance(k):
    close, volume = _walk(), _vol()
    base, scaled = stetsonj_pv_20(close, volume), stetsonj_pv_20(close * k, volume * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base - scaled).abs().max() < 1e-9


def test_column_is_not_constant():
    close = _walk()
    out = stetsonj_pv_20(close, _vol()).dropna()
    assert 0 < len(out) < len(close)
    assert out.nunique() > 100


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close, volume = _walk(200), _vol(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": volume})
    assert "stetsonj_pv_20" in ta.Category["volume"]
    out = df.ta.stetsonj_pv_20()
    assert out.name == "STETSONJ_PV_20"
    pd.testing.assert_series_equal(out, stetsonj_pv_20(close, volume))
    assert df.ta.stetsonj_pv_20(length=10).name == "STETSONJ_PV_10"
