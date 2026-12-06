# -*- coding: utf-8 -*-
"""BUBBLEEN_100_6 -- issue #491 (BUBBLEEN-100). Source: Manis, G.,
Aktaruzzaman, M., & Sassi, R., "Bubble Entropy: An Entropy Almost Free of
Parameters", IEEE Transactions on Biomedical Engineering 64(11): 2711-2718
(2017) (volume/pages confirmed in Crossref), as read via NeuroKit2's
`entropy_bubble` (MIT), which sorts each embedding vector with bubble sort
and counts the swaps. Neither NeuroKit2 nor a bubble-sort routine is
installed in this worktree (`setup.py` names neither, not even as a dev
extra) and web access is unavailable, so this module is built from the
formula in the issue body directly, per Gate A's own instruction, not from
either library's source or from any screen prototype.

Departures from the issue's wording, all the issue-writer's choice: input
is log returns over a fixed 100-return window (the ledger column is on
close); m = 6, so swap counts run 0..15 and 0..21 over 95 and 94 vectors
(the paper itself stresses a large m; its exact recommended value is not
confirmed here); a flat window (all 100 returns identical) is NaN.

GATE A -- source kind "math": no Pine line, no TA-Lib C function, no pinned
library call to read. `tests/test_bubbleen_100.py` checks this module
against an independent, module-free Python loop (actual pairwise swap
counting over nested loops, no numpy broadcasting) written directly from
the formula below.

FORMULA (the issue's own words, restated):
    r_t    = ln(close_t / close_(t-1)), t = 1 .. length         (log return)
    For d in {m, m+1}, delay 1: vectors u_j = (r_j, .., r_(j+d-1)),
        j = 1 .. length - d + 1  (95 vectors at d=6, 94 at d=7)
    S_j    = bubble-sort swap count of u_j = number of pairs a < b with
             u_j[a] > u_j[b] (strict; ties are not counted)
    p_d(s) = share of the vectors of dimension d with S = s
    H2(d)  = -ln(sum_s p_d(s)^2)                      (Renyi order 2, nats)
    BUBBLEEN = (H2(m+1) - H2(m)) / ln((m+1)/(m-1))

CAUSAL: bar T's window is returns T-length+1 .. T (closes T-length .. T),
so nothing at or after T+1 is read.
Scale-free: every S_j depends only on the ORDER of the `d` returns inside
its own vector, never their magnitude, so a transform applied identically
to every return leaves the column unchanged as long as it preserves order.
A positive price rescale `close * k` does not transform the returns that
way directly -- it is `r_t = ln(close_t * k / (close_(t-1) * k))`, which is
ALGEBRAICALLY identical to the unscaled `r_t` (the `k`s cancel in the
ratio) before any return-level transform is even considered. For a
power-of-two `k` that cancellation is also exact in floating point (a
power-of-two multiply only shifts an exponent, so the division that
follows sees bit-identical mantissas), so the returns -- and hence every
swap count -- are provably bit-identical. For an arbitrary `k` the two
multiplications each round independently, so the returns can differ from
the unscaled ones by less than a machine epsilon; whether that is ever
enough to flip one comparison's direction is checked by measurement, not
proof, in docs/BubbleenMeasured.md.
NaN until `length + 1` closes exist (`length` returns), and NaN whenever
all `length` returns in the window are exactly equal -- every vector of
both dimensions then has S = 0, which the formula alone would score 0 at
both H2(6) and H2(7) (so BUBBLEEN = 0), not NaN; the issue's own
instruction overrides that case to NaN explicitly. A non-flat window whose
vectors ALL share one swap count (e.g. every return strictly increasing,
S = 0 throughout) is NOT the flat-window case and is NOT overridden: it
reads the formula's own 0, per the issue's "If all vectors have the same
swap count, H2 = 0 at both dimensions and the value is 0."

Cost: O(length * m^2) per bar. Every dimension-`d` vector across the whole
return series is built once with `sliding_window_view`; the per-bar group
of 95 (or 94) consecutive vectors is a SECOND `sliding_window_view`, over
that array's row axis (a view, not a copy); and every pairwise comparison
inside every vector is one broadcasted `>` over `np.triu_indices(d, 1)` --
no sort, and no per-bar or per-vector Python loop. Row-chunked so peak
memory does not grow with n * length (the same device as `atten_100.py`
and `adnorm_100.py`).
"""
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

M = 6                       # embedding dimension; fixed by the issue, not a
                            # kwarg -- the column name's trailing "_6" would
                            # otherwise go stale
MIN_LENGTH = M + 1          # smallest window holding >= 1 dimension-(m+1)
                            # vector (0 of them at length == m)
PAIRS = {d: np.triu_indices(d, k=1) for d in (M, M + 1)}
PAIRS_COUNT = {d: len(PAIRS[d][0]) for d in (M, M + 1)}   # d*(d-1)//2
NBINS = {d: PAIRS_COUNT[d] + 1 for d in (M, M + 1)}       # swap counts 0..max
LN_RATIO = math.log((M + 1) / (M - 1))
CHUNK_CELLS = 1 << 16       # bar-rows per evaluation chunk, sized against
                            # the larger (m+1)-dimension comparison array


def _swap_counts(vectors, d):
    """Bubble-sort swap count of every vector (last axis length `d`) in
    `vectors` (shape (rows, num_vec, d)): the number of strictly-descending
    pairs `a < b` with `vectors[..., a] > vectors[..., b]`, found by one
    broadcasted comparison over `np.triu_indices(d, 1)`, never a sort."""
    ia, ib = PAIRS[d]
    return (vectors[..., ia] > vectors[..., ib]).sum(axis=-1)


def _renyi2(swap_counts, nbins):
    """Renyi order-2 entropy (nats) of each row's swap-count distribution:
    `-ln(sum_s p(s)^2)`, with one `np.bincount` call across the whole chunk
    (the row index folded into the bin index) rather than one call per row."""
    rows, num_vec = swap_counts.shape
    row = np.broadcast_to(np.arange(rows)[:, None], swap_counts.shape)
    flat = (row * nbins + swap_counts).ravel()
    counts = np.bincount(flat, minlength=rows * nbins).reshape(rows, nbins)
    p = counts.astype(np.float64) / num_vec
    sumsq = (p * p).sum(axis=1)
    return -np.log(sumsq)


def bubbleen_100(close, length=None, offset=None, **kwargs):
    """Indicator: Bubble Entropy of log-return embedding vectors (BUBBLEEN)"""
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

    window_r = sliding_window_view(r, length)             # (rows, length)
    bad = np.isnan(window_r).any(axis=1)
    flat = np.zeros(rows, dtype=bool)
    flat[~bad] = window_r[~bad].max(axis=1) == window_r[~bad].min(axis=1)

    num_vec = {d: length - d + 1 for d in (M, M + 1)}
    # grouped[d]: every consecutive group of `num_vec[d]` dimension-d
    # vectors that makes up one bar's window, shape (rows, num_vec[d], d).
    grouped = {
        d: np.moveaxis(
            sliding_window_view(sliding_window_view(r, d), num_vec[d], axis=0),
            -1, 1,
        )
        for d in (M, M + 1)
    }

    step = max(1, CHUNK_CELLS // (num_vec[M + 1] * PAIRS_COUNT[M + 1]))
    bubbleen = np.full(rows, np.nan)
    for start in range(0, rows, step):
        end = min(start + step, rows)
        h2 = {
            d: _renyi2(_swap_counts(grouped[d][start:end], d), NBINS[d])
            for d in (M, M + 1)
        }
        bubbleen[start:end] = (h2[M + 1] - h2[M]) / LN_RATIO

    bubbleen = np.where(bad | flat, np.nan, bubbleen)

    values = np.full(n, np.nan)
    values[length:length + rows] = bubbleen
    out = Series(values, index=close.index)

    # Offset
    if offset != 0:
        out = out.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        out.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    out.name = f"BUBBLEEN_{length}_{M}"
    out.category = "statistics"

    return out


bubbleen_100.__doc__ = \
"""Bubble Entropy of log-return embedding vectors (BUBBLEEN)

How much the spread of "how disordered is each 6-return vector" changes
when the vector grows by one more return, over the trailing `length` log
returns -- a rank-based measure (it reads only the ORDER of returns inside
each small vector, never their size). Embed the window at two neighbouring
dimensions (m and m+1), histogram each vector's bubble-sort swap count,
take the Renyi order-2 entropy of each histogram, and report the
normalised increment between the two dimensions.

Calculation:
    Default Inputs:
        length=100   (m=6 is fixed, not a parameter -- see the module note)
    r_t    = LN(close_t / close_(t-1)), t = 1 .. length
    For d in {6, 7}: u_j = (r_j, .., r_(j+d-1)), j = 1 .. length - d + 1
    S_j    = number of pairs a < b in u_j with u_j[a] > u_j[b]  (strict)
    p_d(s) = share of the vectors of dimension d with S = s
    H2(d)  = -LN(SUM_s p_d(s)^2)
    BUBBLEEN = (H2(7) - H2(6)) / LN(7/5)

Source: Manis, G., Aktaruzzaman, M., & Sassi, R., "Bubble Entropy: An
Entropy Almost Free of Parameters", IEEE Transactions on Biomedical
Engineering 64(11): 2711-2718 (2017); read via NeuroKit2's `entropy_bubble`
(MIT), which sorts each vector by bubble sort and counts the swaps --
neither NeuroKit2 nor a bubble-sort routine is installed in this worktree,
so this module is built from the formula above directly, per Gate A's own
instruction, and is not a read of NeuroKit2's source. PandasTa issue #491.

Bounded, not unbounded: each H2(d) is the Renyi order-2 entropy of a
distribution over `d*(d-1)/2 + 1` bins (16 at d=6, 22 at d=7), so
H2(6) in [0, LN(16)] and H2(7) in [0, LN(22)] -- a direct consequence of
the finite bin count, not merely a measurement. That puts BUBBLEEN in
[-LN(16)/LN(7/5), LN(22)/LN(7/5)] = [-8.2402, 9.1866]; see
docs/BubbleenMeasured.md for the range actually observed on real and
synthetic data, which is far narrower.

Causal: bar T reads closes T - length .. T (`length` returns), measured by
a future-perturbation sweep. Scale-free: a positive price rescale
`close * k` cancels algebraically in every return's ratio before any
order comparison is made. For a power-of-two `k` that cancellation is also
exact in floating point (the multiply only shifts an exponent), so every
return -- and hence every swap count -- is provably bit-identical; for an
arbitrary `k` the two multiplications round independently, so a return can
differ by less than a machine epsilon, and whether that ever flips a
comparison is checked by measurement in docs/BubbleenMeasured.md, not proof.
NaN on the first `length` bars; on any window holding a close that is NaN,
infinite, zero or negative; and on any window whose `length` returns are
ALL exactly equal (every vector then scores S = 0 at both dimensions, which
the formula alone would read as BUBBLEEN = 0 -- the issue's own instruction
overrides that one case to NaN). A window where every vector shares one
swap count WITHOUT being flat (e.g. a strictly monotone run of returns)
is NOT overridden and reads the formula's literal 0.

Cost: O(length * m^2) per bar; every embedding vector is built once with
`sliding_window_view`, the per-bar group of vectors is a second
`sliding_window_view` (a view, not a copy), and every pairwise comparison
is one broadcasted `>` over `np.triu_indices(d, 1)` -- no sort and no
per-bar Python loop. Evaluated in row-chunks so memory does not grow with
n * length.

Args:
    close (pd.Series): Series of 'close's
    length (int): Log returns per window. At least 7 (one dimension-7
        vector needs 7 returns); a smaller or missing value falls back to
        the default. Default: 100
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: BUBBLEEN_{length}_6, nats, in
        [-LN(16)/LN(7/5), LN(22)/LN(7/5)] = [-8.2402, 9.1866]; see
        docs/BubbleenMeasured.md for the measured range
"""
