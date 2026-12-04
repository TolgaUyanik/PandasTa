# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.performance.maxk` -- the mean of the k largest one-bar
returns over a rolling window, Bali, Cakici and Whitelaw (2011)'s MAX(k)
variant of the MAX lottery measure (`max_return` ships MAX(1)). PandasTa
issue #470. Measurements and the open gates are in `docs/MaxkMeasured.md`.

What these tests pin, in order of how much it would hurt to lose them:

* CORRECTNESS against the source definition: sort the length-21 window of
  one-bar simple returns descending, average the first k. A pure-Python
  reference loop matches the module to float rounding at k in {1, 5, 21}.
  `k=1` reproduces `max_return` EXACTLY (the issue's own test oracle) and
  `k=length` equals the plain rolling mean return.
* CAUSALITY by future-perturbation, same harness as `test_max_return.py`:
  rewrite closes from `j` onward, demand bars `[0:j]` unmoved, over 31
  offsets. Two one-bar look-ahead mutants (`importlib` source read, `exec`'d
  in memory) are each proved live, then caught at 31 of 31.
* SCALE-FREE: close x8/x64 bit-identical, x10/x3.7 within tolerance, NaN
  masks matching in all four. Not constant.
* EDGES: a NaN, zero or negative close blanks the two returns touching it and
  every window holding either; the 21-bar warm-up (22 closes needed); `k`
  outside `[1, length]` raises `ValueError`; `offset`, `fillna`.
* Wiring: `Category`, the accessor forwards `k`, the column name `MAXK_21_5`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.performance.maxk import maxk
from pandas_ta.performance.max_return import max_return


def _walk(n=1200, seed=11):
    """Tick-rounded geometric random walk around 100 (same fixture as max_return)."""
    rng = np.random.default_rng(seed)
    return Series(np.round(100 * np.exp(np.cumsum(rng.normal(0, 0.015, n))), 2))


def _reference(close, length, k):
    """MAX(k) by definition: mean of the k largest one-bar returns in the window."""
    c = [float(x) for x in close]
    out = np.full(len(c), np.nan)
    for t in range(length, len(c)):
        rets = [(c[i] - c[i - 1]) / c[i - 1] for i in range(t - length + 1, t + 1)]
        rets.sort(reverse=True)
        out[t] = sum(rets[:k]) / k
    return out


# ------------------------------------------------------------ correctness


def test_hand_computed():
    # returns: 110/100-1=.1, 99/110-1=-.1(dot9...), 99/99-1=0, 108.9/99-1=.1
    # length 3, k 2: bar 3 window [.1,-.1,0] sorted desc [.1,0,-.1] top2 mean=.05
    #                bar 4 window [-.1,0,.1] sorted desc [.1,0,-.1] top2 mean=.05
    out = maxk(Series([100.0, 110.0, 99.0, 99.0, 108.9]), length=3, k=2)
    assert out.isna().tolist() == [True] * 3 + [False] * 2
    np.testing.assert_allclose(out.values[3:], [0.05, 0.05], rtol=1e-12)


@pytest.mark.parametrize("length,k", [(21, 5), (21, 1), (21, 21), (5, 3)])
def test_matches_the_source_definition(length, k):
    close = _walk(400)
    out = maxk(close, length=length, k=k)
    ref = _reference(close, length, k)
    assert (np.isnan(ref) == out.isna().values).all()
    np.testing.assert_allclose(out.values[length:], ref[length:], rtol=0, atol=1e-13)


def test_k_equals_1_reproduces_max_return_exactly():
    """The issue's own test oracle: MAXK_21_1 == MAXRET_21 on any input."""
    close = _walk()
    pd.testing.assert_series_equal(
        maxk(close, length=21, k=1), max_return(close, length=21), check_names=False)
    # a second length, to rule out a length=21-only coincidence
    pd.testing.assert_series_equal(
        maxk(close, length=5, k=1), max_return(close, length=5), check_names=False)


def test_k_equals_length_is_the_window_mean_return():
    close = _walk()
    out = maxk(close, length=21, k=21)
    ref = close.pct_change().rolling(21, min_periods=21).mean()
    pd.testing.assert_series_equal(out, ref, check_names=False)


def test_invalid_k_raises():
    close = _walk(100)
    for bad_k in (0, -1, 22, 100):
        with pytest.raises(ValueError):
            maxk(close, length=21, k=bad_k)


def test_missing_or_non_positive_closes_blank_their_windows():
    close = _walk()
    for bad in (np.nan, 0.0, -1.0):
        c = close.copy()
        c[500] = bad
        out = maxk(c)
        # returns 500 and 501 are missing; every window holding either is NaN
        assert out[500:522].isna().all() and out[522:].notna().all()
        assert int(out.isna().sum()) == 21 + 22
        assert np.isinf(out.values).sum() == 0


def test_edge_cases():
    close = _walk()
    base = maxk(close)
    assert int(base.isna().sum()) == 21
    assert maxk(close, length=5.9).name == "MAXK_5_5"
    pd.testing.assert_series_equal(maxk(close, offset=1), base.shift(1))
    assert maxk(close, fillna=0).isna().sum() == 0
    assert maxk(close.iloc[:21]) is None  # needs length + 1 closes
    assert int(maxk(close.iloc[:22]).notna().sum()) == 1


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.performance.maxk")


def _load_mutant(old, new, tag):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType(f"_maxk_mutant_{tag}")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANTS = {
    # the return series read one bar ahead: bar T sees r_{T+1}
    "returns": ("ret = np.concatenate(([np.nan], c[1:] / c[:-1] - 1.0))",
                "ret = np.concatenate((c[1:] / c[:-1] - 1.0, [np.nan]))"),
    # the output written one bar early: bar T reports the window ending at T+1
    "write": ("maxk_ = Series(values, index=close.index)",
              "maxk_ = Series(values, index=close.index).shift(-1)"),
}

OFFSETS = range(110, 1150, 34)  # 31 offsets


def _moved(a, b):
    if not (a.isna() == b.isna()).all():
        return True
    m = a.notna()
    return bool((a[m] != b[m]).any())


def _leaks(fn):
    """Count offsets `j` at which rewriting closes >= j moves any bar < j."""
    close = _walk()
    base = fn(close)
    other = _walk(seed=99)
    hits = 0
    for j in OFFSETS:
        for future in (other.iloc[j:].values, close.iloc[j:].values * 1000.0):
            pc = close.copy()
            pc.iloc[j:] = future
            if _moved(base.iloc[:j], fn(pc).iloc[:j]):
                hits += 1
                break
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(maxk) == 0


@pytest.mark.parametrize("tag", sorted(MUTANTS))
def test_mutant_is_caught(tag):
    mod = _load_mutant(*MUTANTS[tag], tag)
    close = _walk()
    assert not mod.maxk(close).equals(maxk(close))
    assert _leaks(mod.maxk) == len(OFFSETS)


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_price_scale_is_bit_identical(k):
    close = _walk()
    base, scaled = maxk(close), maxk(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_price_scale_within_tolerance(k):
    close = _walk()
    base, scaled = maxk(close), maxk(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (scaled[m] - base[m]).abs().max() <= 1e-14


def test_column_is_not_constant():
    out = maxk(_walk())
    m = out.notna()
    assert int(m.sum()) == 1179
    assert out[m].nunique() > 1


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _walk(300)
    df = DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0})
    assert "maxk" in ta.Category["performance"]
    out = df.ta.maxk()
    assert out.name == "MAXK_21_5"
    pd.testing.assert_series_equal(out, maxk(close))
    assert df.ta.maxk(length=5, k=3).name == "MAXK_5_3"


def test_accessor_forwards_k_under_its_own_name():
    """A keyword landing silently in **kwargs (the `supertrend` failure mode)
    would make `k` a no-op; a non-default `k` must change the column name."""
    close = _walk(300)
    df = DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0})
    default = df.ta.maxk()
    custom = df.ta.maxk(k=3)
    assert custom.name == "MAXK_21_3"
    assert not custom.equals(default)
