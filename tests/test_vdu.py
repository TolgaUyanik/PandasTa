# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.volume.vdu` -- the quietest volume of the last
`short` bars over the `long`-bar average volume.
Source: William J. O'Neil, "How to Make Money in Stocks" (4th ed., 2009), ch. 2
(math/book; the windows and ratio form are this port's choices, mirroring the
shipped `maxvol_adv`). Measurements and the open gates are in
`docs/VduMeasured.md`.

What these tests pin, in order of how much it would hurt to lose them:

* CAUSALITY by future-perturbation: rewrite every volume bar from `j` onward
  (another walk, and a x0.001 future that can shrink the rewritten bars),
  demand bars `[0:j]` bit-identical with matching NaN masks, over 31 offsets.
  Two one-bar look-ahead mutants
  (`importlib` source read, the quiet or the average window shifted forward,
  `exec`'d in memory) are each proved live, then caught at 31 of 31.
* SCALE-FREE: the column reads no price, so a price rescaling cannot reach
  it; on the seed-11 walk, volume x8 and x64 are bit-identical, x10 and
  x3.7 differ by at most 2.2e-16 and 4.2e-16 relative, NaN masks match.
  Not constant: 1,151 distinct values over the 1,151 non-warm-up bars,
  range 0.1282 to 1.2730 (measured here; CI's numpy CPU-feature set can
  move the last bits, not the structure).
* ZERO VOLUME is taken as it is: the ratio can be 0, not NaN, when the
  average is still positive. ZERO OR NEGATIVE AVERAGE reads NaN, never inf.
* CORRECTNESS against an independent loop written from the definition, a
  hand-computed sequence, `short > long`, the 49-bar warm-up, a NaN bar
  blanking itself and the next max(short, long) - 1 bars (49 in all at the
  defaults, 79 at short=80), `offset`, `fillna`.
* Wiring: `Category`, the accessor, the column name `VDU_5_50`.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.volume.vdu import vdu


def _walk(n=1200, seed=11):
    """Integer share counts, lognormal."""
    rng = np.random.default_rng(seed)
    return Series(np.round(rng.lognormal(10.0, 0.6, n)))


# ------------------------------------------------------------ correctness


def test_hand_computed():
    v = Series([1.0, 2.0, 6.0, 3.0, 4.0])
    out = vdu(v, short=2, long=4)
    # bar3: min(6,3)=3 / mean(1,2,6,3)=3 ; bar4: min(3,4)=3 / mean(2,6,3,4)=3.75
    assert out.isna().tolist() == [True] * 3 + [False] * 2
    assert out.iloc[3:].tolist() == [1.0, 3.0 / 3.75]


def test_matches_an_independent_loop():
    v = _walk().values
    ref = np.full(len(v), np.nan)
    for t in range(49, len(v)):
        ref[t] = v[t - 4:t + 1].min() / (v[t - 49:t + 1].sum() / 50)
    out = vdu(Series(v))
    assert (np.isnan(ref) == out.isna().values).all()
    np.testing.assert_allclose(out.values[49:], ref[49:], rtol=1e-12)


def test_zero_volume_bar_gives_zero_not_nan():
    v = Series([10.0] * 55 + [0.0] + [10.0] * 4)
    out = vdu(v, short=5, long=50)
    # the 0-volume bar enters the short window for 5 bars; the average stays positive.
    zero_bars = out.iloc[55:60]
    assert zero_bars.notna().all() and (zero_bars == 0.0).all()


def test_zero_or_negative_average_is_nan_not_inf():
    v = Series([0.0] * 60 + [5.0] * 5)
    out = vdu(v, short=5, long=50)
    assert out.iloc[49:60].isna().all()
    assert np.isfinite(out.iloc[60:]).all()
    # negative average: bar 2 mean(-5,1,1) = -1 -> NaN; bar 3 min(1,1)/mean(1,1,1) = 1
    neg = vdu(Series([-5.0, 1.0, 1.0, 1.0]), short=2, long=3)
    assert neg.iloc[:3].isna().all() and neg.iloc[3] == 1.0


def test_short_longer_than_long():
    out = vdu(Series([4.0, 3.0, 2.0, 1.0]), short=4, long=2)
    assert out.iloc[:3].isna().all() and out.iloc[3] == 1.0 / 1.5


def test_edge_cases():
    v = _walk()
    base = vdu(v)
    assert int(base.isna().sum()) == 49
    vn = v.copy()
    vn[500] = np.nan
    gap = vdu(vn)
    assert gap[500:550].isna().all() and gap[550:].notna().all()
    assert int(gap.isna().sum()) == 49 + 50
    # short > long: the quiet window is the longer one, so it sets the gap.
    gap80 = vdu(vn, short=80, long=50)
    assert gap80[500:580].isna().all() and gap80[580:].notna().all()
    assert int(gap80.isna().sum()) == 79 + 80
    pd.testing.assert_series_equal(vdu(v, offset=1), base.shift(1))
    assert vdu(v, fillna=0).isna().sum() == 0


# -------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.volume.vdu")


def _load_mutant(old, new, tag):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType(f"_vdu_mutant_{tag}")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANTS = {
    "quiet": ("quiet = volume.rolling(", "quiet = volume.shift(-1).rolling("),
    "avg": ("avg = volume.rolling(", "avg = volume.shift(-1).rolling("),
}

OFFSETS = range(60, 1100, 34)  # 31 offsets


def _moved(a, b):
    if not (a.isna() == b.isna()).all():
        return True
    m = a.notna()
    return bool((a[m] != b[m]).any())


def _leaks(fn):
    """Count offsets `j` at which rewriting bars >= j moves any bar < j.

    This column takes a MIN, so a future that grows (x1000, as `maxvol_adv`
    uses for its MAX) can leave the window's min untouched -- the random
    walk alone caught only 8 of 31 offsets in a first run. x0.001 drives the
    rewritten bars toward zero, guaranteeing a new minimum whenever the
    window reads them, so a one-bar look-ahead cannot hide behind it.
    """
    v = _walk()
    base = fn(v)
    other = _walk(seed=99)
    hits = 0
    for j in OFFSETS:
        for future in (other.iloc[j:].values, v.iloc[j:].values * 0.001):
            pv = v.copy()
            pv.iloc[j:] = future
            if _moved(base.iloc[:j], fn(pv).iloc[:j]):
                hits += 1
                break
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(vdu) == 0


@pytest.mark.parametrize("tag", sorted(MUTANTS))
def test_mutant_is_caught(tag):
    mod = _load_mutant(*MUTANTS[tag], tag)
    v = _walk()
    assert not mod.vdu(v).equals(vdu(v))
    assert _leaks(mod.vdu) == len(OFFSETS)


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_volume_scale_is_bit_identical(k):
    v = _walk()
    base, scaled = vdu(v), vdu(v * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_volume_scale_within_tolerance(k):
    v = _walk()
    base, scaled = vdu(v), vdu(v * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    # the bound the docstring and VduMeasured.md quote (measured 2.2e-16 and 4.2e-16)
    assert ((scaled[m] - base[m]).abs() / base[m].abs()).max() <= 5e-16


def test_column_is_not_constant():
    out = vdu(_walk())
    m = out.notna()
    assert int(m.sum()) == 1151 and out[m].nunique() == 1151
    assert 0.1282 < out.min() < 0.1283 and 1.2730 < out.max() < 1.2731


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    v = _walk(200)
    df = DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": v})
    assert "vdu" in ta.Category["volume"]
    out = df.ta.vdu()
    assert out.name == "VDU_5_50"
    pd.testing.assert_series_equal(out, vdu(v))
    assert df.ta.vdu(short=10, long=20).name == "VDU_10_20"
