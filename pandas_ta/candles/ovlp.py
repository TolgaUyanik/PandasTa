# -*- coding: utf-8 -*-
# Ported from: // This Pine Script® code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
# // © bnhz11
"""OVLP -- bar overlap fraction, issue #514.

Source: bnhz11, Pine library "BH_Lib" (published 2026-03-26), exported
functions `overlapRange` and `overlapPct`,
https://www.tradingview.com/script/WmzTjacw-BH-Lib/ -- MPL-2.0.

GATE A -- the source, line by line (Pine v6, `//@version=6` at L13; bar t
the current bar, t-1 the prior):
    L25-26   fullRange()    => high - low
             -> `bar_range`
    L203-204 overlapRange() => math.max(0, math.min(high[1], high)
                                          - math.max(low[1], low))
             -> `overlap` (same operands, same order)
    L210-212 overlapPct()   => fr = fullRange()
                               fr != 0 ? overlapRange() / fr * 100 : 0.0
             -> `overlap / bar_range`, without the `* 100` (deviation 1)
                and NaN instead of 0.0 when the range is not positive
                (deviation 2)
On the first bar `high[1]` / `low[1]` are na; read from Pine's na
semantics, not run in Pine, the source's result is na there unless the first
bar is flat (then 0.0, L212; deviation 2). Here the first
bar is NaN through `shift(1)` then `np.minimum` / `np.maximum`, which
propagate NaN (pinned by tests/test_ovlp.py).

TWO DELIBERATE DEVIATIONS from the source (issue #514's choices):
    1. Scale 0..1, not a percentage (the source's value divided by 100).
    2. A flat bar (high == low) is NaN, not 0: 0 means "no shared range",
       and a bar with no range has no fraction to report. A malformed bar
       with high < low is NaN too (the source gives -0.0 there when the
       prior bar has a value: the overlap clips to 0 at L204 and L212
       divides it by the negative range; read from the source, not run in
       Pine); `bar_range.where(bar_range > 0)`
       covers both. The high < low case is the contributor's choice, not
       the issue's (docs/OvlpMeasured.md, decision 3).
The first bar is NaN (no prior bar).

CAUSALITY. Bar t reads high/low at t and t-1 only (`.shift(1)`).

SCALE-FREE. `overlap` and `bar_range` are both differences of prices, so a
price rescale by k scales both by k and the ratio is unchanged.
"""
import numpy as np

from pandas_ta.utils import get_offset, verify_series


def ovlp(high, low, offset=None, **kwargs):
    """Indicator: Bar Overlap Fraction (OVLP)"""
    # Validate Arguments
    high = verify_series(high, 2)
    low = verify_series(low, 2)
    offset = get_offset(offset)
    if high is None or low is None:
        return

    # Calculate Result
    prior_high = high.shift(1)
    prior_low = low.shift(1)
    # np.minimum/np.maximum propagate NaN, so the first bar stays NaN.
    overlap = (np.minimum(high, prior_high) - np.maximum(low, prior_low)).clip(lower=0.0)
    bar_range = high - low
    # Flat bar (range 0): NaN on purpose (deviation 2 above).
    result = overlap / bar_range.where(bar_range > 0)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        result.fillna(method=kwargs["fill_method"], inplace=True)

    # Name & Category
    result.name = "OVLP_1"
    result.category = "candles"
    return result


ovlp.__doc__ = \
"""Bar Overlap Fraction (OVLP)

The share of the current bar's high-low range that lies inside the previous
bar's high-low range. 1 = the bar sits fully inside the previous bar (inside
bar); 0 = a gap, or no shared range; below 1 when the bar engulfs a smaller
previous bar.

Sources:
    bnhz11, BH_Lib (`overlapRange`, `overlapPct`), MPL-2.0,
    https://www.tradingview.com/script/WmzTjacw-BH-Lib/

Calculation:
    Default Inputs: none
    overlap = max(0, min(high, high[1]) - max(low, low[1]))
    OVLP = overlap / (high - low); NaN when high <= low; NaN on the first bar

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.Series: OVLP_1, in [0, 1].
"""
