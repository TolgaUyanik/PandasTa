# -*- coding: utf-8 -*-
"""DISTEN_100_2 -- issue #494. Source: Li, Liu, Li, Zheng, Liu and Hou, "Assessing the
complexity of short-term heartbeat interval series by distribution entropy", Medical and
Biological Engineering and Computing 53(1): 77-87 (2015; online 2014), as implemented in
`entropy_distribution` of the NeuroKit2 library (MIT):

    u_j        = length-m embedding vectors of the series, delay 1
    d_jk       = Chebyshev distance between u_j and u_k, for every pair j < k
    B bins     = Sturges count, B = ceil(log2(N) + 1), N = number of pairs, equal width over
                 [min(d), max(d)]
    DISTEN     = -sum_b p_b * ln(p_b) / ln(B), p_b = bin b's share of the N distances

Unlike the filed SAMPEN_60 (#473), this method has NO match radius: every pairwise distance is
binned, not thresholded against a tolerance.

PandasTa issue #494 departs from NeuroKit2 on three points, each the issue-writer's choice: the
input is LOG RETURNS over a fixed 100-return window, not the raw series; m = 2 (NeuroKit2 default
m = 3) "to keep vectors dense" -- 99 vectors at m = 2 versus 98 at m = 3, closer to filling the
B = 14 bins than one fewer vector would; and B itself is pinned at 14 (this window's own Sturges
count for N = 4,851 pairs), not recomputed from a caller-supplied window length.

TODO(port): none left -- formula, Gate A and the causality argument are in
`disten_100_2.__doc__` below.
"""
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# Window length (L), embedding (m) and bin count (B), all fixed by issue #494 -- the same
# reasoning `sampen_60.py` and `dispen_100_2_6.py` give for their own fixed window/embedding
# constants: a keyword would let a caller emit a `DISTEN_100_2`-shaped column that is not this
# window.
WINDOW_LEN = 100
M = 2
EXTRA_CLOSES = 1                      # WINDOW_LEN returns need WINDOW_LEN + 1 closes
N_VECTORS = WINDOW_LEN - M + 1         # 99 length-m vectors per window, delay = 1
N_PAIRS = N_VECTORS * (N_VECTORS - 1) // 2   # 4,851 unordered pairs j < k
BINS = 14                              # ceil(log2(N_PAIRS) + 1) = ceil(13.2436...) = 14
_LOG_BINS = math.log(BINS)
_IU = np.triu_indices(N_VECTORS, k=1)

# Bars per batch for the O(N_VECTORS^2) pairwise-distance step, so memory stays
# O(chunk * N_PAIRS * M) rather than O(all_bars * N_PAIRS * M) -- the same chunking
# `sampen_60.py` and `corrdim_100.py` use for their own O(n^2) per-bar passes.
CHUNK = 200


def _disten_rows(block):
    """`block`: (rows, WINDOW_LEN) window of LOG RETURNS, oldest first, already known to hold no
    bad (NaN) return -- the caller masks those rows to NaN afterward. Returns one DISTEN value per
    row, vectorised over the pair axis by broadcasting; no per-bar Python loop."""
    vectors = sliding_window_view(block, M, axis=1)       # (rows, N_VECTORS, M)
    diff = vectors[:, _IU[0], :] - vectors[:, _IU[1], :]   # (rows, N_PAIRS, M)
    dist = np.abs(diff).max(axis=-1)                       # Chebyshev distance, (rows, N_PAIRS)

    d_min = dist.min(axis=1)
    d_max = dist.max(axis=1)
    flat = d_max == d_min    # the issue's own flat/holiday-copy case: no spread to bin at all

    # Equal-width bins over [d_min, d_max]; the maximum belongs to the LAST bin (bin index
    # clipped to BINS - 1), not pushed into a nonexistent BINS-th bin by a d == d_max tie.
    width = np.where(flat, 1.0, (d_max - d_min) / BINS)
    with np.errstate(invalid="ignore", divide="ignore"):
        bin_idx = np.floor((dist - d_min[:, None]) / width[:, None]).astype(np.int64)
    bin_idx = np.clip(bin_idx, 0, BINS - 1)

    rows = block.shape[0]
    ent = np.zeros(rows)
    for b in range(BINS):
        p = (bin_idx == b).mean(axis=1)
        ent -= np.where(p > 0, p * np.log(np.where(p > 0, p, 1.0)), 0.0)
    ent = ent / _LOG_BINS
    return np.where(flat, np.nan, ent)


def disten_100_2(close, offset=None, **kwargs):
    """Indicator: Distribution entropy of log returns (DISTEN)"""
    # Validate Arguments
    close = verify_series(close, WINDOW_LEN + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    n = c.size

    # A close that is not finite, positive and normal has no log return: it is missing, and it
    # empties every window it would otherwise sit in via the NaN it leaves in the return.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)

    # r[t] = ln(close[t] / close[t-1]); r[0] has no earlier close, so it is NaN by construction.
    # Spelled as the RATIO under one `np.log` call, not a difference of two separate `np.log`
    # calls: `(k*a) / (k*b)` is the same double as `a / b`, so this is exact under any
    # power-of-two rescale of the closes.
    r = np.empty(n)
    r[0] = np.nan
    with np.errstate(invalid="ignore", divide="ignore"):
        r[1:] = np.log(c[1:] / c[:-1])
    valid_r = np.isfinite(r)

    out = np.full(n, np.nan)
    if n >= WINDOW_LEN + EXTRA_CLOSES:
        r_filled = np.where(valid_r, r, 0.0)  # the distance/bin step rejects NaN
        windows = sliding_window_view(r_filled, WINDOW_LEN)               # (rows, WINDOW_LEN)
        window_ok = sliding_window_view(valid_r, WINDOW_LEN).all(axis=1)  # (rows,)

        rows = windows.shape[0]
        values = np.full(rows, np.nan)
        for start in range(0, rows, CHUNK):
            block = windows[start:start + CHUNK]
            values[start:start + CHUNK] = _disten_rows(block)
        values = np.where(window_ok, values, np.nan)

        # Window j covers r[j : j + WINDOW_LEN], ending at close index j + WINDOW_LEN - 1, which
        # reads closes (j - 1) .. (j + WINDOW_LEN - 1) (WINDOW_LEN + 1 of them) -- bars <= t only.
        out[WINDOW_LEN - 1:WINDOW_LEN - 1 + rows] = values

    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = "DISTEN_100_2"
    result.category = "statistics"

    return result


disten_100_2.__doc__ = \
"""Distribution entropy of log returns (DISTEN)

How evenly the Chebyshev distances between all pairs of 2-bar return states spread over their
own range, over a trailing 100-return window: low means most pairs are close with a few far
outliers, high means distances spread evenly.

    r          = ln(close / close.shift(1)), the window's 100 log returns
    u_j        = (r_j, r_(j+1)),  j = 0 .. 98   (99 vectors, delay 1)
    d_jk       = max(|r_j - r_k|, |r_(j+1) - r_(k+1)|),  for every pair j < k (4,851 distances)
    p_b        = share of the 4,851 distances in bin b, over 14 equal-width bins spanning
                 [min(d), max(d)] (the maximum sits in the last bin)
    DISTEN_100_2 = -sum_b p_b * ln(p_b) / ln(14)

Source: Li, Liu, Li, Zheng, Liu and Hou, "Assessing the complexity of short-term heartbeat
interval series by distribution entropy", Medical and Biological Engineering and Computing
53(1): 77-87 (2015; online 2014); as implemented in `entropy_distribution` of the NeuroKit2
library (MIT). PandasTa issue #494.
⚠ NeuroKit2 is not installed in this worktree (not in `setup.py`'s `extras_require["dev"]`) and
web access is unavailable, so Gate A here is the weakest of the four kinds in
docs/ImplementingAnIndicator.md: a fixture computed by hand from the definition above,
cross-checked against an INDEPENDENT per-window Python loop (plain nested loops over the 99
vectors, no `sliding_window_view`, no `np.triu_indices`) rather than against a read of either
library's own source (docs/Disten1002Measured.md, Gate A).

Unlike the filed SAMPEN_60 (#473), this method has NO match radius: every pairwise distance
between the window's 99 embedding vectors is binned into a histogram, not thresholded against a
tolerance.

Departures from NeuroKit2, each the issue-writer's own choice: the input is LOG RETURNS over a
FIXED 100-return window, not the raw series; m = 2 (NeuroKit2 default m = 3) to keep the 99
vectors dense against the 14 bins -- one fewer vector at m = 3 (98) does not change this
materially, but the issue's own stated reasoning is density, not a measured saturation effect
like `dispen_100_2_6`'s; and the bin count is PINNED at 14 -- this window's own Sturges count for
N = 4,851 pairs, `ceil(log2(4851) + 1) = 14` -- rather than recomputed from a caller-supplied
window length, since the window length itself is fixed.

Heavy tails put most pairs in the first bins (low entropy), so this column may track kurtosis
or tail width rather than contribute an independent signal; the issue asks to keep it only if the
measured Gate E rho is below the gate, and to report rho against `TS_KURT_60`, `TFIQRRET_60` and
`TS_BINENT_20_5` regardless of the Gate E outcome (docs/Disten1002Measured.md).

Bounded in [0, 1] by construction: `DISTEN` is a Shannon entropy over 14 outcomes divided by its
own maximum, `ln(14)` (reached when all 14 bins are equally likely) -- 0 is reached when every
one of the 4,851 distances in a window falls in the same bin (measured on a hand-built fixture,
docs/Disten1002Measured.md).

Causal: bar T reads only log returns T - 99 .. T (100 of them, i.e. closes T - 100 .. T), via a
plain forward slide of `sliding_window_view` with no negative offset anywhere in the write path
-- measured by a future-perturbation mutant test in `tests/test_disten_100_2.py`.
Scale-free: a close rescale by any constant k leaves every log return algebraically identical
(`ln(k*c_t / (k*c_(t-1))) = ln(c_t / c_(t-1))`), so the whole column -- which reads only the
returns and the Chebyshev distances between their own pairs -- is unchanged in exact arithmetic
under ANY constant rescale, not merely a power of two. In floating point this is measured to be
bit-identical at x8 and x64 (the ratio `(k*a)/(k*b)` cancels exactly for a power-of-two k) and
within tolerance at x10 and x3.7, with matching NaN masks (docs/Disten1002Measured.md, Gate D).
NaN until 101 closes exist (the first 100 bars); on any window holding a close that is NaN,
infinite, zero, negative or subnormal (a bad close empties every return, and so every window, it
touches); and when the window's 4,851 pairwise distances are all equal (`max(d) == min(d)`, a
flat or holiday-copy window, the issue's own example) -- the bin width would be zero.

Cost: O(L^2) per bar (4,851 distances and a 14-bin histogram over the window's 99 embedding
vectors), vectorised over a sliding window view with broadcasting across the pair axis (an upper-
triangle index, `np.triu_indices`, picks the 4,851 unordered pairs out of the 99 x 99 matrix);
bars are processed in chunks of 200 so the per-chunk distance arrays stay O(chunk * N_PAIRS * m)
rather than O(all_bars * N_PAIRS * m) -- the same chunking `sampen_60.py` uses for its own O(n^2)
per-bar pass. See docs/Disten1002Measured.md, Cost.

Calculation:
    Fixed Inputs:
        length=100 returns (101 closes), m=2, delay=1, bins=14 (Sturges count) -- none is a
        keyword
    r[t]         = ln(close[t] / close[t-1])
    u_j          = (r_j, r_(j+1))
    d_jk         = Chebyshev(u_j, u_k),  j < k
    p_b          = histogram share of d over 14 equal-width bins spanning [min(d), max(d)]
    DISTEN_100_2 = -sum_b p_b * ln(p_b) / ln(14)

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: DISTEN_100_2, dimensionless, in [0, 1]
"""
