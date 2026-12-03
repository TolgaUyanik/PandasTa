# -*- coding: utf-8 -*-
"""TSV -- Time Segmented Volume, issue #460.

Source: Worden Brothers (TC2000), Time Segmented Volume, the math read in ta4j's
`TimeSegmentedVolumeIndicator` (MIT licence). ta4j's source names no author, so the Worden
Brothers attribution is the one commonly given for TSV and is not confirmed from ta4j itself.
ta4j's javadoc prose says close minus open, but its code computes the close-to-close change;
this port follows the code. ta4j fixes no default window; n = 18 and the two scale-free output
forms below (TSVB, TSVM) are the issue's choice.
"""
from pandas import DataFrame
from pandas_ta.utils import get_offset, verify_series


def tsv(close, volume, length=None, offset=None, **kwargs):
    """Indicator: Time Segmented Volume (TSV)"""
    length = int(length) if length and int(length) > 0 else 18
    close = verify_series(close, length + 1)
    volume = verify_series(volume, length + 1)
    offset = get_offset(offset)

    if close is None or volume is None:
        return

    diff = close.diff()
    signed = diff * volume
    # Window size == min_periods: pandas' rolling sum counts only non-NaN entries
    # towards min_periods, so one NaN (close or volume) anywhere in the window
    # drops the valid count below the window size and the whole sum is NaN.
    tsv_raw = signed.rolling(length, min_periods=length).sum()
    abs_sum = (diff.abs() * volume).rolling(length, min_periods=length).sum()
    vol_sum = volume.rolling(length, min_periods=length).sum()

    tsvb = tsv_raw / abs_sum.where(abs_sum > 0)
    tsvm = tsv_raw / (vol_sum.where(vol_sum > 0) * close.where(close > 0))

    # Offset
    if offset != 0:
        tsvb = tsvb.shift(offset)
        tsvm = tsvm.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        tsvb.fillna(kwargs["fillna"], inplace=True)
        tsvm.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    tsvb.name = f"TSVB_{length}"
    tsvm.name = f"TSVM_{length}"
    tsvb.category = tsvm.category = "volume"

    # Prepare DataFrame to return
    df = DataFrame({tsvb.name: tsvb, tsvm.name: tsvm})
    df.name = f"TSV_{length}"
    df.category = "volume"

    return df


tsv.__doc__ = \
"""Time Segmented Volume (TSV)

Which way volume-weighted price change has pushed over the last `length` bars: a bounded flow
ratio and the volume-weighted mean one-bar change as a fraction of close.

Source: Worden Brothers, Time Segmented Volume (TC2000), the math read in ta4j's
`TimeSegmentedVolumeIndicator` (MIT licence; no author named there). ta4j's javadoc prose says
close minus open, but its code uses the close-to-close change; this port follows the code. ta4j
has no default window; length = 18 and both scale-free output forms are the issue's choice
(#460). The raw rolling sum of signed, volume-weighted change carries the volume level and is
not scale-free on its own; both outputs below divide it by a volume-weighted quantity instead.

Calculation:
    Default Inputs:
        length=18
    diff = close.diff()                                     # close_i - close_(i-1)
    TSV = SUM(diff * volume, length)                         # plain rolling sum, no smoothing
    TSVB = TSV / SUM(|diff| * volume, length)                # NaN where that denominator is 0
    TSVM = TSV / (SUM(volume, length) * close)               # NaN where SUM(volume) <= 0 or close <= 0

    Any NaN close or volume inside the `length`-bar window blanks the whole window's TSV (and
    so both outputs); the series is NaN until `length` + 1 closes exist.

Args:
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    length (int): It's period. Default: 18
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.DataFrame: TSVB and TSVM columns.
"""
