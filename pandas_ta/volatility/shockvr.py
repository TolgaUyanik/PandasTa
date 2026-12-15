# -*- coding: utf-8 -*-
"""SHOCKVR -- issue #446 (SHOCKVR-60). Source: Perry Kaufman, *Trading Systems
and Methods* (5th ed., Wiley 2013), ch. 14 "Behavioral Techniques", the
event-trading sections "Measuring an Event" and "Finding Recent Patterns":
the surprise in a bar is the ratio of its true range to an average true
range lagged so a recent shock cannot inflate it. No earlier author is named.

GATE A -- source kind is a book (the weakest of the four per
docs/ImplementingAnIndicator.md step 4), so there is no line-numbered
original to diff against; the fixture in tests/test_shockvr.py is hand
-computed from the formula below, read directly off the issue body:
    TR_t    = max(high_t, close_{t-1}) - min(low_t, close_{t-1})
    ATR_s   = mean(TR_{s-n+1} .. TR_s)                 (n = length = 60)
    SHOCKVR_t = TR_t / ATR_{t-m}                       (m = lag = 30)
The book's own "average true range" is a plain mean of TR over n bars, not
this fork's `atr` (Wilder-smoothed; see issue #9) -- the issue body is
explicit that the plain mean is the issue-writer's choice, not the book's
only reading. The denominator window is bars t-m-n+1 .. t-m inclusive
(today's TR_t is never in its own denominator); the book's program sets the
ratio to 0 when that lagged average is 0, the only zero-denominator case
handled that way.

CAUSALITY. `close.shift(1)` reads one bar back; the two rolling means that
build TR -> ATR -> ATR.shift(lag) are each backward-looking by construction
(`pandas.Series.rolling` with no `center` reads only the current and prior
rows). Bar T's output reads only `high[T-n-m+1 .. T]`, `low[T-n-m+1 .. T]`
and `close[T-n-m .. T-1]`; composing three causal steps (TR, rolling mean,
shift(lag) with lag > 0) stays causal. tests/test_shockvr.py proves this
with a future-splice probe and a lookahead mutant.

SCALE-FREE. TR is a difference of same-unit prices rescaled by a common
factor k: `max(h*k, c*k) - min(l*k, c*k) = k * (max(h,c) - min(l,c))` exactly
for any real k (max/min of linearly-scaled operands scale by the same
factor; the two terms are then an exact-for-power-of-two subtraction under
k=8/64). ATR is a mean of TR terms, so it scales by k the same way, and the
final ratio `(k*TR)/(k*ATR)` is bit-identical to `TR/ATR` under IEEE-754
division of two operands scaled by the same exact power-of-two k. Under a
non-power-of-two rescale (x10, x3.7) the ratio holds within a tight
tolerance (rounding, not a formula difference). Measured numbers are in
docs/ShockvrMeasured.md.
"""
import numpy as np
import pandas as pd

from pandas_ta.utils import get_offset, verify_series


def shockvr(high, low, close, length=None, lag=None, offset=None, **kwargs):
    """Indicator: Kaufman price-shock ratio (SHOCKVR)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 60
    lag = int(lag) if lag and int(lag) > 0 else 30
    _min_length = length + lag + 1
    high = verify_series(high, _min_length)
    low = verify_series(low, _min_length)
    close = verify_series(close, _min_length)
    offset = get_offset(offset)

    if high is None or low is None or close is None:
        return

    # Calculate Result
    prev_close = close.shift(1)
    tr = pd.concat([high, prev_close], axis=1).max(axis=1) \
        - pd.concat([low, prev_close], axis=1).min(axis=1)
    # DataFrame.max/min(axis=1) skip NaN by default, so a NaN confined to one
    # side of a pick (bar 0's prev_close, or any bar's high/low) would
    # silently fall back to the other side instead of giving NaN.
    tr = tr.mask(prev_close.isna() | high.isna() | low.isna(), np.nan)
    atr = tr.rolling(length).mean()
    atr_lagged = atr.shift(lag)
    with np.errstate(invalid="ignore", divide="ignore"):
        result = tr / atr_lagged
    result = result.mask(atr_lagged == 0, 0.0)  # book's program: 0 on a zero lagged average
    result = result.mask(tr.isna(), np.nan)     # today's TR undefined -> NaN, never 0

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        method = kwargs["fill_method"]
        if method in ("ffill", "pad"):
            result = result.ffill()
        elif method in ("bfill", "backfill"):
            result = result.bfill()
        else:  # a silent bfill on a typo would be a look-ahead
            raise ValueError(f"fill_method must be ffill/pad or bfill/backfill, not {method!r}")

    # Name & Category
    result.name = f"SHOCKVR_{length}_{lag}"
    result.category = "volatility"

    return result


shockvr.__doc__ = \
"""Kaufman price-shock ratio (SHOCKVR)

How large today's true range is relative to a long-run average true range
measured `lag` bars earlier, so a shock cannot inflate the average it is
compared against. Perry Kaufman, *Trading Systems and Methods* (5th ed.,
Wiley 2013), ch. 14 "Behavioral Techniques" ("Measuring an Event",
"Finding Recent Patterns"): the book calls a ratio above 3.0 a likely shock
in prose and uses a 2.0 threshold in its program; neither threshold ships
here -- it is a trading rule, not a feature. "Average true range" is the
book's own plain mean of true range over `length` bars, not this fork's
Wilder-smoothed `atr` (see issue #9). See docs/ShockvrMeasured.md for the
measured numbers and the reported correlation against
`RD_RANGE_CONTRACTION_5_10_50`.

Calculation:
    Default Inputs:
        length=60, lag=30
    TR_t = MAX(high_t, close_{t-1}) - MIN(low_t, close_{t-1})
    ATR_s = MEAN(TR, length) at s            (s-length+1 .. s inclusive)
    SHOCKVR = TR / ATR.shift(lag)            (0 where the lagged ATR is 0)

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    length (int): True-range averaging window. Default: 60
    lag (int): Bars the average is lagged behind today's true range.
        Default: 30
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): 'ffill'/'pad' or 'bfill'/'backfill'

Returns:
    pd.Series: SHOCKVR_{length}_{lag}, >= 0, scale-free. NaN until the
        lagged average true range exists (length + lag + 1 bars) or
        wherever a NaN sits inside either window; 0 where the lagged
        average true range is exactly 0.
"""
