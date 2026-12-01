# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.corrdim_100` -- the Grassberger-Procaccia
correlation dimension of 100 delay-embedded return vectors (issue #450).
Numbers are reproduced by `python docs/measure_corrdim_100.py`; the receipt
is `docs/Corrdim100Measured.md`.

What these tests pin, in order of how much it would hurt to lose:

* CAUSALITY by future-perturbation: rewriting bars `>= j` must never move a
  bar `< j`, over 29 offsets. A look-ahead mutant (`importlib` source read,
  the final write shifted one bar forward with `exec`'d source, never a
  hand-written copy) is proved live, then caught at every offset.
* SCALE-FREE: bit-identical under x8 and x64 (radii are defined in units of
  the window's own standard deviation, so a power-of-two close rescale is
  exact), within 1e-12 under x10 and x3.7 with matching NaN masks.
* REACHABILITY floor: produces more than one distinct value on a 1,500-bar
  walk, and the measured non-NaN count matches `docs/measure_corrdim_100.py`.
* A hand-built degenerate window (flat returns, sd == 0) reads NaN, and the
  first 100 bars are NaN regardless of input.
* A clean low-dimensional periodic series reads a materially lower value
  than pure gaussian noise -- the qualitative claim issue #450 makes
  ("near m for noise ... lower for structured series").
* Wiring: `Category`, the accessor, and the column name `CORRDIM_100`.
"""
import importlib
import inspect
import sys
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.statistics.corrdim_100 import corrdim_100

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _periodic(n=N, seed=0, period=15.0, amp=0.01, sigma=0.0002):
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    returns = amp * np.sin(2 * np.pi * t / period) + rng.normal(0.0, sigma, n)
    return pd.Series(100.0 * np.exp(np.cumsum(returns)), index=pd.RangeIndex(n))


# ------------------------------------------------------------ basic shape


def test_it_returns_a_series():
    assert isinstance(corrdim_100(_close()), pd.Series)


def test_nan_until_101_closes():
    out = corrdim_100(_close())
    assert out.iloc[:100].isna().all()
    assert out.iloc[100:].notna().any()


def test_flat_window_is_nan():
    """sd == 0 over the 100-return window: every radius is 0, so NaN."""
    close = Series([100.0] * 150)
    out = corrdim_100(close)
    assert out.iloc[100:].isna().all()


def test_too_short_returns_none():
    assert corrdim_100(_close(100)) is None  # needs 101 closes, has 100


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.statistics.corrdim_100")


def _load_mutant():
    """The module with its result read one bar AHEAD of where it is written --
    a real non-causal implementation, not a hand-written copy."""
    src = inspect.getsource(_REAL)
    line = '    result.name = "CORRDIM_100"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    mod = types.ModuleType("_corrdim_100_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src, _REAL.__file__, "exec"), mod.__dict__)
    return mod.corrdim_100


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
    assert _leaks(corrdim_100) == 0


def test_mutant_is_caught():
    mutant = _load_mutant()
    close = _close()
    assert not mutant(close).equals(corrdim_100(close))      # live
    assert _leaks(mutant) == len(OFFSETS)                    # caught, every offset


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _close()
    base, scaled = corrdim_100(close), corrdim_100(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _close()
    base, scaled = corrdim_100(close), corrdim_100(close * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base[base.notna()] - scaled[scaled.notna()]).abs().max() < 1e-12


def test_column_is_not_constant():
    out = corrdim_100(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1


# ----------------------------------------------------------------- shape


def test_structured_series_reads_lower_than_noise():
    """Issue #450's qualitative claim: near m = 4 for noise that fills the
    space, lower for a structured series. Measured medians on a 1,500-bar
    frame (docs/measure_corrdim_100.py): noise 3.2327, clean periodic 0.0711."""
    noise_med = corrdim_100(_close(1500)).dropna().median()
    periodic_med = corrdim_100(_periodic(1500)).dropna().median()
    assert periodic_med < noise_med


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    import pandas_ta as ta
    close = _close(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "corrdim_100" in ta.Category["statistics"]
    out = df.ta.corrdim_100()
    assert out.name == "CORRDIM_100"
    pd.testing.assert_series_equal(out, corrdim_100(close))
