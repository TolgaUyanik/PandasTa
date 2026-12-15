# -*- coding: utf-8 -*-
"""Chow-type Dickey-Fuller sup test for a switch to an explosive path (SDFC)
-- issue #437 (SDFC-100). Source: Lopez de Prado, Advances in Financial
Machine Learning (Wiley 2018), 17.4.1: a Chow-type Dickey-Fuller test for a
random walk up to an unknown break k followed by an explosive path, scored
by the sup of the break-point t-statistics:

    dx_i = delta * x_(i-1) * D_i(k) + e_i,  D_i(k) = 1 if i >= k else 0
    DFC_k = delta_hat_k / se(delta_hat_k)
    SDFC  = max over k of DFC_k

The book computes this once at the end of a sample and gives no window and
no trimming value: W = length = 100 and trim = 0.15 are the owner's choice
of 2026-11-29. The book prints the alternative as delta > 1; the explosive
alternative is delta > 0, and SDFC is the signed max (not the max of
|DFC_k|), so a negative sup correctly reads as "no explosive evidence", not
as strong contractionary evidence. The book's regression has no intercept,
so the level origin matters: x_i = ln(close_i) - ln(close_1), anchored at
each window's OWN first close (close_1 is the window's oldest bar, not a
fixed point in history) -- the issue-writer's choice, made so the column is
scale-free.

The issue names two separate skip conditions -- sum(z^2) = 0 and a zero
residual sum -- but this module guards both with the SAME check,
`(sum(z^2) > 0) & (rss > 0)`, not two checks. They are not the same event in
general: sum(z^2) = 0 only pins the ACTIVE regressor range (x_(k-1)..x_(W-1))
to 0, not the pre-break bars and not the window's very last close (which is
a dx endpoint, never itself a regressor) -- a window can satisfy sum(z^2) = 0
while moving plenty before the break or on its final bar, so it need not be
flat. What makes one check catch both is NaN propagation, not flatness: when
z is identically 0 on the active range, sum(z * dx) is exactly 0 too (0
times any finite dx is exactly 0), so delta_hat = 0 / 0 is NaN, and
NaN * 0 is NaN (not 0) -- so the residual-sum shortcut
`total_dx2 - delta_hat * sum(z * dx)` comes out NaN regardless of the
window's true residual, and `rss > 0` excludes it the same way it excludes a
genuinely non-positive residual (both compare False to a NaN).
"""
import math
import warnings

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series


def _break_range(length, trim):
    """Inclusive [k_lo, k_hi] break points, 1-indexed over i = 1..length."""
    k_lo = max(2, math.ceil(trim * length))
    k_hi = min(length, math.floor((1 - trim) * length))
    return k_lo, k_hi


def _sdfc_core(x, k_lo, k_hi):
    """SDFC per row of `x` (rows, length): the signed max of DFC_k, k_lo..k_hi.

    Row-independent of how `x` was built -- it is the window's own x_i values,
    column j holding x_(j+1) -- so this is also the Gate B/D unit under test
    directly (sadf.py's `_adf_t_stats` is the precedent for this split).
    A column whose sum(z^2) is 0 or whose residual sum is not strictly
    positive is excluded from the max (not counted as NaN among the set);
    a row with every column excluded is NaN.
    """
    dx = np.diff(x, axis=1)             # dx_i = x_i - x_(i-1), i = 2..length
    reg = x[:, :-1]                     # x_(i-1), aligned with dx's columns

    total_dx2 = (dx * dx).sum(axis=1)   # sum over ALL i = 2..length; plain sum so one
                                         # NaN entry poisons every window it falls inside
    # Suffix sums over the regression columns: suffix[:, m] = sum_{t=m}^{length-2} arr[:, t],
    # i.e. the sum from break point k = m + 2 to the window's end.
    z2 = reg * reg
    zdx = reg * dx
    suffix_z2 = np.cumsum(z2[:, ::-1], axis=1)[:, ::-1]
    suffix_zdx = np.cumsum(zdx[:, ::-1], axis=1)[:, ::-1]

    length = x.shape[1]
    dof = length - 2
    rows = x.shape[0]
    mat = np.full((k_hi - k_lo + 1, rows), np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        for idx, k in enumerate(range(k_lo, k_hi + 1)):
            col = k - 2                                  # 0-indexed suffix column for this break point
            sz2 = suffix_z2[:, col]
            szdx = suffix_zdx[:, col]
            delta_hat = szdx / sz2
            rss = total_dx2 - delta_hat * szdx
            se2 = (rss / dof) / sz2
            dfc = delta_hat / np.sqrt(se2)
            # Excludes sum(z^2) = 0 and a non-positive residual sum; both
            # comparisons are NaN-safe (a NaN compares False to `> 0`, never True).
            valid = (sz2 > 0) & (rss > 0)
            mat[idx] = np.where(valid, dfc, np.nan)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)  # all-NaN columns (every k skipped), by design
        return np.nanmax(mat, axis=0)


def sdfc_100(close, length=None, trim=None, offset=None, **kwargs):
    """Indicator: Chow-type Dickey-Fuller sup test (SDFC)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 2 else 100
    trim = float(trim) if trim is not None and 0 < float(trim) < 0.5 else 0.15
    k_lo, k_hi = _break_range(length, trim)
    if k_lo > k_hi:
        # No usable break point survives this length/trim combination (only
        # reachable from an out-of-range override): fall back to both defaults,
        # which always leave k_lo <= k_hi (15 <= 85).
        length, trim = 100, 0.15
        k_lo, k_hi = _break_range(length, trim)

    close = verify_series(close, length)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    c = np.where(np.isfinite(c) & (c > 0), c, np.nan)
    n = c.size

    win = sliding_window_view(c, length)               # (rows, length): closes i = 1..length
    with np.errstate(divide="ignore", invalid="ignore"):
        # Ratio before the log, not a difference of two logs: (c*k)/(c0*k) is
        # the exact same float division as c/c0 for a power-of-two k (the
        # scale factor cancels before the log, not merely in exact-arithmetic
        # OLS), so x8/x64 price scaling is bit-identical (sadf.py's device).
        x = np.log(win / win[:, [0]])                  # x_i = ln(close_i / close_1); x[:, 0] == 0

    sdfc_core = _sdfc_core(x, k_lo, k_hi)

    values = np.full(n, np.nan)
    values[length - 1:] = sdfc_core
    sdfc_vals = Series(values, index=close.index)

    # Offset
    if offset != 0:
        sdfc_vals = sdfc_vals.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        sdfc_vals.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    _trim_pct = int(round(trim * 100))
    sdfc_vals.name = f"SDFC_{length}_{_trim_pct}"
    sdfc_vals.category = "statistics"

    return sdfc_vals


sdfc_100.__doc__ = \
"""Chow-type Dickey-Fuller sup test for a switch to an explosive path (SDFC)

The strongest evidence, inside the last `length` bars, that the log price
switched from a random walk to an explosive path at some bar: the largest
Chow-type Dickey-Fuller t-statistic over the trimmed set of break points.

Source: Lopez de Prado, Advances in Financial Machine Learning (2018),
17.4.1. PandasTa issue #437 (SDFC-100).

For the window's own closes i = 1..length (i = length is "today"):

    x_i = ln(close_i) - ln(close_1)                   (anchored at the window's first close)
    dx_i = x_i - x_(i-1),                   i = 2..length
    z_i(k) = x_(i-1) if i >= k else 0,       D_i(k) = 1 if i >= k else 0
    delta_hat_k = sum(z(k) * dx) / sum(z(k)**2)
    se(delta_hat_k)**2 = (sum((dx - delta_hat_k * z(k))**2) / (length - 2)) / sum(z(k)**2)
    DFC_k = delta_hat_k / se(delta_hat_k)

Break points k run over the trimmed set `ceil(trim * length) .. floor((1 -
trim) * length)` (15..85 at the defaults, 71 of them). SDFC is the signed
max of DFC_k over that set, not the max of |DFC_k|: the book's alternative
is delta > 1, the explosive alternative used here is delta > 0, and the
sign is kept so a negative sup reads as "no explosive evidence" rather than
evidence of contraction. A break point whose sum(z^2) is 0 or whose
residual sum is not strictly positive is excluded from the set (not
counted as NaN among the 71) -- one check catches both, via NaN
propagation when sum(z^2) = 0 rather than because the two always coincide
(see the module docstring). SDFC is NaN when no break point survives.

Causal: bar T reads closes T - length + 1 .. T only (the window's own
`length` closes), measured by a future-perturbation sweep. Scale-free:
x_i is a log PRICE RATIO within the window, computed as `ln(close_i /
close_1)` (the ratio taken before the log, not a difference of two logs),
so `(close_i * k) / (close_1 * k)` is the identical float division as
`close_i / close_1` for a power-of-two k -- x8/x64 price scaling is
bit-identical; x10/x3.7 within tolerance. NaN for the first `length - 1`
bars; a close that is NaN, zero, or negative poisons every window it falls
inside.

Cost: `k_hi - k_lo + 1` break points per bar (71 at the defaults), each a
closed-form single-regressor OLS read off two cumulative suffix sums
(sum(z^2), sum(z * dx)) built once per window rather than per break point.

Calculation:
    Default Inputs:
        length=100, trim=0.15
    x_i = ln(close_i) - ln(close_1),         i = 1..length
    dx_i = x_i - x_(i-1),                    i = 2..length
    for k in ceil(trim * length) .. floor((1 - trim) * length):
        z_i = x_(i-1) if i >= k else 0
        delta_hat = sum(z * dx) / sum(z^2)
        se = sqrt((sum((dx - delta_hat * z)^2) / (length - 2)) / sum(z^2))
        DFC_k = delta_hat / se
    SDFC = max(DFC_k set)

Args:
    close (pd.Series): Series of 'close's
    length (int): Window W, > 2. Default: 100
    trim (float): Trim fraction, 0 < trim < 0.5, setting the break-point
        range `ceil(trim * length) .. floor((1 - trim) * length)`. Default: 0.15
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.Series.fillna(value)

Returns:
    pd.Series: SDFC_{length}_{int(round(trim * 100))}, t-statistic units, scale-free
"""
