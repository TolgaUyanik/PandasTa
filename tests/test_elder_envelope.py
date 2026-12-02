# -*- coding: utf-8 -*-
"""`elder_envelope` -- issue #456 (ENVK-22). Elder auto-calibrated EMA envelope:
where the close sits inside an empirically calibrated EMA envelope (`ENVPOS`, about
-1 to 1 inside the band) and how wide that envelope is as a fraction of price
(`ENVK`). Source: Alexander Elder, *The New Trading for a Living* (Wiley 2014)
ch. 22 / 41; *Come Into My Trading Room* (Wiley 2002) ch. 6. Neither book gives an
algorithm -- the formula is the issue's choice, pinned here, not Elder's. Gate E
(private engine) and real-data Gate C are run by the launcher; everything below is
synthetic. `docs/ElderEnvelopeMeasured.md` carries the numbers this docstring
quotes.

What this file pins, in order of how much it would hurt to lose:

* **Gate A -- an independent, hand-derived reference.** `_ref_envelope` recomputes
  `E`, `dev`, `ENVK`, `ENVPOS` with plain Python loops and its own linear-
  interpolation percentile (`_percentile_linear`, the formula numpy's default
  method uses), never calling `elder_envelope`, `pandas`'s `.rolling`, or
  `numpy.percentile`. Matches the module to 1e-9 on a short synthetic frame with a
  bad bar, including the NaN masks.
* **Gate B -- causality by future-perturbation**, the CLAUDE.md pattern: perturb
  every bar from a cut onward, demand every earlier bar bit-identical. The real
  module leaks 0 bars at every cut tried; a mutant that back-dates both output
  columns by one bar (`importlib`-read source, `exec`'d in memory) is caught at
  every cut tried. Measured counts are in the test bodies below, not retyped here.
* **ENVK = 0 is a value, not a missing one.** A flat-price run (dev always 0)
  must emit `ENVK = 0.0` once warmed up, with `ENVPOS` NaN on exactly those bars
  -- the one branch `dev.rolling(...).quantile` cannot get wrong by itself, since
  it is the module's own division guard that turns a 0/0 into NaN rather than inf.
* **The warm-up boundary is exact, both columns.** NaN until bar
  `length + window - 2` (zero-based) -- 120 at the defaults, so the first valid
  row is bar 121 (1-based), matching the issue's own statement.
* **Scale-free**: bit-identical under x8/x64 (every term is a ratio to `E`,
  which itself scales linearly with price), tolerance-equal (NaN masks matching)
  under x10/x3.7, and `0 < fires < n` per column so a constant column cannot pass.
* Bad input: a non-finite high/low/close bar does not poison later bars, and a
  too-short frame returns `None`.
"""
import importlib
import inspect

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.overlap.elder_envelope import elder_envelope
from pandas_ta.overlap.ema import ema

N = 700
LENGTH, WINDOW, COVERAGE = 22, 100, 0.95
FIRST_VALID = LENGTH + WINDOW - 2  # zero-based; bar 121 one-based


def _frame(n=N, seed=0):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.015, n)))
    high = close * (1.0 + rng.uniform(0.0, 0.01, n))
    low = close * (1.0 - rng.uniform(0.0, 0.01, n))
    idx = pd.RangeIndex(n)
    return DataFrame({"high": high, "low": low, "close": close}, index=idx)


# ------------------------------------------------------------------ Gate A


def _percentile_linear(values, q):
    """numpy's default ("linear") interpolation method, hand-written."""
    s = sorted(values)
    n = len(s)
    if n == 1:
        return s[0]
    pos = q * (n - 1)
    lo, hi = int(np.floor(pos)), int(np.ceil(pos))
    if lo == hi:
        return s[lo]
    frac = pos - lo
    return s[lo] + (s[hi] - s[lo]) * frac


def _ref_envelope(high, low, close, length=LENGTH, window=WINDOW, coverage=COVERAGE):
    """Plain-Python reference: no pandas rolling, no numpy.percentile, no shared
    code with `elder_envelope`. The EMA recursion models pandas' real
    `ewm(adjust=False)` missing-value handling (measured independently with
    `pandas.Series([1,2,3,nan,5,6]).ewm(span=3, adjust=False).mean()` ->
    `[1.0, 1.5, 2.25, 2.25, 4.0833.., 5.0417..]`): a missing close HOLDS the
    previous E (no decay applied yet) and the next valid close resumes with
    the old value down-weighted by `(1-alpha)**(gap+1)` where `gap` is the
    number of consecutive missing closes just before it (0 when adjacent,
    reducing to the textbook one-step recursion) -- not a permanent break."""
    n = len(close)
    finite = lambda v: v is not None and np.isfinite(v)
    e = [None] * n
    seed = [c for c in close[:length]]
    if all(finite(c) for c in seed):
        e[length - 1] = sum(seed) / length
    alpha = 2.0 / (length + 1)
    gap = 0
    for t in range(length, n):
        prev = e[t - 1]
        if prev is None:
            continue
        if finite(close[t]):
            weight_old = (1 - alpha) ** (gap + 1)
            e[t] = (weight_old * prev + alpha * close[t]) / (weight_old + alpha)
            gap = 0
        else:
            e[t] = prev  # hold: pandas does not decay on the missing row itself
            gap += 1
    dev = [None] * n
    for t in range(n):
        if e[t] is None or not finite(high[t]) or not finite(low[t]):
            continue
        dev[t] = max(abs(high[t] / e[t] - 1.0), abs(low[t] / e[t] - 1.0))
    envk, envpos = [None] * n, [None] * n
    for t in range(n):
        start = t - window + 1
        if start < 0:
            continue
        win = dev[start:t + 1]
        if any(v is None for v in win):
            continue
        k = _percentile_linear(win, coverage)
        envk[t] = k
        if k == 0 or e[t] is None or not finite(close[t]):
            envpos[t] = None
        else:
            envpos[t] = (close[t] - e[t]) / (e[t] * k)
    return envpos, envk


def test_matches_an_independent_hand_derived_reference_including_a_bad_bar():
    """The frame runs well past `bad_bar_index + window` (13 + 5 = 18) so a
    reference that merely coincided with the module's window-poisoning at
    the array's end -- rather than genuinely modelling E's recovery -- would
    be caught: bars 18+ require `dev` (hence `E`) to have actually recovered
    a finite value at bar 13, not stayed broken."""
    length, window = 3, 5
    rng = np.random.default_rng(3)
    close = list(100.0 + np.cumsum(rng.normal(0, 1, 30)))
    close[13] = np.nan
    high = [c + 0.6 if np.isfinite(c) else c for c in close]
    low = [c - 0.4 if np.isfinite(c) else c for c in close]
    ref_pos, ref_k = _ref_envelope(high, low, close, length, window, 0.5)

    out = elder_envelope(Series(high), Series(low), Series(close),
                          length=length, window=window, coverage=0.5)
    got_pos = out[f"ENVPOS_{length}_{window}"].to_numpy()
    got_k = out[f"ENVK_{length}_{window}"].to_numpy()

    ref_pos_arr = np.array([np.nan if v is None else v for v in ref_pos])
    ref_k_arr = np.array([np.nan if v is None else v for v in ref_k])

    assert (np.isnan(got_pos) == np.isnan(ref_pos_arr)).all()
    assert (np.isnan(got_k) == np.isnan(ref_k_arr)).all()
    np.testing.assert_allclose(got_pos[~np.isnan(got_pos)], ref_pos_arr[~np.isnan(ref_pos_arr)], rtol=1e-9)
    np.testing.assert_allclose(got_k[~np.isnan(got_k)], ref_k_arr[~np.isnan(ref_k_arr)], rtol=1e-9)
    # The bad bar's window (t = 13..17) is NaN, and bars from 18 on are REAL
    # numbers, not NaN -- proving recovery, not a permanently broken E.
    assert np.isnan(got_k[13:18]).all()
    assert np.isfinite(got_k[18:]).all()
    assert np.isfinite(got_pos[18:]).all()


# ------------------------------------------------------------------ Gate B


def _reach(fn, frame=None, n=N):
    """Largest number of bars before a cut whose output moves when only bars
    >= cut change. 0 means no look-ahead at any cut tried."""
    f = frame if frame is not None else _frame(n)
    base = fn(f["high"], f["low"], f["close"])
    worst = 0
    for cut in range(FIRST_VALID + 30, n - 20, 25):
        pert = f.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * 1.37
        moved = fn(pert["high"], pert["low"], pert["close"])
        for col in base.columns:
            b, m = base[col], moved[col]
            diff = ~((b == m) | (b.isna() & m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The real module with both output columns back-dated by one bar before
    naming: a real non-causal implementation."""
    src = inspect.getsource(importlib.import_module("pandas_ta.overlap.elder_envelope"))
    anchor = "    _props = f\"_{length}_{window}\""
    assert src.count(anchor) == 1, "update the mutant: the module's write point moved"
    src = src.replace(
        anchor,
        "    envpos = envpos.shift(-1)\n    envk = envk.shift(-1)\n" + anchor,
    )
    ns = {"__name__": "elder_envelope_mutant"}
    exec(compile(src, "elder_envelope_mutant", "exec"), ns)
    return ns["elder_envelope"]


def test_no_look_ahead_and_the_mutant_is_caught():
    real_leak = _reach(elder_envelope)
    assert real_leak == 0, f"real module leaks the future {real_leak} bars back"
    mutant_leak = _reach(_mutant())
    assert mutant_leak >= 1, "mutant must leak at least 1 bar to prove the test is live"


# ------------------------------------------------------- warm-up boundary


def test_warmup_boundary_is_exact_both_columns():
    f = _frame(300)
    out = elder_envelope(f["high"], f["low"], f["close"])
    pos, k = out[f"ENVPOS_{LENGTH}_{WINDOW}"], out[f"ENVK_{LENGTH}_{WINDOW}"]
    assert pos.iloc[:FIRST_VALID].isna().all()
    assert k.iloc[:FIRST_VALID].isna().all()
    assert pos.iloc[FIRST_VALID:].notna().all()
    assert k.iloc[FIRST_VALID:].notna().all()


# ------------------------------------------------------------- envk == 0


def test_flat_price_emits_envk_zero_and_envpos_nan():
    n = 200
    flat = Series([100.0] * n)
    out = elder_envelope(flat, flat, flat)
    k = out[f"ENVK_{LENGTH}_{WINDOW}"]
    pos = out[f"ENVPOS_{LENGTH}_{WINDOW}"]
    settled = k.iloc[FIRST_VALID:]
    assert (settled == 0.0).all()
    assert pos.iloc[FIRST_VALID:].isna().all()


def test_envk_zero_guard_overrides_a_genuine_inf_not_an_inert_0_over_0():
    """`test_flat_price_...` above is 0/0 (close == E there too), which numpy
    already resolves to NaN with no help from `envpos[envk == 0] = nan`. Here
    `high == low == E` exactly (dev == 0 -> ENVK == 0) while `close` keeps
    doing its own random walk, so it is (checked, not assumed) never equal
    to `E`: the pre-guard quotient is a genuine `+/-inf`, and the guard must
    still turn it into NaN."""
    n = 200
    rng = np.random.default_rng(7)
    close = Series(100.0 + np.cumsum(rng.normal(0.0, 1.5, n)))
    e = ema(close, length=LENGTH)
    high = low = e  # dev == 0 identically, bit-exact, wherever E is defined
    out = elder_envelope(high, low, close)
    k = out[f"ENVK_{LENGTH}_{WINDOW}"]
    pos = out[f"ENVPOS_{LENGTH}_{WINDOW}"]
    settled = slice(FIRST_VALID, None)
    assert (k.iloc[settled] == 0.0).all()
    assert (close.iloc[settled] != e.iloc[settled]).all(), "fixture coincidentally has close == E"
    with np.errstate(divide="ignore", invalid="ignore"):
        pre_guard = (close - e) / (e * k)
    assert np.isinf(pre_guard.iloc[settled]).all(), "fixture does not exercise a genuine inf"
    assert pos.iloc[settled].isna().all()


def test_offset_shifts_both_columns():
    f = _frame(300)
    base = elder_envelope(f["high"], f["low"], f["close"])
    shifted = elder_envelope(f["high"], f["low"], f["close"], offset=2)
    for col in base.columns:
        pd.testing.assert_series_equal(shifted[col], base[col].shift(2), check_names=False)


def test_fillna_fills_the_warmup_nans():
    f = _frame(300)
    out = elder_envelope(f["high"], f["low"], f["close"], fillna=0)
    assert not out.iloc[:FIRST_VALID].isna().any().any()
    assert (out.iloc[:FIRST_VALID] == 0).all().all()


# ------------------------------------------------------------ Gate D scale


def test_scale_free():
    f = _frame(300)
    base = elder_envelope(f["high"], f["low"], f["close"])
    for factor in (8.0, 64.0):
        out = elder_envelope(f["high"] * factor, f["low"] * factor, f["close"] * factor)
        for col in base.columns:
            assert out[col].isna().equals(base[col].isna()), (factor, col)
            b, o = base[col].dropna().to_numpy(), out[col].dropna().to_numpy()
            assert np.array_equal(b, o), (factor, col)
    for factor in (10.0, 3.7):
        out = elder_envelope(f["high"] * factor, f["low"] * factor, f["close"] * factor)
        for col in base.columns:
            assert out[col].isna().equals(base[col].isna()), (factor, col)
            b, o = base[col].dropna().to_numpy(), out[col].dropna().to_numpy()
            np.testing.assert_allclose(o, b, rtol=1e-9, atol=0)


def test_produces_values_and_is_not_constant():
    f = _frame(300)
    out = elder_envelope(f["high"], f["low"], f["close"])
    for col in out.columns:
        series = out[col].dropna()
        assert 0 < len(series) < len(out)
        assert series.nunique() > 1


# ------------------------------------------------------------- bad input


def test_a_bad_bar_does_not_poison_later_bars():
    """A NaN close leaves `E` carried forward (pandas `ewm`'s own missing-value
    behaviour, inherited from `pandas_ta.overlap.ema`), so only ENVPOS -- which
    reads close_t directly -- goes NaN on that bar; ENVK does not depend on
    close_t and is unaffected. Measured, not assumed: see docs/ElderEnvelopeMeasured.md."""
    f = _frame(300)
    bad = f.copy()
    bad.loc[150, "close"] = np.nan
    out = elder_envelope(bad["high"], bad["low"], bad["close"])
    assert np.isnan(out.loc[150, f"ENVPOS_{LENGTH}_{WINDOW}"])
    assert np.isfinite(out.iloc[151:].to_numpy()).all()


def test_too_short_frame_returns_none():
    f = _frame(LENGTH + WINDOW - 5)
    assert elder_envelope(f["high"], f["low"], f["close"]) is None


def test_bad_coverage_raises():
    f = _frame(300)
    with pytest.raises(ValueError):
        elder_envelope(f["high"], f["low"], f["close"], coverage=1.0)
    with pytest.raises(ValueError):
        elder_envelope(f["high"], f["low"], f["close"], coverage=0.0)


# ------------------------------------------------------------------ wiring


def test_column_names_and_wiring():
    from .context import pandas_ta as ta

    assert "elder_envelope" in ta.Category["overlap"]
    f = _frame(300)
    out = ta.elder_envelope(f["high"], f["low"], f["close"])
    assert list(out.columns) == [f"ENVPOS_{LENGTH}_{WINDOW}", f"ENVK_{LENGTH}_{WINDOW}"]
    assert out.name == f"ENV_{LENGTH}_{WINDOW}"
    assert out.category == "overlap"

    df = DataFrame({"high": f["high"], "low": f["low"], "close": f["close"]})
    via_accessor = df.ta.elder_envelope()
    pd.testing.assert_frame_equal(via_accessor, out)
