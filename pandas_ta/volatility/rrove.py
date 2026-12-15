# -*- coding: utf-8 -*-
"""Meyers Range Roving -- issue #458 (RROVE-6). Source: Dennis Meyers, "Range Roving",
Active Trader (March 2003), as Perry Kaufman presents it in *Trading Systems and
Methods* (5th ed., Wiley 2013) ch. 17 "Adaptive Techniques", section "Adaptive
Intraday Breakout System" (Kaufman's footnote 11). The book's two entry thresholds
belong to Meyers' trading rule, not to this column; only the normalized-range
formula below is ported. ``ATR(n)`` is the issue-writer's choice of "simple mean of
the true range over n bars" (not this fork's `atr`, whose default smoothing is not
Wilder's -- see #9).
"""
import numpy as np
from pandas import DataFrame, Series

from pandas_ta.utils import get_offset, verify_series


def rrove(high, low, close, length=None, power=None, offset=None, **kwargs):
    """Indicator: Meyers Range Roving (RROVE)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 6
    power = float(power) if power is not None else 0.75
    _min = 2 * length
    high = verify_series(high, _min)
    low = verify_series(low, _min)
    close = verify_series(close, _min)
    offset = get_offset(offset)

    if high is None or low is None or close is None: return

    # TR_t = max(high_t, close_(t-1)) - min(low_t, close_(t-1)), computed
    # directly from the issue's formula -- NOT `pandas_ta.volatility.true_range`,
    # whose `non_zero_range` helper adds a hidden epsilon to every bar the
    # moment any high==low bar exists anywhere in the series, which would make
    # ATR_t == 0 (an explicit NaN case below) nearly unreachable. `np.maximum`/
    # `np.minimum` propagate NaN, so a missing high/low/prev_close blanks TR_t,
    # including bar 0 (prev_close undefined).
    prev_close = close.shift(1)
    tr = Series(
        np.maximum(high.to_numpy(), prev_close.to_numpy())
        - np.minimum(low.to_numpy(), prev_close.to_numpy()),
        index=close.index,
    )
    # ATR_t = the SIMPLE mean of TR over the trailing `length` bars, bar t
    # included. `.rolling(length).mean()` defaults `min_periods` to `length`,
    # so a NaN anywhere in the window blanks ATR_t rather than averaging
    # around it.
    atr = tr.rolling(length).mean()
    scale = length ** power

    # HR_t = high_t - low_(t-n); LR_t = low_t - high_(t-n): the single bar n
    # bars back, not the n-bar extreme. Both can be negative.
    hr = high - low.shift(length)
    lr = low - high.shift(length)

    with np.errstate(divide="ignore", invalid="ignore"):
        nhr = hr / (scale * atr)
        nlr = lr / (scale * atr)
    # ATR_t == 0 forces NaN rather than +/-inf or an accidental 0/0 NaN.
    nhr = nhr.mask(atr == 0)
    nlr = nlr.mask(atr == 0)

    # HRmax_t = max(NHR_(t-n+1)..NHR_t); LRmax_t = max(NLR_(t-n+1)..NLR_t) of
    # the SIGNED values. Same `min_periods=length` default: one NaN NHR/NLR
    # inside the window blanks the maximum over that window too.
    hrmax = nhr.rolling(length).max()
    lrmax = nlr.rolling(length).max()

    # Offset
    if offset != 0:
        hrmax = hrmax.shift(offset)
        lrmax = lrmax.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        hrmax.fillna(kwargs["fillna"], inplace=True)
        lrmax.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        hrmax.fillna(method=kwargs["fill_method"], inplace=True)
        lrmax.fillna(method=kwargs["fill_method"], inplace=True)

    # Name and Categorize it. Column names are the issue's stated output
    # names literally: `power` prints as given (0.75 -> "0.75").
    _props = f"_{length}_{power}"
    hrmax.name = f"RROVE_HR{_props}"
    lrmax.name = f"RROVE_LR{_props}"

    df = DataFrame({hrmax.name: hrmax, lrmax.name: lrmax})
    df.name = f"RROVE{_props}"
    df.category = "volatility"

    return df


rrove.__doc__ = \
"""Meyers Range Roving (RROVE)

How far today's high reaches above the low of `n` bars ago, and today's low
below the high of `n` bars ago, each in ATR units scaled by `n**power`, as the
highest of the last `n` such (signed) values. Unitless and scale-free.

Source: Dennis Meyers, "Range Roving", Active Trader (March 2003), as Perry
Kaufman presents it in *Trading Systems and Methods* (5th ed., Wiley 2013)
ch. 17 "Adaptive Techniques", section "Adaptive Intraday Breakout System"
(Kaufman's footnote 11). Kaufman's `n=6` and `power=0.75` are the values he
reports from QQQ tests; the book's two entry thresholds belong to Meyers'
trading rule and are not part of this column. The book says "ATR(n)" with no
smoothing flavour: the simple mean of the true range over `n` bars (not this
fork's `atr`, whose default smoothing is not Wilder's) is the issue-writer's
choice, as is applying the formula with no session boundary (the book's
example is intraday, but the formula needs none).

Calculation:
    Default Inputs:
        length=6, power=0.75
    TR_t  = max(high_t, close_(t-1)) - min(low_t, close_(t-1)); computed
            directly here, not via `pandas_ta.volatility.true_range` (its
            `non_zero_range` helper adds a hidden epsilon on any high==low
            bar, which would make ATR_t == 0 unreachable)
    ATR_t = mean(TR_(t-n+1) .. TR_t), the simple (not Wilder's) mean, bar t
            included; NaN if any TR in the window is NaN
    HR_t  = high_t - low_(t-n)
    LR_t  = low_t - high_(t-n)
    NHR_t = HR_t / (n**power * ATR_t); NaN when ATR_t == 0
    NLR_t = LR_t / (n**power * ATR_t); NaN when ATR_t == 0
    HRmax_t = max(NHR_(t-n+1) .. NHR_t), of the SIGNED values
    LRmax_t = max(NLR_(t-n+1) .. NLR_t), of the SIGNED values

    NaN until 2n bars exist (the first NHR/NLR is at zero-based bar n, and n
    of them are needed for the first HRmax/LRmax). A NaN anywhere inside
    either rolling window gives NaN, not a partial average/max.

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    length (int): Lookback `n`. Default: 6
    power (float): Exponent `a` scaling ATR by `n**a`. Default: 0.75
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.DataFrame: RROVE_HR_length_power (HRmax), RROVE_LR_length_power (LRmax)
"""
