# -*- coding: utf-8 -*-
"""HILL_250 -- issue #497. Source: Hill, "A Simple General Approach to Inference About the Tail
of a Distribution", The Annals of Statistics 3(5): 1163-1174 (1975), DOI 10.1214/aos/1176343247;
the estimator is the mean log-ratio of the k largest order statistics to the (k+1)-th. Read for its
description (not its code) in hctsa's `DN_TailIndex` (GPL-3.0; Fulcher, Little and Jones 2013,
J. R. Soc. Interface 10(83): 20130048):
`xi = (1/k) * sum_(i=1..k) ln(s_i) - ln(s_(k+1))`, s_1 >= s_2 >= ... the tail values sorted
descending. Departures from hctsa's description, the issue-writer's choice: input is log returns
over a fixed 250-return window; the tails are distances from the window MEDIAN rather than raw
returns, so the estimator (which needs positive values) applies to returns of either sign; k is a
fixed share of the window (5% per side, 10% for the absolute tail); the absolute-tail and asymmetry
columns are new.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import DataFrame, Series

from pandas_ta.utils import get_offset, verify_series

W = 250                       # window, in returns
K = 13                        # round-half-up(0.05 * 250): per-side tail count
K_ABS = 25                    # round-half-up(0.10 * 250): absolute-tail count
EXTRA_CLOSES = 1              # W returns need W + 1 closes


def _sort_descending(x):
    return np.sort(x, axis=1)[:, ::-1]


def _hill_xi(s, k):
    """`s`: (num_windows, W) each row sorted descending. xi = mean(ln(s_1..s_k)) - ln(s_(k+1)),
    NaN where the tail has fewer than k+1 values (equivalently s_(k+1) <= 0, since `s` is sorted
    descending and anything past the last positive entry is <= 0), or s_k == s_(k+1) (a tie at the
    threshold)."""
    count_pos = (s > 0).sum(axis=1)
    sk, skp1 = s[:, k - 1], s[:, k]
    valid = (count_pos >= k + 1) & (skp1 > 0) & (sk != skp1)
    with np.errstate(divide="ignore", invalid="ignore"):
        topk_mean_log = np.log(s[:, :k]).mean(axis=1)
        xi = topk_mean_log - np.log(skp1)
    return np.where(valid, xi, np.nan)


def hill_250(close, offset=None, **kwargs):
    """Indicator: Hill tail index of upper, lower and absolute tails of 250 returns (HILL_250)"""
    # Validate Arguments
    close = verify_series(close, W + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    c = np.where(np.isfinite(c) & (c > 0.0), c, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.log(c[1:] / c[:-1])  # r[i] is the return ending at close index i + 1

    windows = sliding_window_view(r, W)         # (n_closes - W, W); row j ends at r-index j+W-1
    window_bad = ~np.isfinite(windows).all(axis=1)
    # A bad (non-finite) return would otherwise corrupt the sort / median of its whole window;
    # it is replaced by a placeholder here and the window is forced to NaN below regardless.
    safe = np.where(np.isfinite(windows), windows, 0.0)
    median = np.median(safe, axis=1, keepdims=True)
    dev = safe - median

    up_sorted = _sort_descending(dev)            # upper tail: dev > 0, descending
    lo_sorted = _sort_descending(-dev)            # lower tail: -dev for dev < 0, descending
    abs_sorted = _sort_descending(np.abs(dev))     # absolute tail: |dev| != 0, descending

    xi_up = _hill_xi(up_sorted, K)
    xi_lo = _hill_xi(lo_sorted, K)
    xi_abs = _hill_xi(abs_sorted, K_ABS)

    xi_up = np.where(window_bad, np.nan, xi_up)
    xi_lo = np.where(window_bad, np.nan, xi_lo)
    xi_abs = np.where(window_bad, np.nan, xi_abs)
    xi_asym = xi_up - xi_lo

    n_closes = len(c)
    full_up = np.full(n_closes, np.nan)
    full_lo = np.full(n_closes, np.nan)
    full_abs = np.full(n_closes, np.nan)
    full_asym = np.full(n_closes, np.nan)
    full_up[W:] = xi_up
    full_lo[W:] = xi_lo
    full_abs[W:] = xi_abs
    full_asym[W:] = xi_asym

    hill_up = Series(full_up, index=close.index)
    hill_lo = Series(full_lo, index=close.index)
    hill_abs = Series(full_abs, index=close.index)
    hill_asym = Series(full_asym, index=close.index)

    # Offset
    if offset != 0:
        hill_up = hill_up.shift(offset)
        hill_lo = hill_lo.shift(offset)
        hill_abs = hill_abs.shift(offset)
        hill_asym = hill_asym.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        hill_up.fillna(kwargs["fillna"], inplace=True)
        hill_lo.fillna(kwargs["fillna"], inplace=True)
        hill_abs.fillna(kwargs["fillna"], inplace=True)
        hill_asym.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    hill_up.name, hill_lo.name = "HILL_250_UP", "HILL_250_LO"
    hill_abs.name, hill_asym.name = "HILL_250_ABS", "HILL_250_ASYM"
    hill_up.category = hill_lo.category = "statistics"
    hill_abs.category = hill_asym.category = "statistics"

    df = DataFrame({
        hill_up.name: hill_up, hill_lo.name: hill_lo,
        hill_abs.name: hill_abs, hill_asym.name: hill_asym,
    })
    df.name = "HILL_250"
    df.category = "statistics"
    return df


hill_250.__doc__ = \
"""Hill tail index of the upper, lower and absolute tails of 250 returns (HILL_250)

How heavy the tails of the last 250 log returns are, from the largest 5-10% of moves only, upper
and lower separately: Hill's (1975) estimator of the tail index, applied to the distances of each
window's returns from the window's own median (hctsa's device, described -- not copied -- so the
estimator, which needs strictly positive values, applies to returns of either sign). A larger xi
means a heavier tail.

Source: Hill (1975), "A Simple General Approach to Inference About the Tail of a Distribution",
The Annals of Statistics 3(5): 1163-1174, DOI 10.1214/aos/1176343247; found in the description (only
-- no code read) of hctsa's `DN_TailIndex` (GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc.
Interface 10(83): 20130048):

    xi = (1/k) * sum_(i=1..k) ln(s_i) - ln(s_(k+1))     s_1 >= s_2 >= ... sorted descending

The paper's tail index is 1/xi; this module stores xi so the columns stay finite as xi approaches 0.

Departures from hctsa's description, each the issue-writer's choice (issue #497):
* Input is log returns over a fixed 250-return window, not raw values.
* Tails are distances from the window MEDIAN (`dev = r - median(r)`), not the returns themselves,
  so the estimator applies to a window with returns of either sign.
* k is a fixed share of the window: 5% per side (`round_half_up(0.05 * 250) = 13`), 10% for the
  absolute tail (`round_half_up(0.10 * 250) = 25`).
* The absolute-tail (`HILL_250_ABS`) and asymmetry (`HILL_250_ASYM`) columns are new.

Calculation:
    Default Inputs:
        W = 250, k = 13 (upper/lower), k_abs = 25 (absolute)
    r[t]   = LN(close[t] / close[t-1])
    dev[t] = r[t] - median(r[t-W+1 .. t])
    upper tail values:    dev[t] for dev[t] > 0
    lower tail values:   -dev[t] for dev[t] < 0
    absolute tail values: |dev[t]| for dev[t] != 0
    For each tail, sort descending (s_1 >= s_2 >= ...):
        xi = mean(LN(s_1), .., LN(s_k)) - LN(s_(k+1))
    HILL_250_UP   = xi of the upper tail,   k = 13
    HILL_250_LO   = xi of the lower tail,   k = 13
    HILL_250_ABS  = xi of the absolute tail, k = 25
    HILL_250_ASYM = HILL_250_UP - HILL_250_LO

NaN when a tail has fewer than k + 1 values, when s_(k+1) <= 0, or when s_k == s_(k+1) (a tie at
the threshold); NaN until 251 closes exist (a 250-return window). The issue asserts no reference
value for Gaussian returns, so none is claimed here.

Causal: xi at bar T reads only returns ending at bars <= T (a trailing 250-return window).
Measured by a future-perturbation sweep (docs/measure_hill_250.py, Gate B): 0 of 20 offsets move
any bar before the perturbation by more than 1e-9 (worst measured difference 4.44e-16 -- see the
tolerance note below, not a leak).
Scale-free: xi is a log-ratio of values that are all built from `dev`, itself built from log
returns, so in EXACT arithmetic rescaling price by any positive constant leaves every log return
unchanged (`ln(k*a / k*b) = ln(a/b))` and the whole column is unchanged too. In floating point this
is bit-identical whenever the rescale itself is exact (a power of two: measured bit-identical under
x8/x64), and within 1.5e-14 otherwise (x10/x3.7, measured) -- NaN masks match in both cases.
⚠ The mean-of-top-k-logs reduction this module vectorises over many windows at once is NOT provably
bit-reproducible independent of memory layout: the SAME inputs, run through numpy's own sort/mean,
can differ by about 1 ULP (4.44e-16 measured on a value near 0.2) depending on which SIMD code path
a given call's temporary arrays land on. This is a numpy/IEEE-754 reduction-order artifact, not a
causality or scale defect -- every comparison above, and in `tests/test_hill_250.py`, uses a
tolerance (1e-9) for exactly this reason, not because the underlying mathematics is approximate.
Cost: O(W log W) per bar from the sort, vectorised over a sliding window view with
`numpy.lib.stride_tricks.sliding_window_view` and `np.sort` along the last axis -- no per-bar
Python loop.

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.DataFrame: HILL_250_UP, HILL_250_LO, HILL_250_ABS, HILL_250_ASYM
"""
