# -*- coding: utf-8 -*-
import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# `ddw` (the window's second differences) needs at least 2 values for its
# variance to be anything but identically 0 -- a single value's population
# variance is 0 by definition, which would zero the numerator on every
# window. `ddw` has `length - 2` values, so `length` must be at least 4.
MIN_LENGTH = 4
EXTRA_CLOSES = 1  # `length` returns need `length + 1` closes
# A window whose returns, or whose first differences, vary only at rounding
# level has no dispersion to divide by: the quotient would be the ratio of
# two roundings. The floor is this fork's existing `4096 eps` habit on a
# dimensionless quantity -- `statistics/ts_ac1_60.py`, `statistics/ts_c3_20.py`
# and `statistics/ts_cid_ce_20.py` all floor a return (or return-difference)
# variance with it. It is spelled on the standard deviation and squared into
# the variance so the comparison is the same one those modules make.
NOISE_ULPS = 4096
NOISE_FLOOR = NOISE_ULPS * np.finfo(float).eps  # 9.09e-13
VAR_FLOOR = NOISE_FLOOR ** 2                    # 8.27e-25


def hjorthcx_60(close, length=None, offset=None, **kwargs):
    """Indicator: Hjorth complexity of log returns (HJORTHCX)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 60
    close = verify_series(close, length + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not a finite, normal, positive float (NaN, inf, zero,
    # negative, or subnormal such as 1e-310) is bad data: it has no return to
    # take, so it is missing.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)
    px = Series(c, index=close.index)

    # The log return, spelled as the log of a price RATIO rather than a
    # difference of two logs: `8a / 8b` is the same double as `a / b`, so a
    # x2^k rescale of price cancels EXACTLY in the ratio, before the log is
    # ever taken. `log(8a) - log(8b)` would not have that property -- see
    # docs/measure_hjorthcx_60.py.
    #
    # Both ends are finite, positive and normal by now, so the ratio can only
    # go wrong by OVERFLOW (a huge close over a close at the `tiny` floor) or
    # by UNDERFLOW to exactly 0.0 (the opposite pairing); either is bad data
    # in the same way a NaN close is -- there is no return to take -- so both
    # are silenced here and dropped by the `ratio > 0` test below. A finite,
    # positive, normal ratio has a finite log (double `log` cannot overflow
    # on a representable positive argument), so no further bound is needed
    # once the ratio itself is clean.
    with np.errstate(over="ignore", under="ignore"):
        ratio = px / px.shift(1)
    ratio = ratio.where(np.isfinite(ratio) & (ratio > 0.0))
    r = Series(np.log(ratio.to_numpy()), index=close.index)

    # `dw` and `ddw` are the window's first and second differences, which --
    # because the window is a trailing slice of ONE return series -- are just
    # the trailing `length - 1` and `length - 2` values of the return
    # series's own first and second differences, `d` and `e`. No separate
    # per-window diff is needed.
    d = r.diff()
    e = d.diff()

    # Population variances (`ddof=0`), one rolling pass each, each window
    # ending at the same bar `t` by construction (see the module docstring's
    # alignment note).
    v0 = r.rolling(length, min_periods=length).var(ddof=0)
    v1 = d.rolling(length - 1, min_periods=length - 1).var(ddof=0)
    v2 = e.rolling(length - 2, min_periods=length - 2).var(ddof=0)

    # mobility(w) = sqrt(v1 / v0); mobility(dw) = sqrt(v2 / v1);
    # complexity  = mobility(dw) / mobility(w) = sqrt(v2 * v0) / v1 (v1 > 0).
    # Flooring v0 and v1 first means no zero and no rounding-level value ever
    # reaches a division, so there is nothing for an `errstate` to suppress.
    # `v2 * v0` is non-negative in exact arithmetic (a product of variances);
    # `invalid="ignore"` turns a rounding-level negative product into NaN
    # instead of a RuntimeWarning out of library code.
    v0f = v0.where(v0 > VAR_FLOOR)
    v1f = v1.where(v1 > VAR_FLOOR)
    with np.errstate(invalid="ignore"):
        hjcx = Series(np.sqrt((v2 * v0f).to_numpy()), index=close.index) / v1f

    # Offset
    if offset != 0:
        hjcx = hjcx.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        hjcx.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    hjcx.name = f"HJORTHCX_{length}"
    hjcx.category = "statistics"

    return hjcx


hjorthcx_60.__doc__ = \
"""Hjorth complexity of log returns (HJORTHCX)

How much the SHAPE of the last `length` log returns changes from step to
step, relative to its own change rate -- Hjorth's (1970) complexity, as
`antropy.hjorth_params` computes its second output, applied to a window of
`length` log returns instead of to an arbitrary array.

    r         = log returns, `log(close[t] / close[t-1])`
    w         = the trailing `length` r (the window)
    dw, ddw   = first and second differences of w (`length - 1`, `length - 2`
                values)
    v0,v1,v2  = POPULATION variance (`ddof=0`) of w, dw, ddw
    mobility(x)  = sqrt(var(diff(x)) / var(x))
    HJORTHCX     = mobility(dw) / mobility(w) = sqrt(v2 * v0) / v1

Source: Hjorth, "EEG analysis based on time domain properties",
Electroencephalography and Clinical Neurophysiology 29(3):306-310 (1970),
DOI 10.1016/0013-4694(70)90143-4, as implemented in `hjorth_params` of the
antropy library (BSD-3-Clause), second output -- stated by PandasTa issue
#454. antropy is NOT installed in this worktree and web access is
unavailable, so the formula under test is the issue's own restatement of
`mobility(dw) / mobility(w)` with `mobility(x) = sqrt(var(diff(x)) / var(x))`,
and not a read of antropy's own code; the 60-return window is the issue's own
parameter, a departure from antropy (which takes any array).

Gate A is a derivation, the weakest of the four source kinds
(docs/ImplementingAnIndicator.md): `mobility(dw) / mobility(w) =
sqrt(v2/v1) / sqrt(v1/v0) = sqrt(v2*v0/v1**2) = sqrt(v2*v0)/v1` for `v1 > 0`,
which this module computes directly rather than through two nested square
roots, so there is one division and one square root instead of three of
each. `docs/measure_hjorthcx_60.py` checks the module against an
UNOPTIMISED, literal `mobility(dw) / mobility(w)` applied window by window
with `sliding_window_view` -- no pandas rolling anywhere, so no shared
window machinery -- and against the issue's own worked examples (white
noise about 1.22, a pure sine 1).

Three readings `dw` and `ddw` could mean, decided and priced in
docs/HjorthComplexity60Measured.md rather than assumed:
* `dw`/`ddw` are differences WITHIN the window (`numpy.diff(w)`), not of the
  return series with its own history reaching outside the window. Because the
  window is a trailing slice of one series, the two coincide here -- `diff`
  of a slice equals the slice of `diff` -- so there is no separate reading to
  disclose; this is a derivation, not a measurement.
* The returns are LOG returns (`log(close/close.shift(1))`), the issue's own
  wording ("log returns"). Simple returns are a different, close column.
* `length` is 60 RETURNS, so 61 closes, and the first value lands at bar 60
  (0-indexed), matching this fork's `ts_ac1_60` / `ts_aggac_60` convention.

⚠ **Disclosed because Gate E cannot see it: the issue asks for it by name.**
Complexity is a function of the first two autocorrelations of a stationary
series, so the issue asks this column's rho against this fork's own
`TS_AC1_60` and `TS_AGGAC_60_10` to be reported rather than left to Gate E,
whose 687 comparators hold no pandas_ta port. Measured in
docs/HjorthComplexity60Measured.md.

Causal: bar T reads closes T - length .. T.
Scale-free: every input is a log price RATIO, and `log(k*a / k*b) ==
log(a / b)` bit-for-bit for any positive double `k` such that `k*a` and
`k*b` round the same way -- true whenever `k` is an exact power of 2, since
multiplying by one only shifts the exponent. x10 and x3.7 are not
bit-identical -- they perturb the ratio in its last bits -- but the NaN
masks match and the values agree to the Gate D tolerance.
NaN on the first `length` bars; on any window holding a close that is NaN,
infinite, zero, negative or subnormal (a bad close spoils two returns and so
the `length + 1` windows that hold it); on any window holding a close pair
whose ratio underflows to 0 or overflows; and on any window whose `v0` or
`v1` sits at or below the variance floor.

Calculation:
    Default Inputs:
        length=60
    r[t]          = log(close[t] / close[t-1])
    v0,v1,v2      = population variance of the trailing length/(length-1)/
                    (length-2) values of r, diff(r), diff(diff(r))
    HJORTHCX[T]   = sqrt(v2 * v0) / v1, NaN where v0 or v1 <= 8.27e-25

Args:
    close (pd.Series): Series of 'close's
    length (int): Returns per window. At least 4 -- fewer leaves `ddw` with
        under 2 values, whose variance is identically 0 -- so a smaller or
        missing value falls back to the default. Default: 60
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: HJORTHCX_{length}, dimensionless, non-negative
"""
