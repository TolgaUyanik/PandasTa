# -*- coding: utf-8 -*-
"""MEDBRP_60 -- issue #500. Read as `MedianBRP` in the feets library (MIT; `ext_median_brp.py`),
whose docstring cites D'Isanto et al. (2016), "An analysis of feature relevance in the
classification of astronomical transients with machine learning methods", Monthly Notices of the
Royal Astronomical Society 457(3): 3119-3132 (metadata confirmed in Crossref), and as
`percent_close_to_median` in the cesium library (BSD-3-Clause; `cesium/features/common_functions.py`).
The two sources differ: feets' band is q/2 of the range around the median, cesium's is q of the
range; q = 0.10 in both. This module ships the CESIUM form (the issue-writer's choice):

    x_t = ln(close_t) over the trailing N = 60 closes
    h = 0.10 * (max(x) - min(x)), m = median(x)
    MEDBRP_60 = count(|x_i - m| < h) / N,  strict inequality

The 60-close window, the log-close input (not returns), the strict inequality and NaN for a flat
window are the issue-writer's.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

N = 60    # window, in closes
F = 0.10  # half-band is a tenth of the window's own high-low range


def medbrp_60(close, offset=None, **kwargs):
    """Indicator: share of the last 60 log closes close to the window median (MEDBRP_60)"""
    # Validate Arguments
    close = verify_series(close, N)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    bad = ~(np.isfinite(c) & (c > 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        x = np.where(bad, np.nan, np.log(c))

    n = len(x)
    full = np.full(n, np.nan)

    if n >= N:
        windows = sliding_window_view(x, N)  # windows[k] = x[k : k + N]
        # np.median/np.max/np.min (not their `nan*` counterparts) all propagate a NaN anywhere in
        # the window to the whole reduction, which is exactly the "NaN when any close is bad"
        # rule -- no separate bad-count mask needed.
        m = np.median(windows, axis=1)
        hi = windows.max(axis=1)
        lo = windows.min(axis=1)
        h = F * (hi - lo)

        count = (np.abs(windows - m[:, None]) < h[:, None]).sum(axis=1)
        valid = np.isfinite(m) & (h > 0.0)
        full[N - 1:] = np.where(valid, count / N, np.nan)

    result = Series(full, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = "MEDBRP_60"
    result.category = "statistics"
    return result


medbrp_60.__doc__ = \
"""Share of the last 60 log closes close to the window median (MEDBRP_60)

What share of the last 60 log closes sit close to the window's own median, with "close" measured
as a tenth of the window's own high-low range. A dominant value area (prices repeatedly returning
to one level) reads high; a spread-out trend or a spike reads low.

Source: D'Isanto et al. (2016), "An analysis of feature relevance in the classification of
astronomical transients with machine learning methods", Monthly Notices of the Royal Astronomical
Society 457(3): 3119-3132. Read as `MedianBRP` in the feets library (MIT, `ext_median_brp.py`,
which cites the same paper) and as `percent_close_to_median` in the cesium library (BSD-3-Clause,
`cesium/features/common_functions.py`). The two sources differ: feets' band half-width is
`q * range / 2`, cesium's is `q * range`, both at `q = 0.10`. **This module ships the cesium
form** -- the issue-writer's choice; the 60-close window, the log-close input (price features
built for light curves saturate near 1 on returns), the strict `<` comparison and NaN on a flat
window are the issue-writer's too.

Calculation:
    Default Inputs:
        N = 60, f = 0.10
    x[t] = LN(close[t]), over the trailing N closes
    m    = median(x)
    h    = f * (max(x) - min(x))
    MEDBRP_60 = count(|x_i - m| < h, i in window) / N

A window moving in a straight line (x evenly spaced) gives about 0.2: the band covers `2 * f` of
the range and roughly 2 of the 60 points fall within `f` of either side of the median on a uniform
ladder.

NaN until 60 closes exist; NaN when `max(x) == min(x)` (a flat window, `h = 0`, so nothing can be
strictly inside it); NaN when any close in the window is not positive or is NaN (such a close has
no log, so `x` is NaN there, and `np.median`/`.max`/`.min` all propagate a NaN anywhere in the
window to the whole reduction).

Causal: bar T reads only closes T - 59 .. T. Scale-free: `MEDBRP_60` depends on price only through
`ln(close)` differences (`m`, `h` and each `|x_i - m|` are all differences of logs), so it is
invariant under any positive rescale of price in exact arithmetic (`ln(k*a) - ln(k*b) = ln(a) -
ln(b)`).
Cost: one `np.median`/`.max()`/`.min()` reduction per window over a `sliding_window_view`, O(N) per
bar, no per-bar Python loop.

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: MEDBRP_60, in [0, 1] in steps of 1/60, dimensionless
"""
