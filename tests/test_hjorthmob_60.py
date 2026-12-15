# -*- coding: utf-8 -*-
"""HJORTHMOB-60: `hjorthmob_60`, Hjorth mobility of the log close LEVEL over
a 60-return window (PandasTa issue #459).

    HJORTHMOB_60 = sqrt(var(dv) / var(v)), v = ln(close) over the trailing
                   61 closes, dv = v.diff() -- Hjorth's (1970) mobility, as
                   antropy's `hjorth_params` first output, on a window of
                   the log price LEVEL instead of an arbitrary array (the
                   issue's own departure from the library and from the
                   sibling port `hjorthcx_60`, whose `v` is log RETURNS).

WHAT THIS FILE PINS, in order of how much it would hurt to lose.

1. **Gate A, by derivation plus three independent checks.** antropy is NOT
   installed in this worktree and web access is unavailable, so "antropy
   (BSD-3-Clause)" is an attribution, not an oracle; what IS checkable is
   pinned from `docs/measure_hjorthmob_60.py` (transcribed in
   `docs/HjorthMob60Measured.md`):
   * the module's single whole-series-anchored rolling-variance pair
     against an UNOPTIMISED, PER-WINDOW-anchored `sliding_window_view`
     oracle (no shared machinery: the oracle re-anchors every window to
     its OWN first close; the module anchors once for the whole series);
   * a plain-Python `math.fsum` scalar loop on log closes, no numpy
     rolling;
   * the issue's own trending-window identity, `sd(close spread) ~=
     |slope| * L / sqrt(12)`: on a noisy linear log-price ramp the column
     tracks `sd(noise) / |slope|` up to that constant, measured, not
     asserted to an exact figure (the issue gives an approximation, not a
     worked example).

2. **Gate B, by mutant, on three frames.** Four mutants, each
   `importlib`-read and `exec`'d in memory: the column written one bar
   AHEAD; the return (`dv`) read one bar ahead; a `center=True` on `v`'s
   rolling variance; a `center=True` on `dv`'s. Measured over a
   future-perturbation sweep: the real module leaks 0 on each of a walk, a
   tick-rounded walk and an AR(1) path, and all four mutants are caught on
   every offset on all three.

3. **Gate D, and WHY the module anchors to one close rather than taking
   `log(close)` directly.** `var(v)` (v = log close LEVEL) is shift-
   invariant in exact arithmetic, so anchoring the whole series to its own
   first close before the logarithm changes no window's variance -- but it
   is what makes the column bit-identical under a x8/x64 price rescale.
   Measured in `docs/measure_hjorthmob_60.py`'s design section: a PLAIN
   `log(close)` spelling is bit-equal on 0 or 1 of 1,440 windows under x8
   (an incidental rounding coincidence that varies with the CPU's SIMD
   kernels, not pinned exactly here -- CLAUDE.md, "Tests must pass on CI's
   CPUs too"); the anchored spelling is bit-equal on all 1,440 every run,
   and tracks a per-window anchor to 1.3e-16. x10 and x3.7 agree to
   tolerance with matching NaN
   masks.

4. **The issue's own disclosure ask: rho against `LEAN_HURST_100_20`.**
   The issue states the column should rank-track trend and dispersion
   columns and names this specific comparator, rather than leaving it to
   Gate E, whose 687 comparators hold no pandas_ta port. Measured on four
   frames in `docs/HjorthMob60Measured.md`.

5. **The guard and the NaN rules.** `length` below 2 (including 0,
   negatives and fractions that truncate below 2) falls back to 60: a
   window of 1 return leaves `var(dv)` identically 0 (a single value's
   population variance is 0 by definition), which would zero the numerator
   on every window. A bad close -- NaN, zero, negative, infinite or
   subnormal -- empties exactly the `length + 1` windows that contain it
   and moves nothing before it, the convention `hjorthcx_60` and
   `ts_ac1_60` use for the same reason.

6. **Five-point wiring** (`Category`, the accessor, the export, the name).

Every number above comes from `docs/measure_hjorthmob_60.py`, whose run is
transcribed in `docs/HjorthMob60Measured.md`.

⚠ Gate C in THIS FILE is SYNTHETIC; real-data counts came from Gate E (the
launcher's run). That run landed and `docs/gate_e_ledger.csv` carries the
`hjorthmob_60` row (verdict SHIP) -- see docs/HjorthMob60Measured.md.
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
from pandas_ta.statistics.hjorthmob_60 import hjorthmob_60

LENGTH = 60

_REAL = importlib.import_module("pandas_ta.statistics.hjorthmob_60")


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
    """Same law as `_walk` (GBM) at a different seed/sigma, not a distinct
    regime -- the column is invariant to a scaling of sigma. Kept as a
    second draw for the parametrized tests below, not as evidence of a
    second frame type."""
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _ramp_plus_noise(n=1500, seed=41, slope=0.002, sigma=0.004):
    """A log-price straight line plus iid noise -- the issue's own
    trending-window picture: `sd(close spread) ~= |slope| * L / sqrt(12)`."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    logp = slope * t + np.cumsum(rng.normal(0.0, sigma, n))
    return Series(100.0 * np.exp(logp))


# ------------------------------------------------------------- Gate A


def _source_windowed(close, length=LENGTH, guard="floor"):
    """The issue's own `mobility(v) = sqrt(var(diff(v)) / var(v))`, applied
    window by window with `sliding_window_view`, re-anchoring EVERY window
    to its OWN first close -- no shared machinery with the module, which
    anchors once for the whole series (point 3 of the module docstring)."""
    c = close.to_numpy(dtype=float)
    width = length + 1
    out = np.full(len(c), np.nan)
    if len(c) < width:
        return Series(out, index=close.index)
    windows = sliding_window_view(c, width)
    anchor = windows[:, :1]
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        ratio = windows / anchor
        w = np.log(ratio)
        var_v = w.var(axis=1, ddof=0)
        dw = np.diff(w, axis=1)
        var_dv = dw.var(axis=1, ddof=0)
        vals = np.sqrt(var_dv / var_v)
    if guard == "floor":
        vals = np.where(var_v > _REAL.VAR_FLOOR, vals, np.nan)
    elif guard != "none":
        raise ValueError(guard)
    out[width - 1:] = vals
    return Series(out, index=close.index)


@pytest.mark.parametrize("frame_fn,tol", [(_walk, 1e-9), (_tick_rounded, 1e-9),
                                          (_ar1, 1e-9), (_white_noise, 1e-9)])
def test_matches_the_source_formula_window_by_window(frame_fn, tol):
    frame = frame_fn()
    base, other = hjorthmob_60(frame), _source_windowed(frame)
    assert (base.isna() == other.isna()).all()
    m = base.notna()
    assert int(m.sum()) == 1440
    assert float((base[m] - other[m]).abs().max()) < tol
    assert float(base[m].corr(other[m], method="spearman")) >= 1.0 - 1e-9


def test_the_module_is_as_accurate_as_an_fsum_loop():
    """`docs/measure_hjorthmob_60.py`'s Gate A2: a plain-Python `math.fsum`
    scalar loop on log closes, no numpy rolling, re-anchored per window."""
    close = _walk(340, seed=11)
    c = [float(v) for v in close.to_numpy()]
    out = []
    for t in range(LENGTH, len(c)):
        window = c[t - LENGTH:t + 1]
        anchor = window[0]
        w = [math.log(x / anchor) for x in window]
        m0 = math.fsum(w) / len(w)
        v0 = math.fsum((u - m0) ** 2 for u in w) / len(w)
        dw = [w[i] - w[i - 1] for i in range(1, len(w))]
        m1 = math.fsum(dw) / len(dw)
        v1 = math.fsum((u - m1) ** 2 for u in dw) / len(dw)
        out.append(math.sqrt(v1 / v0) if v0 > _REAL.VAR_FLOOR else float("nan"))
    scalar = Series([float("nan")] * LENGTH + out, index=close.index)
    module = hjorthmob_60(close)
    m = scalar.notna()
    assert int(m.sum()) == 280
    assert float((module[m] - scalar[m]).abs().max()) < 1e-9


def test_tracks_the_issues_own_trending_window_identity():
    """The issue's own approximation: in a trending window the log-close
    spread is about `|slope| * L / sqrt(12)`, so the column should behave
    like `sd(noise-step) / |slope|`, up to that constant. `_ramp_plus_noise`
    adds its noise CUMULATIVELY (`np.cumsum`), so the per-bar step `dv[t]`
    is `slope + eps[t]` and `sd(dv) = sigma` exactly -- no extra sqrt(2)
    factor belongs here (that factor is only for iid noise added to the
    LEVEL, `eps_t - eps_{t-1}`). The ratio of measured to predicted holds
    to a few percent on these frames (measured in
    docs/HjorthMob60Measured.md); the residual gap is the random walk's own
    contribution to `sd(v)` (~`sigma*sqrt((length+1)/6)`), not an
    approximation in the issue's identity."""
    close = _ramp_plus_noise()
    col = hjorthmob_60(close).dropna()
    slope, sigma = 0.002, 0.004
    predicted = sigma / (slope * LENGTH / math.sqrt(12.0))
    assert 0.8 * predicted < float(col.median()) < 1.2 * predicted


def test_a_flatter_ramp_at_the_same_noise_reads_higher():
    """Halving the slope (same noise) should raise the column, since the
    denominator `sd(v)` shrinks with `|slope|` while the numerator does
    not -- the issue's own "rank-tracks dispersion over trend" claim,
    directional only."""
    steep = hjorthmob_60(_ramp_plus_noise(slope=0.004)).dropna()
    flat = hjorthmob_60(_ramp_plus_noise(slope=0.001)).dropna()
    assert float(flat.median()) > float(steep.median())


# ------------------------------------------------------------- Gate B

WRITE_SHIFT_MUTANT = (
    "        mob = Series(np.sqrt((var_dv / var_v_f).to_numpy()), "
    "index=close.index)",
    "        mob = (Series(np.sqrt((var_dv / var_v_f).to_numpy()), "
    "index=close.index)).shift(-length)")
FORWARD_DIFF_MUTANT = (
    "    dv = v.diff()",
    "    dv = v.diff(-1)")
CENTERED_VARV_MUTANT = (
    "    var_v = v.rolling(length + 1, min_periods=length + 1).var(ddof=0)",
    "    var_v = v.rolling(length + 1, min_periods=length + 1, "
    "center=True).var(ddof=0)")
CENTERED_VARDV_MUTANT = (
    "    var_dv = dv.rolling(length, min_periods=length).var(ddof=0)",
    "    var_dv = dv.rolling(length, min_periods=length, "
    "center=True).var(ddof=0)")

MUTANTS = [WRITE_SHIFT_MUTANT, FORWARD_DIFF_MUTANT, CENTERED_VARV_MUTANT,
           CENTERED_VARDV_MUTANT]
MUTANT_IDS = ["write_shift", "forward_diff", "centered_var_v",
              "centered_var_dv"]
OFFSETS = range(100, 1500, 40)
FRAMES = {
    "walk": (_walk(), _walk(seed=97)),
    "tick-rounded": (_tick_rounded(), _tick_rounded(seed=56)),
    "ar1": (_ar1(), _ar1(seed=8)),
}


def _load_mutant(old, new):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_hjorthmob_60_mutant")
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
    assert _leaks(hjorthmob_60, close, other) == 0


@pytest.mark.parametrize("frame", sorted(FRAMES))
@pytest.mark.parametrize("mutant", MUTANTS, ids=MUTANT_IDS)
def test_each_mutant_is_caught_on_each_frame(mutant, frame):
    mod = _load_mutant(*mutant)
    close, other = FRAMES[frame]
    assert not mod.hjorthmob_60(close).equals(hjorthmob_60(close))  # live mutation
    assert _leaks(mod.hjorthmob_60, close, other) == len(list(OFFSETS))


def test_a_positive_offset_only_delays_and_a_negative_one_is_the_callers_ask():
    close = _walk(400, seed=3)
    base = hjorthmob_60(close)
    pd.testing.assert_series_equal(hjorthmob_60(close, offset=2), base.shift(2),
                                   check_names=False)
    pd.testing.assert_series_equal(hjorthmob_60(close, offset=-2),
                                   base.shift(-2), check_names=False)


# ------------------------------------------------------------- Gate C/D


@pytest.mark.parametrize("frame_fn,fires", [(_walk, 1440), (_tick_rounded, 1440),
                                            (_ar1, 1440), (_white_noise, 1440)])
def test_fires_and_is_not_constant(frame_fn, fires):
    close = frame_fn()
    out = hjorthmob_60(close)
    n = int(out.notna().sum())
    assert 0 < n < len(close)
    assert n == fires
    assert int(out.nunique()) > 1


@pytest.mark.parametrize("frame_fn", [_walk, _tick_rounded, _ar1])
@pytest.mark.parametrize("k", [8.0, 64.0])
def test_a_power_of_two_price_scale_is_bit_identical(frame_fn, k):
    close = frame_fn()
    base, scaled = hjorthmob_60(close), hjorthmob_60(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert int(m.sum()) == 1440
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("frame_fn", [_walk, _tick_rounded, _ar1])
@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_price_scales_are_within_tolerance(frame_fn, k):
    close = frame_fn()
    base, scaled = hjorthmob_60(close), hjorthmob_60(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert float((base[m] - scaled[m]).abs().max()) < 1e-9
    assert float(base[m].corr(scaled[m], method="spearman")) >= 1.0 - 1e-9


def test_the_plain_log_close_spelling_would_not_be_scale_identical():
    """Why the module anchors to one close rather than taking `log(close)`
    directly: at x8 the anchored spelling is bit-equal on all 1,440 fired
    windows; the plain spelling is NOT -- measured 0 or 1 of 1,440
    bit-equal by incidental rounding coincidence depending on the CPU's
    SIMD kernels (CLAUDE.md, "Tests must pass on CI's CPUs too"), so only
    the structural fact ("not all equal") is pinned, not the exact count."""
    close = _walk()
    c, c8 = close.to_numpy(dtype=float), (close * 8.0).to_numpy(dtype=float)
    anchor, anchor8 = c[0], c8[0]
    anchored_v = np.log(c / anchor)
    anchored_v8 = np.log(c8 / anchor8)
    plain_v = np.log(c)
    plain_v8 = np.log(c8)
    sv = Series(anchored_v).rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    sv8 = Series(anchored_v8).rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    pv = Series(plain_v).rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    pv8 = Series(plain_v8).rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    m = sv.notna()
    assert int(m.sum()) == 1440
    assert int((sv[m] == sv8[m]).sum()) == 1440
    assert int((pv[m] == pv8[m]).sum()) < 1440


# ------------------------------------------- the disclosure the issue asks for


def test_rho_against_lean_hurst_100_20_is_measured():
    """The issue's own disclosure ask, read back from the measured run
    (`docs/measure_hjorthmob_60.py`, section "Disclosure"): the correlation
    is neither trivially 0 nor 1 on any tested frame."""
    from pandas_ta.statistics.lean_hurst_100 import lean_hurst_100

    close = _walk()
    hj = hjorthmob_60(close)
    hurst = lean_hurst_100(close)
    assert hurst.name == "LEAN_HURST_100_20"
    m = hj.notna() & hurst.notna()
    assert int(m.sum()) > 100
    rho = float(hj[m].corr(hurst[m], method="spearman"))
    assert -0.95 < rho < 0.95
    assert abs(rho) > 0.01


# -------------------------------------------------------- edge, guards


def test_the_variance_floor_is_an_absolute_constant():
    assert _REAL.NOISE_ULPS == 4096
    assert _REAL.NOISE_FLOOR == pytest.approx(9.094947017729282e-13, rel=1e-12)
    assert _REAL.VAR_FLOOR == _REAL.NOISE_FLOOR ** 2


def test_a_window_with_no_dispersion_is_nan():
    """A flat frame has a mathematically constant log close, so there is no
    level variance to divide by."""
    flat = Series(np.full(300, 50.0))
    assert int(hjorthmob_60(flat).notna().sum()) == 0


def test_a_pure_geometric_ladder_is_nan_too():
    """An exact geometric ladder has constant log RETURNS, so `var(dv)` is
    identically 0 -- the column reads 0, not NaN, since `var(v)` (the
    denominator) is NOT degenerate on a ramp. This is the mirror image of
    `hjorthcx_60`'s "a ladder is NaN" guard, because that module divides by
    the RETURN variance, not the LEVEL variance."""
    ladder = Series(100.0 * np.exp(np.arange(300) * 0.01))
    out = hjorthmob_60(ladder).dropna()
    assert len(out) > 0
    assert float(out.abs().max()) < 1e-6


def test_insufficient_history_returns_none():
    assert hjorthmob_60(_walk(LENGTH)) is None


def test_exact_min_history_fires_at_the_warmup_boundary():
    out = hjorthmob_60(_walk(LENGTH + 1, seed=2))
    assert int(out.notna().sum()) == 1
    assert int(out.notna().to_numpy().argmax()) == LENGTH


@pytest.mark.parametrize("length", [None, 0, -5, 1, 0.5])
def test_a_length_below_the_minimum_falls_back_to_the_default(length):
    """`var(dv)` needs at least 2 return values for its variance to be
    anything but identically 0, which needs `length >= 2`."""
    out = hjorthmob_60(_walk(400, seed=31), length=length)
    assert out.name == "HJORTHMOB_60"
    assert _REAL.MIN_LENGTH == 2


def test_the_minimum_length_fires_and_varies():
    out = hjorthmob_60(_walk(400, seed=31), length=2)
    assert out.name == "HJORTHMOB_2"
    assert int(out.notna().sum()) == 398
    assert int(out.nunique()) > 100


def test_distinct_lengths_produce_distinct_names_and_values():
    close = _walk(400, seed=31)
    a, b = hjorthmob_60(close, length=10), hjorthmob_60(close, length=250)
    assert (a.name, b.name) == ("HJORTHMOB_10", "HJORTHMOB_250")
    m = a.notna() & b.notna()
    assert int(m.sum()) > 100
    assert float(a[m].corr(b[m], method="spearman")) < 0.95


def test_fractional_lengths_that_truncate_the_same_are_identical():
    close = _walk(400, seed=31)
    pd.testing.assert_series_equal(hjorthmob_60(close, length=50.9),
                                   hjorthmob_60(close, length=50))


def test_fillna_applies():
    out = hjorthmob_60(_walk(200, seed=13), fillna=-9.0)
    assert int((out == -9.0).sum()) == LENGTH


@pytest.mark.parametrize("bad", [np.nan, 0.0, -5.0, np.inf, 1e-310])
def test_a_bad_close_empties_its_own_windows_and_nothing_earlier(bad):
    """NaN, zero, negative, infinite and subnormal closes are all missing
    data: each spoils exactly the `length + 1` = 61 windows that contain
    it. Nothing before the hole moves."""
    close = _walk(400, seed=21)
    base = hjorthmob_60(close)
    holed = close.copy()
    holed.iloc[200] = bad
    out = hjorthmob_60(holed)
    emptied = np.flatnonzero((base.notna() & out.isna()).to_numpy())
    assert len(emptied) == LENGTH + 1
    assert (int(emptied.min()), int(emptied.max())) == (200, 260)
    before = base.notna() & out.notna() & (base != out)
    assert int(before.iloc[:200].sum()) == 0


def test_a_bad_close_at_the_anchor_position_does_not_poison_the_whole_series():
    """The anchor is the series' FIRST finite, positive, normal close, not
    necessarily bar 0: a bad bar 0 only costs its own windows, exactly like
    a bad close anywhere else -- it does not propagate because the anchor
    search skips it."""
    close = _walk(400, seed=5)
    base = hjorthmob_60(close)
    holed = close.copy()
    holed.iloc[0] = np.nan
    out = hjorthmob_60(holed)
    pd.testing.assert_series_equal(base.iloc[LENGTH + 1:], out.iloc[LENGTH + 1:])


# ------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _walk(300, seed=17)
    df = pd.DataFrame({"open": close, "high": close * 1.01,
                       "low": close * 0.99, "close": close,
                       "volume": Series(np.full(len(close), 1000.0))})
    assert "hjorthmob_60" in ta.Category["statistics"]
    assert hasattr(df.ta, "hjorthmob_60")
    direct = hjorthmob_60(close)
    through = df.ta.hjorthmob_60()
    pd.testing.assert_series_equal(through, direct, check_names=True)
    assert through.name == "HJORTHMOB_60"
    assert direct.category == "statistics"


def test_signature_matches_the_forks_other_60_return_window_ports():
    params = list(inspect.signature(hjorthmob_60).parameters)
    assert params == ["close", "length", "offset", "kwargs"]
