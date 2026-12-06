# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.bubbleen_100` -- Manis, Aktaruzzaman &
Sassi (2017)'s Bubble Entropy of a trailing window of log returns, embedded
at dimensions m=6 and m+1=7, read via NeuroKit2's `entropy_bubble`.
Measurements are in docs/BubbleenMeasured.md.

What these pin, in order of how much it would hurt to lose:

* CORRECTNESS. An independent per-window Python loop (`_loop`, a literal
  bubble sort with adjacent swaps counted -- the paper's own named
  algorithm, no numpy broadcasting, no module code) is the unconditional CI
  oracle. Plus one hand-built 8-return window, swap counts worked out by
  hand pair by pair.
* CAUSALITY by future-perturbation over several offsets, and a mutant (the
  window-to-bar write index moved one bar earlier -- the module's source
  located via `importlib`, read from disk and `exec`'d in memory as a
  separate module object, no reload of the installed one) proved live and
  caught at every offset.
* SCALE-FREE under a positive price rescale: every swap count reads only
  the ORDER of the returns inside its own vector, and a price rescale `* k`
  cancels algebraically in the return ratio before any order comparison --
  x8/x64 (power-of-two) bit-identical by construction; x10/x3.7 measured
  bit-identical too, not merely within tolerance, because the arithmetic
  never touches the rescaled values themselves, only comparisons between
  the (almost unchanged) returns derived from them.
* Edge cases: NaN until `length + 1` closes; a flat window (all returns
  equal) is NaN, not the formula's own 0; a non-flat window where every
  vector shares one swap count (e.g. a monotone run) reads the formula's
  literal 0, NOT NaN -- the issue draws that line explicitly; a bad close
  blanks exactly the `length + 1` windows touching either of its two
  adjacent returns; every value lies in the derived bound
  [-ln(16)/ln(7/5), ln(22)/ln(7/5)].
* Wiring (`Category`, the accessor, `BUBBLEEN_100_6`).
"""
import importlib
import math
import types
from collections import Counter

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.statistics.bubbleen_100 import bubbleen_100

_REAL_MODULE = importlib.import_module("pandas_ta.statistics.bubbleen_100")

N = 400
M = 6
LN_RATIO = math.log((M + 1) / (M - 1))
LO_BOUND = -math.log(M * (M - 1) // 2 + 1) / LN_RATIO
HI_BOUND = math.log((M + 1) * M // 2 + 1) / LN_RATIO


def _walk(n=N, seed=0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


# --------------------------------------------------------- loop-based oracle


def _bubble_swaps(vec):
    """Literal bubble sort on a copy of `vec`, counting adjacent swaps."""
    v = list(vec)
    n = len(v)
    swaps = 0
    for i in range(n):
        for j in range(n - 1 - i):
            if v[j] > v[j + 1]:
                v[j], v[j + 1] = v[j + 1], v[j]
                swaps += 1
    return swaps


def _h2(swap_counts):
    counts = Counter(swap_counts)
    total = len(swap_counts)
    sumsq = sum((cnt / total) ** 2 for cnt in counts.values())
    return -math.log(sumsq)


def _loop(close, length=100):
    """Independent per-window Python loop oracle: no module code."""
    c = close.to_numpy(dtype=float)
    r = np.log(c[1:] / c[:-1])
    out = np.full(c.size, np.nan)
    for t in range(length - 1, r.size):
        window = r[t - length + 1:t + 1]
        if np.isnan(window).any():
            continue
        if window.max() == window.min():
            continue  # flat window: NaN per the issue's own override
        h2 = {}
        for d in (M, M + 1):
            num_vec = length - d + 1
            swaps = [_bubble_swaps(window[j:j + d]) for j in range(num_vec)]
            h2[d] = _h2(swaps)
        out[t + 1] = (h2[M + 1] - h2[M]) / LN_RATIO
    return out


def _mutant():
    """The module with the window-to-bar write index moved one bar earlier:
    a real non-causal implementation (window k's result lands on bar T - 1
    instead of T, so bar T - 1 would read a value that depends on close T)."""
    src = open(_REAL_MODULE.__file__, encoding="utf-8").read()
    old = "values[length:length + rows] = bubbleen"
    new = "values[length - 1:length - 1 + rows] = bubbleen"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_bubbleen_100_mutant")
    mod.__file__ = _REAL_MODULE.__file__
    exec(compile(src.replace(old, new), _REAL_MODULE.__file__, "exec"), mod.__dict__)
    return mod.bubbleen_100


# ------------------------------------------------------------ correctness


def test_it_returns_a_series():
    assert isinstance(bubbleen_100(_walk()), pd.Series)


def test_matches_an_independent_loop():
    close = _walk(250, seed=2)
    out = bubbleen_100(close).to_numpy()
    ref = _loop(close)
    assert np.isnan(out[:100]).all()
    both = ~np.isnan(out) & ~np.isnan(ref)
    assert both.sum() > 0
    np.testing.assert_allclose(out[both], ref[both], rtol=1e-9, atol=1e-9)
    assert (np.isnan(out) == np.isnan(ref)).all()


def test_hand_built_eight_return_window():
    """8 returns, r = [5, 1, 4, 2, 8, 3, 7, 6], length=8 (M=6, M+1=7):

    d=6 (3 vectors): [5,1,4,2,8,3] -> 7 swaps, [1,4,2,8,3,7] -> 4 swaps,
    [4,2,8,3,7,6] -> 6 swaps (all distinct) -> p = 1/3 each ->
    sum(p^2) = 1/3 -> H2(6) = ln(3).

    d=7 (2 vectors): [5,1,4,2,8,3,7] -> 8 swaps, [1,4,2,8,3,7,6] -> 6 swaps
    -> p = 1/2 each -> sum(p^2) = 1/2 -> H2(7) = ln(2).

    BUBBLEEN = (ln(2) - ln(3)) / ln(7/5), worked out here independently of
    the module's broadcasted comparisons (`_bubble_swaps` on the raw lists
    instead) -- NOT independent of `_loop` above, which calls this same
    `_bubble_swaps` helper; Gate A's independence from the module is what
    this fixture adds beyond `_loop`, not independence from the helper."""
    r = [5.0, 1.0, 4.0, 2.0, 8.0, 3.0, 7.0, 6.0]
    close = Series(100.0 * np.exp(np.concatenate([[0.0], np.cumsum(r)])))
    out = bubbleen_100(close, length=8).dropna()
    assert len(out) == 1

    d6_vectors = [r[j:j + 6] for j in range(3)]
    d7_vectors = [r[j:j + 7] for j in range(2)]
    assert [_bubble_swaps(v) for v in d6_vectors] == [7, 4, 6]
    assert [_bubble_swaps(v) for v in d7_vectors] == [8, 6]
    h2_6 = _h2([7, 4, 6])
    h2_7 = _h2([8, 6])
    assert h2_6 == pytest.approx(math.log(3), abs=1e-12)
    assert h2_7 == pytest.approx(math.log(2), abs=1e-12)
    expected = (h2_7 - h2_6) / math.log(7.0 / 5.0)
    assert out.iloc[0] == pytest.approx(expected, abs=1e-9)


# -------------------------------------------------------------- causality


# r-index offsets (not close-index): this column reads only the ORDER of
# returns inside each vector, so the usual "continue on an independent
# random path" splice under-detects here too, exactly as in atten_100 --
# a replacement return drawn at random has only a coin-flip chance of
# landing in a new rank relative to its vector-mates, and even that one
# vector's new rank only sometimes moves the Renyi-2 entropy (see
# `_leaks`'s docstring). Forcing the touched return to a deterministic
# global extreme instead makes the detection a measured fact for the
# seed used here, not a coin flip.
OFFSETS = range(60, 220, 20)


def _differs(a, b):
    return not (a.isna() == b.isna()).all() or (a[a.notna()] != b[a.notna()]).any()


def _leaks(fn, length=50):
    """r[k] appears in exactly ONE vector per dimension (the one ending at
    the window's last slot). Forcing it to the series' global max makes
    that vector's trailing swap contribution exactly 0; forcing it to the
    global min makes that contribution exactly `d - 1`; those two can never
    both already equal the vector's ORIGINAL trailing contribution, so at
    least one of the two trials changes that one vector's swap count --
    but a changed swap count can still, rarely, leave the Renyi-2 entropy
    itself unmoved (moving one histogram item from bucket a to bucket b
    leaves sum(p^2) unchanged exactly when b = a - 1). `seed=1` below is
    measured clean (8/8) in docs/BubbleenMeasured.md, Gate B; `seed=11`
    hits that coincidence once, at offset 180, which is why this is a
    measurement and not a proof."""
    close = _walk(seed=1)
    c = close.to_numpy(dtype=float)
    r = np.log(c[1:] / c[:-1])
    base = fn(close, length=length)
    hits = 0
    for k in OFFSETS:
        found = False
        for extreme in (r.max() + 10.0, r.min() - 10.0):
            r2 = r.copy()
            r2[k] = extreme
            p = Series(100.0 * np.exp(np.concatenate([[0.0], np.cumsum(r2)])))
            out = fn(p, length=length)
            # bar k (close index) is exactly the one the one-bar-early write
            # newly exposes to r[k]; bars < k never depend on r[k] either way.
            if _differs(base.iloc[:k + 1], out.iloc[:k + 1]):
                found = True
                break
        if found:
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(bubbleen_100, length=50) == 0


def test_mutant_is_caught():
    mutant = _mutant()
    close = _walk(seed=11)
    assert not mutant(close, length=50).equals(bubbleen_100(close, length=50))  # live
    assert _leaks(mutant, length=50) == len(OFFSETS)


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_price_scale_is_bit_identical(k):
    """A power-of-two rescale is an exact float multiply: the `k`s cancel
    bit-exactly in every return's ratio, so every swap count -- and the
    column -- is bit-identical, provably, not just measured."""
    close = _walk(seed=4)
    assert _same(bubbleen_100(close * k), bubbleen_100(close))


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_arbitrary_price_scale_matches_within_tolerance(k):
    """An arbitrary positive rescale is NOT provably bit-identical -- the
    two multiplications round independently -- but only a tolerance and
    matching NaN masks are guaranteed here; bit-identity on this walk is a
    measured bonus recorded in docs/BubbleenMeasured.md, not pinned here."""
    close = _walk(seed=4)
    base = bubbleen_100(close)
    scaled = bubbleen_100(close * k)
    assert base.isna().equals(scaled.isna())
    np.testing.assert_allclose(
        base[base.notna()], scaled[scaled.notna()], rtol=1e-9
    )


def test_fires_and_is_not_constant():
    out = bubbleen_100(_walk())
    assert 0 < out.notna().sum() < len(out)
    assert out.dropna().nunique() > 1


def test_values_are_within_the_derived_bound():
    out = bubbleen_100(_walk(600, seed=5)).dropna()
    assert (out >= LO_BOUND - 1e-9).all()
    assert (out <= HI_BOUND + 1e-9).all()


# ------------------------------------------------------------- edge cases


def test_nan_on_the_warmup():
    out = bubbleen_100(_walk(150))
    assert out.iloc[:100].isna().all()
    assert out.iloc[100:].notna().any()


def test_flat_window_is_nan_not_zero():
    """A constant close: every log return is exactly 0.0, so every vector of
    both dimensions scores S = 0 -- the formula alone would read BUBBLEEN
    = 0, but the issue's own instruction overrides a fully flat window to
    NaN."""
    close = Series([100.0] * 150)
    assert bubbleen_100(close).isna().all()


def test_monotone_non_flat_window_reads_zero_not_nan():
    """Strictly increasing returns: every vector of both dimensions is
    already sorted, so S = 0 throughout, H2(6) = H2(7) = 0, and
    BUBBLEEN = 0 -- the issue's own "if all vectors have the same swap
    count, H2 = 0 at both dimensions and the value is 0" case, which is
    NOT the flat-window override above (the returns are not equal, just
    monotone)."""
    length = 20
    r = np.linspace(0.001, 0.02, length)
    close = Series(100.0 * np.exp(np.concatenate([[0.0], np.cumsum(r)])))
    out = bubbleen_100(close, length=length).dropna()
    assert len(out) == 1
    assert out.iloc[0] == pytest.approx(0.0, abs=1e-9)


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_blanks_exactly_its_windows(bad):
    length = 40
    close = _walk(250, seed=1)
    base = bubbleen_100(close, length=length)
    c2 = close.copy()
    c2.iloc[150] = bad
    out = bubbleen_100(c2, length=length)
    # a bad close at p corrupts returns p-1 and p, which together touch
    # every window ending at close index p .. p + length (length + 1 bars)
    lo, hi = 150, 150 + length
    assert out.iloc[lo:hi + 1].isna().all()
    kept = list(range(0, lo)) + list(range(hi + 1, 250))
    pd.testing.assert_series_equal(out.iloc[kept], base.iloc[kept])


# -------------------------------------------------------------------- wiring


def test_wired_into_category_and_the_accessor():
    assert "bubbleen_100" in ta.Category["statistics"]
    close = _walk(150)
    df = pd.DataFrame({"close": close})
    out = df.ta.bubbleen_100()
    assert out.name == "BUBBLEEN_100_6"
    assert out.equals(bubbleen_100(close))
