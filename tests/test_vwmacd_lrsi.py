# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.momentum.vwmacd` and `pandas_ta.momentum.lrsi` (#429).

vwmacd -- Buff Dormeier's Volume-Weighted MACD (TASC February 2001), from secondary
sources (LuxAlgo, Optuma): `VWMA(fast) - VWMA(slow)`, signal a plain `EMA(signal)` of
that line, histogram their difference. Before #429 the signal was a VWMA; the MACD
line itself is unchanged.

lrsi -- John Ehlers' Laguerre RSI (Cybernetic Analysis for Stocks and Futures, 2004),
checked against backtrader's LaguerreRSI. #429 changed only its docstring; these tests
pin that its values follow the published recursion, with the module's three stated
differences (0-100 scale, L seeded with the first close, CU + CD = 0 gives 0).

What is pinned: correctness against independent recompositions (vwmacd: pandas sums and
a hand-written EMA recursion; lrsi: a scalar transcription of backtrader's `next()`),
causality by future-perturbation, NaN gaps, and the column names. Not pinned: scale-free
(the vwmacd line and signal are price-scaled, PX) and a mutant test -- both modules are
grandfathered in Gate E, and the vwmacd line's STRUCK verdict predates #429.
"""
import numpy as np
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.momentum.lrsi import lrsi
from pandas_ta.momentum.vwmacd import vwmacd


def _cv(n=500, seed=5):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.015, n)))
    return Series(c), Series(rng.lognormal(10.0, 0.6, n))


def _ema_seeded(x, n):
    """EMA(n) seeded with the SMA of the first n defined values, alpha = 2/(n+1)."""
    x = np.asarray(x, float)
    out = np.full(len(x), np.nan)
    f = int(np.argmax(~np.isnan(x)))
    out[f + n - 1] = x[f:f + n].mean()
    a = 2.0 / (n + 1)
    for i in range(f + n, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


@pytest.mark.parametrize("fast,slow,signal", [(12, 26, 9), (5, 20, 4)])
def test_vwmacd_matches_vwma_difference_and_ema_signal(fast, slow, signal):
    c, v = _cv()
    out = vwmacd(c, v, fast=fast, slow=slow, signal=signal)
    p = f"_{fast}_{slow}_{signal}"
    vw = lambda n: (c * v).rolling(n).sum() / v.rolling(n).sum()
    line = vw(fast) - vw(slow)
    sig = _ema_seeded(line, signal)
    np.testing.assert_allclose(out[f"VWMACD{p}"].values, line.values, rtol=1e-9, equal_nan=True)
    np.testing.assert_allclose(out[f"VWMACDs{p}"].values, sig, rtol=1e-9, atol=1e-12, equal_nan=True)
    np.testing.assert_allclose(out[f"VWMACDh{p}"].values, line.values - sig, rtol=1e-9, atol=1e-12, equal_nan=True)
    assert out[f"VWMACDs{p}"].notna().sum() == len(c) - (slow - 1) - (signal - 1)


def _lrsi_reference(close, gamma):
    """backtrader's LaguerreRSI.next(), seeded with the first close, scaled by 100."""
    c = [float(x) for x in close]
    l0 = l1 = l2 = l3 = c[0]
    out = [0.0]  # bar 0: every stage equals the close, CU + CD = 0 -> 0
    for x in c[1:]:
        l0_1, l1_1, l2_1 = l0, l1, l2
        l0 = (1.0 - gamma) * x + gamma * l0_1
        l1 = -gamma * l0 + l0_1 + gamma * l1_1
        l2 = -gamma * l1 + l1_1 + gamma * l2_1
        l3 = -gamma * l2 + l2_1 + gamma * l3
        cu = cd = 0.0
        for a, b in ((l0, l1), (l1, l2), (l2, l3)):
            if a >= b:
                cu += a - b
            else:
                cd += b - a
        den = cu + cd
        out.append(0.0 if not den else 100.0 * cu / den)
    return np.array(out)


@pytest.mark.parametrize("gamma", [0.5, 0.2, 0.8])
def test_lrsi_follows_the_laguerre_recursion(gamma):
    c, _ = _cv()
    out = lrsi(c, gamma=gamma)
    np.testing.assert_allclose(out.values, _lrsi_reference(c, gamma), rtol=1e-12, atol=1e-12)
    assert out.name == "LRSI_14"


def test_vwmacd_signal_is_nan_wherever_the_line_is():
    c, v = _cv()
    v.iloc[300] = np.nan
    out = vwmacd(c, v)
    line, sig = out["VWMACD_12_26_9"], out["VWMACDs_12_26_9"]
    assert line.iloc[300:326].isna().all()
    assert sig[line.isna()].isna().all()
    assert out["VWMACDh_12_26_9"][line.isna()].isna().all()
    assert sig.iloc[-1] == sig.iloc[-1]


def _leaks(fn, n=500):
    c, v = _cv(n)
    base = fn(c, v)
    oc, ov = _cv(n, seed=99)
    hits = 0
    for j in range(60, n - 20, 50):
        pc, pv = c.copy(), v.copy()
        pc.iloc[j:], pv.iloc[j:] = oc.iloc[j:].values, ov.iloc[j:].values
        a, b = base.iloc[:j], fn(pc, pv).iloc[:j]
        if not a.equals(b):
            hits += 1
    return hits


def test_neither_reads_the_future():
    assert _leaks(lambda c, v: vwmacd(c, v)) == 0
    assert _leaks(lambda c, v: lrsi(c)) == 0


def test_accessors():
    c, v = _cv(200)
    df = DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": v})
    assert df.ta.vwmacd().equals(vwmacd(c, v))
    assert df.ta.lrsi().equals(lrsi(c))
