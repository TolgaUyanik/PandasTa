# -*- coding: utf-8 -*-
"""DEMPIVOT -- issue #461. Source: Tom DeMark pivot points, read in ta4j
(`DeMarkPivotPointIndicator` / `DeMarkReversalIndicator`, MIT), which cites no
book or page -- the formula is quoted directly below and Gate A is checked
against it, not against any prototype.

Anchored to the prior bar only (not a day/week/month period as ta4j does it,
the issue-writer's choice), and shipped as distances to the current close
(price levels are not scale-free).
"""
from pandas import DataFrame, Series

from pandas_ta.utils import get_offset, verify_series


def dempivot(open_, high, low, close, offset=None, **kwargs):
    """Indicator: DeMark Pivot Point and Reversal Levels, as distances to close (DEMPIVOT)"""
    open_ = verify_series(open_, 2)
    high = verify_series(high, 2)
    low = verify_series(low, 2)
    close = verify_series(close, 2)
    offset = get_offset(offset)

    if open_ is None or high is None or low is None or close is None: return

    prior_open = open_.shift(1)
    prior_high = high.shift(1)
    prior_low = low.shift(1)
    prior_close = close.shift(1)

    down = prior_close < prior_open
    up = prior_close > prior_open
    # Default branch is C == O (exact float equality, as ta4j codes it); any
    # NaN input also lands here via `down`/`up` both being False, so it is
    # overwritten by `prior_invalid` below rather than read.
    x = (prior_high + prior_low + 2 * prior_close).copy()
    x[down] = (prior_high + 2 * prior_low + prior_close)[down]
    x[up] = (2 * prior_high + prior_low + prior_close)[up]

    prior_invalid = prior_open.isna() | prior_high.isna() | prior_low.isna() | prior_close.isna()
    x[prior_invalid] = float("nan")

    p = x / 4.0
    r1 = x / 2.0 - prior_low
    s1 = x / 2.0 - prior_high

    # NaN, not a division-by-zero warning, when close is 0 or NaN.
    close_safe = close.mask(close.isna() | (close == 0.0))

    dmp_p = (close_safe - p) / close_safe
    dmp_r1 = (close_safe - r1) / close_safe
    dmp_s1 = (close_safe - s1) / close_safe

    # Offset
    if offset != 0:
        dmp_p = dmp_p.shift(offset)
        dmp_r1 = dmp_r1.shift(offset)
        dmp_s1 = dmp_s1.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        dmp_p.fillna(kwargs["fillna"], inplace=True)
        dmp_r1.fillna(kwargs["fillna"], inplace=True)
        dmp_s1.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        dmp_p.fillna(method=kwargs["fill_method"], inplace=True)
        dmp_r1.fillna(method=kwargs["fill_method"], inplace=True)
        dmp_s1.fillna(method=kwargs["fill_method"], inplace=True)

    dmp_p.name = "DMP_P"
    dmp_r1.name = "DMP_R1"
    dmp_s1.name = "DMP_S1"

    df = DataFrame({
        dmp_p.name: dmp_p,
        dmp_r1.name: dmp_r1,
        dmp_s1.name: dmp_s1,
    })
    df.name = "DEMPIVOT"
    df.category = "overlap"

    return df


dempivot.__doc__ = \
"""DeMark Pivot Point and Reversal Levels, as distances to close (DEMPIVOT)

Tom DeMark's pivot point, first resistance (R1) and first support (S1),
anchored to the single PRIOR bar only (not ta4j's day/week/month period --
the issue's choice, because the single prior bar is what this project ports
elsewhere, e.g. `priorday_fib`), and emitted as a fraction of the current
close rather than as a price level (price levels are not scale-free).

Source: read in ta4j's `DeMarkPivotPointIndicator` and `DeMarkReversalIndicator`
(MIT licence), which link the StockCharts pivot-points page and cite no book
or page number; none is given here either. ta4j's own labels are kept for
the two reversal levels: R1 = X/2 - L, S1 = X/2 - H.

Calculation:
    O, H, L, C = the prior bar's (t-1) open, high, low, close

    X = H + 2L + C   if C < O
    X = 2H + L + C   if C > O
    X = H + L + 2C   if C == O   (exact float equality, as ta4j codes it)

    P  = X / 4
    R1 = X / 2 - L
    S1 = X / 2 - H

    DMP_P  = (close - P)  / close
    DMP_R1 = (close - R1) / close
    DMP_S1 = (close - S1) / close

NaN on the first bar (no prior bar), whenever any of the prior bar's O, H, L,
C is NaN, and whenever the current close is 0 or NaN.

Args:
    open_ (pd.Series): Series of 'open's
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.DataFrame: DMP_P, DMP_R1, DMP_S1 columns, dimensionless fractions of close.
"""
