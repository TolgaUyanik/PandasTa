# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.cycles.zcperiod` -- Zero-Crossing Period, the cycle
length from interpolated zero crossings of a highpassed close (issue #672).
Source: Dekalog, Dekalog Blog, "Zero Crossing Frequency/Period Measuring
Function" (2014-09-17) and "Inputs For Zero Crossing Function" (2014-09-19);
no open licence, the mathematics is restated in the module, no code copied.
The numbers quoted here are printed by `python docs/measure_zcperiod.py`
(which runs this module's own mutants for the catch counts); the receipt is `docs/ZcperiodMeasured.md`. Gate E is OWED (owner-only harness).

What these tests pin, in order of how much it would hurt to lose them:

* CAUSALITY by future-perturbation: rewrite every bar from `j` onward, demand
  bars `[0:j]` bit-identical, over 208 offsets (60, 65 .. 1095). Mutants read
  off the module source (`importlib`), edited and `exec`'d in memory, each
  proved live, then caught: `input_lookahead` (reads `close.shift(-1)`) and
  `write_half` / `write_qtr` (write bar t's value to bar t-1, the "shift a
  write index earlier" mutant). The real module leaks at 0 of 208.
  The mutants are caught at 177 / 169 / 167 of the 208 offsets, not all, and
  that is not a weak test: the output is HELD between crossings, so a value written one bar
  early differs from the held one only when a crossing happens at the next
  bar. The counts are asserted exactly (below), so a mutant that starts being
  caught less often is noticed too.
* CORRECTNESS (Gate A) against an independent reference written from the
  issue's definition as an EVENT LIST (build c and q, list every handled
  crossing with its interpolated time, derive the periods from the list,
  forward-fill) and not as the module's one-pass state machine: NaN masks
  equal and difference exactly 0 on 14 tick-rounded frames (11,728 handled
  crossings, 924 zero-change closes). Four correctness mutants the issue names are each
  live and each DIFFERS from the reference: the `* 2` factor dropped, the
  `* 4` factor dropped, the crossing time taken as the current bar (no
  interpolation) and as the previous bar. A sine of period p anchors the
  scale of the output: HALF reads p. QTR ALTERNATES between about p - 2 and
  p + 2 (p = 20: 17.9942 on 300 of the last 500 bars, 22.0058 on 200), because
  a one-bar difference leads its signal by 90 - 180/p degrees and not by 90,
  so the I-to-Q and Q-to-I gaps are p/4 - 1/2 and p/4 + 1/2 bars. The highpass
  is not the cause: a bare sine and its one-bar difference alternate too.
* THE ZERO SIGN at bar 49 is never a crossing. None of the 14 frames reaches
  that rule, so a close held flat for its first 50 bars does: the module matches
  the reference there, and a mutant without either guard does not.
* SCALE-FREE (Gate D): bit-identical under x8 and x64 (every operation is
  linear in `close` and a power of two is exact, and `t*` is a ratio), within
  1e-9 under x10 and x3.7 (measured max|diff| 8.19e-12 / 6.37e-12) with
  matching NaN masks, and `0 < fires < n`.
* REACHABILITY (Gate C), 14 synthetic frames of 1,500 bars: first valid bar
  51..57 (HALF) / 51..55 (QTR) -- a data-dependent warm-up, never before bar
  50; 20,259 / 20,265 valid of 21,000; 643..696 / 735..787 distinct values per
  frame. ⚠ HALF sits at the floor of 2 on 3,889 bars (19%) and at the ceiling
  of 100 on 12; QTR at 2 on 1,745 and at 100 on none (max 52.074). The floor is
  reached often on a random walk, and is part of what the miner sees.
* SPEC DETAILS: a non-finite close stops the output (NaN from there on), the
  warm-up is bars 0..49, the column names encode alpha in hundredths.
* Wiring: `Category`, the accessor, and the column names.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.cycles.zcperiod import zcperiod


def _frame(seed, n=1500):
    """Tick-rounded close, ticks 0.01 / 0.05 / 0.1 by seed (ties present)."""
    r = np.random.default_rng(seed)
    tick = [0.01, 0.05, 0.1][seed % 3]
    vol = 0.015 * np.exp(0.5 * np.sin(np.arange(n) / r.uniform(40, 120)) + 0.2 * r.standard_normal(n))
    c = 40 * np.exp(np.cumsum(r.standard_t(4, n) / np.sqrt(2) * vol))
    c = np.maximum(np.round(np.round(c / tick) * tick, 2), tick)
    return Series(c)


def _reference(close, alpha=0.07, warmup=50, lo=2.0, hi=100.0):
    """The issue's definition as an event list (see the module docstring of
    docs/measure_zcperiod.py): crossings first, periods derived after."""
    x = np.asarray(close, dtype=float)
    n = len(x)
    c = [0.0] * n
    for t in range(2, n):
        c[t] = ((1 - alpha / 2) ** 2 * (x[t] - 2 * x[t - 1] + x[t - 2])
                + 2 * (1 - alpha) * c[t - 1] - (1 - alpha) ** 2 * c[t - 2])
    q = [0.0] + [c[t] - c[t - 1] for t in range(1, n)]

    def sign(arr, t):
        if t == warmup - 1:
            return int(arr[t] > 0) - int(arr[t] < 0)
        return 1 if arr[t] >= 0 else -1

    events = []
    for t in range(warmup, n):
        for who, arr in ((0, c), (1, q)):
            a, b = sign(arr, t - 1), sign(arr, t)
            if a != 0 and a != b:
                events.append((t, who, (t - 1) + arr[t - 1] / (arr[t - 1] - arr[t])))
                break
    half, qtr = Series(np.nan, index=range(n)), Series(np.nan, index=range(n))
    last, last_any = {0: None, 1: None}, None
    for bar, who, ts in events:
        if last[who] is not None:
            half[bar] = 2 * (ts - last[who])
        last[who] = ts
        if last_any is not None:
            qtr[bar] = 4 * (ts - last_any)
        last_any = ts
    out = []
    for s in (half, qtr):
        s = s.ffill()
        s.iloc[:warmup] = np.nan
        out.append(s.clip(lo, hi).to_numpy())
    return out


# ------------------------------------------------------------ correctness


@pytest.mark.parametrize("seed", range(14))
def test_matches_an_independent_event_list(seed):
    close = _frame(seed)
    out = zcperiod(close)
    for col, ref in zip(out.columns, _reference(close)):
        a = out[col].to_numpy()
        assert (np.isnan(a) == np.isnan(ref)).all()
        assert np.nanmax(np.abs(a - ref)) == 0


@pytest.mark.parametrize("p", [10, 20, 40])
def test_a_sine_reads_p_on_half_and_alternates_around_p_on_qtr(p):
    """Both QTR levels are asserted: an earlier version checked only the
    median, which lands on the lower level and hid the upper one."""
    out = zcperiod(Series(100 + np.sin(2 * np.pi * np.arange(1000) / p))).iloc[500:]
    assert (out.iloc[:, 0] - p).abs().max() < 1e-4
    # A one-bar difference leads by 90 - 180/p degrees, so the gaps alternate.
    low, high = (out.iloc[:, 1] - (p - 2)).abs() < 0.01, (out.iloc[:, 1] - (p + 2)).abs() < 0.01
    assert (low | high).all()
    assert low.sum() >= 200 and high.sum() >= 200


def _flat_start():
    """c and q are exactly 0 at bar 49, so both signs there are 0."""
    close = _frame(3)
    close.iloc[:50] = close.iloc[0]
    return close


def _equals_reference(out, ref):
    return all(np.array_equal(out[col].to_numpy(), r, equal_nan=True) for col, r in zip(out.columns, ref))


ZERO_SIGN_MUTANTS = {
    "no_zero_guard_i": ("new_i != sgn_i and sgn_i != 0", "new_i != sgn_i"),
    "no_zero_guard_q": ("new_q != sgn_q and sgn_q != 0", "new_q != sgn_q"),
}


@pytest.mark.parametrize("tag", sorted(ZERO_SIGN_MUTANTS))
def test_a_zero_sign_is_never_a_crossing(tag):
    close = _flat_start()
    ref = _reference(close)
    assert _equals_reference(zcperiod(close), ref)
    assert not _equals_reference(_load_mutant(*ZERO_SIGN_MUTANTS[tag], tag).zcperiod(close), ref)


def test_warmup_and_bounds():
    out = zcperiod(_frame(3))
    assert out.iloc[:50].isna().all().all()
    assert out.iloc[:, 0].first_valid_index() >= 50 and out.iloc[:, 1].first_valid_index() >= 50
    v = out.dropna()
    assert ((v >= 2) & (v <= 100)).all().all()


def test_a_non_finite_close_stops_the_output_there():
    close = _frame(3)
    close.iloc[800] = np.nan
    out = zcperiod(close)
    assert out.iloc[800:].isna().all().all()
    pd.testing.assert_frame_equal(out.iloc[:800], zcperiod(close.iloc[:800]))


def test_short_series_and_bad_arguments():
    assert zcperiod(_frame(1, 50)) is None            # needs warmup + 1 bars
    assert list(zcperiod(_frame(1), alpha=-1).columns) == ["ZCPERIOD_HALF_A7", "ZCPERIOD_QTR_A7"]
    assert list(zcperiod(_frame(1), alpha=0.1).columns) == ["ZCPERIOD_HALF_A10", "ZCPERIOD_QTR_A10"]
    for bad in (dict(period_min=200), dict(period_min=100), dict(period_min=9, period_max=5)):
        pd.testing.assert_frame_equal(zcperiod(_frame(1), **bad), zcperiod(_frame(1)))
    custom = zcperiod(_frame(1), warmup=30, period_min=3, period_max=40)
    assert list(custom.columns)[0] == "ZCPERIOD_HALF_A7_30_3_40"
    assert custom.iloc[:30].isna().all().all() and custom.dropna().max().max() <= 40


# -------------------------------------------------------------- causality


_REAL = importlib.import_module("pandas_ta.cycles.zcperiod")


def _load_mutant(old, new, tag):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType(f"_zcperiod_mutant_{tag}")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


# Causality mutants (Gate B): each reads or writes across a bar.
LOOKAHEAD_MUTANTS = {
    "input_lookahead": ("x = close.to_numpy(dtype=float)", "x = close.shift(-1).to_numpy(dtype=float)"),
    "write_half": ("half[t] = h", "half[t - 1] = h"),
    "write_qtr": ("qtr[t] = k", "qtr[t - 1] = k"),
}

# Correctness mutants the issue names (Gate A): each must DIFFER from the reference.
MATH_MUTANTS = {
    "drop_half_factor": ("h = 2.0 * (ts - prev[who])", "h = 1.0 * (ts - prev[who])"),
    "drop_qtr_factor": ("k = 4.0 * (ts - prev_any)", "k = 1.0 * (ts - prev_any)"),
    "no_interpolation": ("ts = (t - 1) + y0 / (y0 - y1)", "ts = float(t)"),
    "previous_bar_time": ("ts = (t - 1) + y0 / (y0 - y1)", "ts = float(t - 1)"),
}

OFFSETS = range(60, 1100, 5)  # 208 offsets


def _leaks(fn):
    """Count offsets `j` at which rewriting bars >= j moves any bar < j."""
    close = _frame(3)
    base = fn(close)
    other = _frame(4)
    hits = 0
    for j in OFFSETS:
        pert = close.copy()
        pert.iloc[j:] = other.iloc[j:].values
        out = fn(pert)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all().all():
            hits += 1
            continue
        m = a.notna()
        if (a.where(m, 0.0) != b.where(m, 0.0)).any().any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(zcperiod) == 0


@pytest.mark.parametrize("tag", sorted(LOOKAHEAD_MUTANTS))
def test_mutant_is_caught(tag):
    mod = _load_mutant(*LOOKAHEAD_MUTANTS[tag], tag)
    close = _frame(3)
    assert not mod.zcperiod(close).equals(zcperiod(close))  # live
    assert _leaks(mod.zcperiod) == EXPECTED_CAUGHT[tag]     # caught


@pytest.mark.parametrize("tag", sorted(MATH_MUTANTS))
def test_math_mutant_differs_from_the_reference(tag):
    mod = _load_mutant(*MATH_MUTANTS[tag], tag)
    close = _frame(3)
    ref = _reference(close)
    real, mut = zcperiod(close), mod.zcperiod(close)
    assert np.allclose(real.iloc[:, 0].fillna(-1), np.nan_to_num(ref[0], nan=-1), atol=1e-9)
    assert not (np.allclose(mut.iloc[:, 0].fillna(-1), np.nan_to_num(ref[0], nan=-1), atol=1e-9)
                and np.allclose(mut.iloc[:, 1].fillna(-1), np.nan_to_num(ref[1], nan=-1), atol=1e-9))


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _frame(3)
    base, scaled = zcperiod(close), zcperiod(close * k)
    assert (base.isna() == scaled.isna()).all().all()
    m = base.notna()
    assert (base.where(m, 0.0) == scaled.where(m, 0.0)).all().all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _frame(3)
    base, scaled = zcperiod(close), zcperiod(close * k)
    assert (base.isna() == scaled.isna()).all().all()
    assert (base - scaled).abs().max().max() < 1e-9


def test_scale_column_fires_and_is_not_constant():
    out = zcperiod(_frame(3))
    for col in out:
        v = out[col].dropna()
        assert 0 < len(v) < len(out)
        assert v.nunique() > 100
        assert 0 < int((v > v.median()).sum()) < len(v)


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _frame(3, 300)
    df = DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0})
    assert "zcperiod" in ta.Category["cycles"]
    out = df.ta.zcperiod(append=False)
    assert list(out.columns) == ["ZCPERIOD_HALF_A7", "ZCPERIOD_QTR_A7"]
    pd.testing.assert_frame_equal(out, zcperiod(close))


def test_the_accessor_forwards_every_parameter():
    close = _frame(3, 300)
    df = DataFrame({"close": close})
    kw = dict(alpha=0.1, warmup=30, period_min=3, period_max=40, offset=2)
    pd.testing.assert_frame_equal(df.ta.zcperiod(append=False, **kw), zcperiod(close, **kw))


# Offsets (of 208) at which each mutant is caught: measured, frame 3 rewritten from `j` by frame 4.
EXPECTED_CAUGHT = {"input_lookahead": 177, "write_half": 169, "write_qtr": 167}
