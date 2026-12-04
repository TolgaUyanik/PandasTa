# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.candles.ovlp` -- bar overlap fraction, issue #514
(bnhz11, BH_Lib `overlapRange` / `overlapPct`, MPL-2.0). Measurements are in
docs/OvlpMeasured.md.

What these pin, in order of how much it would hurt to lose:

* GATE A, CORRECTNESS: one hand-built bar per case of the issue's definition
  -- inside bar -> 1, gap up -> 0, gap down -> 0, engulfing -> the exact
  fraction, partial overlap -> the exact fraction, touching ranges -> 0,
  flat bar -> NaN (the source returns 0; issue #514 chose NaN), malformed
  bar with high < low -> NaN (decision 3, the contributor's choice), first
  bar -> NaN. Plus an independent per-bar Python loop over plain floats, bit-equal
  to the module on every frame.
* GATE B, CAUSALITY: changing only bars >= a cut moves no bar before it, and
  two mutants built by exec of the real source are caught with reach 1 on
  every frame: the final result read one bar ahead, and the prior bar's
  high/low read from the next bar (`shift(1)` -> `shift(-1)`).
* GATE D, SCALE-FREE: bit-identical under x8 / x64; under x10 / x3.7 the NaN
  masks match and values agree within 1e-9 relative (the scaffold's bound); 0 < fires < n.
* RANGE AND TIES: every value is in [0, 1]; the shares of exact 0s and
  exact 1s on the synthetic frames are pinned, because Gate E's Spearman
  ranking has to handle those ties (numbers in docs/OvlpMeasured.md).
* WIRING: `Category`, the `df.ta.ovlp()` accessor and the column name.
"""
import importlib
import inspect

import numpy as np
import pandas as pd
import pytest

from .context import pandas_ta as ta

_REAL = importlib.import_module("pandas_ta.candles.ovlp")
ovlp = _REAL.ovlp

N = 1500


# ---------------------------------------------------------------------
# frames
# ---------------------------------------------------------------------
def _walk(n=N, seed=0, tick=None):
    """Synthetic high/low: a log random walk with random wicks.

    `tick` rounds prices to a grid, which produces exact ties (flat bars,
    shared highs/lows) the way real exchange prices do."""
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    open_ = np.r_[close[0], close[:-1]] * np.exp(rng.normal(0, 0.004, n))
    high = np.maximum(open_, close) * np.exp(np.abs(rng.normal(0, 0.006, n)))
    low = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, 0.006, n)))
    if tick is not None:
        high, low = np.round(high / tick) * tick, np.round(low / tick) * tick
    idx = pd.RangeIndex(n)
    return pd.Series(high, index=idx), pd.Series(low, index=idx)


FRAMES = {
    "walk": lambda: _walk(seed=0),
    "walk-2": lambda: _walk(seed=7),
    "tick-rounded": lambda: _walk(seed=3, tick=0.5),
}


def _hl(rows):
    """rows: (high, low) pairs, oldest first."""
    h, l = zip(*rows)
    return pd.Series(h, dtype=float), pd.Series(l, dtype=float)


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


# ---------------------------------------------------------------------
# Gate A
# ---------------------------------------------------------------------
@pytest.mark.parametrize("current,expected", [
    ((9.5, 8.5), 1.0),         # inside bar: fully inside (10, 8)
    ((12.0, 11.0), 0.0),       # gap up
    ((7.0, 6.0), 0.0),         # gap down
    ((13.0, 6.0), 2.0 / 7.0),  # engulfing: shares (10, 8) = 2 of its 7
    ((11.0, 9.0), 0.5),        # partial: shares (10, 9) = 1 of its 2
    ((12.0, 10.0), 0.0),       # touching at 10: zero-width overlap
])
def test_gate_a_each_case_of_the_definition(current, expected):
    high, low = _hl([(10.0, 8.0), current])
    out = ovlp(high, low)
    assert pd.isna(out.iloc[0])                      # first bar: no prior bar
    assert out.iloc[1] == expected


def test_gate_a_flat_bar_is_nan_not_zero():
    """Deviation 2: the source returns 0 on a flat bar; issue #514 chose NaN."""
    high, low = _hl([(10.0, 8.0), (9.0, 9.0), (9.5, 8.5)])
    out = ovlp(high, low)
    assert pd.isna(out.iloc[1])
    # The bar AFTER a flat bar still has a value: it reads the flat bar as its
    # prior range, and (9, 9) lies inside (9.5, 8.5) -> zero-width overlap -> 0.
    assert out.iloc[2] == 0.0


def test_gate_a_malformed_bar_is_nan():
    """Decision 3: a bar with high < low is NaN (the source gives -0.0 when the
    prior bar has a value). No synthetic frame has such a bar, so only this
    hand-built case pins the `bar_range > 0` guard."""
    high, low = _hl([(10.0, 8.0), (5.0, 6.0)])
    assert pd.isna(ovlp(high, low).iloc[1])


def _loop(high, low):
    """Independent spelling: plain Python floats, one bar at a time."""
    h, l = high.tolist(), low.tolist()
    out = [float("nan")]
    for t in range(1, len(h)):
        rng = h[t] - l[t]
        if not rng > 0:
            out.append(float("nan"))
            continue
        overlap = max(0.0, min(h[t], h[t - 1]) - max(l[t], l[t - 1]))
        out.append(overlap / rng)
    return pd.Series(out, index=high.index)


@pytest.mark.parametrize("name", sorted(FRAMES))
def test_gate_a_bit_equal_to_an_independent_loop(name):
    high, low = FRAMES[name]()
    assert _same(ovlp(high, low).rename(None), _loop(high, low))


# ---------------------------------------------------------------------
# Gate B
# ---------------------------------------------------------------------
def _reach(fn, high, low):
    """Largest number of bars before a cut whose output moves when only
    bars >= cut change."""
    base = fn(high, low)
    worst = 0
    for cut in range(100, len(high) - 20, 25):
        h, l = high.copy(), low.copy()
        h.iloc[cut:] *= 1.37
        l.iloc[cut:] *= 1.37
        moved = fn(h, l)
        hb, hm = base.iloc[:cut], moved.iloc[:cut]
        diff = ~((hb == hm) | (hb.isna() & hm.isna()))
        if diff.any():
            worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _exec(src):
    ns = {"__name__": "ovlp_mutant"}
    exec(compile(src, "ovlp_mutant", "exec"), ns)
    return ns["ovlp"]


def _mutant():
    """The real module source with its result read one bar AHEAD."""
    src = inspect.getsource(_REAL)
    line = "    result.name = "
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    return _exec(src.replace(line, "    result = result.shift(-1)\n" + line))


def _prior_mutant():
    """The real module source with the PRIOR bar read from the NEXT bar:
    `high.shift(1)` / `low.shift(1)` become `shift(-1)`."""
    src = inspect.getsource(_REAL)
    for old in ("high.shift(1)", "low.shift(1)"):
        assert src.count(old) == 1, f"update the mutant: {old} moved"
        src = src.replace(old, old.replace("(1)", "(-1)"))
    return _exec(src)


@pytest.mark.parametrize("name", sorted(FRAMES))
def test_no_look_ahead_and_the_mutants_are_caught(name):
    high, low = FRAMES[name]()
    assert _reach(ovlp, high, low) == 0
    assert _reach(_mutant(), high, low) == 1
    assert _reach(_prior_mutant(), high, low) == 1


# ---------------------------------------------------------------------
# Gate D
# ---------------------------------------------------------------------
@pytest.mark.parametrize("name", sorted(FRAMES))
def test_scale_free(name):
    high, low = FRAMES[name]()
    base = ovlp(high, low)
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(ovlp(high * f, low * f), base), f
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = ovlp(high * f, low * f)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=0)
    fires = int(base.notna().sum())
    assert 0 < fires < len(base)


# ---------------------------------------------------------------------
# range and ties
# ---------------------------------------------------------------------
# Measured on the frames above; see docs/OvlpMeasured.md.
TIES = {
    # name: (bars with a value, exact 0s, exact 1s)
    "tick-rounded": (1494, 104, 398),
    "walk": (1499, 28, 260),
    "walk-2": (1499, 34, 276),
}


@pytest.mark.parametrize("name", sorted(FRAMES))
def test_values_in_unit_interval_and_tie_counts(name):
    out = ovlp(*FRAMES[name]()).dropna()
    assert out.between(0.0, 1.0).all()
    assert out.nunique() > 2                         # not only 0s and 1s
    counts = (len(out), int((out == 0.0).sum()), int((out == 1.0).sum()))
    assert counts == TIES[name], counts


# ---------------------------------------------------------------------
# wiring
# ---------------------------------------------------------------------
def test_wiring_category_accessor_and_name():
    assert "ovlp" in ta.Category["candles"]
    high, low = FRAMES["walk"]()
    df = pd.DataFrame({"high": high, "low": low})
    out = df.ta.ovlp()
    assert out.name == "OVLP_1"
    assert _same(out, ovlp(high, low))
