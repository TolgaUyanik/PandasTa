# -*- coding: utf-8 -*-
"""LEVCORR_250 -- issue #499. Source: Bouchaud, Matacz and Potters, "Leverage Effect in Financial
Markets: The Retarded Volatility Model", Physical Review Letters 87(22): 228701 (2001),
DOI 10.1103/PhysRevLett.87.228701 (its arXiv abstract describes the leverage effect as the negative
correlation between past returns and future volatility); the leverage correlation function pairs a
return with a later squared return. hctsa's `CO_NonlinearAutocorr` (GPL-3.0; Fulcher, Little and
Jones 2013, J. R. Soc. Interface 10(83): 20130048) is a generic template that can express a product
of z-scored values at chosen delays, read for its description only (no hctsa code used) -- its own
description names no paper, so the finance meaning and the Bouchaud-Matacz-Potters citation are the
issue-writer's.

    L(tau) = corr(r_t, r_(t+tau)^2),  LEVCORR_250 = mean of L(tau), tau = 1..5

Departures from the paper, each the issue-writer's choice (the paper's exact normalisation was not
read, so the Pearson form here is the issue-writer's): fixed 250-return window; lags 1..5 averaged
(a single lag has a standard error near 0.06).
"""
import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

W = 250                 # window, in returns
TAUS = (1, 2, 3, 4, 5)  # lags averaged
EXTRA_CLOSES = 1        # W returns need W + 1 closes


def levcorr_250(close, offset=None, **kwargs):
    """Indicator: leverage correlation, past return vs later squared return (LEVCORR_250)"""
    # Validate Arguments
    close = verify_series(close, W + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    c = np.where(np.isfinite(c) & (c > 0.0), c, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.log(c[1:] / c[:-1])  # r[i] is the return ending at close index i + 1

    nr = len(r)
    # A single non-finite return would otherwise poison every cumulative sum from its index
    # onward forever (NaN - NaN is NaN, not a cancellation): replaced by 0 here, and any window
    # that actually touches it is forced to NaN below via the separate bad-count prefix sum
    # (same device hill_250 uses for its sliding windows).
    bad = ~np.isfinite(r)
    r_safe = np.where(bad, 0.0, r)
    rsq_safe = r_safe * r_safe
    r4_safe = rsq_safe * rsq_safe

    zero = np.zeros(1)
    cr = np.concatenate([zero, np.cumsum(r_safe)])      # cr[k]   = sum(r_safe[0:k])
    crsq = np.concatenate([zero, np.cumsum(rsq_safe)])   # crsq[k] = sum(rsq_safe[0:k])
    cr4 = np.concatenate([zero, np.cumsum(r4_safe)])     # cr4[k]  = sum(r4_safe[0:k])
    cbad = np.concatenate([zero, np.cumsum(bad.astype(np.float64))])  # cbad[k] = count(bad[0:k])

    n_windows = nr - W + 1
    n_closes = len(c)
    full = np.full(n_closes, np.nan)

    if n_windows > 0:
        j = np.arange(n_windows)  # window j = r[j : j + W], written to close index j + W
        l_taus = np.full((len(TAUS), n_windows), np.nan)

        for idx, tau in enumerate(TAUS):
            n = W - tau  # pairs per lag: t = 1 .. W - tau
            p_safe = r_safe[:nr - tau] * rsq_safe[tau:]  # p[k] = r[k] * rsq[k + tau], safe inputs
            cp = np.concatenate([zero, np.cumsum(p_safe)])

            # x = window[0:n] (r_t), y = window[tau:W]**2 (r_(t+tau)^2); sums over the n pairs.
            sum_x = cr[j + n] - cr[j]
            sum_x2 = crsq[j + n] - crsq[j]
            sum_y = crsq[j + W] - crsq[j + tau]
            sum_y2 = cr4[j + W] - cr4[j + tau]
            sum_xy = cp[j + n] - cp[j]

            # p[k] (k in [j, j+n)) is bad iff r[k] is bad (counted by bad_x, k in [j, j+n)) or
            # r[k+tau] is bad (counted by bad_y, k+tau in [j+tau, j+W)) -- the same two ranges
            # already checked, so no separate bad-count is needed for the cross term.
            bad_x = cbad[j + n] - cbad[j]
            bad_y = cbad[j + W] - cbad[j + tau]

            var_x = n * sum_x2 - sum_x * sum_x
            var_y = n * sum_y2 - sum_y * sum_y
            with np.errstate(divide="ignore", invalid="ignore"):
                l = (n * sum_xy - sum_x * sum_y) / np.sqrt(var_x * var_y)
            valid = (bad_x == 0.0) & (bad_y == 0.0) & (var_x > 0.0) & (var_y > 0.0) & np.isfinite(l)
            l_taus[idx] = np.where(valid, l, np.nan)

        # Plain mean, not nanmean: a NaN L(tau) (zero sd on either side) must NaN the whole bar.
        full[W:] = l_taus.mean(axis=0)

    result = Series(full, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = "LEVCORR_250"
    result.category = "statistics"
    return result


levcorr_250.__doc__ = \
"""Leverage correlation: past return vs later squared return (LEVCORR_250)

Whether down moves in the last 250 days were followed by large moves (negative correlation) or up
moves were (positive), averaged over lags 1 to 5.

Source: Bouchaud, Matacz and Potters (2001), "Leverage Effect in Financial Markets: The Retarded
Volatility Model", Physical Review Letters 87(22): 228701, DOI 10.1103/PhysRevLett.87.228701.
hctsa's `CO_NonlinearAutocorr` (GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc. Interface
10(83): 20130048) is a generic template that can express a product of z-scored values at chosen
delays, read only for its description (no hctsa code used) -- it names no paper itself, so the
finance meaning and the citation above are the issue-writer's (issue #499).

Calculation:
    Default Inputs:
        W = 250 (returns), tau = 1..5
    r[t] = LN(close[t] / close[t-1])
    For each tau in 1..5, over the trailing 250-return window:
        pairs (r[t], r[t+tau]^2) for t = 1 .. W - tau
        L(tau) = Pearson correlation of the two columns (ddof cancels)
    LEVCORR_250 = mean of L(tau), tau = 1..5

Departures from the paper, each the issue-writer's choice: the paper's exact normalisation was not
read, so the Pearson form above is the issue-writer's choice; fixed 250-return window; lags 1 to 5
averaged (a single lag has a standard error near 0.06).

NaN if, for any tau, the sd of r_t or of r_(t+tau)^2 over its pairs is 0 (the mean is a plain mean,
not a nanmean, so one undefined lag NaNs the whole bar); NaN until 251 closes exist.

Causal: the bar at close index T reads only the 250 returns ending at T (r[T-250 .. T-1] in this
module's 0-indexed `r`), nothing at or after T. Measured by a future-perturbation sweep and a
write-index mutant (Gate B, docs/measure_levcorr_250.py / tests/test_levcorr_250.py).
Scale-free: a log-return ratio, invariant under any positive rescale of price in exact arithmetic
(`ln(k*a/k*b) = ln(a/b)`); measured bit-identical under x8/x64 and within tolerance under x10/x3.7
(Gate D).
Cost: O(W) per lag via rolling prefix sums of r, r^2, r^4 and the tau-shifted product r[t]*r[t+tau]^2,
5 lags per bar, no per-bar Python loop.

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: LEVCORR_250
"""
