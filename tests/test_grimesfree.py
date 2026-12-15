# -*- coding: utf-8 -*-
"""`grimesfree` -- Adam Grimes's "free bar" flag over a 20-period EMA Keltner
channel, issue #467. What this file pins, in order of how much it would
hurt to lose:

1. **Gate A -- a hand-rolled loop, not a copy of the module's own vectorized
   math.** `test_gate_a_matches_a_hand_rolled_loop` recomputes `mid`/`ATR`/
   the flag bar-by-bar with a plain Python `for` loop (no `rolling`, no
   `ewm`) over a 60-bar synthetic OHLC fixture and asserts it agrees with
   `grimesfree` bit-for-bit on every defined bar. This is the weakest of the
   four Gate A kinds (paper/book source, no reference implementation to
   diff against) -- disclosed here and in `docs/GrimesfreeMeasured.md`.
2. **Gate B -- causality**, by future-perturbation (`_reach`, scaled OHLC
   from a cut onward) and a mutant (`.shift(-1)` inserted before the
   module's final `result.name =` write). Measured on a 600-bar synthetic
   frame: real module leaks 0 bars at every swept cut; the mutant leaks at
   every one it is checked at.
3. **Gate D -- scale-free, exactly at powers of two, near-exactly otherwise.**
   `EMA` is linear in `close` and `true_range` is linear in `(high, low,
   close)` together, so `low > mid + band` is invariant under `(high, low,
   close) *= k` for any `k > 0` -- but a REAL float64 multiply is not an
   exact linear map, so only `k` a power of two (8, 64) is tested for
   bit-identical equality; `k` = 10 and 3.7 are tested for "at most a
   handful of near-tie bars differ", matching the precedent in
   `tests/test_altport2_ports.py::test_gate_d_is_bit_identical_not_a_tolerance`
   for another +/-1/0 flag (`smc_sweep`), which skips the fractional case
   entirely for the same reason: a discrete flag has no continuous
   `np.allclose` to apply tolerance to, and a rounding-induced tie-flip at
   a channel boundary is not a scale-freedom violation.
"""
import inspect
import sys

import numpy as np
import pandas as pd
import pytest

from pandas_ta.volatility.grimesfree import grimesfree

N = 600


def _ohlc(n=N, seed=0):
    """Synthetic OHLC: close a random walk, high/low straddling it by a
    random positive spread so high >= close >= low always holds."""
    rng = np.random.default_rng(seed)
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))
    spread = pd.Series(np.abs(rng.normal(0, 0.5, n)) + 0.05, index=close.index)
    high = close + spread
    low = close - spread
    return high, low, close


def _call(fn, high, low, close):
    return fn(high, low, close)


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _reach(fn, n=N, seed=0):
    """Largest number of bars before a cut whose output moves when only bars >= cut change."""
    high, low, close = _ohlc(n, seed)
    base = _call(fn, high, low, close)
    worst = 0
    for cut in range(100, n - 20, 25):
        ph, pl, pc = high.copy(), low.copy(), close.copy()
        ph.iloc[cut:] *= 1.37
        pl.iloc[cut:] *= 1.37
        pc.iloc[cut:] *= 1.37
        moved = _call(fn, ph, pl, pc)
        head_b, head_m = base.iloc[:cut], moved.iloc[:cut]
        diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
        if diff.any():
            worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The module with its result read one bar AHEAD: a real non-causal implementation."""
    src = inspect.getsource(sys.modules["pandas_ta.volatility.grimesfree"])
    line = "    result.name = "
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    ns = {"__name__": "grimesfree_mutant"}
    exec(compile(src, "grimesfree_mutant", "exec"), ns)
    return ns["grimesfree"]


def test_it_returns_a_series():
    high, low, close = _ohlc()
    assert isinstance(grimesfree(high, low, close), pd.Series)


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(grimesfree) == 0
    assert _reach(_mutant()) >= 1


@pytest.mark.parametrize("mult", [8.0, 64.0])
def test_gate_d_is_bit_identical_at_powers_of_two(mult):
    high, low, close = _ohlc()
    base = grimesfree(high, low, close)
    scaled = grimesfree(high * mult, low * mult, close * mult)
    assert _same(scaled, base)


@pytest.mark.parametrize("mult", [10.0, 3.7])
def test_gate_d_is_near_identical_at_other_positive_scales(mult):
    """Measured on this 600-bar fixture: 0 of the 580 defined bars differ at
    x10 or x3.7 -- the float64 rounding a real rescale introduces never
    lands exactly on a channel boundary here. The bound (<= 2 bars) is a
    tolerance for *some* fixture landing on a near-tie, not a claim that
    this one does."""
    high, low, close = _ohlc()
    base = grimesfree(high, low, close)
    scaled = grimesfree(high * mult, low * mult, close * mult)
    assert scaled.isna().equals(base.isna())
    b, s = base.dropna(), scaled.dropna()
    differing = int((b != s).sum())
    assert differing <= 2, f"x{mult}: {differing} of {len(b)} defined bars differ"


def test_fires_both_signs_and_is_not_constant():
    """A floor, not Gate C: on real data this needs counts, not adjectives
    (docs/GrimesfreeMeasured.md). Here it is enough that the synthetic
    fixture produces both +1 and -1 at least once, and that not every bar
    is 0 -- a constant column cannot pass Gate D's invariance checks for
    the right reason."""
    high, low, close = _ohlc()
    out = grimesfree(high, low, close).dropna()
    assert len(out) > 0
    assert set(out.unique().tolist()) == {-1.0, 0.0, 1.0}


def test_the_first_defined_bar_is_bar_index_length():
    """NaN until both the EMA (first valid at length-1) and the ATR (first
    valid at length, since true_range is itself NaN on bar 0) exist --
    bar index `length`, the `length + 1`-th bar, per the issue's own
    "Definition" section."""
    high, low, close = _ohlc()
    out = grimesfree(high, low, close, length=20)
    assert out.iloc[:20].isna().all()
    assert out.iloc[20:].notna().all()


def test_gate_a_matches_a_hand_rolled_loop():
    """Independent of `rolling`/`ewm`: a plain Python loop recomputing the
    issue's own formula bar-by-bar, compared against `grimesfree` on a
    60-bar fixture. The weakest Gate A kind (book/paper source) -- see
    docs/GrimesfreeMeasured.md."""
    n = 60
    length, scalar = 20, 2.25
    high, low, close = _ohlc(n, seed=3)
    h, l, c = high.tolist(), low.tolist(), close.tolist()

    tr = [float("nan")] * n
    for t in range(1, n):
        tr[t] = max(h[t], c[t - 1]) - min(l[t], c[t - 1])

    mid = [float("nan")] * n
    alpha = 2.0 / (length + 1)
    seed = sum(c[:length]) / length
    mid[length - 1] = seed
    for t in range(length, n):
        mid[t] = alpha * c[t] + (1 - alpha) * mid[t - 1]

    atr = [float("nan")] * n
    for t in range(length, n):
        window = tr[t - length + 1: t + 1]
        if any(np.isnan(x) for x in window):
            continue
        atr[t] = sum(window) / length

    expected = []
    for t in range(n):
        if np.isnan(mid[t]) or np.isnan(atr[t]):
            expected.append(float("nan"))
            continue
        band = scalar * atr[t]
        if l[t] > mid[t] + band:
            expected.append(1.0)
        elif h[t] < mid[t] - band:
            expected.append(-1.0)
        else:
            expected.append(0.0)

    got = grimesfree(high, low, close, length=length, scalar=scalar)
    exp = pd.Series(expected, index=close.index)
    assert _same(got, exp)


def test_strict_comparisons_a_tie_at_the_band_is_zero_not_a_flag():
    """The issue's comparisons are STRICT: a bar whose low sits EXACTLY on
    the upper band is not free.

    `low[t]` feeds `band[t]` too (bar `t`'s own TR is in its ATR window),
    so the boundary moves when `low[t]` moves: this finds the SELF-CONSISTENT
    fixed point by iterating `low[t] -> mid[t] + scalar*ATR(low[t])[t]`, a
    contraction of rate `scalar/length = 0.1125 < 1`, then checks either
    side of it."""
    from pandas_ta.overlap.ema import ema
    from pandas_ta.volatility.true_range import true_range

    high, low, close = _ohlc(n=40, seed=5)
    out = grimesfree(high, low, close, length=20)
    t = 25
    assert not np.isnan(out.iloc[t])

    def upper_at(v):
        trial = low.copy()
        trial.iloc[t] = v
        mid_t = ema(close, length=20).iloc[t]
        atr_t = true_range(high, trial, close).rolling(20, min_periods=20).mean().iloc[t]
        return mid_t + 2.25 * atr_t

    guess = low.iloc[t]
    for _ in range(50):
        guess = upper_at(guess)

    tied_low = low.copy()
    tied_low.iloc[t] = guess
    tied_out = grimesfree(high, tied_low, close, length=20)
    assert tied_out.iloc[t] == 0.0

    just_above = low.copy()
    just_above.iloc[t] = guess + 1e-6
    above_out = grimesfree(high, just_above, close, length=20)
    assert above_out.iloc[t] == 1.0


def test_a_nan_close_poisons_the_flag_for_the_full_atr_window():
    """Review-fix round 2026-12-04: a NaN `close` at bar 25 must NaN bars
    25..45 (the bar itself, masked directly, plus every bar whose ATR window
    still contains the NaN-gap TR at bar 26), with bar 46 finite again --
    the issue's "while any input in the windows is NaN" rule. Before this
    round, `true_range`'s default `skipna=True` silently dropped the NaN
    gap term and `ema`'s `ewm` held its last value through the gap, so
    neither leg of the formula actually enforced it."""
    length = 20
    high, low, close = _ohlc(60, seed=3)
    close = close.copy()
    close.iloc[25] = np.nan

    out = grimesfree(high, low, close, length=length)
    assert out.iloc[25:46].isna().all()
    assert not np.isnan(out.iloc[46])


def test_naming_encodes_both_parameters():
    high, low, close = _ohlc(n=50)
    out = grimesfree(high, low, close)
    assert out.name == "GRIMESFREE_20_2.25"
    out2 = grimesfree(high, low, close, length=10, scalar=2.0)
    assert out2.name == "GRIMESFREE_10_2.0"
