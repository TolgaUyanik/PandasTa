# -*- coding: utf-8 -*-
from pandas_ta.utils import get_offset, verify_series


def vdu(volume, short=None, long=None, offset=None, **kwargs):
    """Indicator: Volume Dry-Up (VDU)"""
    short = int(short) if short and short > 0 else 5
    long = int(long) if long and long > 0 else 50
    volume = verify_series(volume, max(short, long))
    offset = get_offset(offset)

    if volume is None: return

    quiet = volume.rolling(short, min_periods=short).min()
    avg = volume.rolling(long, min_periods=long).mean()
    # A zero or negative average volume has no ratio; NaN, not inf.
    vdu = quiet / avg.where(avg > 0)

    # Offset
    if offset != 0:
        vdu = vdu.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        vdu.fillna(kwargs["fillna"], inplace=True)

    vdu.name = f"VDU_{short}_{long}"
    vdu.category = "volume"

    return vdu


vdu.__doc__ = \
"""Volume Dry-Up (VDU)

The quietest single-bar volume of the last `short` bars, divided by the
average volume of the last `long` bars. 1 means the quietest recent bar
was an ordinary bar; values well below 1 mean a dry-up. Both windows end
at, and include, the current bar.

Source: William J. O'Neil, "How to Make Money in Stocks: A Winning System
in Good Times and Bad", 4th ed. (McGraw-Hill, 2009), ch. 2, section "Look
for Volume Dry-Ups Near the Lows of a Price Pattern": nearly all proper
bases show a dramatic drying up of volume for one or two weeks along the
low of the base and in the handle. The book gives no number for
"dramatic" and names no window. The 5-bar short window (one week), the
50-bar long window and the ratio form are this port's choices, mirroring
the shipped `maxvol_adv` (peak instead of trough). Existence, not
evidence: nothing here tests predictive value.

Volume only, so no price rescaling can change it. A volume rescaling
cancels up to float rounding: bit-identical for power-of-two factors (x8,
x64), within tolerance otherwise (x10, x3.7 measured).

Both windows need every bar, so one NaN volume bar blanks its own output
and the next max(short, long) - 1 bars (49 bars in all at the defaults).
A bar with volume 0 is taken as it is: the minimum, and so the ratio, can
then be 0. Filtering no-trade bars is a data-cleaning step outside this
column.

Calculation:
    Default Inputs:
        short=5, long=50
    QUIET = rolling min(volume, short)
    AVG = SMA(volume, long)
    VDU = QUIET / AVG, NaN where AVG <= 0

Args:
    volume (pd.Series): Series of 'volume's
    short (int): Window of the quietest bar. Default: 5
    long (int): Window of the average. Default: 50
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: VDU_{short}_{long}
"""
