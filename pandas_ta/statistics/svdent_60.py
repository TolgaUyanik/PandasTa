# -*- coding: utf-8 -*-
"""SVDENT_60 -- issue #447. Source: Roberts, Penny and Rezek, "Temporal and spatial complexity
measures for electroencephalogram based brain-computer interfacing", Medical & Biological
Engineering & Computing 37:93-98 (1999); as the formula is stated by PandasTa issue #447 and by
the antropy library's (BSD-3-Clause) `svd_entropy` docstring:

    H = -sum_k sbar_k * log2(sbar_k) / log2(order),  sbar_k = s_k / sum_j s_j

with s_k the singular values of the lag-embedded matrix Y of a window of LOG RETURNS (not the
close level -- on a price level the first singular value dominates and H collapses towards 0).

TODO(port): none left -- formula, Gate A and the causality argument are in `svdent_60.__doc__`
below.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# Embedding order (dimension) and delay. The issue fixes both at the antropy library's own
# defaults -- "order = 3 and delay = 1 are the library defaults" -- so neither is a parameter
# here, the same reasoning `ts_perment_20.py` gives for its DIMENSION/TAU: a `delay` keyword
# would let a caller emit a `SVDENT_*` column that is not this embedding.
ORDER = 3
DELAY = 1
# A window of `length` returns holds `length - (ORDER - 1) * DELAY` embedding rows. For all
# ORDER singular values to be defined (numpy's SVD returns `min(rows, ORDER)` of them), the
# embedding needs at least ORDER rows, so `length >= ORDER + (ORDER - 1) * DELAY` = 5.
MIN_LENGTH = ORDER + (ORDER - 1) * DELAY
EXTRA_CLOSES = 1  # `length` returns need `length + 1` closes


def svdent_60(close, length=None, offset=None, **kwargs):
    """Indicator: SVD entropy of the lag-embedded log returns (SVDENT)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 60
    close = verify_series(close, length + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    n = c.size

    # A close that is not finite, positive and normal has no log return: it is missing, and it
    # empties the (up to) `length + 1` windows it would otherwise sit in via the NaN it leaves
    # in the log-price difference below.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)

    # r[t] = ln(close[t] / close[t-1]); r[0] has no earlier close, so it is NaN by construction
    # (not by a mask), which is what keeps the very first window -- the one that would otherwise
    # read one bar before the series starts -- empty rather than silently short. Spelled as the
    # RATIO under one `np.log` call, not a difference of two separate `np.log` calls: `(k*a) /
    # (k*b)` is the same double as `a / b`, so this is exact (not merely close) under any
    # constant rescale of the closes, including a non-power-of-two one.
    r = np.empty(n)
    r[0] = np.nan
    r[1:] = np.log(c[1:] / c[:-1])
    valid_r = np.isfinite(r)

    # Every window of `length` consecutive returns, oldest first; window j covers r[j : j +
    # length] and so ends at close index t = j + length - 1. `r[0]` is NaN, so the first window
    # that can be entirely valid is the one NOT containing it, ending at t = length -- i.e.
    # needing `length + 1` closes, as the issue states. `verify_series` above already refused a
    # `close` shorter than `length + 1`, so `n >= length + 1` here and this view always has at
    # least one window.
    r_filled = np.where(valid_r, r, 0.0)  # SVD rejects NaN; masked out again below
    windows = sliding_window_view(r_filled, length)               # (M, length)
    window_ok = sliding_window_view(valid_r, length).all(axis=1)  # (M,)

    # The embedding matrix Y for each window: row i = [w_i, w_{i+DELAY}, .., w_{i+(ORDER-1)*
    # DELAY}]. At DELAY = 1 this is exactly a sliding window of ORDER consecutive returns along
    # the window's own axis -- no centring, no scaling, as the issue specifies.
    y = sliding_window_view(windows, ORDER, axis=-1)  # (M, length - (ORDER-1)*DELAY, ORDER)

    s = np.linalg.svd(y, compute_uv=False)  # (M, ORDER), descending
    sum_s = s.sum(axis=1)
    nonzero = sum_s > 0

    sbar = np.zeros_like(s)
    sbar[nonzero] = s[nonzero] / sum_s[nonzero, None]
    # 0 * log2(0) = 0: substitute 1.0 under the log where sbar is 0 so log2 never sees a 0, and
    # the substitution is erased by the `sbar *` that multiplies it right after.
    log2_sbar = np.log2(np.where(sbar > 0, sbar, 1.0))
    h = -(sbar * log2_sbar).sum(axis=1)
    normalized = h / np.log2(ORDER)

    valid = window_ok & nonzero
    out = np.full(n, np.nan)
    end_idx = np.arange(length - 1, n)
    out[end_idx[valid]] = normalized[valid]
    svdent = Series(out, index=close.index)

    # Offset
    if offset != 0:
        svdent = svdent.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        svdent.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    svdent.name = f"SVDENT_{length}"
    svdent.category = "statistics"

    return svdent


svdent_60.__doc__ = \
"""SVD entropy of the lag-embedded log returns (SVDENT)

How many orthogonal directions share the energy of the trailing `length` log returns, read
through a 3-column lag embedding: 0 means one direction carries all of it, 1 means all three
singular values are equal.

    r            = ln(close / close.shift(1)), the window's `length` log returns
    Y            = the (length - 2) x 3 embedding matrix, row i = [r_i, r_{i+1}, r_{i+2}]
    s_1..s_3     = singular values of Y
    sbar_k       = s_k / sum(s)
    SVDENT       = -sum_k sbar_k * log2(sbar_k) / log2(3), with 0 * log2(0) = 0

Source: Roberts, Penny and Rezek, "Temporal and spatial complexity measures for electroencephalogram
based brain-computer interfacing", Medical & Biological Engineering & Computing 37:93-98 (1999), as
implemented in `svd_entropy` of the antropy library (BSD-3-Clause; its docstring does not cite this
paper -- the citation was confirmed against a bibliographic database, not read from antropy's code).
PandasTa issue #447 states the formula directly and departs from the library on three points, each
the issue-writer's choice: the input is `length` = 60 LOG RETURNS rather than a price level (on a
price level the first singular value dominates and the column collapses towards 0 -- this is not
merely a different normalisation, it is a different, far less informative column); `order` = 3 and
`delay` = 1 are the library's own defaults, not swept; and the entropy is NORMALISED by `log2(order)`,
which the library gates behind `normalize=True` (default `False`).
⚠ antropy is NOT installed in this worktree and web access is unavailable, so Gate A here is the
weakest of the four kinds in docs/ImplementingAnIndicator.md: a fixture computed by hand from the
formula, cross-checked against an INDEPENDENT numerical path (singular values as the square roots of
the eigenvalues of `Y.T @ Y`, via `numpy.linalg.eigh` rather than `numpy.linalg.svd`) rather than
against a read of antropy's own source (docs/Svdent60Measured.md, Gate A).

Causal: bar T reads closes T - length .. T only, measured by a future-perturbation sweep.
Scale-free: `sbar` is a ratio of singular values, and the singular values of `k * Y` are exactly
`|k|` times those of `Y` for any real `k != 0`, so the ratio -- and therefore the whole column --
is unchanged by any constant rescaling of the returns, IN EXACT ARITHMETIC. `r` is computed here
as `np.log(c[1:] / c[:-1])`, a single RATIO under one `np.log` call, so `(k*a) / (k*b)` is the
same double as `a / b`: `r`, hence `Y`, hence the bytes `numpy.linalg.svd` sees, is BIT-IDENTICAL
under any constant rescale `k`, power-of-two or not. Measured on the column itself: BIT-IDENTICAL
on all 540/540 compared bars at x8 and x64. x10 and x3.7 are not powers of two, so `k * close` is
not itself exact in float64 before the log even runs, and in practice 353/540 and 352/540 bars
respectively are still bit-identical -- the rest move by at most 3.331e-16, well inside
`test_scale_free`'s tolerance, with NaN masks identical in every case (docs/Svdent60Measured.md,
Gate D).
NaN on the first `length` bars (needs `length + 1` closes); on any window holding a close that is
NaN, infinite, zero, negative or subnormal (a bad close empties every return it touches, and so every
window those returns sit in); and on any window whose `length` returns are ALL exactly zero (a flat
or exactly-geometric price run), since `sum(s) = 0` there and the ratio is 0/0.

Calculation:
    Default Inputs:
        length=60   (order 3, delay 1, both fixed by issue #447 at the antropy defaults)
    r[t]      = ln(close[t] / close[t-1])
    Y[t]      = the (length-2) x 3 matrix of the window's returns, row i = r[t-length+1+i : t-length+4+i]
    s         = singular values of Y[t]
    SVDENT[t] = -sum(s/sum(s) * log2(s/sum(s))) / log2(3)

Args:
    close (pd.Series): Series of 'close's
    length (int): Log returns per window. At least 5 -- fewer leaves the embedding with fewer
        than 3 rows, so `numpy.linalg.svd` returns fewer than 3 singular values and the formula's
        `s_1..s_3` is undefined -- so a smaller or missing value falls back to the default.
        Default: 60
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: SVDENT_{length}, dimensionless, in [0, 1]
"""
