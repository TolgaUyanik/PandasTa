# -*- coding: utf-8 -*-
"""HURSTRS_100 -- issue #468. Source: Hurst, "The problem of long-term
storage in reservoirs", Hydrological Sciences Bulletin 1(3):13-27 (1956),
with the Anis-Lloyd-Peters expected-R/S correction as presented in Weron,
"Estimating long-range dependence: finite sample properties and confidence
intervals", Physica A 312(1):285-299 (2002); as implemented in `hurst_rs` of
the nolds library (MIT; `corrected=True`, `unbiased=True`). nolds is NOT
installed in this worktree and web access is unavailable, so Gate A is a
hand/independent-reimplementation fixture, not a diff against the library's
own code (docs/ImplementingAnIndicator.md's weakest-of-four source kind, as
MFHURST_DH_100 above used for the same reason). The issue's own departures
from the library: input is log returns over a fixed 100-return window; the
sub-series lengths are the library default grid for 100 points, fixed here
as a constant rather than recomputed from `length`; the line fit is
ordinary least squares (nolds' `fit='poly'`; its default RANSAC is random).
"""
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

#: nolds' `logmid_n(100, ratio=1/4, nsteps=15)`, the issue's own statement of
#: the library's default sub-series length grid for a ~100-point series:
#: round(exp(l * 0.375 + l * 0.25 * k / 15)) for k = 0 .. 14, l = ln(100),
#: duplicates dropped. Fixed as a constant (the issue's choice), not
#: recomputed from `length`; verified against the formula once (not part of
#: this module) and matches the issue's stated 11 values exactly.
GRID = (6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16)
#: The largest grid length needs at least one non-overlapping sub-series,
#: i.e. `length // n >= 1`, i.e. `length >= n`. Since every n <= max(GRID),
#: `length >= MIN_LENGTH` guarantees every grid length gets at least one
#: sub-series (the same floor style as MFHURST_DH_100's MIN_LENGTH).
MIN_LENGTH = max(GRID)

LOG_GRID = np.log(np.array(GRID, dtype=float))


def _expected_rs(n):
    """Anis-Lloyd-Peters expected R/S for white noise of length `n` (Weron
    2002's Gamma form, exact for n <= 340, which covers the whole grid):
    E[RS_n] = ((n - 0.5) / n) * Gamma((n-1)/2) / (sqrt(pi) * Gamma(n/2))
              * sum_{i=1}^{n-1} sqrt((n - i) / i)
    Depends on n only, so computed once per grid value at import time."""
    s = sum(math.sqrt((n - i) / i) for i in range(1, n))
    return ((n - 0.5) / n) * math.gamma((n - 1) / 2) / (math.sqrt(math.pi) * math.gamma(n / 2)) * s


LOG_E_RS = np.array([math.log(_expected_rs(n)) for n in GRID], dtype=float)


def _rs_n(windows, n):
    """RS_n for every window row, at sub-series length `n`: reshape the first
    `m * n` returns of each window (`m = windows.shape[1] // n`) into `m`
    non-overlapping sub-series taken from the start, mean-adjust each,
    cumulative-sum it, take its range `R` over its sample sd `S` (ddof=1),
    drop sub-series with `R == 0`, and average the rest. A sub-series with
    `R == 0` is exactly a constant sub-series (every deviation from the mean
    is 0, since the demeaned cumulative sum ends at 0 and can only be
    constant throughout if every term added was 0), so it also has `S == 0`
    in exact arithmetic. `R` (linear, from a cumsum) and `S` (from a squared
    sum) do not underflow at the same point in floating point, so the `S > 0`
    half of the guard below is kept explicit rather than assumed from `R`
    alone -- the same defensive style `lean_hurst_100.py`'s `NOISE_FLOOR`
    uses for an analogous "don't divide by a numerically-dead denominator"
    case. `(RS, count)` is returned rather than folding the "no survivor"
    case to NaN here, so the caller can tell "no sub-series survived"
    (count == 0) apart from a true RS value -- needed to build the >= 2 grid
    lengths rule across all of GRID, not just this one length."""
    rows, width = windows.shape
    m = width // n
    used = m * n
    sub = windows[:, :used].reshape(rows, m, n)
    dev = sub - sub.mean(axis=2, keepdims=True)
    cumsum = np.cumsum(dev, axis=2)
    r = cumsum.max(axis=2) - cumsum.min(axis=2)
    s = sub.std(axis=2, ddof=1)
    nonzero = (r > 0) & (s > 0)
    count = nonzero.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio_sum = np.where(nonzero, r / s, 0.0).sum(axis=1)
        rs = np.where(count > 0, ratio_sum / np.maximum(count, 1), np.nan)
    return rs, count


def _ols_slope_masked(y, valid):
    """OLS slope of `y` (rows, len(GRID)) on `LOG_GRID`, one slope per row,
    using only the columns `valid` marks True for that row (every grid
    length may have a different set of surviving rows, since a flat
    sub-series can drop a length's RS_n independently at each bar). NaN
    where fewer than 2 columns are valid. `LOG_GRID`'s 11 values are
    distinct, so any 2 valid columns give a strictly positive denominator --
    no separate zero-denominator case to guard beyond `count >= 2`."""
    count = valid.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        logn_b = np.broadcast_to(LOG_GRID, y.shape)
        safe_count = np.maximum(count, 1)
        mean_logn = np.where(valid, logn_b, 0.0).sum(axis=1) / safe_count
        mean_y = np.where(valid, y, 0.0).sum(axis=1) / safe_count
        dx = np.where(valid, logn_b - mean_logn[:, None], 0.0)
        dy = np.where(valid, y - mean_y[:, None], 0.0)
        numerator = (dx * dy).sum(axis=1)
        denominator = (dx ** 2).sum(axis=1)
        slope = numerator / denominator
    return np.where(count >= 2, slope, np.nan)


def hurstrs_100(close, length=None, offset=None, **kwargs):
    """Indicator: Rescaled-range Hurst exponent, corrected (HURSTRS)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 100
    close = verify_series(close, length + 1)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not a finite, normal, positive float (NaN, inf, zero,
    # negative, or subnormal such as 1e-310) is bad data: it has no price
    # ratio to take a logarithm of, so it is missing (the same convention
    # LEAN_HURST_100_20 and MFHURST_DH_100 use).
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        returns = np.log(c[1:] / c[:-1])

    n_closes = c.size
    out = np.full(n_closes, np.nan)
    if n_closes >= length + 1:
        windows = sliding_window_view(returns, length)  # (rows, length)
        rows = windows.shape[0]
        bad_window = np.isnan(windows).any(axis=1)

        y = np.full((rows, len(GRID)), np.nan)
        valid = np.zeros((rows, len(GRID)), dtype=bool)
        for j, n in enumerate(GRID):
            rs, count = _rs_n(windows, n)
            with np.errstate(invalid="ignore", divide="ignore"):
                y[:, j] = np.log(rs) - LOG_E_RS[j]
            valid[:, j] = count > 0

        slope = _ols_slope_masked(y, valid)
        # `_rs_n`'s per-sub-series drop test (`r > 0`) is false for a NaN
        # `r` too, so a bad close that corrupts only SOME of a grid length's
        # sub-series gets that sub-series excluded, not the whole length
        # blanked -- if other sub-series at that length are clean, `RS_n`
        # (and so the slope) can still come out finite from incomplete data.
        # `bad_window`, built straight from the raw window before any of
        # that per-length dropping, is the only thing that guarantees every
        # window holding a bad close reports NaN -- the same "any bad close
        # in the window" rule as the rest of this package's statistics
        # ports -- so this override is load-bearing, not redundant insurance.
        values = np.where(bad_window, np.nan, 0.5 + slope)
        out[length:] = values

    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = f"HURSTRS_{length}"
    result.category = "statistics"

    return result


hurstrs_100.__doc__ = \
"""Rescaled-range Hurst exponent, corrected (HURSTRS)

The persistence exponent of log returns over a trailing window: how fast the
range of cumulated mean-adjusted deviations grows with the sub-series length,
relative to what white noise gives (0.5 = none, above = persistent,
below = mean-reverting).

For each sub-series length `n` in a fixed grid, split the window's `length`
log returns into `m = length // n` non-overlapping sub-series (dropping the
last `length % n` returns, taken from the START of the window), and for each
sub-series: subtract its own mean, take the cumulative sum, and divide the
range of that cumulative sum (its max minus its min) by the sub-series'
sample standard deviation (ddof=1). Sub-series whose range is exactly 0 (a
constant sub-series) are dropped. `RS_n` is the mean of the surviving
ratios; it is missing when none survive. The column is the ordinary-least-
-squares slope of `ln(RS_n) - ln(E[RS_n])` on `ln(n)`, plus 0.5, where
`E[RS_n]` is the Anis-Lloyd-Peters expected value of `RS_n` for white noise
(Weron 2002's Gamma form). The `+ 0.5` makes white noise read 0.5: by
construction `E[ln(RS_n)] ~ ln(E[RS_n])` for white noise, so the slope of
the correction term is ~0, and the raw R/S scaling slope for white noise is
itself 0.5 (Hurst 1956).

Unlike `LEAN_HURST_100_20` and `MFHURST_DH_100` above, the corrected level
is NOT measurably biased on a 100-bar window. Measured on 200 independent
250-bar iid-normal-return paths (docs/HurstRs100Measured.md carries every
number, `python docs/measure_hurstrs_100.py`): 30,000 fired values, median
0.5034, mean 0.5022, sd 0.0851, above 0.5 on 51.52% of bars -- close to the
50% a statistic truly centred at 0.5 would give. The ordering moves
monotonically with return persistence: over 30 1,500-bar AR(1)-return paths
per phi, the median is 0.7794 at phi = +0.8, 0.6360 at +0.4, 0.5013 for iid
returns, 0.3720 at -0.4 and 0.2222 at -0.8.

Companions (the issue's own ask, not Gate E): Spearman rho against this
package's `LEAN_HURST_100_20`, `TS_KURT_60` and `TS_PERMENT_20_3`, on three
synthetic 1,500-bar frames (docs/HurstRs100Measured.md, "rho against
companions"; NOT the 89-frame real-data Gate E sweep, which the launcher
runs separately): iid normal -0.3727 / -0.0264 / 0.0052, AR(1) phi=+0.4
returns -0.3795 / 0.1287 / -0.0539, AR(1) phi=-0.4 returns -0.2753 / -0.0997
/ 0.0928. All three companions stay under |rho| 0.38 on every frame tried,
so none is redundant with this column on the frames measured here -- that
is three synthetic frames, not Gate E's real-data sweep, which is the
authoritative check. The negative sign against `LEAN_HURST_100_20` across
all three frames is a measured fact, not assumed: `LEAN_HURST_100_20` is
itself biased low on a 100-bar window (its own docstring), so the two
estimators' level biases move in different directions even though both aim
at the same underlying exponent.

Source: Hurst (1956); Weron (2002); nolds `hurst_rs`, `corrected=True,
unbiased=True`. nolds is NOT installed in this worktree and web access is
unavailable, so (per docs/ImplementingAnIndicator.md) Gate A here is the
weakest of the four source kinds: a fixture computed BY HAND from the
issue's own formula, and an independent plain-Python/`math` re-derivation
of the full pipeline, both checked against this module in
`tests/test_hurstrs_100.py` -- not a diff against the library's own code,
which MFHURST_DH_100 above documents using the same device for the same
reason.

Sub-series length grid: GRID = {grid} -- nolds' `logmid_n(100, ratio=1/4,
nsteps=15)` for a ~100-point series, fixed as a constant (the issue's
choice) rather than recomputed from `length`: round(exp(l * 0.375 +
l * 0.25 * k / 15)) for k = 0..14, l = ln(100), duplicates dropped. Spelled
out here because this module does not call nolds to derive it.

Causal: bar T's value reads returns T - length + 1 .. T, i.e. closes
T - length .. T (`length + 1` closes), never a close after T.
`tests/test_hurstrs_100.py`'s `_reach`/`_mutant` pair (CLAUDE.md Gate B)
perturbs only bars at or after a cut and shows the real module moves 0 bars
before the cut while a mutant that reads its result one bar ahead moves at
least 1.

Scale-free: every sub-series' R and S are built from log returns (log price
ratios), so R/S is bit-identical under a close x8/x64 rescale and within
`rtol=1e-9` under x10/x3.7 (`tests/test_hurstrs_100.py::test_scale_free`).
NaN until `length + 1` closes exist; on any window holding a close that is
NaN, infinite, zero, negative or subnormal (the bad-data convention this
fork's other statistics ports share, e.g. LEAN_HURST_100_20,
MFHURST_DH_100); and when fewer than 2 of the 11 grid lengths have a
sub-series surviving the `R == 0` drop (for example an all-equal window,
where every sub-series at every grid length is dropped).

Calculation:
    Default Inputs:
        length=100
    n in GRID (11 values)
    for each n: m = length // n non-overlapping sub-series of n returns each,
                from the start of the window
    for each sub-series: dev = x - mean(x); cum = cumsum(dev)
                         R = max(cum) - min(cum); S = sd(x, ddof=1)
                         dropped if R == 0
    RS_n    = mean(R / S) over the surviving sub-series (missing if none)
    HURSTRS_100 = 0.5 + OLS slope of (ln(RS_n) - ln(E[RS_n])) on ln(n),
                  over the n with a defined RS_n (NaN if fewer than 2)

Args:
    close (pd.Series): Series of 'close's
    length (int): Log returns per window, so `length + 1` closes. At least
        {min_length} -- the largest grid length needs one sub-series -- and
        a smaller or missing value falls back to the default. The sub-series
        length grid GRID is NOT recomputed from `length`: it is the issue's
        own fixed constant, derived for a ~100-return series. Default: 100
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: HURSTRS_{{length}}, dimensionless, 0.5 for white noise, above
        for persistent (trending) series, below for mean-reverting ones
""".format(grid=GRID, min_length=MIN_LENGTH)
