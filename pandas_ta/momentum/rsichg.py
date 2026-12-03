# -*- coding: utf-8 -*-
"""RSICHG -- issue #462 (RSICHG-50). Source: speaker's illustrative screener
construction, video KTXJdkhedaM, QuantInsti channel, "How to Build a Stock
Screener in Python" -- "I will use change divided by two into the standard
deviation." The speaker turns RSI into a momentum score in [-1, 1] with a
clip; this fork's issue drops the clip (a monotone squash a rank-based check
does not need) and fixes N = 50 / ddof = 1, left unstated in the video.

Gate A (math source, weakest of the four kinds -- see
docs/ImplementingAnIndicator.md): the formula is reproduced directly, so the
check is an independent from-scratch loop in tests/test_rsichg.py, not a
line-by-line source citation.
"""
from pandas_ta.momentum.rsi import rsi
from pandas_ta.utils import get_offset, verify_series


def rsichg(close, rsi_length=None, stdev_length=None, offset=None, **kwargs):
    """Indicator: RSI Change Score (RSICHG)"""
    rsi_length = int(rsi_length) if rsi_length and int(rsi_length) > 0 else 14
    stdev_length = int(stdev_length) if stdev_length and int(stdev_length) > 0 else 50
    close = verify_series(close, rsi_length + stdev_length)
    offset = get_offset(offset)
    if close is None:
        return

    # d_t = RSI_t - RSI_(t-1); stdev(d, N)_t over d_(t-N+1) .. d_t, current bar included.
    d = rsi(close, length=rsi_length).diff(1)
    stdev = d.rolling(stdev_length).std(ddof=1)
    result = d / (2 * stdev)
    result[stdev == 0] = float("nan")  # explicit: a nonzero d over a zero stdev is otherwise +-inf

    if offset != 0:
        result = result.shift(offset)

    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    result.name = f"RSICHG_{rsi_length}_{stdev_length}"
    result.category = "momentum"
    return result


rsichg.__doc__ = \
"""RSI Change Score (RSICHG)

How large the latest one-bar change of the 14-bar RSI is compared with its
own typical change over the last 50 bars. The speaker's illustrative
screener construction (not a published indicator, not tested here for
predictive value) from a QuantInsti video turns RSI into a momentum score
between -1 and 1 by dividing the one-bar RSI change by twice its standard
deviation; this port drops the video's clip to [-1, 1] (a clip is a
monotone squash and a rank-based check does not need it) and fixes the
standard-deviation window (N = 50) and its ddof (1, the pandas default),
both left unstated in the video.

Sources:
    QuantInsti, "How to Build a Stock Screener in Python" (video KTXJdkhedaM)

Calculation:
    Default Inputs:
        rsi_length=14, stdev_length=50
    RSI = Relative Strength Index (Wilder smoothing, this fork's `rsi`)

    d = RSI(close, rsi_length).diff(1)
    stdev = STDEV(d, stdev_length, ddof=1)   # current bar included
    RSICHG = d / (2 * stdev)                 # NaN when stdev is 0

Args:
    close (pd.Series): Series of 'close's
    rsi_length (int): RSI period. Default: 14
    stdev_length (int): Standard-deviation window over the RSI change. Default: 50
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: New feature generated, dimensionless and unbounded.
"""
