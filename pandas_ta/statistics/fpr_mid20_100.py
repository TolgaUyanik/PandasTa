# -*- coding: utf-8 -*-
"""FPR_MID20_100 -- issue #496 (FPR-MID20-100). Source: D'Isanto, A. et al.,
"An analysis of feature relevance in the classification of astronomical
transients with machine learning methods", Monthly Notices of the Royal
Astronomical Society 457(3): 3119-3132 (2016) (metadata confirmed in
Crossref), as read via the feets library's (MIT) `PercentageRatio`
(`ext_percentage_ratio.py`, defaults 0.40 over 0.05) and cesium's (BSD-3-
Clause) `flux_percentile_ratio_mid20`. The FATS paper (Nun et al. 2015,
"FATS: Feature Analysis for Time Series", arXiv:1506.00010) lists the
FluxPercentileRatioMid family and credits Richards et al. (2011). Neither
feets nor cesium is installed in this worktree (`setup.py` names neither,
not even as a dev extra) and web access is unavailable, so this module is
built from the formula in the issue body directly, per Gate A's own
instruction, not from either library's source.

Departures from the issue's wording, all the issue-writer's choice: input is
log returns over a fixed 100-return window (both source libraries read
flux/magnitude levels; feets' own default windows the whole light curve
rather than a trailing slice); only the mid-20% member is filed, not the 35,
50, 65 or 80 variants; linear-interpolation quantiles (numpy's and pandas'
shared default); NaN for a zero denominator.

GATE A -- source kind "math": no Pine line, no TA-Lib C function, no pinned
library call to read. `tests/test_fpr_mid20_100.py` checks this module
against an independent, module-free Python loop (`sorted()` plus the
textbook linear-interpolation blend, no numpy quantile call) written
directly from the formula below.

FORMULA (the issue's own words, restated):
    r_t      = ln(close_t / close_(t-1)), t = 1 .. length           (log return)
    s        = the window's `length` returns, SORTED
    i(p)     = p * (length - 1),  k = floor(i(p)),  f = i(p) - k
    Q(p)     = s[k] + (s[k + 1] - s[k]) * f               (linear interpolation)
    FPR      = (Q(0.60) - Q(0.40)) / (Q(0.95) - Q(0.05))

CAUSAL: bar T's window is returns T-length+1 .. T (closes T-length .. T),
so nothing at or after T+1 is read.
Scale-free: every return is `ln(close_t / close_(t-1))`, and for a positive
price rescale `close * k` the `k`s cancel algebraically inside the ratio
before the log is taken (`ln(c_t*k / c_(t-1)*k) = ln(c_t / c_(t-1))`). For a
power-of-two `k` that cancellation is also exact in floating point, so every
return is bit-identical and so is the column; for an arbitrary `k` the two
multiplications each round independently, so a return can differ by less
than a machine epsilon -- whether that moves a quantile is checked by
measurement in docs/FprMid20100Measured.md, not proof.
NaN until `length + 1` closes exist (`length` returns); NaN whenever any
return in the window is NaN (a bad close spoils two adjacent returns); and
NaN whenever Q(0.95) == Q(0.05) exactly (a zero denominator -- the module
checks the denominator and not the window's dispersion, so a window where
only the DENOMINATOR quantiles happen to tie, while interior ones do not,
is blanked too; measured in docs/FprMid20100Measured.md whether that case is
reachable without the whole window being tied).

Cost: O(length log length) per bar; every window's four quantiles are read
with ONE `np.quantile` call per evaluation chunk over a `sliding_window_view`
(shape (rows, length)), vectorised along the window axis per the issue's own
cost note, rather than four separate rolling passes or a per-bar Python
loop. The float64 window itself is a VIEW (no copy); both the per-chunk NaN
scan and the `np.quantile` copy are bounded at `CHUNK_CELLS` cells each, so
neither grows with n * length (the same device as `atten_100.py`'s chunk
loop, which puts its `np.isnan(...).any(axis=1)` scan inside the loop for
the same reason -- an EARLIER version of this module ran that scan once over
the full `(rows, length)` view before chunking, which defeated the chunking
for exactly that one array).
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

MIN_LENGTH = 2        # smallest window holding two distinct order statistics
#: The four quantiles the formula reads, in one fixed order: Q05, Q40, Q60,
#: Q95. Module constants and not kwargs -- the issue files only the mid-20
#: member, so a caller cannot retarget them without the column name going
#: stale (`docs/FprMid20100Measured.md`, A5, prices the sibling members).
Q = (0.05, 0.40, 0.60, 0.95)
CHUNK_CELLS = 1 << 16   # window cells per evaluation chunk


def fpr_mid20_100(close, length=None, offset=None, **kwargs):
    """Indicator: percentile ratio of log returns, mid-20 (FPR_MID20)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 100
    close = verify_series(close, length + 1)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not finite and positive has no log: it, and both
    # returns touching it, are missing.
    c = np.where(np.isfinite(c) & (c > 0), c, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.log(c[1:] / c[:-1])        # r[t] = ln(close[t+1] / close[t])

    n = c.size
    rows = r.size - length + 1            # >= 1, guaranteed by verify_series

    windows = sliding_window_view(r, length)      # (rows, length) view
    q = np.full((rows, len(Q)), np.nan)
    step = max(1, CHUNK_CELLS // length)
    for start in range(0, rows, step):
        end = min(start + step, rows)
        chunk = windows[start:end]
        good = ~np.isnan(chunk).any(axis=1)
        if good.any():
            q[start:end][good] = np.quantile(chunk[good], Q, axis=1).T

    num = q[:, 2] - q[:, 1]               # Q(0.60) - Q(0.40)
    den = q[:, 3] - q[:, 0]               # Q(0.95) - Q(0.05)
    with np.errstate(invalid="ignore", divide="ignore"):
        fpr = np.where(den == 0.0, np.nan, num / den)

    values = np.full(n, np.nan)
    values[length:length + rows] = fpr
    out = Series(values, index=close.index)

    # Offset
    if offset != 0:
        out = out.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        out.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    out.name = f"FPR_MID20_{length}"
    out.category = "statistics"

    return out


fpr_mid20_100.__doc__ = \
"""Percentile ratio of log returns, mid-20 (FPR_MID20)

How peaked the last `length` daily log returns are: the width of the middle
20% of returns (Q60 - Q40) over the width of the 5%-95% span (Q95 - Q05).
Volatility cancels in the ratio, so this is a pure SHAPE column -- about
0.154 for a normal distribution, 0.222 for a uniform one; higher means more
peaked with fatter tails.

Calculation:
    Default Inputs:
        length=100   (the four quantiles 0.05/0.40/0.60/0.95 are fixed, not
        parameters -- see the module note)
    r_t         = LN(close_t / close_(t-1)), t = 1 .. length
    s           = the window's `length` returns, SORTED
    Q(p)        = linear-interpolation percentile of s at p (numpy's default)
    FPR_MID20   = (Q(0.60) - Q(0.40)) / (Q(0.95) - Q(0.05))

Source: D'Isanto, A. et al., "An analysis of feature relevance in the
classification of astronomical transients with machine learning methods",
Monthly Notices of the Royal Astronomical Society 457(3): 3119-3132 (2016);
read via feets' (MIT) `PercentageRatio` (defaults 0.40 over 0.05) and
cesium's (BSD-3-Clause) `flux_percentile_ratio_mid20`. Neither library is
installed in this worktree, so this module is built from the formula above
directly, per Gate A's own instruction, and is not a read of either
library's source. PandasTa issue #496.

Bounded in [0, 1] by construction when it fires: Q(p) is non-decreasing in
`p` for a fixed sorted window, so the numerator span (0.40..0.60) is
non-negative and lies entirely inside the denominator span (0.05..0.95),
which is also non-negative -- a direct consequence of quantile monotonicity,
not merely a measurement; see docs/FprMid20100Measured.md for the range
observed on real and synthetic data.

Causal: bar T reads closes T - length .. T (`length` returns), measured by a
future-perturbation sweep. Scale-free: a positive price rescale `close * k`
cancels algebraically in every return's ratio before any quantile is taken.
For a power-of-two `k` that cancellation is also exact in floating point (the
multiply only shifts an exponent), so every return -- and hence every
quantile -- is provably bit-identical; for an arbitrary `k` the two
multiplications round independently, so a return can differ by less than a
machine epsilon, and whether that ever moves a quantile is checked by
measurement in docs/FprMid20100Measured.md, not proof.
NaN on the first `length` bars; on any window holding a close that is NaN,
infinite, zero or negative (a bad close spoils two adjacent returns, so it
blanks the `length + 1` windows that touch either one); and on any window
whose Q(0.95) equals Q(0.05) exactly (a zero denominator).

Cost: one `np.quantile` call per evaluation chunk over a `sliding_window_view`
(shape (chunk, length)), reading all four needed quantiles at once, so
O(length log length) per bar from the per-window sort and no per-bar Python
loop. The NaN scan and the quantile copy are both done PER CHUNK, so neither
grows with n * length; the float64 window itself is a view.

Args:
    close (pd.Series): Series of 'close's
    length (int): Log returns per window. At least 2; a smaller or missing
        value falls back to the default. Default: 100
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: FPR_MID20_{length}, dimensionless and scale-free, in [0, 1]
        whenever it fires (NaN on a zero denominator or inside a bad-close
        window)
"""
