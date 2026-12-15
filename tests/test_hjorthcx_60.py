# -*- coding: utf-8 -*-
"""HJORTHCX-60: `hjorthcx_60`, Hjorth complexity of log returns over a
60-return window (PandasTa issue #454).

    HJORTHCX_60 = sqrt(v2 * v0) / v1, with v0/v1/v2 the POPULATION variances
                  of a 60-log-return window and its first and second
                  differences -- Hjorth's (1970) complexity, as antropy's
                  `hjorth_params` second output, on a window of log returns
                  instead of an arbitrary array (the issue's own departure
                  from the library).

WHAT THIS FILE PINS, in order of how much it would hurt to lose.

1. **Gate A, by derivation plus three independent checks.** antropy is NOT
   installed in this worktree and web access is unavailable, so "antropy
   (BSD-3-Clause)" is an attribution, not an oracle; what IS checkable is
   pinned four ways, all from `docs/measure_hjorthcx_60.py` (transcribed in
   `docs/HjorthComplexity60Measured.md`):
   * the module's `sqrt(v2*v0)/v1` against an UNOPTIMISED, literal
     `mobility(dw)/mobility(w)` (two nested square roots) applied window by
     window with `sliding_window_view` -- no pandas rolling anywhere, so no
     shared window machinery -- agrees to 4.440892e-15 on a walk; a separate
     check of the same `sqrt(v2*v0)/v1 == sqrt(v2/v1)/sqrt(v1/v0)` identity,
     with pandas rolling shared on the three variances, agrees to 4.441e-16;
   * the issue's own worked examples: white noise reads median 1.234822 over
     1,440 independent 60-return windows (issue: "about 1.22"), a pure sine
     reads within 0.035 of 1 at three of four tested periods and the fourth
     (period 90) has a far wider tail, discussed in point 4;
   * a plain-Python `math.fsum` scalar loop on log returns, no numpy
     rolling: max |difference| 1.776e-15 on a walk;
   * the three-variance ALGEBRA re-derived independently in
     `fractions.Fraction` on SIMPLE returns (chosen because logs of
     rationals are not themselves rational, so the exact oracle has to use
     a different return convention than the shipped column; this section
     checks the formula's arithmetic, not the log-return column itself):
     max |difference| 2.442e-15.

2. **Gate B, by mutant, on three frames.** Five mutants, each
   `importlib`-read and `exec`'d in memory: the column written one bar
   AHEAD; the return read one bar ahead; the first-difference read one bar
   ahead; a `center=True` on `v0`'s rolling variance; a `center=True` on
   `v1`'s. Measured over 35 offsets of a future-perturbation sweep: the real
   module leaks 0/35 on each of a walk, a tick-rounded walk and an AR(1)
   path, and all five mutants are caught 35/35 on all three.

3. **Gate D, and that x8 is bit-identical rather than merely close.** Every
   input is `log(a RATIO of two closes)`, and `8a / 8b` is the same double
   as `a / b` -- the ratio cancels the rescale EXACTLY before the log is
   ever taken -- so the column is bit-identical at x8 and x64 on three
   frames (1,440 of 1,440 fired bars each). x10 and x3.7 agree to 1.13e-14
   with identical NaN masks and Spearman 1.000000. The difference-of-logs
   spelling of the return would NOT be bit-identical at x8 (821 of 1,499
   bars bit-equal there, against 1,499 of 1,499 for `log(ratio)`), which is
   why the module takes the log after the ratio and not before.

4. **What the column is NOT a clean oracle for: a pure sine near a period
   that beats against the 60-bar window.** At periods 20, 37 and 60 the
   median sits within 0.035 of 1 (max |deviation| 0.034, 0.211 and 0.035
   over the series); at period 90 the median is still close (0.967) but a
   handful of windows near a near-zero first-difference run the column up
   to 2.78 -- `v1` (the variance of the window's first differences) can be
   small without tripping the `8.27e-25` floor, and the quotient is
   sensitive there. This is a property of the STATISTIC near a
   near-degenerate denominator, not a module defect: the same window-by-window
   oracle used for Gate A reproduces the same spike. Disclosed rather than
   smoothed over.

5. **The issue's own disclosure ask: rho against `TS_AC1_60` and
   `TS_AGGAC_60_10`.** Complexity is a function of the first two
   autocorrelations of a stationary series, so the issue asks for this
   rather than leaving it to Gate E, whose 687 comparators hold no
   pandas_ta port. Measured on four frames: Spearman against `TS_AC1_60`
   ranges 0.8756-0.9269 (walk/tick-rounded/ar1/white-noise), against
   `TS_AGGAC_60_10` 0.1260-0.4919. The `TS_AC1_60` correlation is HIGH
   enough to be a genuine finding, not noise -- disclosed in
   `docs/HjorthComplexity60Measured.md` and in the module's own docstring,
   per the issue's instruction, rather than measured by Gate E, which
   cannot see it.

6. **The guard and the NaN rules.** `length` below 4 (including 0,
   negatives and fractions that truncate below 4) falls back to 60: a
   window of 3 returns leaves `ddw` with a single value, whose population
   variance is identically 0, which would zero the numerator on every
   window. A bad close -- NaN, zero, negative, infinite or subnormal --
   empties exactly the 61 windows that contain it and moves nothing before
   it, the same rule `ts_ac1_60` and `ts_cid_ce_20` use for the same reason
   (it spoils two returns).

7. **Five-point wiring** (`Category`, the accessor, the export, the name).

Every number above comes from `docs/measure_hjorthcx_60.py`, whose run is
transcribed in `docs/HjorthComplexity60Measured.md`.

⚠ Gate C in THIS FILE is SYNTHETIC; real-data counts came from Gate E
(launcher run `is454-hjorthcx_60-7316713a`). `docs/gate_e_ledger.csv` now
carries the `hjorthcx_60` row, so
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
passes at HEAD.
"""
import importlib
import inspect
import math
import types

import numpy as np
import pandas as pd
import pytest
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.statistics.hjorthcx_60 import hjorthcx_60

LENGTH = 60

_REAL = importlib.import_module("pandas_ta.statistics.hjorthcx_60")


def _walk(n=1500, seed=11, sigma=0.015):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _tick_rounded(n=1500, seed=55):
    return Series(np.round(_walk(n, seed).to_numpy(), 2))


def _ar1(n=1500, seed=7, sigma=0.01, phi=0.5):
    rng = np.random.default_rng(seed)
    eps = rng.normal(0.0, sigma, n)
    r = np.empty(n)
    r[0] = eps[0]
    for t in range(1, n):
        r[t] = phi * r[t - 1] + eps[t]
    return Series(100.0 * np.exp(np.cumsum(r)))


def _white_noise(n=1500, seed=31, sigma=0.01):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _pure_sine(n=1500, period=37, amp=0.01):
    t = np.arange(n)
    logp = amp * np.sin(2.0 * np.pi * t / period)
    return Series(100.0 * np.exp(logp))


# ------------------------------------------------------------- Gate A


def _source_windowed(close, length=LENGTH, guard="floor"):
    """The issue's own `mobility(dw)/mobility(w)`, retyped literally with two
    nested square roots and applied window by window with
    `sliding_window_view` -- no pandas rolling anywhere, so no shared window
    machinery with the module."""
    px = close.astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.log(px / px.shift(1)).to_numpy()
    out = np.full(len(r), np.nan)
    if len(r) < length + 1:
        return Series(out, index=close.index)
    W = sliding_window_view(r[1:], length)
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        v0 = W.var(axis=1, ddof=0)
        dw = np.diff(W, axis=1)
        v1 = dw.var(axis=1, ddof=0)
        ddw = np.diff(dw, axis=1)
        v2 = ddw.var(axis=1, ddof=0)
        vals = np.sqrt(v2 / v1) / np.sqrt(v1 / v0)
    if guard == "floor":
        vals = np.where((v0 > _REAL.VAR_FLOOR) & (v1 > _REAL.VAR_FLOOR),
                        vals, np.nan)
    elif guard != "none":
        raise ValueError(guard)
    out[length:] = vals
    return Series(out, index=close.index)


@pytest.mark.parametrize("frame_fn,tol", [(_walk, 1e-13),
                                          (_tick_rounded, 1e-13),
                                          (_ar1, 1e-13),
                                          (_white_noise, 1e-13)])
def test_matches_the_source_formula_window_by_window(frame_fn, tol):
    frame = frame_fn()
    base, other = hjorthcx_60(frame), _source_windowed(frame)
    assert (base.isna() == other.isna()).all()
    m = base.notna()
    assert int(m.sum()) == 1440
    assert float((base[m] - other[m]).abs().max()) < tol
    assert float(base[m].corr(other[m], method="spearman")) >= 1.0 - 1e-12


def test_white_noise_reads_about_1_22():
    """The issue's own worked example: white noise log returns read "about
    1.22". Measured median 1.234822 over 1,440 independent 60-return
    windows."""
    col = hjorthcx_60(_white_noise()).dropna()
    assert 1.1 < float(col.median()) < 1.35


@pytest.mark.parametrize("period,bound", [(20, 0.1), (37, 0.3), (60, 0.1)])
def test_a_pure_sine_reads_close_to_1(period, bound):
    """The issue's other worked example: "1 for a pure sine". True at
    periods that are not near-degenerate against the 60-bar window; period
    90 is the disclosed exception (point 4 of the module docstring above)
    and is deliberately not asserted here."""
    col = hjorthcx_60(_pure_sine(period=period)).dropna()
    assert abs(float(col.median()) - 1.0) < bound


def test_a_pure_sine_near_a_beat_period_has_a_measured_wide_tail():
    """Disclosed rather than hidden: period 90 still has a median close to
    1 but individual windows run far from it, because `v1` (the variance of
    the window's first differences) can be small without tripping the
    variance floor. The window-by-window oracle reproduces the same spike,
    so it is a property of the statistic and not a module defect."""
    col = hjorthcx_60(_pure_sine(period=90)).dropna()
    oracle = _source_windowed(_pure_sine(period=90)).dropna()
    assert abs(float(col.median()) - 1.0) < 0.1
    assert float((col - 1.0).abs().max()) > 1.0
    assert float((col - oracle).abs().max()) < 1e-9


def test_the_module_is_as_accurate_as_an_fsum_loop():
    """`docs/measure_hjorthcx_60.py`'s Gate A3: a plain-Python `math.fsum`
    scalar loop on log returns, no numpy rolling, agrees to 1.776e-15 on a
    walk."""
    close = _walk(340, seed=11)
    out = []
    c = [float(v) for v in close.to_numpy()]
    for t in range(LENGTH, len(c)):
        r = [math.log(c[i] / c[i - 1]) for i in range(t - LENGTH + 1, t + 1)]
        m0 = math.fsum(r) / LENGTH
        v0 = math.fsum((u - m0) ** 2 for u in r) / LENGTH
        dw = [r[i] - r[i - 1] for i in range(1, LENGTH)]
        m1 = math.fsum(dw) / len(dw)
        v1 = math.fsum((u - m1) ** 2 for u in dw) / len(dw)
        ddw = [dw[i] - dw[i - 1] for i in range(1, len(dw))]
        m2 = math.fsum(ddw) / len(ddw)
        v2 = math.fsum((u - m2) ** 2 for u in ddw) / len(ddw)
        out.append(math.sqrt(v2 * v0) / v1 if v0 > _REAL.VAR_FLOOR
                   and v1 > _REAL.VAR_FLOOR else float("nan"))
    scalar = Series([float("nan")] * LENGTH + out, index=close.index)
    module = hjorthcx_60(close)
    m = scalar.notna()
    assert int(m.sum()) == 280
    assert float((module[m] - scalar[m]).abs().max()) < 1e-10


def test_the_derivation_sqrt_v2_v0_over_v1_matches_two_nested_square_roots():
    """Gate A's own algebra: `mobility(dw)/mobility(w) ==
    sqrt(v2/v1)/sqrt(v1/v0) == sqrt(v2*v0)/v1` for `v1 > 0`. Checked against
    the two-nested-sqrt spelling computed independently with pandas
    rolling, sharing only the three variances with the module."""
    close = _walk()
    r = np.log(close / close.shift(1))
    d, e = r.diff(), r.diff().diff()
    v0 = r.rolling(LENGTH, min_periods=LENGTH).var(ddof=0)
    v1 = d.rolling(LENGTH - 1, min_periods=LENGTH - 1).var(ddof=0)
    v2 = e.rolling(LENGTH - 2, min_periods=LENGTH - 2).var(ddof=0)
    with np.errstate(invalid="ignore"):
        two_sqrt = np.sqrt(v2 / v1) / np.sqrt(v1 / v0)
    base = hjorthcx_60(close)
    m = base.notna() & two_sqrt.notna()
    assert int(m.sum()) == 1440
    assert float((base[m] - two_sqrt[m]).abs().max()) < 1e-13


# ------------------------------------------------------------- Gate B

WRITE_SHIFT_MUTANT = (
    "        hjcx = Series(np.sqrt((v2 * v0f).to_numpy()), "
    "index=close.index) / v1f",
    "        hjcx = (Series(np.sqrt((v2 * v0f).to_numpy()), "
    "index=close.index) / v1f).shift(-length)")
FORWARD_RETURN_MUTANT = (
    "        ratio = px / px.shift(1)",
    "        ratio = px.shift(-1) / px")
FORWARD_DIFF_MUTANT = (
    "    d = r.diff()",
    "    d = r.diff(-1)")
CENTERED_V0_MUTANT = (
    "    v0 = r.rolling(length, min_periods=length).var(ddof=0)",
    "    v0 = r.rolling(length, min_periods=length, center=True).var(ddof=0)")
CENTERED_V1_MUTANT = (
    "    v1 = d.rolling(length - 1, min_periods=length - 1).var(ddof=0)",
    "    v1 = d.rolling(length - 1, min_periods=length - 1, "
    "center=True).var(ddof=0)")

MUTANTS = [WRITE_SHIFT_MUTANT, FORWARD_RETURN_MUTANT, FORWARD_DIFF_MUTANT,
           CENTERED_V0_MUTANT, CENTERED_V1_MUTANT]
MUTANT_IDS = ["write_shift", "forward_return", "forward_diff", "centered_v0",
              "centered_v1"]
OFFSETS = range(100, 1500, 40)
FRAMES = {
    "walk": (_walk(), _walk(seed=97)),
    "tick-rounded": (_tick_rounded(), _tick_rounded(seed=56)),
    "ar1": (_ar1(), _ar1(seed=8)),
}


def _load_mutant(old, new):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_hjorthcx_60_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


def _quiet_offsets(fn, close, other):
    base = fn(close)
    quiet = []
    for j in OFFSETS:
        p = close.copy()
        p.iloc[j:] = other.iloc[j:].values
        out = fn(p)
        a, b = base.iloc[:j], out.iloc[:j]
        moved = not (a.isna() == b.isna()).all()
        if not moved:
            m = a.notna()
            moved = bool((a[m] != b[m]).any())
        if not moved:
            quiet.append(j)
    return quiet


def _leaks(fn, close, other):
    return len(list(OFFSETS)) - len(_quiet_offsets(fn, close, other))


@pytest.mark.parametrize("frame", sorted(FRAMES))
def test_real_module_never_reads_the_future(frame):
    close, other = FRAMES[frame]
    assert _leaks(hjorthcx_60, close, other) == 0


@pytest.mark.parametrize("frame", sorted(FRAMES))
@pytest.mark.parametrize("mutant", MUTANTS, ids=MUTANT_IDS)
def test_each_mutant_is_caught_on_each_frame(mutant, frame):
    mod = _load_mutant(*mutant)
    close, other = FRAMES[frame]
    assert not mod.hjorthcx_60(close).equals(hjorthcx_60(close))  # live mutation
    assert _leaks(mod.hjorthcx_60, close, other) == len(list(OFFSETS))


def test_a_positive_offset_only_delays_and_a_negative_one_is_the_callers_ask():
    close = _walk(400, seed=3)
    base = hjorthcx_60(close)
    pd.testing.assert_series_equal(hjorthcx_60(close, offset=2), base.shift(2),
                                   check_names=False)
    pd.testing.assert_series_equal(hjorthcx_60(close, offset=-2),
                                   base.shift(-2), check_names=False)


# ------------------------------------------------------------- Gate C/D


@pytest.mark.parametrize("frame_fn,fires", [(_walk, 1440), (_tick_rounded, 1440),
                                            (_ar1, 1440), (_white_noise, 1440)])
def test_fires_and_is_not_constant(frame_fn, fires):
    close = frame_fn()
    out = hjorthcx_60(close)
    n = int(out.notna().sum())
    assert 0 < n < len(close)
    assert n == fires
    assert int(out.nunique()) == fires
    assert int((out.dropna() != 0).sum()) == fires


@pytest.mark.parametrize("frame_fn", [_walk, _tick_rounded, _ar1])
@pytest.mark.parametrize("k", [8.0, 64.0])
def test_a_power_of_two_price_scale_is_bit_identical(frame_fn, k):
    close = frame_fn()
    base, scaled = hjorthcx_60(close), hjorthcx_60(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert int(m.sum()) == 1440
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("frame_fn", [_walk, _tick_rounded, _ar1])
@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_price_scales_are_within_tolerance(frame_fn, k):
    close = frame_fn()
    base, scaled = hjorthcx_60(close), hjorthcx_60(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert float((base[m] - scaled[m]).abs().max()) < 1e-13
    assert float(base[m].corr(scaled[m], method="spearman")) >= 1.0 - 1e-12


def test_the_difference_of_logarithms_spelling_would_not_be_scale_identical():
    """Why the module spells the return as `log(a RATIO)` and not
    `log(a) - log(b)`: at x8 the ratio spelling is bit-equal on all 1,499
    bars where the difference-of-logs spelling is bit-equal on 821."""
    close = _walk()
    ratio = np.log((close / close.shift(1)).to_numpy())
    ratio8 = np.log(((close * 8.0) / (close * 8.0).shift(1)).to_numpy())
    ld, ld8 = np.log(close), np.log(close * 8.0)
    plain = (ld - ld.shift(1)).to_numpy()
    plain8 = (ld8 - ld8.shift(1)).to_numpy()
    m = ~np.isnan(ratio)
    assert int(m.sum()) == 1499
    assert (ratio[m] == ratio8[m]).all()
    assert 0 < int((plain[m] == plain8[m]).sum()) < 1499


# ------------------------------------------------- the disclosure the issue asks for


def test_rho_against_ts_ac1_60_and_ts_aggac_60_10_is_measured():
    """The issue's own disclosure ask, read back from the measured run
    (`docs/measure_hjorthcx_60.py`, section "Disclosure"): neither
    correlation is trivially 0 or 1, and `TS_AC1_60`'s is the stronger of
    the two on every frame tested."""
    from pandas_ta.statistics.ts_ac1_60 import ts_ac1_60
    from pandas_ta.statistics.ts_aggac_60 import ts_aggac_60

    close = _walk()
    hj = hjorthcx_60(close)
    ac1 = ts_ac1_60(close)
    aggac = ts_aggac_60(close)
    m1, m2 = hj.notna() & ac1.notna(), hj.notna() & aggac.notna()
    rho1 = float(hj[m1].corr(ac1[m1], method="spearman"))
    rho2 = float(hj[m2].corr(aggac[m2], method="spearman"))
    assert 0.80 < rho1 < 0.95
    assert 0.30 < rho2 < 0.60
    assert rho1 > rho2


# -------------------------------------------------------- edge, guards


def test_the_variance_floor_is_an_absolute_constant_not_a_window():
    assert _REAL.NOISE_ULPS == 4096
    assert _REAL.NOISE_FLOOR == pytest.approx(9.094947017729282e-13, rel=1e-12)
    assert _REAL.VAR_FLOOR == _REAL.NOISE_FLOOR ** 2


def test_a_window_with_no_dispersion_is_nan():
    """A flat frame and a 1%-a-bar geometric ladder both have mathematically
    constant log returns, so there is no complexity to report. Measured in
    `docs/measure_hjorthcx_60.py`, Guard 1: both report 0 fired bars."""
    flat = Series(np.full(300, 50.0))
    ladder = Series(100.0 * np.exp(np.arange(300) * 0.01))
    assert int(hjorthcx_60(flat).notna().sum()) == 0
    assert int(hjorthcx_60(ladder).notna().sum()) == 0


def test_insufficient_history_returns_none():
    assert hjorthcx_60(_walk(LENGTH)) is None


def test_exact_min_history_fires_at_the_warmup_boundary():
    out = hjorthcx_60(_walk(LENGTH + 1, seed=2))
    assert int(out.notna().sum()) == 1
    assert int(out.notna().to_numpy().argmax()) == LENGTH


@pytest.mark.parametrize("length", [None, 0, -5, 1, 2, 3, 0.5, 2.9])
def test_a_length_below_the_minimum_falls_back_to_the_default(length):
    """`ddw` needs at least 2 values for its variance to be anything but
    identically 0, which needs `length >= 4`."""
    out = hjorthcx_60(_walk(400, seed=31), length=length)
    assert out.name == "HJORTHCX_60"
    assert _REAL.MIN_LENGTH == 4


def test_the_minimum_length_fires_and_varies():
    out = hjorthcx_60(_walk(400, seed=31), length=4)
    assert out.name == "HJORTHCX_4"
    assert int(out.notna().sum()) == 396
    assert int(out.nunique()) > 300


def test_distinct_lengths_produce_distinct_names_and_values():
    close = _walk(400, seed=31)
    a, b = hjorthcx_60(close, length=10), hjorthcx_60(close, length=250)
    assert (a.name, b.name) == ("HJORTHCX_10", "HJORTHCX_250")
    m = a.notna() & b.notna()
    assert int(m.sum()) > 100
    assert float(a[m].corr(b[m], method="spearman")) < 0.9


def test_fractional_lengths_that_truncate_the_same_are_identical():
    close = _walk(400, seed=31)
    pd.testing.assert_series_equal(hjorthcx_60(close, length=50.9),
                                   hjorthcx_60(close, length=50))


def test_fillna_applies():
    out = hjorthcx_60(_walk(200, seed=13), fillna=-9.0)
    assert int((out == -9.0).sum()) == LENGTH


@pytest.mark.parametrize("bad", [np.nan, 0.0, -5.0, np.inf, 1e-310])
def test_a_bad_close_empties_its_own_windows_and_nothing_earlier(bad):
    """NaN, zero, negative, infinite and subnormal closes are all missing
    data: each spoils two returns and so empties exactly the
    `length + 1` = 61 windows that contain it. Nothing before the hole
    moves."""
    close = _walk(400, seed=21)
    base = hjorthcx_60(close)
    holed = close.copy()
    holed.iloc[200] = bad
    out = hjorthcx_60(holed)
    emptied = np.flatnonzero((base.notna() & out.isna()).to_numpy())
    assert len(emptied) == LENGTH + 1
    assert (int(emptied.min()), int(emptied.max())) == (200, 260)
    before = base.notna() & out.notna() & (base != out)
    assert int(before.iloc[:200].sum()) == 0


# ------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _walk(300, seed=17)
    df = pd.DataFrame({"open": close, "high": close * 1.01,
                       "low": close * 0.99, "close": close,
                       "volume": Series(np.full(len(close), 1000.0))})
    assert "hjorthcx_60" in ta.Category["statistics"]
    assert hasattr(df.ta, "hjorthcx_60")
    direct = hjorthcx_60(close)
    through = df.ta.hjorthcx_60()
    pd.testing.assert_series_equal(through, direct, check_names=True)
    assert through.name == "HJORTHCX_60"
    assert direct.category == "statistics"


def test_signature_matches_the_forks_other_60_return_window_ports():
    params = list(inspect.signature(hjorthcx_60).parameters)
    assert params == ["close", "length", "offset", "kwargs"]
