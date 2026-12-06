# -*- coding: utf-8 -*-
"""TRMV -- issue #457. Source: Perry Kaufman, Trading Systems and Methods (5th ed.,
Wiley 2013), ch. 9 "Momentum and Oscillators", sections "Adding Volume to Momentum" and
"Scaling by a Percentage or Volatility". Kaufman multiplies an n-bar momentum by average
volume and, in the TRMV form, first divides the momentum by an average true range; he
names no earlier author, gives no n, and only bounds the ATR window to 20-65 days. n=10,
p=20, averaging the true range as a plain simple mean (not this fork's Wilder-style
`atr`, see #9), and dividing by a longer m=60 average volume (instead of Kaufman's raw,
not-comparable-across-tickers average volume) are the issue's choices, not the book's.
"""
from numpy import maximum, minimum
from pandas_ta.utils import get_offset, verify_series


def trmv(high, low, close, volume, n=None, p=None, m=None, offset=None, **kwargs):
    """Indicator: Kaufman True-Range-scaled Momentum-Volume (TRMV)"""
    # Validate arguments
    n = int(n) if n and int(n) > 0 else 10
    p = int(p) if p and int(p) > 0 else 20
    m = int(m) if m and int(m) > 0 else 60
    _min = max(n + 1, p + 1, m)
    high = verify_series(high, _min)
    low = verify_series(low, _min)
    close = verify_series(close, _min)
    volume = verify_series(volume, _min)
    offset = get_offset(offset)

    if high is None or low is None or close is None or volume is None: return

    # Calculate Result
    prev_close = close.shift(1)
    # NumPy's maximum/minimum propagate NaN (unlike Python's max/min), so TR
    # is NaN on bar 0, where there is no previous close.
    tr = maximum(high, prev_close) - minimum(low, prev_close)

    atr_sma = tr.rolling(p).mean()
    vol_n = volume.rolling(n).mean()
    vol_m = volume.rolling(m).mean()

    # 0/0 -> NaN, not inf: a dead TR window or a dead volume window carries
    # no information, and `/0` on a signed numerator would produce +-inf.
    denom_tr = atr_sma.where(atr_sma != 0)
    denom_vol = vol_m.where(vol_m != 0)

    trmv = (close - close.shift(n)) / denom_tr * (vol_n / denom_vol)

    # Offset
    if offset != 0:
        trmv = trmv.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        trmv.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    trmv.name = f"TRMV_{n}_{p}_{m}"
    trmv.category = "volume"

    return trmv


trmv.__doc__ = \
"""Kaufman True-Range-scaled Momentum-Volume (TRMV)

Perry Kaufman, Trading Systems and Methods (5th ed., Wiley 2013), ch. 9,
"Adding Volume to Momentum" and "Scaling by a Percentage or Volatility": an
n-bar price change, scaled by the average true range instead of price (so
the result is scale-free), weighted by how the recent average volume
compares with a longer-term average volume. Kaufman multiplies by the raw
average volume (shares, not comparable across tickers); dividing by a
longer m-bar average volume is this fork's scale-free adaptation, not his.
Kaufman names no earlier author for either form and bounds the ATR window
to 20-65 days without naming one; n=10, p=20, m=60 are the issue's choices.

The average true range here is the plain p-bar SIMPLE mean of TR, not this
fork's `atr` (Wilder-style smoothing, a different average -- #9).

Calculation:
    Default Inputs:
        n=10, p=20, m=60
    TR = max(high, close[1]) - min(low, close[1])     (NaN on bar 0)
    ATR_SMA = SMA(TR, p)
    VOL_N = SMA(volume, n)
    VOL_M = SMA(volume, m)
    TRMV = (close - close[n]) / ATR_SMA * (VOL_N / VOL_M)

NaN until `close[n]`, `ATR_SMA` and `VOL_M` all exist (`m` bars with the
defaults, since m > p >= n), and whenever `ATR_SMA` or `VOL_M` is 0. A NaN
anywhere inside a rolling window propagates to that window's mean, which
propagates to the output.

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    n (int): Momentum lookback. Default: 10
    p (int): True-range averaging window. Default: 20
    m (int): Longer volume-averaging window. Default: 60
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: New feature generated, signed, scale-free.
"""
