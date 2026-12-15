# -*- coding: utf-8 -*-
"""MPDISC_250_10 -- issue #501. Yeh, Zhu, Ulanova, Begum, Ding, Dau, Silva, Mueen and Keogh, "Matrix
Profile I: All Pairs Similarity Joins for Time Series: A Unifying View That Includes Motifs,
Discords and Shapelets", 2016 IEEE 16th International Conference on Data Mining (ICDM), pp.
1317-1322, DOI 10.1109/ICDM.2016.0179 -- defines the nearest-neighbour distance between
z-normalised subsequences and the discord as the subsequence whose nearest neighbour is farthest.
The idea was found in the description of the MATLAB operation `CO_MatrixProfile` of the hctsa
library (GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc. Interface 10(83): 20130048), read for
its description only, no hctsa code used.

    x_t = ln(close_t); Q = x_(t-m+1 .. t) (query, the last m log closes)
    S_j = x_(j .. j+m-1), j = t-W+1 .. t-2m+1  (W - 2m + 1 candidates, none overlapping Q)
    z(v) = (v - mean(v)) / sd(v), population sd (ddof=0)
    r_j = (1/m) * sum_k z(Q)_k * z(S_j)_k           (Pearson correlation of the two z-normalised
                                                      windows; for z-normalised windows
                                                      d^2 = 2m(1 - r), so r is the matrix-profile
                                                      nearest-neighbour distance written as a
                                                      correlation -- algebra, not a new definition)
    MPDISC_250_10 = max_j r_j

Departures from hctsa's description, each the issue-writer's choice: fixed W = 250-close window;
m = 10 (hctsa derives m from the autocorrelation zero crossing); candidates must not overlap Q at
all (hctsa excludes only |i-j| < m/2); the output is the best match's correlation, not a distance;
the flat-shape rule below; only the newest subsequence is queried each bar (cost O(W*m), not the
full O(W^2) all-pairs matrix profile).

Flat shape: a subsequence (candidate or query) with sd < 1e-8 * sd(the W log closes in the window)
has no shape and is skipped; a subsequence with sd == 0 is skipped unconditionally (z is 0/0, not
merely "small"), closing the one case (a fully flat W-window) where the 1e-8 threshold itself comes
out to zero. NaN if Q is flat or no candidate is left; NaN until W closes exist.

Because every log value here is `LN(close / the window's own first close)` rather than a shared
`LN(close)`, a window of bit-identical closes reduces EXACTLY (`close[i] / close[0] == 1.0`,
`LN(1.0) == 0.0`, both exact in IEEE-754 for any finite nonzero close): `.std()` of an array of
exact zeros has nothing to round, so it returns exactly 0, not a tiny nonzero rounding artefact.
docs/MpDisc250Measured.md has the measurement that confirms `.std()` alone (no extra flatness
override) already satisfies the `sd == 0` rule on a fully flat window under this ratio-anchored
computation.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

W = 250                 # window, in closes
M = 10                  # query / candidate subsequence length
N_CAND = W - 2 * M + 1  # 231 non-overlapping candidates per window
FLAT_EPS = 1e-8         # a subsequence's sd below this share of the window's own sd has no shape


def mpdisc_250(close, offset=None, **kwargs):
    """Indicator: best earlier match of the last 10 log closes within the last 250 bars (MPDISC_250_10)"""
    # Validate Arguments
    close = verify_series(close, W)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    bad = ~(np.isfinite(c) & (c > 0.0))
    c_safe = np.where(bad, np.nan, c)

    n = len(c_safe)
    full = np.full(n, np.nan)
    n_windows = n - W + 1

    if n_windows > 0:
        # raw[p] = close[p : p + W], the window ending at close index p + W - 1. Logging the
        # RATIO to the window's own first close (not a shared global log(close)) is the
        # `rd_quadfit_resid_20` / `level_shift_size` device: under a power-of-two price rescale,
        # both the numerator and the window's own first close scale by the same exactly-
        # representable factor, so the ratio -- and so `rel`, and every mean/sd/z built from it --
        # comes back bit-identical, not merely invariant in real-number arithmetic. z-normalisation
        # is invariant to which reference bar is subtracted off, so this is the same quantity the
        # module's docstring formula (`x[t] = LN(close[t])`) describes, just computed in a way
        # that survives floating-point rescaling.
        raw = sliding_window_view(c_safe, W)
        with np.errstate(divide="ignore", invalid="ignore"):
            rel = np.log(raw / raw[:, :1])  # (n_windows, W); NaN propagates from any bad close

        # A fully flat window has `rel` exactly 0 everywhere (close[i] / close[0] == 1.0 and
        # LN(1.0) == 0.0 are both exact for any finite nonzero close), so `.std()` of exact zeros
        # is exactly 0 too -- no separate flatness override is needed here (measured in
        # docs/MpDisc250Measured.md).
        window_sd = rel.std(axis=1)
        thresh = FLAT_EPS * window_sd

        # sub[p, j] = rel[p, j : j + M] -- every length-M subsequence inside window p, in that
        # window's own basis. Local index j = 0 .. N_CAND - 1 is a candidate; j = W - M is the
        # query (the window's last M bars) -- one `sliding_window_view` gives every window's
        # candidates AND query at once, no per-candidate or per-bar Python loop.
        sub = sliding_window_view(rel, M, axis=1)  # (n_windows, W - M + 1, M)
        sub_mean = sub.mean(axis=2)
        sub_sd = sub.std(axis=2)
        with np.errstate(divide="ignore", invalid="ignore"):
            z_sub = (sub - sub_mean[..., None]) / sub_sd[..., None]

        q_sd = sub_sd[:, W - M]
        q_z = z_sub[:, W - M, :]
        valid_q = (q_sd > 0.0) & (q_sd >= thresh)

        cand_sd = sub_sd[:, :N_CAND]
        cand_z = z_sub[:, :N_CAND, :]
        valid_cand = (cand_sd > 0.0) & (cand_sd >= thresh[:, None])

        # One matrix-vector product per bar (batched via einsum over all bars at once):
        # r[p, c] = dot(q_z[p], cand_z[p, c]) / M.
        r = np.einsum("pk,pck->pc", q_z, cand_z) / M
        best = np.where(valid_cand, r, -np.inf).max(axis=1)
        has_candidate = valid_cand.any(axis=1)

        full[W - 1:] = np.where(valid_q & has_candidate, best, np.nan)

    result = Series(full, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = "MPDISC_250_10"
    result.category = "statistics"
    return result


mpdisc_250.__doc__ = \
"""Best earlier match of the last 10 closes within the last 250 bars (MPDISC_250_10)

How well the shape of the last 10 log closes has already occurred earlier in the last 250 bars.
Low means no earlier analogue -- a discord, in matrix-profile terms.

Source: Yeh, Zhu, Ulanova, Begum, Ding, Dau, Silva, Mueen and Keogh (2016), "Matrix Profile I: All
Pairs Similarity Joins for Time Series: A Unifying View That Includes Motifs, Discords and
Shapelets", 2016 IEEE 16th International Conference on Data Mining (ICDM), pp. 1317-1322,
DOI 10.1109/ICDM.2016.0179. The idea was found in the description of hctsa's `CO_MatrixProfile`
(GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc. Interface 10(83): 20130048), read for its
description only -- no hctsa code used (issue #501).

Calculation:
    Default Inputs:
        W = 250 (closes), m = 10 (query/candidate length)
    x[t] = LN(close[t])
    Q = x[t-m+1 .. t]                                       (query: the last m log closes)
    S_j = x[j .. j+m-1], j = t-W+1 .. t-2m+1                 (231 candidates, none overlapping Q)
    z(v) = (v - mean(v)) / STDEV(v, ddof=0)
    r_j = (1/m) * sum_k z(Q)_k * z(S_j)_k                    (Pearson correlation)
    MPDISC_250_10 = max_j r_j

Departures from hctsa's description, each the issue-writer's choice: fixed 250-close window;
m = 10 fixed (hctsa derives it from the autocorrelation zero crossing); candidates must not overlap
Q at all (hctsa excludes only |i-j| < m/2); the output is the best match's correlation, not a
distance; the flat-shape rule below; only the newest subsequence is queried each bar, not the full
all-pairs matrix profile.

A subsequence (candidate or query) with STDEV < 1e-8 * STDEV(the W log closes in the window) has no
shape and is skipped as a candidate; a subsequence with STDEV == 0 is skipped unconditionally. NaN
if Q is flat, or no candidate is left, or the window holds a non-positive or NaN close (such a close
has no log, so `x` -- and every mean/sd reduction over a window touching it -- is NaN there).

`x` here is computed as `LN(close / the window's own first close)`, not a shared `LN(close)`
(see "Cost" below), which also makes a fully flat window's STDEV come back EXACTLY 0 rather than a
floating-point rounding artefact: `close[i] / close[0] == 1.0` and `LN(1.0) == 0.0` are both exact.

Causal: bar T reads only closes T - 249 .. T. Scale-free and level-free: both subsequences are
z-normalised, so `MPDISC_250_10` is invariant under any positive affine transform of price in exact
arithmetic.
Cost: O(W*m) time per bar -- a sliding window view of the 231 candidates and one matrix-vector
product per bar, not the O(W^2) all-pairs matrix profile. Batched across all bars via one `einsum`
call, so the batched form also holds O(n*W*m) floats at once (n = series length); long series pay
for that in memory, not the per-bar time bound.

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: MPDISC_250_10, Pearson correlation in [-1, 1], scale-free and level-free
"""
