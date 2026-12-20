# -*- coding: utf-8 -*-
"""`vshk` -- Macrosynergy's volatility shock: half-life-11 EWMA volatility of
log returns over its own 63-bar simple mean, minus 1, issue #671. What this
file pins, in order of how much it would hurt to lose:

1. **Gate A -- a plain double loop over the issue's formula, not a copy of the
   module's `ewm`.** `test_gate_a_matches_the_literal_weighted_formula`
   recomputes `w_k = (1-a)^k`, the weighted mean, the reliability-weights
   variance `sum(w (r-m)^2) / (sum(w) - sum(w^2)/sum(w))`, `sigma`, the
   63-bar mean and `sigma / mean - 1` with Python loops (no `ewm`, no
   `rolling`) over a 150-bar synthetic close series and asserts agreement to
   1e-10 with identical NaN masks. Measured over seeds 0-4 (66 defined bars
   each): max |diff| 2.0e-15, NaN masks equal, first defined bar index 84
   (`docs/VshkMeasured.md`). A blog post is the weakest Gate A kind (no
   reference implementation to diff against) -- disclosed.
2. **Gate B -- causality**, by future-perturbation (`_reach`: closes scaled
   from a cut onward) and a mutant (`.shift(-1)` inserted before the module's
   final `result.name =` write, `exec`'d in memory from `inspect`-read
   source). Measured on the 600-bar fixture: the real module leaks 0 bars at
   every swept cut; the mutant leaks 1.
3. **Gate D -- scale-free.** `close_t / close_(t-1)` is the only place the
   price level enters, so x8 and x64 are bit-identical in values and NaN
   masks (516 of 516); x10 and x3.7 agree under `np.allclose` with matching
   NaN masks (max |diff| 1.0e-14 and 8.7e-15; 28 and 37 of 516 values are
   bit-equal, the rest differ in the last digits).
   `0 < fires < n`: the column is not constant.
4. **Gate C -- reachability with counts**: how many bars are defined and how
   many sit above +0.33 (the post's "shock" line, a trading rule that does
   not ship) and below -0.33 on the fixture: seed 0 has 516 defined bars of
   600, 54 above +1/3 and 81 below -1/3 (min -0.4608, max 2.5486); across
   seeds 0-5 every seed has both tails (54-159 above, 81-170 below). The
   synthetic fixture has volatility regimes; real-data counts belong to the
   owed Gate E.
5. **Zero variance is NaN**: a flat start moves the first value from bar 84 to
   bar 122, and a constant-growth close (true variance 0, float residue near
   1e-16) is NaN on all 400 bars. Both tests also show that the module without
   its floor gets the case wrong.
6. The warm-up (first value at bar index 84), the NaN rules for a NaN and a
   non-positive close, the `>= -1` bound, the name `VSHK_11_63`, and the
   `df.ta.vshk()` accessor, at the defaults and with its parameters set.
"""
import inspect
import math
import sys

import numpy as np
import pandas as pd
import pytest

from pandas_ta.volatility.vshk import vshk

N = 600


def _close(n=N, seed=0):
    """Random-walk close with 50-bar volatility regimes, so the shock column moves."""
    rng = np.random.default_rng(seed)
    vol = np.repeat(rng.choice([0.005, 0.012, 0.03], n // 50 + 1), 50)[:n]
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 1, n) * vol)), index=pd.RangeIndex(n))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _reach(fn, n=N, seed=0):
    """Largest number of bars before a cut whose output moves when only bars >= cut change."""
    close = _close(n, seed)
    base = fn(close)
    worst = 0
    for cut in range(100, n - 20, 25):
        moved_close = close.copy()
        moved_close.iloc[cut:] *= 1.37
        moved_close.iloc[cut:] *= np.exp(np.linspace(0, 0.3, n - cut))  # changes returns too
        moved = fn(moved_close)
        head_b, head_m = base.iloc[:cut], moved.iloc[:cut]
        diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
        if diff.any():
            worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The module with its result read one bar AHEAD: a real non-causal implementation."""
    src = inspect.getsource(sys.modules["pandas_ta.volatility.vshk"])
    line = "    result.name = "
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    ns = {"__name__": "vshk_mutant"}
    exec(compile(src, "vshk_mutant", "exec"), ns)
    return ns["vshk"]


def _literal(close, half_life=11, length=63):
    """The issue's formula as plain loops: no ewm, no rolling."""
    c = close.tolist()
    n = len(c)
    a = 1 - math.exp(-math.log(2) / half_life)
    r = [float("nan")] + [math.log(c[t] / c[t - 1]) for t in range(1, n)]
    sigma = [float("nan")] * n
    for t in range(1, n):
        x = r[1:t + 1][::-1]  # x[k] = return k bars back
        if len(x) < 2 * half_life:
            continue
        w = [(1 - a) ** k for k in range(len(x))]
        sw, sw2 = sum(w), sum(v * v for v in w)
        m = sum(wk * xk for wk, xk in zip(w, x)) / sw
        var = sum(wk * (xk - m) ** 2 for wk, xk in zip(w, x)) / (sw - sw2 / sw)
        if var > 0:
            sigma[t] = math.sqrt(252) * math.sqrt(var)
    out = [float("nan")] * n
    for t in range(length - 1, n):
        win = sigma[t - length + 1:t + 1]
        if not any(math.isnan(v) for v in win):
            out[t] = sigma[t] / (sum(win) / length) - 1
    return pd.Series(out, index=close.index)


def test_it_returns_a_series():
    assert isinstance(vshk(_close()), pd.Series)


def test_gate_a_matches_the_literal_weighted_formula():
    close = _close(150, seed=3)
    got, exp = vshk(close), _literal(close)
    assert got.isna().equals(exp.isna())
    assert got.notna().sum() == 150 - 84
    assert np.abs((got - exp).dropna()).max() < 1e-10


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(vshk) == 0
    assert _reach(_mutant()) >= 1


@pytest.mark.parametrize("mult", [8.0, 64.0])
def test_gate_d_is_bit_identical_at_powers_of_two(mult):
    close = _close()
    assert _same(vshk(close * mult), vshk(close))


@pytest.mark.parametrize("mult", [10.0, 3.7])
def test_gate_d_is_close_at_other_positive_scales(mult):
    close = _close()
    base, scaled = vshk(close), vshk(close * mult)
    assert scaled.isna().equals(base.isna())
    assert np.allclose(base.dropna(), scaled.dropna(), rtol=1e-9, atol=1e-9)


def test_fires_and_is_not_constant():
    out = vshk(_close()).dropna()
    assert 0 < len(out) < N
    assert out.nunique() > 100
    assert out.min() >= -1.0


def test_gate_c_reachability_counts():
    """Counts on seed 0 (also printed by docs/measure_vshk.py); 1/3 is the post's
    shock line, used here only to show both tails are reachable."""
    out = vshk(_close()).dropna()
    assert len(out) == 516
    assert (out > 1 / 3).sum() == 54
    assert (out < -1 / 3).sum() == 81


def test_the_first_defined_bar_is_index_84():
    out = vshk(_close())
    assert out.iloc[:84].isna().all()
    assert out.iloc[84:].notna().all()


def test_a_nan_close_poisons_the_mean_window_and_a_nonpositive_close_too():
    close = _close(300, seed=1)
    for bad in (np.nan, 0.0, -5.0):
        c = close.copy()
        c.iloc[150] = bad
        out = vshk(c)
        # sigma[150] and sigma[151] are NaN; the last 63-bar mean holding 151 ends at 213
        assert out.iloc[150:214].isna().all()
        assert out.iloc[214:].notna().all()


def _no_floor():
    """The module with its zero-variance guard removed."""
    src = inspect.getsource(sys.modules["pandas_ta.volatility.vshk"])
    guard = " & (std > _STD_FLOOR)"
    assert src.count(guard) == 1, "update this: the module's zero-variance guard moved"
    ns = {"__name__": "vshk_no_floor"}
    exec(compile(src.replace(guard, ""), "vshk_no_floor", "exec"), ns)
    return ns["vshk"]


def test_zero_variance_at_the_start_is_nan():
    """Replaces `test_a_flat_stretch_gives_nan_not_inf`, which was wrong: its flat
    stretch sat mid-series, where earlier returns keep the variance positive, so no
    bar was NaN and the zero-variance rule could be deleted unnoticed. Here closes
    0..59 are flat: sigma first exists at bar 60, and 63 sigmas at bar 122."""
    close = _close(300, seed=2)
    close.iloc[:60] = close.iloc[0]
    got, exp = vshk(close), _literal(close)
    assert got.first_valid_index() == 122
    assert got.isna().equals(exp.isna())
    assert np.abs((got - exp).dropna()).max() < 1e-10
    assert _no_floor()(close).first_valid_index() != 122


def test_constant_growth_is_nan_not_rounding_noise():
    close = pd.Series(100 * 1.001 ** np.arange(400))
    assert vshk(close).isna().all()
    assert vshk(close * 10).isna().all()
    assert _no_floor()(close).notna().any()


def test_a_mid_series_flat_stretch_stays_finite():
    close = _close(300, seed=2)
    close.iloc[100:200] = close.iloc[100]
    assert np.isfinite(vshk(close).iloc[84:]).all()


def test_naming_encodes_both_parameters():
    close = _close(150)
    assert vshk(close).name == "VSHK_11_63"
    assert vshk(close, half_life=5, length=20).name == "VSHK_5_20"


def test_accessor_matches_the_function():
    close = _close()
    df = pd.DataFrame({"close": close})
    assert _same(df.ta.vshk(), vshk(close))
    tuned = df.ta.vshk(half_life=5, length=20, offset=2)
    assert tuned.name == "VSHK_5_20"
    assert _same(tuned, vshk(close, 5, 20, 2))
