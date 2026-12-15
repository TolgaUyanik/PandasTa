# -*- coding: utf-8 -*-
import numpy as np
from pandas_ta.utils import get_offset, verify_series


def vcnt_20(volume, length=None, offset=None, **kwargs):
    """Indicator: Volume Count Indicator (VCNT)"""
    # Validate arguments
    length = int(length) if length and int(length) > 0 else 20
    volume = verify_series(volume, length + 1)
    offset = get_offset(offset)

    if volume is None: return

    # Calculate Result: diff is NaN whenever either side is NaN, so a NaN
    # volume blanks its own sign and the next bar's (issue's rule). Equal
    # volume (diff == 0) counts as -1, per the issue's "otherwise" literally.
    diff = volume.diff()
    sign = diff.where(diff.isna(), np.where(diff > 0, 1.0, -1.0))
    # The window has exactly `length` bars, so min_periods=length demands all
    # of them be non-NaN -- one NaN sign blanks the whole mean, not just one slot.
    vcnt = sign.rolling(length, min_periods=length).mean()

    # Offset
    if offset != 0:
        vcnt = vcnt.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        vcnt.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    vcnt.name = f"VCNT_{length}"
    vcnt.category = "volume"

    return vcnt


vcnt_20.__doc__ = \
"""Volume Count Indicator (VCNT)

Issue #444. Perry Kaufman, *Trading Systems and Methods* (5th ed., Wiley
2013), ch. 12 "Volume, Open Interest, and Breadth", section "Volume Count
Indicator": a running total that adds one on a day volume rises from the day
before and subtracts one otherwise, a close relative of On-Balance Volume.
No earlier author is named there.

Kaufman's line is a cumulative level whose value depends on where it starts
counting -- not scale-free, not stationary. The issue (#444) keeps Kaufman's
per-bar sign rule exactly (`s_t`) but replaces the running total with the
mean of the last `length` signs, rescaled to [-1, 1]: the SHARE of up-volume
days in the window, not a level. The 20-bar window and the rescaling are the
issue-writer's choice, not Kaufman's; so is keeping "otherwise" literal, so
that equal volume counts as -1 like a down day, never a tie.

Gate A (book/math source -- the weakest of the four oracle kinds, no running
code to check against): hand-computed against the issue's own formula,
`s_t = +1 if volume_t > volume_(t-1) else -1`, `VCNT_t = mean(s_(t-19)..s_t)`.
See docs/Vcnt20Measured.md.

Causality: `s_t` reads `volume_t` and `volume_(t-1)` only; `VCNT_t` reads the
last `length` values of `s`, bar `t` included. Never a bar `> t`.

Scale-free by construction, more strongly than the usual x8/x64 check: `s_t`
is the SIGN of `volume_t - volume_(t-1)`, and multiplying every `volume` by
any positive constant leaves that sign (and the `== 0` tie) unchanged, so
`VCNT` is invariant under any positive rescaling of volume representable
without float64 overflow/underflow -- not only a power of two -- ignores
price entirely and ignores the SIZE of the volume change, only its
direction. Measured bit-identical at x8, x64, x10, x3.7 and x1e6
(docs/Vcnt20Measured.md); real volume series never approach the ~1e300
boundary where a rescaling could overflow a difference to inf or underflow
a genuine tie to exactly 0.

Calculation:
    Default Inputs:
        length=20
    diff = volume.diff()                       # NaN if either side is NaN
    s = +1 if diff > 0 else -1, NaN where diff is NaN
    VCNT = MEAN(s, length)                      # NaN unless all `length` signs are non-NaN

Args:
    volume (pd.Series): Series of 'volume's
    length (int): The lookback window over the signs. Default: 20
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: VCNT_{length}, in [-1, 1], NaN until `length` + 1 bars of
        volume (and none of them NaN) are seen.
"""
