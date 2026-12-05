# -*- coding: utf-8 -*-
"""ADNORM_100 -- issue #489. Source: Anderson, T. W., & Darling, D. A. (1952),
"Asymptotic Theory of Certain 'Goodness of Fit' Criteria Based on Stochastic
Processes", Annals of Mathematical Statistics 23(2): 193-212 (metadata
confirmed in Crossref). Read as `AndersonDarling` in feets (MIT,
`ext_anderson_darling.py`), which prints the statistic with the same
small-sample factor `1 + 4/N - 25/N^2` and cites no source for it, and as
`anderson_darling` in cesium (BSD-3-Clause), which calls a standard
statistics routine; neither library's code is copied here. FATS (Nun et al.
2015, "FATS: Feature Analysis for Time Series", arXiv:1506.00010) lists the
feature as the Anderson-Darling test, citing Kim et al. (2008). A later
Anderson-Darling paper (1954) was not confirmed and is not cited.

Gate A oracle: this module's weighted-log-CDF sum and small-sample factor are
the same arithmetic `scipy.stats.anderson(x, dist="norm")` uses internally
(`scipy/stats/_morestats.py`) -- re-derived from the formula below, not read
from scipy's source. `tests/test_adnorm_100.py` checks the module against
that function where it is installed (a dev-only extra, see below) and,
unconditionally, against an independent per-window Python loop written from
this same formula.

Departures from the issue's own wording, all the issue-writer's choice:
input is log returns over a fixed 100-return window; the normal CDF is
clipped to [1e-12, 1 - 1e-12] before the logs; NaN for zero spread.
"""
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

MIN_LENGTH = 2            # ddof=1 sample sd needs at least 2 returns
EXTRA_CLOSES = 1          # `length` returns need `length + 1` closes
CDF_CLIP = 1e-12          # the issue's clip on the normal CDF before the logs
CHUNK_CELLS = 1 << 16     # window cells per evaluation chunk; smaller than arch_lm.py's
                          # 1 << 18 because this module's per-row cost is a sort, not a
                          # regression -- keeps peak chunk memory comparable

# `scipy` is a DEV-ONLY dependency in this fork (setup.py extras_require
# ["dev"]) and must never be imported by shipped code -- the same rule
# CLAUDE.md states for `talib`, and for the same reason: the parent repo
# installs this package without it. The issue names `scipy.special.ndtr`;
# the standard normal CDF is Phi(x) = 0.5 * (1 + erf(x / sqrt(2))), and
# `math.erf` (stdlib, libm-backed, the same accuracy class as `ndtr`)
# replaces it. `np.frompyfunc` applies it elementwise over the whole chunked
# window matrix at once -- there is no per-bar (or per-window) Python loop,
# only this one elementwise dispatch, same as using any other numpy ufunc.
_ERF = np.frompyfunc(math.erf, 1, 1)
_SQRT2 = math.sqrt(2.0)


def _ndtr(z):
    """Standard normal CDF, elementwise, matching `scipy.special.ndtr`."""
    return (0.5 * (1.0 + _ERF(z / _SQRT2))).astype(np.float64)


def adnorm_100(close, length=None, offset=None, **kwargs):
    """Indicator: Anderson-Darling normality statistic of log returns (ADNORM)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 100
    close = verify_series(close, length + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not a finite, positive float is bad data: it has no
    # log return to take, so it (and both returns touching it) is missing.
    c = np.where(np.isfinite(c) & (c > 0), c, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.log(c[1:] / c[:-1])  # r[t] = ln(close[t+1] / close[t])

    N = length
    # (2i+1) for i = 0..N-1, ascending; the second weight the issue names,
    # (2(N-i)-1), is this same array reversed (see the module docstring's
    # Gate A note and docs/AdnormMeasured.md for the index algebra).
    weights = 2.0 * np.arange(N) + 1.0
    rweights = weights[::-1]
    small_sample = 1.0 + 4.0 / N - 25.0 / (N * N)

    # Bar T reads the N returns ending at T (closes T - N .. T). Windows are
    # evaluated in chunks so peak memory does not grow with n * N (same
    # device as arch_lm.py).
    win = sliding_window_view(r, N)
    step = max(1, CHUNK_CELLS // N)
    values = np.full(c.size, np.nan)
    for start in range(0, win.shape[0], step):
        chunk = win[start:start + step]
        ok = ~np.isnan(chunk).any(axis=1)
        rows = np.full(chunk.shape[0], np.nan)
        if ok.any():
            # Sorting the raw returns ascending is the same order as sorting
            # the standardised z: z is r shifted by the window mean and
            # scaled by the window sd, a positive affine map whenever
            # sd > 0, and sd < 0 cannot happen.
            good = np.sort(chunk[ok], axis=1)
            sd = good.std(axis=1, ddof=1)
            with np.errstate(invalid="ignore", divide="ignore"):
                z = (good - good.mean(axis=1, keepdims=True)) / sd[:, None]
                phi = np.clip(_ndtr(z), CDF_CLIP, 1.0 - CDF_CLIP)
                s = (weights * np.log(phi)).sum(axis=1) \
                    + (rweights * np.log(1.0 - phi)).sum(axis=1)
                a2 = small_sample * (-N - s / N)
            rows[ok] = np.where(sd > 0, a2, np.nan)
        lo = N + start
        values[lo:lo + rows.size] = rows

    adnorm = Series(values, index=close.index)

    # Offset
    if offset != 0:
        adnorm = adnorm.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        adnorm.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    adnorm.name = f"ADNORM_{length}"
    adnorm.category = "statistics"

    return adnorm


adnorm_100.__doc__ = \
"""Anderson-Darling normality statistic of log returns (ADNORM)

How far the last `length` daily log returns are from a normal distribution,
weighting the whole empirical CDF rather than one point of it, so tails,
skew and bimodality all raise it. Near 0 reads as normal-looking; it has no
upper bound.

Calculation:
    Default Inputs:
        length=100
    r[t]  = LN(close[t] / close[t-1])                      (log return)
    z     = (r - mean(r)) / sd(r)  over the trailing `length` returns,
            sd is the sample standard deviation, ddof=1
    y     = SORT(z) ascending, y[0] <= .. <= y[N-1]
    Phi_i = CLIP(NORMAL_CDF(y[i]), 1e-12, 1 - 1e-12)
    S     = SUM_i[ (2i+1) * LN(Phi_i) + (2*(N-i)-1) * LN(1 - Phi_i) ]  , i = 0..N-1
    ADNORM = (1 + 4/N - 25/N^2) * (-N - S/N)

Source: Anderson, T. W., & Darling, D. A. (1952), Annals of Mathematical
Statistics 23(2): 193-212; read via feets' `AndersonDarling` (small-sample
factor, uncited there) and cesium's `anderson_darling`; named by FATS (Nun
et al. 2015, arXiv:1506.00010), citing Kim et al. (2008). PandasTa issue #489.

Gate A: the weighted-log-CDF sum and small-sample factor are the same
arithmetic `scipy.stats.anderson(x, dist="norm").statistic` computes
internally -- re-derived from the formula above, not read from scipy's
source, since `scipy` is a dev-only dependency here and is never imported by
this module. See docs/AdnormMeasured.md for the measured agreement and the
independent-loop check that runs without scipy installed.

Causal: bar T reads closes T - length .. T (`length` returns), measured by a
future-perturbation sweep. Scale-free: every input is a log PRICE RATIO, and
`log((c*k)/(p*k))` is bit-identical to `log(c/p)` under a power-of-two `k`
(multiplying by a power of two is an exact float operation, so the ratio,
and then the log, are unaffected); not bit-identical, but within tolerance,
under an arbitrary rescale. NaN on the first `length` bars; on any window
holding a close that is NaN, infinite, zero or negative (a bad close empties
the two returns touching it, and so the `length + 1` windows holding
either); and on any window whose `length` returns are all equal (sd = 0,
undefined z).

Cost: one sort per window (O(length log length)) plus one elementwise CDF
call, vectorised over a sliding-window view in chunks so memory does not
grow with n * length; see docs/AdnormMeasured.md, Cost.

Args:
    close (pd.Series): Series of 'close's
    length (int): Log returns per window. At least 2; a smaller or missing
        value falls back to the default. Default: 100
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: ADNORM_{length}, dimensionless, >= 0 (up to floating rounding
        at the clip boundary); see docs/AdnormMeasured.md for the measured
        range.
"""
