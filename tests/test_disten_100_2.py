# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.disten_100_2` -- distribution entropy (Li, Liu, Li, Zheng,
Liu and Hou 2015) of the Chebyshev distances between 100 log returns' 99 length-2 embedding
vectors, binned into 14 Sturges bins (issue #494). Numbers are reproduced by
`python docs/measure_disten_100_2.py`; the receipt is `docs/Disten1002Measured.md`.

What these tests pin, in order of how much it would hurt to lose:

* GATE A, the formula itself, against two independent re-derivations that share no code with
  `_disten_rows`: a hand-built two-value alternating window whose 99 vectors collapse to exactly
  two distinct points, so every one of the 4,851 pairwise distances is one of two values and the
  histogram -- hence the entropy -- has a closed form checked at `abs=1e-9`
  (`test_hand_built_two_value_window_matches_the_closed_form`), and a brute-force oracle (plain
  Python double loop over the 99 vectors, no `sliding_window_view`, no `np.triu_indices`) run bar
  by bar over several bars of a real frame (`test_oracle_matches_the_module_over_several_bars`).
  NeuroKit2 is not installed in this worktree and web access is unavailable, so neither check is
  against the library's own source -- the weakest of the four Gate A kinds, per
  `docs/ImplementingAnIndicator.md` step 4.
* CAUSALITY by future-perturbation: rewriting bars `>= j` must never move a bar `< j`, over many
  offsets. A look-ahead mutant (`inspect.getsource`, the final write shifted bars forward with
  `exec`'d source, never a hand-written copy) is proved live, then caught at every offset.
* SCALE-FREE: bit-identical under x8 and x64 (a close rescale leaves the log returns exactly
  unchanged under exact arithmetic), within tolerance under x10 and x3.7, matching NaN masks.
* BOUNDS: the column stays in [0, 1] (a Shannon entropy over 14 outcomes divided by its own
  maximum).
* A hand-built flat window (every distance equal, so the bin width is undefined) reads NaN --
  the issue's own example.
* REACHABILITY floor: produces more than one distinct value on a 1,500-bar probe.
* Wiring: `Category`, the accessor, and the column name `DISTEN_100_2`.
"""
import importlib
import inspect
import math
import types
from collections import Counter

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.statistics.disten_100_2 import disten_100_2

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


# --------------------------------------------------------------------- basic shape


def test_it_returns_a_series():
    assert isinstance(disten_100_2(_close()), pd.Series)


def test_nan_until_101_closes():
    out = disten_100_2(_close())
    assert out.iloc[:100].isna().all()


def test_too_short_returns_none():
    assert disten_100_2(_close(100)) is None  # needs 101 closes, has 100


def test_flat_window_is_nan():
    """Every one of the 100 returns identical: the 99 vectors collapse to one point, every
    pairwise distance is 0, so max(d) == min(d) and the bin width is undefined -- the issue's own
    example of a flat (or holiday-copy) window."""
    close = Series([100.0] * 105)
    out = disten_100_2(close)
    assert out.iloc[99:].isna().all()


# ------------------------------------------------------------------------- Gate A


def test_hand_built_two_value_window_matches_the_closed_form():
    """A hand-derivable fixture, straight from the issue's own definition -- the weakest of the
    four Gate A kinds (no NeuroKit2 read available), stated as such in
    `docs/Disten1002Measured.md`.

    100 returns alternating LOW, HIGH, LOW, HIGH, ... (50 of each). The 99 consecutive-pair
    vectors u_j = (r_j, r_(j+1)) then alternate (LOW, HIGH) at every even j (j = 0, 2, .., 98 --
    50 of them) and (HIGH, LOW) at every odd j (j = 1, 3, .., 97 -- 49 of them): exactly two
    distinct points. The Chebyshev distance between the two point types is `d = HIGH - LOW`
    (both coordinates flip by the same amount); between two vectors of the SAME type it is 0.

    Of the 4,851 unordered pairs: pairs within the 50 even-j vectors (50*49/2 = 1,225) and within
    the 49 odd-j vectors (49*48/2 = 1,176) have distance 0 (2,401 total); cross pairs (50*49 =
    2,450) have distance d. Two distinct distance values land the histogram's 14 equal-width bins
    over [0, d] into exactly 2 occupied bins: bin 0 (d == 0, width > 0 so 0 sits strictly inside
    it) and bin 13 (d == d_max, which this module's bin rule assigns to the LAST bin). The
    resulting entropy has the closed form below.
    """
    low, high = -0.01, 0.01
    returns = np.tile([low, high], 50)  # 100 returns
    closes = Series(100.0 * np.exp(np.concatenate([[0.0], np.cumsum(returns)])))

    p_zero, p_d = 2401 / 4851, 2450 / 4851
    expected = -(p_zero * math.log(p_zero) + p_d * math.log(p_d)) / math.log(14)

    # 101 closes hold exactly one fired bar: r[0] (no earlier close) sits in the window ending at
    # bar 99, emptying it, so the first (and only) value is at bar 100.
    value = float(disten_100_2(closes).iloc[100])
    assert value == pytest.approx(expected, abs=1e-9)


def _oracle_disten(window):
    """Independent brute-force reimplementation of the issue's formula -- an explicit Python
    double loop over the 99 vectors, no `sliding_window_view`, no `np.triu_indices`.
    `window`: 100 log returns, oldest first."""
    w = [float(v) for v in window]
    n = len(w)
    vectors = [(w[j], w[j + 1]) for j in range(n - 1)]  # 99 length-2 vectors
    m = len(vectors)
    distances = []
    for j in range(m):
        for k in range(j + 1, m):
            distances.append(max(abs(vectors[j][0] - vectors[k][0]), abs(vectors[j][1] - vectors[k][1])))

    d_min, d_max = min(distances), max(distances)
    if d_max == d_min:
        return float("nan")

    width = (d_max - d_min) / 14
    counts = Counter(min(13, int((d - d_min) / width)) for d in distances)
    total = len(distances)
    ent = -sum((c / total) * math.log(c / total) for c in counts.values())
    return ent / math.log(14)


def test_oracle_matches_the_module_over_several_bars():
    """The brute-force oracle above against the module, bar by bar, on several bars of
    real-shaped (non-degenerate) returns."""
    close = _close(350, seed=7)
    out = disten_100_2(close)
    r = np.log(close.to_numpy()[1:] / close.to_numpy()[:-1])
    checked = 0
    for t in range(100, 350, 17):  # every 17th eligible bar
        window = r[t - 100:t]
        expected = _oracle_disten(window)
        got = float(out.iloc[t])
        if np.isnan(expected):
            assert np.isnan(got)
        else:
            assert got == pytest.approx(expected, abs=1e-9)
        checked += 1
    assert checked == 15


# -------------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.statistics.disten_100_2")


def _load_mutant():
    """The module with its result read TWO bars AHEAD of where it is written -- a real
    non-causal implementation, not a hand-written copy. Measured
    (`docs/measure_disten_100_2.py`, "Mutant depth probe")."""
    src = inspect.getsource(_REAL)
    line = '    result.name = "DISTEN_100_2"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-2)\n" + line)
    mod = types.ModuleType("_disten_100_2_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src, _REAL.__file__, "exec"), mod.__dict__)
    return mod.disten_100_2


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
    assert _leaks(disten_100_2) == 0


def test_mutant_is_caught():
    mutant = _load_mutant()
    close = _close()
    assert not mutant(close).equals(disten_100_2(close))     # live
    assert _leaks(mutant) == len(OFFSETS)                      # caught, every offset


# ------------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _close()
    base, scaled = disten_100_2(close), disten_100_2(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _close()
    base, scaled = disten_100_2(close), disten_100_2(close * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base[base.notna()] - scaled[scaled.notna()]).abs().max() < 1e-9


# ----------------------------------------------------------------- bounds / shape


def test_column_is_bounded_in_unit_interval():
    out = disten_100_2(_close(1500, seed=1)).dropna()
    assert len(out) > 0
    assert out.min() >= -1e-12
    assert out.max() <= 1.0 + 1e-12


def test_column_is_not_constant():
    out = disten_100_2(_close(1500, seed=1)).dropna()
    assert len(out) > 0 and out.nunique() > 1


# --------------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    import pandas_ta as ta
    close = _close(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "disten_100_2" in ta.Category["statistics"]
    out = df.ta.disten_100_2()
    assert out.name == "DISTEN_100_2"
    pd.testing.assert_series_equal(out, disten_100_2(close))
