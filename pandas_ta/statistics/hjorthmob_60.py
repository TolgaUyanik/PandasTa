# -*- coding: utf-8 -*-
import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

EXTRA_CLOSES = 1  # `length` returns need `length + 1` closes
# `diff(v)` has `length` values (the window holds `length + 1` log closes).
# With `length == 1` that is a single value, whose population variance is
# identically 0 by definition -- there is no dispersion to report. At least
# 2 keeps the numerator from being trivially zero on every window.
MIN_LENGTH = 2
# `var(v)` (the level variance, the denominator) at or below rounding level
# is not dispersion to divide by -- it is the rounding `log(a / b)` leaves
# behind on an exactly flat or exactly geometric window. The floor is this
# fork's existing `4096 eps` habit on a dimensionless quantity, squared into
# a variance -- `statistics/hjorthcx_60.py`, `statistics/ts_ac1_60.py` and
# `statistics/ts_c3_20.py` all floor a return (or return-difference)
# variance with it; this module floors a LEVEL variance the same way.
NOISE_ULPS = 4096
NOISE_FLOOR = NOISE_ULPS * np.finfo(float).eps  # 9.09e-13
VAR_FLOOR = NOISE_FLOOR ** 2                    # 8.27e-25


def hjorthmob_60(close, length=None, offset=None, **kwargs):
    """Indicator: Hjorth mobility of the log close level (HJORTHMOB)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 60
    close = verify_series(close, length + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not a finite, normal, positive float (NaN, inf, zero,
    # negative, or subnormal such as 1e-310) is bad data: it has no
    # logarithm worth taking, so it is missing.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)

    # The window's `var(v)` (v = log close LEVEL) is shift-invariant in
    # exact arithmetic: `var(v + k) == var(v)` for any constant k, so
    # anchoring the whole series to ONE of its own closes before taking the
    # log changes no window's variance. Anchoring matters for FLOATING
    # POINT scale-freedom: `log(close)` alone is not bit-identical under a
    # x2^k price rescale (`log(8x)` is not `log(x) + log(8)` bit-for-bit),
    # but `log(close / anchor)` IS, because `(k*close) / (k*anchor)` cancels
    # the rescale exactly before the logarithm is ever taken -- the same
    # device `kalman_trend.py` uses for its own level state, and the one
    # every return-based module in this fork uses for its returns. A
    # per-window anchor would also work but costs O(length) memory per bar;
    # docs/measure_hjorthmob_60.py's design section measures the two to
    # agree to 1.3e-16 and picks the single whole-series anchor, which is
    # O(1) extra memory and lets the rest of the column use plain pandas
    # rolling variance (O(1) amortised per bar, not an explicit window loop).
    first_valid = np.flatnonzero(np.isfinite(c))
    if first_valid.size == 0:
        anchor = np.nan
    else:
        anchor = c[first_valid[0]]
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        ratio = c / anchor
    ratio = np.where(np.isfinite(ratio) & (ratio > 0.0), ratio, np.nan)
    v = Series(np.log(ratio), index=close.index)

    dv = v.diff()

    # Population variances (`ddof=0`), one rolling pass each, both windows
    # ending at the same bar `t`: `var(v)` over the trailing `length + 1`
    # log closes, `var(dv)` over the `length` returns inside that same
    # window (the window's own first differences, since the window is a
    # trailing slice of one series).
    var_v = v.rolling(length + 1, min_periods=length + 1).var(ddof=0)
    var_dv = dv.rolling(length, min_periods=length).var(ddof=0)

    # Flooring the denominator before the division means there is nothing
    # left for an `errstate` to suppress except a rounding-level negative
    # variance (`var_dv` computed by pandas can land at -1e-20 instead of
    # exactly 0 on an exactly flat run), whose square root is legitimately
    # NaN rather than a RuntimeWarning out of library code.
    var_v_f = var_v.where(var_v > VAR_FLOOR)
    with np.errstate(invalid="ignore"):
        mob = Series(np.sqrt((var_dv / var_v_f).to_numpy()), index=close.index)

    # Offset
    if offset != 0:
        mob = mob.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        mob.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    mob.name = f"HJORTHMOB_{length}"
    mob.category = "statistics"

    return mob


hjorthmob_60.__doc__ = \
"""Hjorth mobility of the log close level (HJORTHMOB)

How choppy the last `length` log closes are around their own trend line,
relative to how much that trend line itself has moved -- Hjorth's (1970)
mobility, as `antropy.hjorth_params` computes its first output, applied to
a window of `length + 1` log closes (the price LEVEL) instead of to an
arbitrary array. High = choppy around a flat level; low = smooth drift.

    v         = ln(close), the trailing `length + 1` values (the window)
    dv        = v.diff(), the window's `length` log returns
    var(v)    = POPULATION variance (`ddof=0`) of the window's `length + 1`
                log closes
    var(dv)   = POPULATION variance (`ddof=0`) of the window's `length`
                returns, around their OWN window mean (not around 0)
    HJORTHMOB = sqrt(var(dv) / var(v))

Source: Hjorth, "EEG analysis based on time domain properties",
Electroencephalography and Clinical Neurophysiology 29(3):306-310 (1970),
DOI 10.1016/0013-4694(70)90143-4, as implemented in `hjorth_params` of the
antropy library (BSD-3-Clause, first output, `sf` unset), stated by PandasTa
issue #459. antropy is NOT installed in this worktree and web access is
unavailable, so the formula under test is the issue's own restatement --
`mobility = sqrt(var(diff(v)) / var(v))` -- and not a read of antropy's own
code; `v = ln(close)` over a 60-return window is the issue's own departure
from antropy (which takes any array and no fixed window).

Gate A is a derivation plus three independent checks
(docs/measure_hjorthmob_60.py, transcribed in docs/HjorthMob60Measured.md):
the module's single rolling-variance pair against an UNOPTIMISED window-by-
window `numpy.lib.stride_tricks.sliding_window_view` oracle that re-anchors
every window to its OWN first close (no shared machinery with the module,
which anchors once for the whole series -- see below); a plain-Python
`math.fsum` scalar loop on log closes, no numpy rolling; and the trending-
window identity the issue itself states, `sd(close spread) ~= |slope| * L /
sqrt(12)`, so HJORTHMOB on a straight log-price ramp plus noise should track
`sd(noise) / |slope|` up to that constant.

A trailing window's `var(v)` (v = log close LEVEL) is shift-invariant in
exact arithmetic -- `var(v + k) == var(v)` for any constant k -- so this
module anchors the WHOLE series to one of its own closes (the first finite,
positive, normal one) before taking the logarithm, rather than taking
`log(close)` directly. This changes no window's variance (measured
max|difference| 1.3e-16 against a per-window anchor in
docs/measure_hjorthmob_60.py) and is why `log(close)` alone is NOT the
column's spelling: `log(8*close)` is not `log(close) + log(8)` bit-for-bit
(measured 0-1 of 1,440 windows bit-equal under a x8 rescale with the plain
spelling -- an incidental rounding coincidence that varies with the CPU's
SIMD kernels -- against 1,440 of 1,440, every run, with the anchored one),
because a x2^k
rescale only cancels EXACTLY inside a RATIO, before the logarithm is ever
taken, not after two separately-rounded logarithms are subtracted or added.
The anchored spelling is also the cheap one: it is one O(n) pass turning
`close` into a ratio-to-anchor series, after which both rolling variances
run at pandas's normal O(1)-amortised-per-bar cost, not the O(length) per
bar a literal per-window anchor (or the issue's own stated cost estimate)
would need -- order of magnitude tens of ms / 22 MB for four window lengths
over 400,000 bars, against several hundred ms / 803 MB for an explicit
per-window `sliding_window_view` materialisation at one length (both figures
are wall-clock-noisy; see docs/HjorthMob60Measured.md's "Cost" section and
"Design decision" table for the measured ranges, kept in one place rather
than duplicated here).

⚠ **Disclosed because Gate E cannot see it: the issue asks for it by name.**
The issue states the column should rank-track trend and dispersion columns,
and asks for rho against this fork's own `LEAN_HURST_100_20` specifically,
rather than leaving it to Gate E, whose 687 comparators hold no pandas_ta
port. Measured in docs/HjorthMob60Measured.md.

Causal: bar T reads closes T - length .. T. Scale-free: every input is a
log price RATIO to a fixed anchor close, bit-identical under a x8/x64
rescale (measured); x10 and x3.7 are not bit-identical -- they perturb the
ratio in its last bits -- but the NaN masks match and the values agree to
the Gate D tolerance.
NaN on the first `length` bars; on any window holding a close that is NaN,
infinite, zero, negative or subnormal (a bad close spoils two log-close
positions and so the `length + 1` windows that hold it); on any window
whose anchor-relative ratio underflows to 0 or overflows; and on any window
whose `var(v)` sits at or below the variance floor.

Calculation:
    Default Inputs:
        length=60
    v[t]          = ln(close[t] / anchor), anchor = the series' first
                    finite, positive, normal close
    var(v), var(dv) = population variance of the trailing length+1 / length
                    values of v / diff(v)
    HJORTHMOB[T]  = sqrt(var(dv) / var(v)), NaN where var(v) <= 8.27e-25

Args:
    close (pd.Series): Series of 'close's
    length (int): Returns per window. At least 2 -- a single return leaves
        `var(dv)` identically 0 -- so a smaller or missing value falls back
        to the default. Default: 60
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: HJORTHMOB_{length}, dimensionless, non-negative
"""
