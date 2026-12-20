# -*- coding: utf-8 -*-
"""VOA_10 -- issue #670.

Source: David Varadi, CSS Analytics, "A New (Better?) Measure of Risk and
Uncertainty: The Volatility of Acceleration" (2014-11-28) and "Volatility of
Acceleration Part Two" (2014-12-01). The measure is the blog author's own;
the post uses 10 days and says shorter lengths are too noisy. The formula
printed in the post carries a typo in its last term, so the prose definition
(the average absolute first difference of daily log returns) is followed.
The post's Forecast VOA extension is not part of this module. Nothing here
tests predictive value; existence, not evidence (the issue's own words).

GATE A -- the issue's formula, read bar-by-bar:

    r_k   = ln(close_k / close_(k-1))
    a_k   = |r_k - r_(k-1)|
    VOA_t = (1/n) * sum_(k = t-n+1 .. t) a_k          (n = 10)

The first `a` needs three closes, so the first value lands on the 12th close
(index `length + 1`). A window holding any NaN, or a close that is not a
finite positive number, is NaN: the return that uses it is dropped and every
`a` that reads that return with it, so a bad close empties the `length + 2`
windows it can reach (measured in tests/test_voa_10.py).

CAUSALITY. `r[t]` reads closes `t-1` and `t`, `a[t]` reads `r[t]` and
`r[t-1]`, the window ends at `t`. No step reads an index greater than `t`.

SCALE-FREE. The return is `ln(close / close.shift(1))` on a price RATIO, so a
x2^k rescale cancels exactly (`8a / 8b` is the same double as `a / b`); the
difference-of-logs spelling is not bit-identical (measured in
docs/measure_voa_10.py). The mean is pandas' rolling mean, O(1) per bar.
"""
import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series


def voa_10(close, length=None, offset=None, **kwargs):
    """Indicator: Varadi Volatility of Acceleration (VOA)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 10
    close = verify_series(close, length + 2)
    offset = get_offset(offset)

    if close is None:
        return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not finite and positive has no log return: it is missing.
    c = np.where(np.isfinite(c) & (c > 0), c, np.nan)
    px = Series(c, index=close.index)
    with np.errstate(over="ignore", divide="ignore"):
        r = np.log(px / px.shift(1))
    r = r.where(np.isfinite(r))
    voa = r.diff().abs().rolling(length, min_periods=length).mean()

    # Offset
    if offset != 0:
        voa = voa.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        voa.fillna(kwargs["fillna"], inplace=True)

    # Name & Category
    voa.name = f"VOA_{length}"
    voa.category = "volatility"

    return voa


voa_10.__doc__ = \
"""Varadi Volatility of Acceleration (VOA)

How much the daily log return keeps changing from one bar to the next,
averaged over the last `length` bars: a risk reading that rises with
direction changes. David Varadi, CSS Analytics (2014); see the module
source above and docs/Voa10Measured.md.

Calculation:
    Default Inputs:
        length=10
    r[T]   = LN(close[T] / close[T-1])
    a[T]   = ABS(r[T] - r[T-1])
    VOA[T] = SMA(a, length)[T]       (all `length` values required)

Args:
    close (pd.Series): Series of 'close's
    length (int): Bars in the mean. Default: 10
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: VOA_{length}, >= 0, log-return units, not annualised. NaN
        until the 12th close at the default, and while any close in the span
        is NaN, zero, negative or infinite.
"""
