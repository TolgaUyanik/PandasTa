# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.adnorm_100` -- the Anderson-Darling (1952)
normality statistic of a trailing window of log returns, with the
small-sample factor `1 + 4/N - 25/N^2` feets prints and cesium's routine
applies. Measurements are in docs/AdnormMeasured.md.

What these pin, in order of how much it would hurt to lose:

* CORRECTNESS. `scipy.stats.anderson(window, dist="norm").statistic`
  computes the SAME weighted-log-CDF sum and small-sample factor internally
  (`scipy/stats/_morestats.py`) -- this was re-derived by index algebra from
  the issue's own formula, not read from scipy's source, and is checked
  against every window of a walk. `scipy` is a dev-only dependency here
  (setup.py `extras_require["dev"]`), so that test skips where it is
  absent; an independent per-window Python loop -- `math.erf` and a plain
  sort, no module code, no scipy -- runs unconditionally and is the one
  oracle this module's shipped correctness rests on in CI. Plus one
  hand-built four-point window.
* CAUSALITY by future-perturbation over 16 offsets, and a mutant (the write
  index moved one bar earlier -- `importlib`-free source read, `exec`'d in
  memory) proved live and caught at every offset.
* SCALE-FREE: `ln((c*k)/(p*k))` is bit-identical to `ln(c/p)` under a
  power-of-two `k` (an exact float multiply), so x8/x64 is bit-identical;
  x10/x3.7 within tolerance, NaN masks matching.
* Edge cases: NaN until `length` bars; a flat window (sd = 0) is NaN, not 0
  or -3-like garbage; a bad close (NaN/zero/negative) blanks exactly the
  `length + 1` windows touching either of its two adjacent returns.
* Non-negativity (up to the clip boundary's own float rounding) and wiring
  (`Category`, the accessor, `ADNORM_100`).
"""
import importlib
import math
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.statistics.adnorm_100 import adnorm_100

_REAL_MODULE = importlib.import_module("pandas_ta.statistics.adnorm_100")

N = 600


def _walk(n=N, seed=0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _loop(close, length=100):
    """Independent per-window Python loop, written from the issue's formula
    directly -- no module code, no scipy. `math.erf` gives the normal CDF."""
    c = close.to_numpy(dtype=float)
    r = np.log(c[1:] / c[:-1])
    n = r.size
    weights = [2 * i + 1 for i in range(length)]
    out = np.full(c.size, np.nan)
    for t in range(length, c.size):
        window = r[t - length:t]
        if np.isnan(window).any():
            continue
        mean = window.mean()
        sd = window.std(ddof=1)
        if sd == 0:
            continue
        z = sorted((window - mean) / sd)
        phi = [min(max(0.5 * (1.0 + math.erf(v / math.sqrt(2.0))), 1e-12), 1 - 1e-12)
               for v in z]
        s = sum(w * math.log(p) + (2 * (length - i) - 1) * math.log(1 - p)
                for i, (w, p) in enumerate(zip(weights, phi)))
        out[t] = (1 + 4 / length - 25 / length ** 2) * (-length - s / length)
    return out


def _mutant():
    """The module with the window-to-bar write index moved one bar earlier:
    a real non-causal implementation (window k's result lands on bar T - 1
    instead of T, so bar T - 1 would read a value that depends on close T)."""
    src = open(_REAL_MODULE.__file__, encoding="utf-8").read()
    old, new = "lo = N + start", "lo = N - 1 + start"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_adnorm_100_mutant")
    mod.__file__ = _REAL_MODULE.__file__
    exec(compile(src.replace(old, new), _REAL_MODULE.__file__, "exec"), mod.__dict__)
    return mod.adnorm_100


# ------------------------------------------------------------ correctness


def test_it_returns_a_series():
    assert isinstance(adnorm_100(_walk()), pd.Series)


@pytest.mark.parametrize("length", [20, 100])
def test_matches_scipy_stats_anderson(length):
    """`scipy.stats.anderson(x, dist="norm").statistic` returns the RAW
    `-N - sum(...)` with no small-sample factor -- that scipy version
    divides the CRITICAL VALUES by it instead of multiplying the statistic
    (read from `inspect.getsource(scipy.stats.anderson)`: `critical =
    around(_Avals_norm / (1.0 + 4.0/N - 25.0/N/N), 3)`, and `A2` itself is
    returned unscaled). feets and this issue multiply the STATISTIC by that
    factor instead, so the oracle comparison applies it here."""
    stats = pytest.importorskip("scipy.stats")
    close = _walk(500, seed=1)
    out = adnorm_100(close, length=length).to_numpy()
    c = close.to_numpy()
    r = np.log(c[1:] / c[:-1])
    small_sample = 1.0 + 4.0 / length - 25.0 / length ** 2
    for t in range(length, c.size):
        window = r[t - length:t]
        ref = stats.anderson(window, dist="norm").statistic * small_sample
        assert abs(out[t] - ref) < 1e-9, t


def test_matches_an_independent_loop():
    close = _walk(400, seed=2)
    out = adnorm_100(close).to_numpy()
    ref = _loop(close)
    assert np.isnan(out[:100]).all()
    np.testing.assert_allclose(out[100:], ref[100:], rtol=1e-9, atol=1e-9)


def test_hand_built_four_point_window():
    """Four raw log returns, standardised and the Anderson-Darling sum
    computed here by the issue's own formula line by line -- independent of
    both the module and `_loop`."""
    raw = [-1.5, -0.5, 0.3, 1.9]
    close = Series(100.0 * np.exp(np.cumsum([0.0] + raw)))
    out = adnorm_100(close, length=4).dropna()
    assert len(out) == 1
    mean = sum(raw) / 4
    sd = math.sqrt(sum((v - mean) ** 2 for v in raw) / 3)  # ddof=1
    z = sorted((v - mean) / sd for v in raw)
    phi = [0.5 * (1 + math.erf(v / math.sqrt(2.0))) for v in z]
    s = sum((2 * i + 1) * math.log(phi[i]) + (2 * (4 - i) - 1) * math.log(1 - phi[i])
            for i in range(4))
    expected = (1 + 4 / 4 - 25 / 16) * (-4 - s / 4)
    assert out.iloc[0] == pytest.approx(expected, abs=1e-9)


# -------------------------------------------------------------- causality


OFFSETS = range(130, 600, 30)  # 16 offsets


def _leaks(fn):
    close = _walk(seed=11)
    other = _walk(seed=99)
    base = fn(close)
    hits = 0
    for j in OFFSETS:
        p = close.copy()
        p.iloc[j:] = other.iloc[j:].to_numpy() * (close.iloc[j - 1] / other.iloc[j - 1])
        out = fn(p)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all() or (a[a.notna()] != b[a.notna()]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(adnorm_100) == 0


def test_mutant_is_caught():
    mutant = _mutant()
    close = _walk(seed=11)
    assert not mutant(close).equals(adnorm_100(close))  # live
    assert _leaks(mutant) == len(OFFSETS)


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_price_scale_is_bit_identical(k):
    close = _walk(seed=4)
    assert _same(adnorm_100(close * k), adnorm_100(close))


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_price_scale_within_tolerance(k):
    close = _walk(seed=4)
    base, scaled = adnorm_100(close), adnorm_100(close * k)
    assert base.isna().equals(scaled.isna())
    np.testing.assert_allclose(scaled.dropna(), base.dropna(), rtol=1e-9, atol=1e-9)


def test_fires_and_is_not_constant():
    out = adnorm_100(_walk())
    assert 0 < out.notna().sum() < len(out)
    assert out.dropna().nunique() > 1


# ------------------------------------------------------------- edge cases


def test_nan_on_the_warmup():
    out = adnorm_100(_walk(150))
    assert out.iloc[:100].isna().all()
    assert out.iloc[100:].notna().any()


def test_flat_window_is_nan_not_zero():
    """A constant close: every log return is exactly 0.0, so sd is exactly
    0 (bit-exact, not merely small) and z is undefined."""
    close = Series([100.0] * 150)
    assert adnorm_100(close).isna().all()


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_blanks_exactly_its_windows(bad):
    close = _walk(300, seed=1)
    base = adnorm_100(close)
    c2 = close.copy()
    c2.iloc[150] = bad
    out = adnorm_100(c2)
    assert out.iloc[150:251].isna().all()  # length + 1 = 101 bars: 150..250
    pd.testing.assert_series_equal(out.drop(range(150, 251)), base.drop(range(150, 251)))


def test_non_negative_up_to_clip_rounding():
    out = adnorm_100(_walk(2000, seed=7)).dropna()
    assert (out >= -1e-9).all()


# -------------------------------------------------------------------- wiring


def test_wired_into_category_and_the_accessor():
    assert "adnorm_100" in ta.Category["statistics"]
    close = _walk(150)
    df = pd.DataFrame({"close": close})
    out = df.ta.adnorm_100()
    assert out.name == "ADNORM_100"
    assert out.equals(adnorm_100(close))
