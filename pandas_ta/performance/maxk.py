# -*- coding: utf-8 -*-
import numpy as np
from pandas import Series
from pandas_ta.utils import get_offset, verify_series


def maxk(close, length=None, k=None, offset=None, **kwargs):
    """Indicator: Mean of the k largest one-bar returns, MAX(k) lottery (MAXK)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 21
    k = 5 if k is None else int(k)
    if not 1 <= k <= length:
        raise ValueError(f"maxk: need 1 <= k <= length, got k={k}, length={length}")
    close = verify_series(close, length + 1)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    c = np.where(c > 0, c, np.nan)
    # One-bar simple return as a price ratio, same convention as max_return.
    ret = np.concatenate(([np.nan], c[1:] / c[:-1] - 1.0))

    n = len(ret)
    values = np.full(n, np.nan)
    if n >= length:
        windows = np.lib.stride_tricks.sliding_window_view(ret, length)
        # min_periods=length: a window with a missing return is NaN, not a
        # mean over fewer than k values.
        complete = ~np.isnan(windows).any(axis=1)
        top_k = -np.sort(-windows[complete], axis=1)[:, :k]
        tail = values[length - 1:]
        tail[complete] = top_k.mean(axis=1)
    maxk_ = Series(values, index=close.index)

    # Offset
    if offset != 0:
        maxk_ = maxk_.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        maxk_.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    maxk_.name = f"MAXK_{length}_{k}"
    maxk_.category = "performance"

    return maxk_


maxk.__doc__ = \
"""Mean of the k largest one-bar returns, MAX(k) lottery (MAXK)

The average of the `k` largest one-bar simple returns over the last `length`
bars, the current bar included: one outlier day no longer sets the whole
value, unlike `max_return`'s single largest return. `MAXK_21_1` equals
`MAXRET_21` exactly -- the test oracle for this port.

Source: Bali, Cakici and Whitelaw (2011), "Maxing out: Stocks as lotteries
and the cross-section of expected returns", J. Financial Economics 99 (the
2009 working-paper record is the only one Crossref returns; no page range is
stated here), MAX(k) variant, named from this fork's `max_return` docstring
and not re-read in the paper for this port. The five-day form (k=5) is from
Alpha Architect's "Investor Attention and the Low Volatility Anomaly"
(2018-05-24), describing a Finance Research Letters study (Hsu and Chen,
November 2017) that uses the average of the five highest daily returns in a
month as an attention proxy. `length`=21 and the simple (not log) return are
copied from `max_return` for comparability; its docstring says the mean-of-k
variant is not ported -- this is that variant. PandasTa issue #470.

Causal: bar T reads closes T - length .. T. Scale-free: each return is a
price ratio minus one, so a constant price factor cancels; bit-identical
under x8 and x64. A NaN, zero or negative close leaves the returns into and
out of it missing, and any window holding a missing return is NaN. `k` must
satisfy 1 <= k <= length; at k = length the column is the window mean return.

Calculation:
    Default Inputs:
        length=21, k=5
    r_t = close_t / close_{t-1} - 1
    MAXK = mean of the k largest values among r_{T-length+1}, ..., r_T

Args:
    close (pd.Series): Series of 'close's
    length (int): Returns in the window. Default: 21
    k (int): Number of largest returns averaged. Default: 5
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: MAXK_{length}_{k}
"""
