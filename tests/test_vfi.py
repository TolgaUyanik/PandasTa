# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.vfi` -- Markos Katsanos' Volume Flow Indicator,
"Using Money Flow To Stay With The Trend", TASC June 2004 (#429). The article's
MetaStock code, as reprinted on the MetaStock forum:

    INTER:=Log(Typical())-Log(Ref(Typical(),-1));
    VINTER:=Stdev(INTER,30);
    CUTOFF:=COEF*VINTER*C;
    VAVE:=Ref(Mov(V,PERIOD,S),-1);
    VMAX:=VAVE*VCOEF;
    VC:=If(V<vmax,V,VMAX);
    MF:=Typical()-Ref(Typical(),-1);
    VFI:=Sum(If(MF>CUTOFF,+VC,If(MF<-CUTOFF,-VC,0)),PERIOD)/VAVE;
    Mov(VFI,3,E);

Before #429 the module cut on `|dP| > 0.2 * close` (almost never true) and divided by
`non_zero_range(x, x)` (epsilon), so `VFI_130` was constant 0. Measurements are in
`docs/FormulaResourceMeasured.md`.

What these tests pin, in order of how much it would hurt to lose them:

* CORRECTNESS against a scalar, bar-by-bar transcription of the MetaStock lines
  above (its own loops, not the module's pandas calls), at two parameter sets.
* NOT CONSTANT: the #429 defect. The column takes many distinct values and both signs.
* CAUSALITY by future-perturbation, plus a mutant (the one-bar lag on VAVE turned
  into a one-bar lead, `exec`'d from the module source) proved live and then caught.
* SCALE-FREE: bit-identical under x8/x64 price and volume scaling, within tolerance
  under x10/x3.7, with `0 < fires < n`.
* Wiring: the accessor reads high/low/close/volume; column `VFI_130`.
"""
import importlib
import math
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.volume.vfi import vfi


def _hlcv(n=700, seed=7, sigma=0.015):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    h = c * (1.0 + np.abs(rng.normal(0, 0.006, n)))
    l = c * (1.0 - np.abs(rng.normal(0, 0.006, n)))
    v = rng.lognormal(10.0, 0.6, n)
    return Series(h), Series(l), Series(c), Series(v)


def _reference(h, l, c, v, length, coef, vcoef):
    """The MetaStock lines, one bar at a time, in plain Python floats."""
    h, l, c, v = (list(map(float, x)) for x in (h, l, c, v))
    n = len(c)
    typ = [(h[i] + l[i] + c[i]) / 3.0 for i in range(n)]
    inter = [math.nan] + [math.log(typ[i]) - math.log(typ[i - 1]) for i in range(1, n)]
    vcp = [math.nan] * n
    vave = [math.nan] * n
    for i in range(n):
        if i >= length:  # Ref(Mov(V,PERIOD,S),-1): the mean of v[i-length .. i-1]
            vave[i] = sum(v[i - length:i]) / length
        if i < 30 or math.isnan(vave[i]):
            continue
        w = inter[i - 29:i + 1]  # Stdev(INTER,30), population
        mu = sum(w) / 30.0
        sd = math.sqrt(sum((x - mu) ** 2 for x in w) / 30.0)
        cutoff = coef * sd * c[i]
        vmax = vave[i] * vcoef
        vc = v[i] if v[i] < vmax else vmax
        mf = typ[i] - typ[i - 1]
        vcp[i] = vc if mf > cutoff else (-vc if mf < -cutoff else 0.0)
    raw = [math.nan] * n
    for i in range(n):
        win = vcp[i - length + 1:i + 1] if i >= length - 1 else []
        if len(win) == length and not any(math.isnan(x) for x in win):
            raw[i] = sum(win) / vave[i]
    # Mov(VFI,3,E): EMA(3), seeded with the SMA of the first 3 defined values
    out = [math.nan] * n
    first = next(i for i in range(n) if not math.isnan(raw[i]))
    alpha = 2.0 / 4.0
    out[first + 2] = sum(raw[first:first + 3]) / 3.0
    for i in range(first + 3, n):
        out[i] = alpha * raw[i] + (1 - alpha) * out[i - 1]
    return Series(out)


# ------------------------------------------------------------ correctness


@pytest.mark.parametrize("length,coef,vcoef", [(130, 0.2, 2.5), (40, 0.1, 1.5)])
def test_matches_the_metastock_code_bar_by_bar(length, coef, vcoef):
    h, l, c, v = _hlcv()
    out = vfi(h, l, c, v, length=length, coef=coef, vcoef=vcoef)
    exp = _reference(h, l, c, v, length, coef, vcoef)
    assert (out.isna() == exp.isna()).all()
    m = out.notna()
    assert m.sum() > 300
    np.testing.assert_allclose(out[m].values, exp[m].values, rtol=1e-9, atol=1e-9)


def test_is_not_constant_and_takes_both_signs():
    h, l, c, v = _hlcv()
    out = vfi(h, l, c, v).dropna()
    assert out.nunique() > 100
    assert (out > 0).any() and (out < 0).any()


def test_zero_average_volume_gives_nan_not_inf():
    h, l, c, v = _hlcv(n=300)
    v.iloc[:] = 0.0
    out = vfi(h, l, c, v, length=40)
    assert not np.isinf(out).any()
    assert out.isna().all()


def test_a_nan_volume_bar_is_not_counted_and_not_carried():
    # One missing volume bar: VC must not become VMAX (NaN < VMAX is False), and the
    # EMA must not print its last value through the bars whose raw VFI is NaN.
    h, l, c, v = _hlcv()
    v.iloc[300] = np.nan
    out = vfi(h, l, c, v, length=40)
    assert out.iloc[300:341].isna().all()  # bar 300 in SUM(.,40) to 339, in VAVE to 340
    assert out.iloc[299] == out.iloc[299] and out.iloc[-1] == out.iloc[-1]


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.volume.vfi")
OFFSETS = range(200, 680, 40)


def _leaks(fn):
    h, l, c, v = _hlcv()
    base = fn(h, l, c, v)
    oh, ol, oc, ov = _hlcv(seed=99)
    hits = 0
    for j in OFFSETS:
        ph, pl, pc, pv = h.copy(), l.copy(), c.copy(), v.copy()
        ph.iloc[j:], pl.iloc[j:] = oh.iloc[j:].values, ol.iloc[j:].values
        pc.iloc[j:], pv.iloc[j:] = oc.iloc[j:].values, ov.iloc[j:].values
        a, b = base.iloc[:j], fn(ph, pl, pc, pv).iloc[:j]
        if not (a.isna() == b.isna()).all() or (a[a.notna()] != b[a.notna()]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(vfi) == 0


def test_lead_mutant_is_caught():
    src = open(_REAL.__file__, encoding="utf-8").read()
    old = "vave = volume.rolling(length, min_periods=length).mean().shift(1)"
    assert src.count(old) == 1
    mod = types.ModuleType("vfi_mutant")
    exec(compile(src.replace(old, old.replace("shift(1)", "shift(-1)")), "vfi_mutant", "exec"), mod.__dict__)
    h, l, c, v = _hlcv()
    assert not mod.vfi(h, l, c, v).equals(vfi(h, l, c, v))  # live
    # caught at most offsets, not all: a lead hides when the perturbed bar does not change a sign or cap decision (measured: 10 of 12 offsets)
    assert _leaks(mod.vfi) > len(OFFSETS) // 2


# ------------------------------------------------------------- scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_bit_identical_under_power_of_two_scaling(k):
    h, l, c, v = _hlcv()
    base = vfi(h, l, c, v)
    assert base.equals(vfi(h * k, l * k, c * k, v))
    assert base.equals(vfi(h, l, c, v * k))


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_invariant_under_other_scaling(k):
    h, l, c, v = _hlcv()
    base = vfi(h, l, c, v)
    for out in (vfi(h * k, l * k, c * k, v), vfi(h, l, c, v * k)):
        assert (out.isna() == base.isna()).all()
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=1e-9)
    fires = base.notna().sum()
    assert 0 < fires < len(base)


# ----------------------------------------------------------------- wiring


def test_accessor_and_name():
    h, l, c, v = _hlcv(n=300)
    df = DataFrame({"open": c, "high": h, "low": l, "close": c, "volume": v})
    out = df.ta.vfi(length=40)
    assert out.name == "VFI_40"
    assert out.equals(vfi(h, l, c, v, length=40))
    assert vfi(h, l, c, v).name == "VFI_130"
    assert "vfi" in ta.Category["volume"]
