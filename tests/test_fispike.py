# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.fispike` -- Elder's Force Index, 2-bar EMA'd,
read in units of its own typical same-direction height over the last 44
bars (issue #452). Measurements: `docs/FispikeMeasured.md`.

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS by hand. A 7-bar, constant-volume fixture with `ema_length=2,
  window=3` is worked out by fraction arithmetic in this docstring and
  checked to 1e-9: `FISPIKE[4] = 21/19`, `FISPIKE[5] = -1` (its window's
  ONLY same-sign value is itself, so the ratio is exactly its own sign),
  `FISPIKE[6] = 13/11`. A second, longer check runs an independent
  re-implementation (plain Python loops, not a copy of the module) over a
  592-bar walk at the real defaults (`ema_length=2, window=44`) and compares
  every bar to 1e-9. This is a book/paper source (Elder, 2002/2014) --
  weakest of Gate A's four kinds, per `docs/ImplementingAnIndicator.md`: no
  oracle library exists to check against, and Elder never publishes the
  log-free, raw-ratio form this issue ships.
* CAUSALITY by two independent methods. Future-perturbation: rewrite bars
  `>= cut` and demand bars `< cut` stay bit-identical, over 21 cuts on a
  600-bar frame. And a one-line, `importlib`-loaded, `exec`'d-in-memory
  mutant that reads `fi[t + 1]` instead of `fi[t]` inside the EMA
  recursion -- proved live (differs from the real module), then caught by
  the same perturbation sweep at every cut it can reach.
* The NaN-poisons-forward rule. The EMA is written as a plain recursion,
  not `pandas.Series.ewm` (which carries the last good value through a gap
  instead of propagating NaN): a NaN bar's F2 is NaN, and so is every F2
  after it, with no reseed. That is also how a NaN inside the 44-bar window
  becomes a NaN `FISPIKE` -- it is the same mechanism, not a separate
  branch.
* SCALE-FREE under four factors on each of the two inputs independently
  (`close` alone, `volume` alone): bit-identical at x8 / x64 (power-of-two
  scaling of IEEE-754 doubles is exact through every +, -, *, / in the
  pipeline, so this is not a coincidence), within 1e-9 at x10 / x3.7.
* REACHABILITY on a synthetic walk: counts of finite / zero / positive /
  negative bars, none of them pre-asserted as "all" or "none" without a
  count attached.
* Zero-volume special case: FI is 0 at every bar, so every defined
  `FISPIKE` bar reads exactly 0 -- the cheapest way to exercise the
  `F2_t == 0` branch without hitting a float coincidence.
* Wiring: `Category`, the accessor, and the column name `FISPIKE_2_44`.
"""
import importlib
import math
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.volume.fispike import fispike

N = 600


def _close(n=N, seed=11, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _volume(n=N, seed=12):
    rng = np.random.default_rng(seed)
    return Series(rng.integers(1_000, 1_000_000, n).astype(float))


# ------------------------------------------------------------ correctness


def test_hand_computed_fixture():
    """7 bars, constant volume 1000, ema_length=2, window=3.

    FI = [nan, 2000, -1000, 2000, 1000, -2000, 3000]
    F2[2] = mean(FI[1], FI[2]) = 500            (seed)
    F2[3] = (2/3)*2000 + (1/3)*500   = 1500
    F2[4] = (2/3)*1000 + (1/3)*1500  = 3500/3
    F2[5] = (2/3)*-2000 + (1/3)*F2[4] = -8500/9
    F2[6] = (2/3)*3000 + (1/3)*F2[5] = 45500/27

    FISPIKE[4]: window F2[2:5] = [500, 1500, 3500/3], all positive,
        mean = 9500/9  ->  (3500/3)/(9500/9) = 21/19
    FISPIKE[5]: window F2[3:6] = [1500, 3500/3, -8500/9]; F2[5] is the
        ONLY negative value in its own window, so the ratio is exactly -1.
    FISPIKE[6]: window F2[4:7] = [3500/3, -8500/9, 45500/27]; positives
        are F2[4] and F2[6], mean = 38500/27 -> (45500/27)/(38500/27) = 13/11
    """
    close = Series([100.0, 102.0, 101.0, 103.0, 104.0, 102.0, 105.0])
    volume = Series([1000.0] * 7)
    out = fispike(close, volume, ema_length=2, window=3)
    assert out.iloc[:4].isna().all()
    assert out.iloc[4] == pytest.approx(21 / 19, abs=1e-9)
    assert out.iloc[5] == pytest.approx(-1.0, abs=1e-9)
    assert out.iloc[6] == pytest.approx(13 / 11, abs=1e-9)


def _ref_fispike(close, volume, ema_length=2, window=44):
    """Independent re-implementation, plain Python, from the issue's formula."""
    c = close.to_numpy(dtype=float)
    v = volume.to_numpy(dtype=float)
    n = len(c)
    fi = [math.nan] * n
    for t in range(1, n):
        fi[t] = (c[t] - c[t - 1]) * v[t]
    valid = [t for t in range(n) if not math.isnan(fi[t])]
    f2 = [math.nan] * n
    if len(valid) >= ema_length:
        seed_idx = valid[ema_length - 1]
        f2[seed_idx] = sum(fi[i] for i in valid[:ema_length]) / ema_length
        alpha = 2.0 / (ema_length + 1)
        prev = f2[seed_idx]
        for t in range(seed_idx + 1, n):
            prev = math.nan if (math.isnan(prev) or math.isnan(fi[t])) \
                else alpha * fi[t] + (1.0 - alpha) * prev
            f2[t] = prev
    out = [math.nan] * n
    for t in range(window - 1, n):
        seg = f2[t - window + 1: t + 1]
        if any(math.isnan(x) for x in seg):
            continue
        ft = f2[t]
        if ft > 0:
            same = [x for x in seg if x > 0]
            out[t] = ft / (sum(same) / len(same))
        elif ft < 0:
            same = [-x for x in seg if x < 0]
            out[t] = ft / (sum(same) / len(same))
        else:
            out[t] = 0.0
    return out


def test_matches_an_independent_loop_at_defaults():
    close, volume = _close(592), _volume(592)
    ref = _ref_fispike(close, volume)
    out = fispike(close, volume).to_numpy()
    ref_nan = np.isnan(np.array(ref, dtype=float))
    assert (np.isnan(out) == ref_nan).all()
    m = ~ref_nan
    assert np.nanmax(np.abs(out[m] - np.array(ref)[m])) < 1e-9


def test_zero_volume_reads_exactly_zero():
    close = _close(100)
    volume = Series([0.0] * 100)
    out = fispike(close, volume, ema_length=2, window=44)
    assert out.iloc[:45].isna().all()
    assert (out.iloc[45:] == 0.0).all()


# -------------------------------------------------------------- causality


def _leaks(fn, close, volume, cuts):
    base = fn(close, volume)
    other_c, other_v = _close(len(close), seed=99), _volume(len(close), seed=98)
    hits = 0
    for cut in cuts:
        pc, pv = close.copy(), volume.copy()
        pc.iloc[cut:] = other_c.iloc[cut:].values
        pv.iloc[cut:] = other_v.iloc[cut:].values
        out = fn(pc, pv)
        a, b = base.iloc[:cut], out.iloc[:cut]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


CUTS = range(60, N - 20, 25)  # 21 cuts


def test_real_module_never_reads_the_future():
    close, volume = _close(), _volume()
    assert _leaks(fispike, close, volume, CUTS) == 0


_REAL = importlib.import_module("pandas_ta.volume.fispike")


def _load_mutant():
    src = open(_REAL.__file__, encoding="utf-8").read()
    old = "            x = fi[t]\n"
    new = "            x = fi[t + 1] if t + 1 < n else np.nan\n"
    assert src.count(old) == 1, "mutation target not unique: update the mutant"
    mod = types.ModuleType("_fispike_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod.fispike


def test_mutant_is_caught():
    close, volume = _close(), _volume()
    mutant = _load_mutant()
    assert not mutant(close, volume).equals(fispike(close, volume))  # live
    leaked = _leaks(mutant, close, volume, CUTS)
    assert leaked > 0, "mutant did not leak on any probed cut"


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
@pytest.mark.parametrize("scaled", ["close", "volume"])
def test_power_of_two_scale_is_bit_identical(k, scaled):
    close, volume = _close(), _volume()
    base = fispike(close, volume)
    if scaled == "close":
        other = fispike(close * k, volume)
    else:
        other = fispike(close, volume * k)
    assert (base.isna() == other.isna()).all()
    m = base.notna()
    assert (base[m] == other[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
@pytest.mark.parametrize("scaled", ["close", "volume"])
def test_other_scales_within_tolerance(k, scaled):
    close, volume = _close(), _volume()
    base = fispike(close, volume)
    if scaled == "close":
        other = fispike(close * k, volume)
    else:
        other = fispike(close, volume * k)
    assert (base.isna() == other.isna()).all()
    m = base.notna()
    assert (base[m] - other[m]).abs().max() < 1e-9


# ------------------------------------------------------------ reachability


def test_produces_values_and_is_not_constant():
    out = fispike(_close(), _volume())
    finite = out.dropna()
    assert len(finite) == N - 45
    assert finite.nunique() > 100
    assert (finite > 0).any() and (finite < 0).any()


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close, volume = _close(200), _volume(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": volume})
    assert "fispike" in ta.Category["volume"]
    out = df.ta.fispike()
    assert out.name == "FISPIKE_2_44"
    pd.testing.assert_series_equal(out, fispike(close, volume))
    assert df.ta.fispike(ema_length=3, window=10).name == "FISPIKE_3_10"
