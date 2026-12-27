# -*- coding: utf-8 -*-
"""`voa_10` -- Varadi's volatility of acceleration, issue #670: the 10-bar mean
of the absolute bar-to-bar change in log return. What this file pins, in
order of how much it would hurt to lose:

1. **Gate A -- a plain Python loop, not the module's own rolling mean.**
   `test_gate_a_matches_a_per_bar_loop` recomputes `r_k = ln(c_k / c_(k-1))`,
   `a_k = |r_k - r_(k-1)|` and the mean of the last 10 `a` with `math.log` and
   `math.fsum` over a tick-rounded frame (ties included) and compares every
   bar. Measured (docs/measure_voa_10.py): 0 NaN-mask mismatches over 3
   frames x 1,500 bars (166 / 50 / 1,134 tied closes for seeds 0 / 1 / 2), 1,489 bars compared
   on each, max |module - loop| 1.4e-17 (values ~1e-2). This is
   the weakest Gate A kind (blog source, no reference implementation); the
   issue's formula is the oracle, not the post's printed one (its last term
   carries a typo). The first value is bar index 11, the 12th close.
2. **Gate B -- causality, by a mutant.** `_mutant` reads the module source with
   `inspect`, shifts the written column one bar EARLIER (`voa.shift(-1)`),
   `exec`s it in memory; `test_causal_and_the_mutant_is_caught` shows the real
   module moves 0 bars before a cut when only bars >= cut change, and the
   mutant leaks 1 bar (the most a `.shift(-1)` can).
3. **Gate D -- scale-free.** The return is a price ratio, so x8 and x64 are
   bit-identical (`test_scale_is_bit_identical_at_powers_of_two`); x10 and
   x3.7 agree to a tolerance with the same NaN mask
   (`test_scale_is_near_identical_at_other_positive_scales`). Measured:
   x8 / x64 identical on 1,489 of 1,489 bars; x10 / x3.7 identical on 190 /
   231 of 1,489, max |diff| 1.8e-16 / 1.6e-16, NaN masks equal.
   `0 < fires < n` so a constant column cannot pass.
4. **Gate C -- reachability, with counts** (`test_reachability_counts`): on
   four 1,500-bar frames 1,489 of 1,500 bars fire (11 warm-up), all > 0.
   Not asserted, printed by docs/measure_voa_10.py: median 0.0111-0.0115, max 0.0206-0.0267, min 0.0025-0.0041
   (docs/Voa10Measured.md).
5. **NaN rules**: a bad close (NaN, 0, negative, inf) empties exactly the
   `length + 2` windows it can reach and moves no earlier bar.
"""
import inspect
import math
import sys

import numpy as np
import pandas as pd
import pytest

from pandas_ta.volatility.voa_10 import voa_10

N = 1500


def _close(n=N, seed=0, tick=0.05):
    """Tick-rounded random-walk close (ties are common at tick 0.05 and price ~20)."""
    rng = np.random.default_rng(seed)
    px = 20 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    return pd.Series(np.maximum(np.round(px / tick) * tick, tick), index=pd.RangeIndex(n))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _mutant():
    """The module with its result written one bar EARLIER: a real non-causal implementation."""
    src = inspect.getsource(sys.modules["pandas_ta.volatility.voa_10"])
    line = "    # Offset\n"
    assert src.count(line) == 1, "update the mutant: the module's offset block moved"
    src = src.replace(line, "    voa = voa.shift(-1)\n" + line)
    ns = {"__name__": "voa_10_mutant"}
    exec(compile(src, "voa_10_mutant", "exec"), ns)
    return ns["voa_10"]


def _reach(fn, seed=0):
    """Largest number of bars before a cut whose output moves when only bars >= cut change."""
    close = _close(seed=seed)
    base = fn(close)
    worst = 0
    for cut in range(100, N - 20, 50):
        moved = close.copy()
        moved.iloc[cut:] *= 1.37
        out = fn(moved)
        b, m = base.iloc[:cut], out.iloc[:cut]
        diff = ~((b == m) | (b.isna() & m.isna()))
        if diff.any():
            worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _loop(c, n=10):
    r = [float("nan")] + [math.log(c[i] / c[i - 1]) for i in range(1, len(c))]
    a = [float("nan")] * 2 + [abs(r[i] - r[i - 1]) for i in range(2, len(c))]
    out = [float("nan")] * len(c)
    for t in range(n + 1, len(c)):
        w = a[t - n + 1: t + 1]
        if not any(math.isnan(x) for x in w):
            out[t] = math.fsum(w) / n
    return pd.Series(out)


def test_it_returns_a_named_series():
    out = voa_10(_close())
    assert isinstance(out, pd.Series)
    assert out.name == "VOA_10"
    assert voa_10(_close(), length=5).name == "VOA_5"
    assert out.category == "volatility"


@pytest.mark.parametrize("seed,tick", [(0, 0.05), (1, 0.01), (2, 0.5)])
def test_gate_a_matches_a_per_bar_loop(seed, tick):
    close = _close(seed=seed, tick=tick)
    got, exp = voa_10(close), _loop(close.tolist())
    assert got.isna().equals(exp.isna())
    assert got.first_valid_index() == 11
    assert np.allclose(got.dropna(), exp.dropna(), rtol=0, atol=1e-12)


def test_hand_value():
    """closes 1, 2, 1, 2, ...: r alternates +ln2 / -ln2, so every a is 2 ln2."""
    close = pd.Series([1.0, 2.0] * 10)
    out = voa_10(close)
    assert out.iloc[:11].isna().all()
    assert np.allclose(out.iloc[11:], 2 * math.log(2), rtol=0, atol=1e-15)


def test_a_constant_close_reads_exactly_zero():
    out = voa_10(pd.Series([7.0] * 40)).dropna()
    assert len(out) == 29 and (out == 0.0).all()


def test_causal_and_the_mutant_is_caught():
    assert _reach(voa_10) == 0
    assert _reach(_mutant()) >= 1


@pytest.mark.parametrize("mult", [8.0, 64.0])
def test_scale_is_bit_identical_at_powers_of_two(mult):
    close = _close()
    assert _same(voa_10(close * mult), voa_10(close))


@pytest.mark.parametrize("mult", [10.0, 3.7])
def test_scale_is_near_identical_at_other_positive_scales(mult):
    close = _close()
    base, scaled = voa_10(close), voa_10(close * mult)
    assert scaled.isna().equals(base.isna())
    assert np.allclose(base.dropna(), scaled.dropna(), rtol=0, atol=1e-12)


@pytest.mark.parametrize("seed", range(4))
def test_reachability_counts(seed):
    out = voa_10(_close(seed=seed))
    fired = out.dropna()
    assert 0 < len(fired) < len(out)
    assert len(fired) == N - 11
    assert (fired >= 0).all() and (fired > 0).sum() == len(fired)


@pytest.mark.parametrize("bad", [np.nan, 0.0, -3.0, np.inf])
def test_a_bad_close_empties_the_windows_it_reaches_and_no_earlier_bar(bad):
    close = _close(80, seed=3)
    base = voa_10(close)
    broken = close.copy()
    broken.iloc[40] = bad
    out = voa_10(broken)
    # close 40 feeds r[40], r[41]; those feed a[40..42]; a[40..42] sit in windows ending 40..51
    assert out.iloc[40:52].isna().all()
    assert out.iloc[52:].notna().all()
    assert _same(out.iloc[:40], base.iloc[:40])


def test_too_short_a_series_returns_none():
    assert voa_10(pd.Series([1.0, 2.0, 3.0])) is None
