# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.vcnt_20` -- issue #444's Volume Count
Indicator: the share of the last 20 bars volume rose from the day before,
rescaled to [-1, 1]. Measurements in `docs/Vcnt20Measured.md`.

Kaufman (2013, ch. 12) names the per-bar sign rule, `s_t`, as a close
relative of OBV; his own line is a cumulative level, not stationary. The
20-bar mean and the [-1, 1] rescaling are issue #444's own construction, not
Kaufman's -- Gate A here is a hand fixture against the issue's formula, the
weakest of the four oracle kinds (no running code to check against).

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS against a hand-computed 11-bar fixture with a tie (diff == 0,
  counts as -1) and a NaN volume bar (blanks its own sign and the next
  bar's, per the issue). Verified by hand in docs/measure_vcnt_20.py's
  output and reproduced here bar by bar.
* CAUSALITY by future-perturbation: rewrite every bar from `j` onward,
  demand bars `[0:j]` bit-identical (NaN masks compared first), over 31
  offsets. A look-ahead mutant (`importlib`-read source, the rolling mean's
  input shifted one bar into the future, `exec`'d in memory -- never a hand
  copy) is proven live, then caught at 31 of 31.
* SCALE-FREE, more strongly than the usual x8/x64 bit-identical check:
  `s_t` is the SIGN of a volume difference, so it is invariant under any
  positive rescaling of volume representable without float64
  overflow/underflow, not only a power of two. Checked at x8, x64, x10,
  x3.7 and x1e6, all bit-identical (measured here, not merely within
  tolerance; real volume series never approach the ~1e300 boundary where a
  rescaling could overflow to inf or underflow a tie to exactly 0).
* NaN PROPAGATION: a single NaN volume bar blanks exactly `length + 1`
  extra VCNT bars (measured 21 at length=20 in docs/measure_vcnt_20.py,
  matching docs/Vcnt20Measured.md).
* Wiring: `Category`, the accessor, and the column name `VCNT_20`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.volume.vcnt_20 import vcnt_20


def _volume(n=1200, seed=11, sigma=0.3):
    rng = np.random.default_rng(seed)
    v = 1_000_000.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    return Series(np.round(v))


# ------------------------------------------------------------ correctness


def test_hand_fixture_with_a_tie_and_a_nan():
    v = Series([10, 10, 15, 15, 5, 20, 20, 20, np.nan, 30, 25], dtype=float)
    out = vcnt_20(v, length=3)
    expected = [np.nan, np.nan, np.nan, -1 / 3, -1 / 3, -1 / 3, -1 / 3, -1 / 3,
                np.nan, np.nan, np.nan]
    assert out.isna().tolist() == [pd.isna(x) for x in expected]
    for a, b in zip(out, expected):
        if not pd.isna(b):
            assert a == pytest.approx(b, abs=1e-12)


def test_first_bar_is_nan_no_previous_volume():
    v = Series([100.0, 110.0, 90.0, 120.0])
    out = vcnt_20(v, length=2)
    assert pd.isna(out.iloc[0])


def test_equal_volume_counts_as_minus_one():
    v = Series([10.0] * 5)  # every bar ties its predecessor
    out = vcnt_20(v, length=3)
    valid = out.dropna()
    assert len(valid) > 0
    assert (valid == -1.0).all()


def test_nan_volume_blanks_its_own_sign_and_the_next():
    length = 20
    vol = _volume()
    base = vcnt_20(vol, length=length)
    blanked = vol.copy()
    blanked.iloc[500] = np.nan
    out = vcnt_20(blanked, length=length)
    extra_nan = int(out.isna().sum()) - int(base.isna().sum())
    # bars 500 and 501 of `s` both go NaN; a window of `length` consecutive
    # signs is blanked by either, spanning VCNT indices 500 .. 501+length-1.
    assert extra_nan == length + 1


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.volume.vcnt_20")


def _load_mutant():
    """The real module with the rolling mean's input read one bar AHEAD."""
    src = open(_REAL.__file__, encoding="utf-8").read()
    old = "    vcnt = sign.rolling(length, min_periods=length).mean()"
    assert src.count(old) == 1, "update the mutant: this line moved"
    new = "    vcnt = sign.shift(-1).rolling(length, min_periods=length).mean()"
    mod = types.ModuleType("_vcnt_20_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


OFFSETS = range(40, 1100, 35)  # 31 offsets


def _flip_future(vol, j):
    """`vol` unchanged before `j`; from `j` on, every bar's sign (relative
    to its predecessor) is forced to the OPPOSITE of the original series'
    sign there -- a deterministic flip, not a coincidence-prone resample,
    so a mutant reading even one bar ahead cannot pass by luck (sign is
    binary, so a random replacement matches by chance ~half the time)."""
    direction = np.where(vol.diff().to_numpy() > 0, 1.0, -1.0)  # ties -> -1, matches the module's own rule
    out = vol.to_numpy().copy()
    for i in range(j, len(out)):
        out[i] = out[i - 1] - direction[i]  # opposite of the original direction, never a tie
    return Series(out, index=vol.index)


def _leaks(fn):
    """Count offsets `j` at which rewriting bars >= j moves any bar < j."""
    vol = _volume()
    base = fn(vol)
    hits = 0
    for j in OFFSETS:
        out = fn(_flip_future(vol, j))
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(vcnt_20) == 0


def test_mutant_is_caught():
    mod = _load_mutant()
    vol = _volume()
    assert not mod.vcnt_20(vol).equals(vcnt_20(vol))  # live
    assert _leaks(mod.vcnt_20) == len(OFFSETS)         # caught, 31 of 31


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0, 10.0, 3.7, 1_000_000.0])
def test_scale_free_bit_identical_under_any_positive_rescaling(k):
    # Unlike a price ratio, `s_t` is the SIGN of a volume difference: ANY
    # positive k leaves it unchanged, so this is bit-identical even at x10
    # and x3.7, not merely within tolerance.
    vol = _volume()
    base, scaled = vcnt_20(vol), vcnt_20(vol * k)
    assert base.isna().equals(scaled.isna())
    m = base.notna()
    assert (base[m] == scaled[m]).all()


def test_bounded_and_not_constant():
    out = vcnt_20(_volume()).dropna()
    assert len(out) > 0 and out.nunique() > 1
    assert ((out >= -1.0) & (out <= 1.0)).all()


# ------------------------------------------------------- plumbing (offset / fillna)


def test_offset_shifts_the_series():
    vol = _volume()
    pd.testing.assert_series_equal(vcnt_20(vol, offset=1), vcnt_20(vol).shift(1))


def test_fillna_fills_the_warmup_nans():
    vol = _volume()
    assert vcnt_20(vol, fillna=0).isna().sum() == 0


def test_gate_c_synthetic_counts():
    """1200-bar synthetic volume walk (seed 11): warm-up and finite count,
    quoted in docs/Vcnt20Measured.md."""
    out = vcnt_20(_volume())
    assert int(out.isna().sum()) == 20   # length + 1 bars before the first sign window fills
    assert int(out.notna().sum()) == 1180


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    vol = _volume(200)
    df = DataFrame({"open": vol, "high": vol, "low": vol, "close": vol, "volume": vol})
    assert "vcnt_20" in ta.Category["volume"]
    out = df.ta.vcnt_20()
    assert out.name == "VCNT_20"
    pd.testing.assert_series_equal(out, vcnt_20(vol))
    assert df.ta.vcnt_20(length=5).name == "VCNT_5"
