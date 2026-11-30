# -*- coding: utf-8 -*-
"""OBTR -- issue #440. Source: Thomas Bierovic's On-Balance True Range, as given by
Perry Kaufman, *Trading Systems and Methods* (5th ed., Wiley 2013), ch. 20: OBV's
accumulation rule with true range in place of volume, plus a 9-bar EMA signal line.
The line-minus-signal gap, divided by ATR(14), is the issue writer's scale-free choice
(not the book's own column), made so the output does not depend on the line's start bar.

TODO(port): none left -- Gate A citation, formula and causality argument are below.
"""
import numpy as np
from pandas_ta.overlap import ema
from pandas_ta.volatility import atr, true_range
from pandas_ta.utils import get_offset, verify_series


def obtr(high, low, close, signal=None, atr_length=None, offset=None, **kwargs):
    """Indicator: On-Balance True Range (OBTR)"""
    # Validate Arguments
    signal = int(signal) if signal and int(signal) > 0 else 9
    atr_length = int(atr_length) if atr_length and int(atr_length) > 0 else 14
    min_length = max(signal, atr_length)
    high = verify_series(high, min_length)
    low = verify_series(low, min_length)
    close = verify_series(close, min_length)
    offset = get_offset(offset)
    if high is None or low is None or close is None:
        return

    # Calculate Result
    # TR_t = max(high_t, close_{t-1}) - min(low_t, close_{t-1}); the fork's
    # `true_range` computes this as the abs-max of [high-low, high-prev_close,
    # low-prev_close], which is the same value (Wilder's true range).
    tr = true_range(high=high, low=low, close=close)
    diff = close.diff()
    sign = diff.where(diff.isna(), np.sign(diff))  # NaN diff stays NaN, not "unchanged"
    contrib = sign * tr
    # OBTR is 0 on the first bar that HAS a previous close (bar 1): there is
    # no OBTR_(-1)/OBTR_0 to add a signed TR onto yet, so that bar is the
    # recursion's seed, not its first step. From the next bar on, the
    # ordinary OBTR_t = OBTR_(t-1) +/- TR_t / unchanged rule applies; a
    # same-close bar (sign 0) already leaves the running total unchanged.
    first_valid = contrib.first_valid_index()
    if first_valid is not None:
        contrib.loc[first_valid] = 0.0
    obtr_line = contrib.cumsum()

    obtr_signal = ema(obtr_line, length=signal)
    atr_val = atr(high=high, low=low, close=close, length=atr_length)

    result = (obtr_line - obtr_signal) / atr_val
    result = result.mask(atr_val == 0)  # NaN at ATR_t = 0, per the issue

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        result.fillna(method=kwargs["fill_method"], inplace=True)

    # Name and Categorize it
    result.name = f"OBTR_{signal}_{atr_length}"
    result.category = "momentum"
    return result


obtr.__doc__ = \
"""On-Balance True Range (OBTR)

Whether recent bars' true ranges came mostly on up-closes or on down-closes: the gap
between Bierovic's on-balance true range line and its 9-bar EMA signal, in ATR units.
OBV's rule (sum true range, signed by the day's close direction, instead of volume)
applied to true range instead of volume, then compared to its own EMA so the column
does not carry the line's dependence on its arbitrary start bar, and divided by ATR so
it is scale-free.

Sources:
    Thomas Bierovic, in Perry Kaufman, "Trading Systems and Methods", 5th ed.
    (Wiley, 2013), ch. 20.

Calculation:
    Default Inputs:
        signal=9, atr_length=14
    TR = True Range (the fork's `true_range`, Wilder's true range)
    OBTR_t = OBTR_(t-1) + TR_t    if close_t > close_(t-1)
           = OBTR_(t-1) - TR_t    if close_t < close_(t-1)
           = OBTR_(t-1)           otherwise
    (OBTR_1 = 0: the seed, on the first bar with a previous close)
    OBTR_SIGNAL = EMA(OBTR, signal)
    ATR = ATR(high, low, close, atr_length), the fork's default smoothing ("rma",
        which is not Wilder's smoothing; see `atr`'s docstring)

    OBTR_<signal>_<atr_length> = (OBTR - OBTR_SIGNAL) / ATR
    NaN until both OBTR_SIGNAL and ATR exist, and at ATR_t = 0.

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    signal (int): EMA length for the signal line. Default: 9
    atr_length (int): ATR length for the scale-free divisor. Default: 14
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.Series: New feature generated.
"""
