# -*- coding: utf-8 -*-
"""ASTOCH_ER -- issue #441. Source: Perry Kaufman, *Trading Systems and Methods*
(5th ed., Wiley 2013), ch. 17, "Making Momentum Calculations Adaptive": a stochastic
%K whose look-back is set each bar by Kaufman's efficiency ratio (the same ER as
KAMA), shortening in efficient (trending) stretches and lengthening in noisy ones.
The book gives the fast/slow ends as "the same as KAMA" (2 and 30); ER = 0 on a flat
10-bar path is the issue writer's choice, not stated in the book.
"""
import numpy as np
from pandas import Series
from pandas_ta.overlap.sma import sma
from pandas_ta.utils import get_offset, verify_series


def astoch_er(high, low, close, er_length=None, fast=None, slow=None, smooth=None,
              offset=None, **kwargs):
    """Indicator: Adaptive Stochastic, Efficiency-Ratio look-back (ASTOCH_ER)"""
    # Validate Arguments
    er_length = int(er_length) if er_length and int(er_length) > 0 else 10
    fast = int(fast) if fast and int(fast) > 0 else 2
    slow = int(slow) if slow and int(slow) > 0 else 30
    smooth = int(smooth) if smooth and int(smooth) > 0 else 3
    if slow < fast:
        fast, slow = slow, fast
    min_length = max(slow, er_length + 1)
    high = verify_series(high, min_length)
    low = verify_series(low, min_length)
    close = verify_series(close, min_length)
    offset = get_offset(offset)
    if high is None or low is None or close is None:
        return

    # Kaufman's Efficiency Ratio: net change over er_length bars divided by the
    # sum of the er_length trailing one-bar absolute changes; 0 where that sum
    # is 0 (the issue writer's choice for a flat path, not the book's).
    net_change = close.diff(er_length).abs()
    volatility_sum = close.diff(1).abs().rolling(er_length).sum()
    er = net_change / volatility_sum
    er = er.where(volatility_sum != 0, 0.0)

    # per_t = int(slow - (slow - fast) * ER_t), truncated toward zero. By the
    # triangle inequality |sum of signed diffs| <= sum of their absolutes, ER
    # is in [0, 1] in exact arithmetic, which already bounds per_t to
    # [fast, slow]; the clip guards that bound against float noise in the
    # ratio, it does not change the formula.
    per = slow - (slow - fast) * er
    per_arr = np.trunc(per.to_numpy())
    per_arr = np.clip(per_arr, fast, slow)
    valid = ~np.isnan(per_arr)

    n = high.size
    windows = np.arange(fast, slow + 1)
    high_arr = high.to_numpy(dtype=float)
    low_arr = low.to_numpy(dtype=float)
    hh_by_window = np.full((n, windows.size), np.nan)
    ll_by_window = np.full((n, windows.size), np.nan)
    high_s = Series(high_arr)
    low_s = Series(low_arr)
    for j, w in enumerate(windows):
        hh_by_window[:, j] = high_s.rolling(int(w)).max().to_numpy()
        ll_by_window[:, j] = low_s.rolling(int(w)).min().to_numpy()

    col_idx = np.zeros(n, dtype=int)
    col_idx[valid] = (per_arr[valid] - fast).astype(int)
    rows = np.arange(n)
    hh = hh_by_window[rows, col_idx]
    ll = ll_by_window[rows, col_idx]
    hh[~valid] = np.nan
    ll[~valid] = np.nan

    close_arr = close.to_numpy(dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        raw = 100 * (close_arr - ll) / (hh - ll)
    raw[hh == ll] = np.nan

    # NaN until `slow` bars and `er_length` close changes both exist -- the
    # issue's explicit floor, independent of what any single bar's per_t needs.
    floor = slow - 1
    if floor > 0:
        raw[:floor] = np.nan

    raw = Series(raw, index=close.index)
    result = sma(raw, length=smooth)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        result.fillna(method=kwargs["fill_method"], inplace=True)

    # Name and Categorize it
    result.name = f"ASTOCH_{er_length}_{fast}_{slow}_{smooth}"
    result.category = "momentum"
    return result


astoch_er.__doc__ = \
"""Adaptive Stochastic, Efficiency-Ratio look-back (ASTOCH_ER)

A stochastic %K whose look-back shortens in efficient (trending) stretches and
lengthens in noisy ones, set each bar by Kaufman's efficiency ratio -- the same
ratio KAMA uses to adapt its own smoothing constant.

Sources:
    Perry Kaufman, "Trading Systems and Methods", 5th ed. (Wiley, 2013), ch. 17,
    "Making Momentum Calculations Adaptive".

Calculation:
    Default Inputs:
        er_length=10, fast=2, slow=30, smooth=3
    ER_t = ABS(close_t - close_(t-er_length)) / SUM(ABS(close.diff(1)), er_length)
        (0 when the denominator is 0)
    per_t = int(slow - (slow - fast) * ER_t), truncated toward zero, in [fast, slow]
    HH = highest high of the last per_t bars (bar t included)
    LL = lowest low of the last per_t bars (bar t included)
    raw_t = 100 * (close_t - LL) / (HH - LL), NaN when HH == LL
    ASTOCH_ER = SMA(raw, smooth), NaN if any of the smooth bars is NaN
    NaN until `slow` bars and `er_length` close changes both exist.

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    er_length (int): Efficiency Ratio period. Default: 10
    fast (int): Shortest look-back, at ER = 1 (fully efficient). Default: 2
    slow (int): Longest look-back, at ER = 0 (flat/noisy). Default: 30
    smooth (int): SMA period applied to the raw %K. Default: 3
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.Series: New feature generated.
"""
