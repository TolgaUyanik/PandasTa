# -*- coding: utf-8 -*-
# Volume Weighted Moving Average Convergence Divergence (Volume Weighted MACD)
from typing import Any, Optional
from numpy import nan
from pandas import DataFrame, Series
from pandas_ta.overlap.ema import ema
from pandas_ta.overlap.vwma import vwma
from pandas_ta.utils import get_offset, verify_series


def vwmacd(
    close: Series,
    volume: Series,
    fast: Optional[int] = None,
    slow: Optional[int] = None,
    signal: Optional[int] = None,
    offset: Optional[int] = None,
    **kwargs: Any,
) -> Optional[DataFrame]:
    """Indicator: Volume Weighted MACD (VWMACD)"""
    # Validate arguments
    fast = int(fast) if fast and fast > 0 else 12
    slow = int(slow) if slow and slow > 0 else 26
    signal = int(signal) if signal and signal > 0 else 9
    if slow < fast:
        fast, slow = slow, fast
    close = verify_series(close, max(fast, slow, signal))
    volume = verify_series(volume, max(fast, slow, signal))
    offset = get_offset(offset)

    if close is None or volume is None:
        return None

    # Calculate Result
    # Volume weighted moving averages
    fast_vwma = vwma(close, volume, length=fast)
    slow_vwma = vwma(close, volume, length=slow)

    # VWMACD line
    vwmacd = fast_vwma - slow_vwma

    # Signal line: a plain EMA of the VW-MACD line, started at its first defined bar
    # (as `macd` seeds its signal)
    first = vwmacd.first_valid_index()
    signal_line = vwmacd * nan
    if first is not None:
        _signal = ema(vwmacd.loc[first:], length=signal)
        if _signal is not None:
            # NaN wherever the line is NaN: the EMA would carry its last value across a gap
            signal_line = _signal.reindex(vwmacd.index).where(vwmacd.notna())

    # Histogram
    histogram = vwmacd - signal_line

    # Offset
    if offset != 0:
        vwmacd = vwmacd.shift(offset)
        signal_line = signal_line.shift(offset)
        histogram = histogram.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        vwmacd.fillna(kwargs["fillna"], inplace=True)
        signal_line.fillna(kwargs["fillna"], inplace=True)
        histogram.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        if kwargs["fill_method"] == "ffill":
            vwmacd.ffill(inplace=True)
            signal_line.ffill(inplace=True)
            histogram.ffill(inplace=True)
        elif kwargs["fill_method"] == "bfill":
            vwmacd.bfill(inplace=True)
            signal_line.bfill(inplace=True)
            histogram.bfill(inplace=True)

    # Name and Categorize it
    _props = f"_{fast}_{slow}_{signal}"
    vwmacd.name = f"VWMACD{_props}"
    signal_line.name = f"VWMACDs{_props}"
    histogram.name = f"VWMACDh{_props}"
    vwmacd.category = signal_line.category = histogram.category = "momentum"

    # Prepare DataFrame to return
    data = {
        vwmacd.name: vwmacd,
        histogram.name: histogram,
        signal_line.name: signal_line,
    }
    df = DataFrame(data)
    df.name = f"VWMACD{_props}"
    df.category = "momentum"

    return df


vwmacd.__doc__ = """Volume Weighted MACD (VWMACD)

Buff Dormeier's Volume-Weighted MACD: Appel's MACD with the two exponential averages
replaced by volume-weighted moving averages. The signal line stays a plain EMA.

Sources:
    Buff Dormeier, "Buff Up Your Moving Averages", Technical Analysis of Stocks &
    Commodities, February 2001, and "Investing With Volume Analysis" (2011); neither was
    read directly. Formula from secondary sources:
    https://www.luxalgo.com/library/concept/volume-weighted-macd/
    https://www.optuma.com/kb/optuma/tools/volume/volume-weighted-macd

Calculation:
    Default Inputs:
        fast=12, slow=26, signal=9

    VWMA(n) = SUM(close * volume, n) / SUM(volume, n)
    VWMACD = VWMA(fast) - VWMA(slow)
    Signal = EMA(VWMACD, signal)
    Histogram = VWMACD - Signal

    Signal is NaN wherever the line is NaN. After such a gap the EMA is not re-seeded:
    pandas `ewm(adjust=False)` keeps the pre-gap value with its weight decayed over the
    gap, so the first value after it is not (1 - a) * prev + a * x.

Args:
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    fast (int): The fast period. Default: 12
    slow (int): The slow period. Default: 26
    signal (int): The signal period. Default: 9
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.DataFrame: VWMACD, Signal, and Histogram columns.
"""
