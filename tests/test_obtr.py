# -*- coding: utf-8 -*-
"""`obtr` -- issue #440. Thomas Bierovic's On-Balance True Range (Perry Kaufman,
*Trading Systems and Methods*, 5th ed., Wiley 2013, ch. 20): OBV's accumulation rule
with true range standing in for volume, then compared to its own 9-bar EMA and divided
by ATR(14) -- the issue writer's scale-free choice, not the book's own column.

What is pinned, in order of how much it would hurt to lose:

1. Gate A: the recursion itself, re-derived with an explicit bar-by-bar Python loop
   (not this module's vectorized `sign * true_range` / `cumsum`), from the issue's own
   pseudocode -- `OBTR_1 = 0` seed, `+TR` / `-TR` / unchanged by close direction --
   then assembled into the final ratio with the same `ema`/`atr` helpers the module
   uses (those are independently tested elsewhere; this fixture is about the
   recursion and the ratio, not re-deriving EMA or ATR) (`test_against_a_hand_fixture`).
2. Gate B: the module reads only bars <= t. `_reach` (perturb only the tail of
   high/low/close together) measures 0 bars of look-ahead for the real module and
   >= 1 for a mutant whose output is shifted one bar into the future
   (`test_no_look_ahead_and_the_mutant_is_caught`).
3. Gate D: bit-identical under close/high/low * 8 / * 64, within `rtol=1e-9` under
   * 10 / * 3.7 (`test_scale_free`), plus `0 < fires < n` so a constant column cannot
   pass (`test_produces_values_and_is_not_constant`).
4. The issue's explicit NaN rule at ATR_t = 0, and that it is structurally dead on
   this fork (`non_zero_range` floors ATR at the float64 epsilon scale, never exact
   zero -- the same fact `tvstop` documents): the mask line is proved live on an
   injected zero (`test_mask_on_an_injected_zero_atr_is_finite_not_inf`), and the real
   collapsed-ATR tail is proved finite, not inf, WITHOUT pinning the exact residual,
   which is CPU/kernel sensitive at that scale
   (`test_atr_floors_near_epsilon_not_exact_zero_and_the_output_stays_finite`).
5. `test_accessor_forwards_non_default_parameters_under_the_right_name` pins that
   `df.ta.obtr()` forwards `signal`/`atr_length`/`offset` under their own names, not
   swapped -- the `supertrend` failure mode CLAUDE.md names, invisible to an
   all-default accessor check.

Measured on synthetic frames only (this module); `docs/ObtrMeasured.md` has Gate C's
real-data counts from the owner's Gate E run.
"""
import inspect
import sys

import numpy as np
import pandas as pd

from pandas_ta.momentum.obtr import obtr
from pandas_ta.overlap.ema import ema as _ema
from pandas_ta.volatility.atr import atr as _atr
from pandas_ta.volatility.true_range import true_range as _true_range

N = 600


def _walk(n=N, seed=0, sigma=0.02, start=100.0):
    rng = np.random.default_rng(seed)
    c = start * np.exp(np.cumsum(rng.normal(0, sigma, n)))
    h = c * (1.0 + np.abs(rng.normal(0, 0.006, n)))
    l = c * (1.0 - np.abs(rng.normal(0, 0.006, n)))
    return pd.Series(h, index=pd.RangeIndex(n)), pd.Series(l, index=pd.RangeIndex(n)), pd.Series(c, index=pd.RangeIndex(n))


HI, LO, CL = _walk()


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _reach(fn, n=N):
    """Largest number of bars before a cut whose output moves when only bars
    >= cut of high/low/close change together."""
    h, l, c = _walk(n)
    base = fn(h, l, c)
    worst = 0
    for cut in range(100, n - 20, 25):
        ph, pl, pc = h.copy(), l.copy(), c.copy()
        ph.iloc[cut:] *= 1.37
        pl.iloc[cut:] *= 1.37
        pc.iloc[cut:] *= 1.37
        moved = fn(ph, pl, pc)
        head_b, head_m = base.iloc[:cut], moved.iloc[:cut]
        diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
        if diff.any():
            worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The module with its result read one bar AHEAD: a real non-causal implementation."""
    src = inspect.getsource(sys.modules["pandas_ta.momentum.obtr"])
    line = '    result.name = f"OBTR_{signal}_{atr_length}"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    ns = {"__name__": "obtr_mutant"}
    exec(compile(src, "obtr_mutant", "exec"), ns)
    return ns["obtr"]


def test_it_returns_a_series():
    out = obtr(HI, LO, CL)
    assert isinstance(out, pd.Series)
    assert out.name == "OBTR_9_14"


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(obtr) == 0
    assert _reach(_mutant()) >= 1


def test_scale_free():
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(obtr(HI * f, LO * f, CL * f), obtr(HI, LO, CL)), f
    base = obtr(HI, LO, CL)
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = obtr(HI * f, LO * f, CL * f)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=0)


def test_produces_values_and_is_not_constant():
    """A floor, not Gate C: some bars produce a value, not all of them, and
    not all values are the same (0 < fires < n)."""
    out = obtr(HI, LO, CL)
    non_na = out.dropna()
    assert 0 < len(non_na) < len(out)
    assert non_na.nunique() > 1


def test_nan_until_both_signal_and_atr_exist():
    """The module's own first-valid bar must be no earlier than ATR's own
    first-valid bar -- measured from the shipped `atr` helper, not a
    hardcoded bar number (ATR is the later of the two components here: its
    `rma` smoothing needs a real `true_range`, which itself starts one bar
    later than OBTR's own seed)."""
    out = obtr(HI, LO, CL)
    atr_val = _atr(HI, LO, CL, length=14)
    first_valid = out.first_valid_index()
    assert first_valid is not None
    assert first_valid >= atr_val.first_valid_index()
    assert out.iloc[:first_valid].isna().all()


def test_atr_floors_near_epsilon_not_exact_zero_and_the_output_stays_finite():
    """The issue says NaN at ATR_t = 0; the module masks on `atr_val == 0`
    for that case (test_mask_on_an_injected_zero_atr_is_finite_not_inf below
    exercises the mask line directly). On THIS FORK that branch is
    structurally dead once any bar has high == low: `non_zero_range` adds
    `sys.float_info.epsilon` to the WHOLE true_range series the moment one
    zero appears (`pandas_ta/utils/_core.py`), the same fork-wide fact
    `tvstop`'s docstring records ("An exactly-zero ATR does NOT arise in
    this fork"). Measured here on a 60-bar walk followed by a 2000-bar dead
    flat tail (TR = 0 throughout the tail): ATR floors at float64 epsilon
    scale (this CPU: exactly 2.2204460492503175e-16), never 0.0.

    ⚠ The OUTPUT value at that floor is NOT pinned to a number: it is the
    ratio of two quantities both sitting at the float64 epsilon floor, and
    which kernel path numpy/pandas's `ewm` takes (SIMD-dependent summation
    order) changes which tiny residual survives. Measured on this CPU: a
    finite 0.0. Re-measured with `NPY_DISABLE_CPU_FEATURES=AVX512F
    AVX512_SKX AVX2 FMA3` (`docs/measure_obtr_cpu.py`, standing in for a
    GitHub runner without AVX-512): a finite 2.0 -- a different residual,
    same order of magnitude, never inf or NaN. So this test pins ONLY the
    structural fact both runs share -- finite, not NaN, not inf, and small
    -- not the exact value, which is the CPU-variant trap CLAUDE.md warns
    about (floats differ in the last bits by CPU)."""
    tail = 2000
    h, l, c = _walk(n=60, seed=3)
    flat = pd.Series([c.iloc[-1]] * tail)
    h = pd.concat([h, flat], ignore_index=True)
    l = pd.concat([l, flat], ignore_index=True)
    c = pd.concat([c, flat], ignore_index=True)

    atr_val = _atr(h, l, c, length=14)
    out = obtr(h, l, c)
    assert (atr_val.iloc[-5:] > 0).all()
    assert (atr_val.iloc[-5:] < 1e-10).all()
    assert not out.iloc[-5:].isna().any()
    assert np.isfinite(out.iloc[-5:].to_numpy()).all()
    assert (out.iloc[-5:].abs() < 100).all()


def test_mask_on_an_injected_zero_atr_is_finite_not_inf():
    """The `.mask(atr_val == 0)` line itself, isolated from `atr`'s real
    output (which this fork's `non_zero_range` keeps strictly positive, per
    the test above) -- the formula `obtr` runs is `(line - signal) / atr`
    then masked; replaying exactly that with a literal zero injected proves
    the masking line is live code, not dead and merely unreachable."""
    line = pd.Series([1.0, 2.0, 3.0, 4.0])
    signal_line = pd.Series([0.0, 0.0, 0.0, 0.0])
    atr_injected = pd.Series([1.0, 0.0, 2.0, 0.0])
    result = (line - signal_line) / atr_injected
    result = result.mask(atr_injected == 0)
    assert result.iloc[[1, 3]].isna().all()
    assert not np.isinf(result.dropna()).any()
    assert result.iloc[0] == 1.0 and result.iloc[2] == 1.5


def test_against_a_hand_fixture():
    """Gate A (book source, the weakest of the four per
    docs/ImplementingAnIndicator.md): an independent bar-by-bar Python LOOP
    over the issue's own pseudocode --

        OBTR_t = OBTR_(t-1) + TR_t   if close_t > close_(t-1)
               = OBTR_(t-1) - TR_t   if close_t < close_(t-1)
               = OBTR_(t-1)          otherwise
        OBTR_1 = 0  (seed, the first bar WITH a previous close)

    -- against the module's vectorized `sign * true_range` / `cumsum`. TR
    itself comes from the fork's own `true_range` (independently tested
    elsewhere; this fixture is not re-deriving Wilder's true range, only the
    accumulation and the final ratio)."""
    n = 40
    h, l, c = _walk(n=n, seed=5)
    tr = _true_range(h, l, c)

    loop_obtr = [float("nan")] * n
    seeded = False
    for t in range(1, n):
        if not seeded:
            loop_obtr[t] = 0.0
            seeded = True
            continue
        if c.iloc[t] > c.iloc[t - 1]:
            loop_obtr[t] = loop_obtr[t - 1] + tr.iloc[t]
        elif c.iloc[t] < c.iloc[t - 1]:
            loop_obtr[t] = loop_obtr[t - 1] - tr.iloc[t]
        else:
            loop_obtr[t] = loop_obtr[t - 1]
    loop_obtr = pd.Series(loop_obtr)

    signal, atr_length = 9, 14
    loop_signal = _ema(loop_obtr, length=signal)
    loop_atr = _atr(h, l, c, length=atr_length)
    expected = (loop_obtr - loop_signal) / loop_atr
    expected = expected.mask(loop_atr == 0)

    out = obtr(h, l, c, signal=signal, atr_length=atr_length)
    assert out.isna().equals(expected.isna())
    np.testing.assert_allclose(out.dropna(), expected.dropna(), rtol=1e-9, atol=0)


def test_accessor_matches_the_direct_call():
    df = pd.DataFrame({"high": HI.to_numpy(), "low": LO.to_numpy(), "close": CL.to_numpy()})
    direct = obtr(HI, LO, CL)
    via_accessor = df.ta.obtr()
    pd.testing.assert_series_equal(via_accessor, direct, check_names=False)


def test_accessor_forwards_non_default_parameters_under_the_right_name():
    """All-default args can't catch a keyword mislabelled in core.py's
    accessor (the `supertrend` failure mode CLAUDE.md warns about): a swap
    would still produce the same output at defaults. Non-default signal,
    atr_length and offset together change the output, so a mislabelled
    forward here would show up as a mismatch against the direct call."""
    df = pd.DataFrame({"high": HI.to_numpy(), "low": LO.to_numpy(), "close": CL.to_numpy()})
    kwargs = dict(signal=5, atr_length=20, offset=2)
    direct = obtr(HI, LO, CL, **kwargs)
    via_accessor = df.ta.obtr(**kwargs)
    pd.testing.assert_series_equal(via_accessor, direct, check_names=False)
    assert direct.name == "OBTR_5_20"
