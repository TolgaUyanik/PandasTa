# -*- coding: utf-8 -*-
# Projection Oscillator (PO)
from typing import Any, Optional
from numpy import nan
from pandas import Series
from pandas_ta.overlap.linreg import linreg
from pandas_ta.utils import get_offset, verify_series


def po(
    high: Series,
    low: Series,
    close: Series,
    length: Optional[int] = None,
    offset: Optional[int] = None,
    **kwargs: Any,
) -> Optional[Series]:
    """Indicator: Projection Oscillator (PO)"""
    # Validate arguments
    length = int(length) if length and length > 1 else 14
    high = verify_series(high, length)
    low = verify_series(low, length)
    close = verify_series(close, length)
    offset = get_offset(offset)

    if high is None or low is None or close is None:
        return None

    # Calculate Result
    # Slopes of the least-squares lines through the last `length` highs and lows
    slope_high = linreg(high, length=length, slope=True)
    slope_low = linreg(low, length=length, slope=True)

    # Projection bands: each of the last `length` highs (lows), carried forward to
    # today along its regression slope; the band is the max (min) of them.
    # k = 0 is today's bar, so only past and current bars are read.
    upper = high.copy()
    lower = low.copy()
    for k in range(1, length):
        upper = upper.combine(high.shift(k) + k * slope_high, max)
        lower = lower.combine(low.shift(k) + k * slope_low, min)
    defined = slope_high.notna() & slope_low.notna()
    upper = upper.where(defined)
    lower = lower.where(defined)

    # Where the close sits between the bands, 0 at the lower and 100 at the upper
    width = upper - lower
    po = 100 * (close - lower) / width.where(width > 0, nan)

    # Offset
    if offset != 0:
        po = po.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        po.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        if kwargs["fill_method"] == "ffill":
            po.ffill(inplace=True)
        elif kwargs["fill_method"] == "bfill":
            po.bfill(inplace=True)

    # Name and Categorize it
    po.name = f"PO_{length}"
    po.category = "momentum"

    return po


po.__doc__ = """Projection Oscillator (PO)

Mel Widner's Projection Oscillator: where the close sits between his Projection Bands,
as a percentage (0 at the lower band, 100 at the upper). The bands take the highs (lows)
of the last `length` bars, carry each forward to the current bar parallel to the
linear regression line of the highs (lows), and keep the highest (lowest).

Sources:
    Mel Widner, "Signaling Change with Projection Bands", Technical Analysis of
    Stocks & Commodities, July 1995 (not read directly). Formula as transcribed at
    https://www.prorealcode.com/prorealtime-indicators/projection-oscillator/
    and https://www.prorealcode.com/prorealtime-indicators/projection-bands/

Calculation:
    Default Inputs:
        length=14

    SH = slope of the linear regression of high over `length` bars
    SL = slope of the linear regression of low over `length` bars
    UPPER = max(high[k] + k * SH, k = 0 .. length-1)
    LOWER = min(low[k] + k * SL, k = 0 .. length-1)
    PO = 100 * (close - LOWER) / (UPPER - LOWER)

    Two choices where the transcription's code differs from its own description,
    which says the extremes of "the specified number of days" are projected
    "forward (parallel to a linear regression line)": the window is `length` bars
    (the code loops k = 0 .. length, one bar more), and lows are carried forward
    with + k * SL like the highs (the code subtracts). UPPER = LOWER gives NaN.

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    length (int): The period. Default: 14
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.Series: New feature generated.
"""
