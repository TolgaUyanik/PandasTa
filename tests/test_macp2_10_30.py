# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.trend.macp2_10_30` -- A. Solodukhin's moving-average
projected-crossover price, as given in Perry Kaufman, *Trading Systems and
Methods* (5th ed., Wiley 2013), ch. 8: how far tomorrow's close must move,
as a fraction of today's close, for the fast- and slow-bar SMAs to be equal
tomorrow. Measurements and the open Gate E are in `docs/Macp21030Measured.md`.

What these tests pin, in order of how much it would hurt to lose them:

* CORRECTNESS against an independent loop built from the issue's formula
  (not from the module) and a hand-computed 5-bar window.
* CAUSALITY by future-perturbation (`_reach`): perturbing bars `>= cut` must
  never move a bar `< cut`. Two look-ahead mutants (`a_t`, `b_t`, each read
  one bar ahead; `importlib`-read source, string-replaced, `exec`'d in a
  fresh module -- never a hand-written copy) are each proved live on the
  real walk, then caught at every probed offset.
* SCALE-FREE: bit-identical under x8/x64 (the formula is homogeneous degree
  1 in `close`, then divided by `close`), within 1e-9 relative under
  x10/x3.7 with matching NaN masks, and `0 < fires < n` so a constant
  column cannot pass.
* `fast < slow` is enforced: equal or inverted lengths return `None`.
* NaN until `slow - 1` closes exist, exactly -- not one bar more or less.
* Wiring: `Category`, the accessor, the column name `MACP2_10_30`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.trend.macp2_10_30 import macp2_10_30


def _walk(n=600, seed=0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


# ------------------------------------------------------------ correctness


def test_matches_an_independent_loop():
    fast, slow = 10, 30
    close = _walk(300)
    c = close.values
    ref = np.full(len(c), np.nan)
    for t in range(slow - 2, len(c)):
        a_t = c[t - fast + 2:t + 1].sum()
        b_t = c[t - slow + 2:t + 1].sum()
        p_t = (fast * b_t - slow * a_t) / (slow - fast)
        ref[t] = p_t / c[t] - 1
    out = macp2_10_30(close)
    assert (np.isnan(ref) == out.isna().values).all()
    assert np.nanmax(np.abs(out.values - ref)) < 1e-9


def test_hand_computed_window():
    """fast=3, slow=5: A_t sums the last fast-1=2 closes, B_t the last
    slow-1=4 closes, bar t included. First valid bar is index 3 (B_t needs
    4 observations)."""
    close = Series([10.0, 11.0, 12.0, 13.0, 14.0, 20.0])
    out = macp2_10_30(close, fast=3, slow=5)
    assert out.iloc[:3].isna().all()
    a_t, b_t = 12.0 + 13.0, 10.0 + 11.0 + 12.0 + 13.0
    p_t = (3 * b_t - 5 * a_t) / (5 - 3)
    assert out.iloc[3] == pytest.approx(p_t / 13.0 - 1, abs=1e-9)
    a_t, b_t = 14.0 + 20.0, 12.0 + 13.0 + 14.0 + 20.0
    p_t = (3 * b_t - 5 * a_t) / (5 - 3)
    assert out.iloc[5] == pytest.approx(p_t / 20.0 - 1, abs=1e-9)


def test_requires_fast_less_than_slow():
    close = _walk(50)
    assert macp2_10_30(close, fast=30, slow=10) is None
    assert macp2_10_30(close, fast=10, slow=10) is None


def test_nan_until_slow_minus_one_closes():
    close = _walk(60, seed=1)
    out = macp2_10_30(close, fast=10, slow=30)
    assert out.iloc[:28].isna().all()
    assert out.iloc[28:].notna().all()


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.trend.macp2_10_30")

OFFSETS = range(40, 550, 35)  # 15 offsets


def _reach(fn):
    """Largest number of bars before a cut whose output moves when only
    bars >= cut change."""
    close = _walk()
    base = fn(close)
    other = _walk(seed=99)
    worst = 0
    for cut in OFFSETS:
        pert = close.copy()
        pert.iloc[cut:] = other.iloc[cut:].values
        moved = fn(pert)
        head_b, head_m = base.iloc[:cut], moved.iloc[:cut]
        diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
        if diff.any():
            worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _load_mutant(old, new, tag):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType(f"_macp2_10_30_mutant_{tag}")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANTS = {
    "a_t": ("a_t = close.rolling(fast - 1).sum()",
            "a_t = close.rolling(fast - 1).sum().shift(-1)"),
    "b_t": ("b_t = close.rolling(slow - 1).sum()",
            "b_t = close.rolling(slow - 1).sum().shift(-1)"),
}


def test_real_module_never_reads_the_future():
    assert _reach(macp2_10_30) == 0


@pytest.mark.parametrize("tag", sorted(MUTANTS))
def test_mutant_is_caught(tag):
    mod = _load_mutant(*MUTANTS[tag], tag)
    close = _walk()
    assert not mod.macp2_10_30(close).equals(macp2_10_30(close))  # live
    assert _reach(mod.macp2_10_30) > 0                            # caught


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _walk()
    base, scaled = macp2_10_30(close), macp2_10_30(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _walk()
    base, scaled = macp2_10_30(close), macp2_10_30(close * k)
    assert (base.isna() == scaled.isna()).all()
    np.testing.assert_allclose(base.dropna(), scaled.dropna(), rtol=1e-9, atol=0)


def test_fires_but_is_not_constant():
    out = macp2_10_30(_walk())
    fires = out.notna().sum()
    assert 0 < fires < len(out)
    assert out.dropna().nunique() > 1


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _walk(80)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "macp2_10_30" in ta.Category["trend"]
    out = df.ta.macp2_10_30()
    assert out.name == "MACP2_10_30"
    pd.testing.assert_series_equal(out, macp2_10_30(close))
    assert df.ta.macp2_10_30(fast=5, slow=20).name == "MACP2_5_20"
