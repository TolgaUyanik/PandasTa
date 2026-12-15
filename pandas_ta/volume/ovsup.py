# -*- coding: utf-8 -*-
"""OVSUP -- issue #471 (OVSUP-504). O'Neil overhead supply: the share of the
volume traded over the previous 504 bars at closes above today's close.
Source: William J. O'Neil, *How to Make Money in Stocks: A Winning System in
Good Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 2, "What Is Overhead
Supply?" -- holders who bought above the current price tend to sell when the
price returns to their entry, and supply areas more than two years old create
less resistance. O'Neil gives no formula; the issue text gives this one. Gate
E: pending, run by issue-solver after this session.

GATE A. O'Neil states no formula -- only the idea that stock bought above the
current price is potential supply, and that older supply (his "more than two
years" read as 504 bars, 252/year) resists less. The issue turns this into:

    OVSUP[t] = sum(volume[i] for i in [t-504, t-1] if close[i] > close[t])
               / sum(volume[i] for i in [t-504, t-1])

The window is the `length` bars strictly BEFORE `t` -- `t-length .. t-1` --
bar `t` itself never enters either sum, only supplies the comparison level
`close[t]`. "Above" is the issue's own strict `>`: a bar whose close equals
`close[t]` is not supply. A window entry with `volume[i] == 0` adds nothing
to either sum, so it cannot move the ratio either way.

CAUSALITY. `OVSUP[t]` reads `close` and `volume` only over `[t-length, t-1]`
plus `close[t]` itself for the comparison -- never a bar after `t`. Pinned by
`tests/test_ovsup.py`'s future-perturbation sweep and two mutants, each
`importlib`-read and `exec`'d in memory: one shifts the write index `length`
bars forward, the other slides the window itself one bar later so it reads
`[t-length+1, t]` (includes `t`) instead of `[t-length, t-1]`.

SCALE-FREE. `close` enters only through the strict comparison `close[i] >
close[t]`; multiplying every close by a positive `k` preserves that ordering
in real arithmetic, and for a power-of-two `k` the comparison is bit-identical
(multiplying both sides of a strict inequality by the same exact power-of-two
factor cannot flip which side is larger, nor create a tie that was not
already exact). `volume` enters only as two sums whose ratio is invariant
under any positive rescale of volume, bit-identical for a power-of-two factor
(a sum of `j`-scaled terms scales by the same exact `j`; dividing two
`j`-scaled floats reproduces the unscaled quotient bit-for-bit). A
non-power-of-two factor (`x10`, `x3.7`) rounds the rescaled inputs
independently before the sums run, so the invariance holds only to within
float64 tolerance, including the rare case where independent rounding of
`close[i]*k` and `close[t]*k` moves a bar across the strict `>` boundary it
sat exactly on before scaling. Measured in `docs/measure_ovsup.py` (see
`docs/OvsupMeasured.md`): price-only, volume-only and both together, at
`x8`/`x64` (bit-identical) and `x10`/`x3.7` (tolerance).
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series


def ovsup(close, volume, length=None, offset=None, **kwargs):
    """Indicator: O'Neil Overhead Supply (OVSUP)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 504
    close = verify_series(close, length + 1)
    volume = verify_series(volume, length + 1)
    offset = get_offset(offset)

    if close is None or volume is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    v = volume.to_numpy(dtype=float)
    n = len(c)
    n_out = n - length  # number of bars t with a full prior window, t = length .. n-1

    close_windows = sliding_window_view(c, length)[:n_out]   # row i -> bars [i, i+length-1] == t-length..t-1 for t=i+length
    vol_windows = sliding_window_view(v, length)[:n_out]
    c_t = c[length:]

    above = close_windows > c_t[:, None]
    vol_above = np.where(above, vol_windows, 0.0).sum(axis=1)
    vol_total = vol_windows.sum(axis=1)

    window_has_nan = np.isnan(close_windows).any(axis=1) | np.isnan(vol_windows).any(axis=1)
    valid = ~window_has_nan & ~np.isnan(c_t) & (vol_total > 0)

    with np.errstate(invalid="ignore", divide="ignore"):
        frac = vol_above / vol_total
    frac = np.where(valid, frac, np.nan)

    out = np.full(n, np.nan)
    out[length:] = frac
    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        method = kwargs["fill_method"]
        if method in ("ffill", "pad"):
            result = result.ffill()
        elif method in ("bfill", "backfill"):
            result = result.bfill()
        else:  # a silent bfill on a typo would be a look-ahead
            raise ValueError(f"fill_method must be ffill/pad or bfill/backfill, not {method!r}")

    # Name & Category
    result.name = f"OVSUP_{length}"
    result.category = "volume"

    return result


ovsup.__doc__ = \
"""O'Neil Overhead Supply (OVSUP)

The share of the volume traded over the previous `length` bars at closes
above today's close: 0 means none of that volume traded above today's price
(no overhead supply), 1 means all of it did. Source kind: math -- O'Neil's
chapter states the idea (holders who bought above the current price tend to
sell when price returns to their entry, and older supply resists less) but
gives no formula; the formula, the 504-bar (252/year x 2) window, the
volume weighting, the close-as-price convention and the strict comparison
are the issue's own choices, not O'Neil's. Existence, not evidence: nothing
here tests predictive value. See the module source above and
docs/OvsupMeasured.md for what was actually measured.

Source:
    William J. O'Neil, *How to Make Money in Stocks: A Winning System in Good
    Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 2, "What Is Overhead
    Supply?"

Calculation:
    Default Inputs:
        length=504
    window = bars [t-length, t-1]  (t itself excluded from both sums)
    OVSUP[t] = sum(volume[i] for i in window if close[i] > close[t])
               / sum(volume[i] for i in window)

Args:
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    length (int): The number of prior bars in the window. Default: 504
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): 'ffill'/'pad' or 'bfill'/'backfill'

Returns:
    pd.Series: OVSUP_{length}. NaN until `length` prior bars exist (bar index
        `length`, the `length + 1`-th bar), and on any later bar whose
        close is NaN, whose window has any NaN close or volume, or whose
        window's total volume is zero.
"""
