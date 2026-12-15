# -*- coding: utf-8 -*-
"""MFHURST_DH_100 -- issue #448. Source: Barabasi & Vicsek, "Multifractality
of self-affine fractals", Physical Review A 44(4):2730-2733 (1991); applied
to finance by Di Matteo, Aste & Dacorogna, "Scaling behaviors in differently
developed markets", Physica A 324(1-2):183-188 (2003); as implemented in
`mfhurst_b` of the nolds library (MIT), which cites both papers in its own
source. The issue's own departures from the library: q = (1, 3) instead of
nolds' default q = [1]; the reported column is H(1) - H(3) rather than a
single H(q); the lag grid is nolds' default grid for a series of about 100
points (`logarithmic_n(1, max(20, 0.02*len), 1.5)`), fixed here as a
constant rather than recomputed from `length`; the line fit is ordinary
least squares (nolds' `fit='poly'`, deterministic).
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

#: nolds' `logarithmic_n(1, max(20, 0.02*len), 1.5)` for len ~= 100 or 101:
#: start at 1, repeatedly multiply by 1.5, floor to an int, drop repeats --
#: the issue's own statement of the library's default lag grid. Fixed as a
#: constant (the issue's choice), not recomputed from `length`.
LAGS = (1, 2, 3, 5, 7, 11, 17)
#: The two moment orders the issue asks for; the column is H(LOW) - H(HIGH).
Q_LOW, Q_HIGH = 1, 3
#: The largest lag needs at least one pair with both ends inside the
#: window, i.e. `length + 1 - max(LAGS) >= 1`.
MIN_LENGTH = max(LAGS)

_LOG_D = np.log(np.array(LAGS, dtype=float))
_LOG_D_C = _LOG_D - _LOG_D.mean()
_LOG_D_DENOM = float((_LOG_D_C ** 2).sum())


def _ols_slope(log_c):
    """OLS slope of `log_c` (..., len(LAGS)) on `log(LAGS)`, one slope per row.
    `log(LAGS)` is the same vector for every row and every bar, so its mean
    and centred sum of squares (`_LOG_D_C`, `_LOG_D_DENOM`) are built once at
    import time rather than per call."""
    centred = log_c - log_c.mean(axis=-1, keepdims=True)
    return (centred * _LOG_D_C).sum(axis=-1) / _LOG_D_DENOM


def _lag_diff(windows, d):
    """(diff, nonzero, bad) at lag `d` for every window row: `diff = log(x[t+d]
    / x[t])` over the window's `width - d` pairs; `nonzero` marks the diffs
    that survive the library's "drop exact-zero diffs" rule; `bad` marks a
    non-finite diff (a close in the window that was NaN, infinite,
    non-positive or subnormal -- replaced by NaN before this runs, so its
    ratio is NaN too). Computed once per lag and shared by every moment
    order `_mean_q` is asked for, since `diff` itself does not depend on q."""
    # x_(t+d) - x_t for x = log(close), spelled as ONE logarithm of a price
    # RATIO: a x2^k rescale of the whole series then cancels EXACTLY, where a
    # difference of two separately-taken logarithms cancels only to
    # rounding (the same device as lean_hurst_100.py and ts_kurt_60.py).
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        diff = np.log(windows[:, d:] / windows[:, :-d])
    bad = ~np.isfinite(diff)
    nonzero = (diff != 0) & ~bad
    return diff, nonzero, bad


def _mean_q(diff, nonzero, bad, q):
    """c_q(d) for every window row: mean(|diff|^q) over the surviving
    (non-zero, finite) diffs of one lag's `_lag_diff` output. NaN on a row
    with no surviving diff, or with any non-finite one."""
    count = nonzero.sum(axis=1)
    summed = np.where(nonzero, np.abs(diff) ** q, 0.0).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean_q = summed / count
    valid = (count > 0) & ~bad.any(axis=1) & np.isfinite(mean_q)
    return np.where(valid, mean_q, np.nan)


def _c_q(windows, d, q):
    """c_q(d) for every window row, at lag `d` and moment order `q`. A thin
    wrapper over `_lag_diff` + `_mean_q` for a single (d, q) cell -- used
    directly by the Gate A hand fixture in tests/test_mfhurst_dh_100.py.
    `mfhurst_dh_100` below calls `_lag_diff` once per lag and `_mean_q` twice
    (once per q) rather than this wrapper, so the log/ratio is computed once
    per lag, not once per (lag, q) cell."""
    diff, nonzero, bad = _lag_diff(windows, d)
    return _mean_q(diff, nonzero, bad, q)


def mfhurst_dh_100(close, length=None, offset=None, **kwargs):
    """Indicator: multifractal width of generalised Hurst exponents (MFHURST_DH)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 100
    close = verify_series(close, length + 1)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not a finite, normal, positive float (NaN, inf, zero,
    # negative, or subnormal such as 1e-310) is bad data: it has no price
    # ratio to take a logarithm of, so it is missing.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)

    width = length + 1  # closes per window: x_0 .. x_length
    n = c.size
    out = np.full(n, np.nan)
    if n >= width:
        windows = sliding_window_view(c, width)  # (rows, width)
        rows = windows.shape[0]
        log_c_low = np.empty((rows, len(LAGS)))
        log_c_high = np.empty((rows, len(LAGS)))
        for j, d in enumerate(LAGS):
            diff, nonzero, bad = _lag_diff(windows, d)
            c_low = _mean_q(diff, nonzero, bad, Q_LOW)
            c_high = _mean_q(diff, nonzero, bad, Q_HIGH)
            with np.errstate(invalid="ignore", divide="ignore"):
                log_c_low[:, j] = np.log(c_low)
                log_c_high[:, j] = np.log(c_high)

        h_low = _ols_slope(log_c_low) / Q_LOW
        h_high = _ols_slope(log_c_high) / Q_HIGH
        out[width - 1:] = h_low - h_high

    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = f"MFHURST_DH_{length}"
    result.category = "statistics"

    return result


mfhurst_dh_100.__doc__ = \
"""Multifractal width of generalised Hurst exponents (MFHURST_DH)

How differently small and large log-close moves scale with the horizon,
over a trailing window of `length` returns. For each lag d in a fixed grid
and each moment order q, take the absolute lag-d differences of the log
close inside the window, drop the exact-zero ones, and average the
survivors raised to the q-th power:

    x          = log(close)
    diff(t, d) = x[t + d] - x[t],  t = 0 .. length - d   (within the window)
    c_q(d)     = mean(|diff(t, d)|^q over t, excluding diff(t, d) == 0)

Fit a line by ordinary least squares to ln(c_q(d)) against ln(d) over the
grid; its slope divided by q is the generalised Hurst exponent H(q)
(Barabasi & Vicsek 1991's moment-scaling relation c_q(d) ~ d^(q H(q)),
applied to markets by Di Matteo, Aste & Dacorogna 2003). The column is the
spread between two orders:

    MFHURST_DH_100 = H(1) - H(3)

0 for a monofractal series, where every moment scales with the same
exponent; positive when large moves (q = 3, which weights big |diff| more)
scale differently from small ones (q = 1) -- the signature of
multifractality. `LEAN_HURST_100_20` in this package is the q = 2 level of
the same family (a single Hurst exponent, different lag grid and fit); this
column is a DIFFERENCE of moment orders of a related but distinct family,
so the q = 2 level cancels out of it by construction. That construction
argument says nothing about empirical redundancy on its own, so it is
checked: Spearman rho against `LEAN_HURST_100_20` on three synthetic
1,500-bar frames (docs/MfhurstDh100Measured.md) is 0.2897 (iid normal),
-0.2933 (student-t(3)) and -0.2842 (AR(1) latent-vol) -- all well under the
0.90 Gate E STRUCK band and even opposite in sign between frames, so the
two columns are not redundant on the frames measured here. That is three
synthetic frames, not Gate E's real-data sweep, which is the authoritative
check.

⚠ **The LEVEL is biased positive on a 100-bar window, and 0 is not its
median.** Measured on 200 independent 250-bar iid-normal-return paths
(docs/MfhurstDh100Measured.md carries every number): 30,000 fired values
(150 per path), median 0.0193, mean 0.0170, sd 0.0335, positive on 71.28%
of bars -- not the 50% a statistic that is truly centred at 0 would give on
a process with no multifractality at all. Do not read 0 as the monofractal
line on a 100-bar window; read the ORDERING against other regimes instead.
The ordering does move in the expected direction: over 50 paths apiece, the
median is 0.1023 under student-t(3) iid returns (heavy tails) and 0.0937
under an AR(1) latent-volatility process (volatility clustering), both
well above the iid-normal median of 0.0193.

Source kind: math (Barabasi & Vicsek 1991; Di Matteo, Aste & Dacorogna
2003; nolds `mfhurst_b`, whose source cites both). nolds is NOT installed
in this worktree and web access is unavailable, so Gate A is the weakest of
the four source kinds per docs/ImplementingAnIndicator.md: a fixture
computed BY HAND from the formula the issue states, not a diff against the
library's own code. `tests/test_mfhurst_dh_100.py` carries a hand-worked
18-close, one-lag example (every lag-1 diff recomputed from the formula
with `math.log`) and an
independent plain-Python/`math` re-derivation of the full 7-lag, two-q
pipeline on a longer synthetic window, checked to float tolerance against
the vectorised module.

Lags D = {LAGS} -- nolds' `logarithmic_n(1, max(20, 0.02*len), 1.5)` for a
series of about 100-101 points, fixed as a constant (the issue's choice)
rather than recomputed from `length`: start at 1, repeatedly multiply by
1.5, floor to an int, drop repeats. Spelled out here because this module
does not call nolds to derive it.

Diffs are written as ONE logarithm of a price RATIO, `log(x[t+d] / x[t])`,
not as a difference of two separately-computed logarithms -- the same
device `lean_hurst_100` and `ts_kurt_60` use, and for the same reason: a
close rescaled by a power of two cancels EXACTLY out of the ratio before
`log` ever runs (IEEE division is correctly rounded, so `(k*a)/(k*b)` and
`a/b` round to the identical double whenever `k` is an exact binary
scale), where subtracting two independently-rounded logarithms would only
cancel to rounding.

Causal: bar T's value reads closes T - length .. T (`length + 1` = `width`
closes), never a close after T. `tests/test_mfhurst_dh_100.py`'s
`_reach`/`_mutant` pair (CLAUDE.md Gate B) perturbs only bars at or after a
cut and shows the real module moves 0 bars before the cut while a mutant
that reads its result one bar ahead moves at least 1.

Scale-free: every lag's diff is a log price RATIO, so the column is
bit-identical under a close x8/x64 rescale and within `rtol=1e-9` under
x10/x3.7 (`tests/test_mfhurst_dh_100.py::test_scale_free`). NaN until
`length + 1` closes exist; on any window holding a close that is NaN,
infinite, zero, negative or subnormal (the bad-data convention this fork's
other statistics ports share); and, per lag, when every diff at that lag
is dropped as exactly zero -- which (by construction) makes `c_q(d)` and so
`ln(c_q(d))` undefined, which blanks that bar's slope and so the whole
column at that bar, matching the issue's own NaN rule.

Companions (the issue's own ask, not Gate E): Spearman rho against this
package's `TS_KURT_60` (excess kurtosis of returns) and `ARCHLM_100` (ARCH
LM statistic), on three synthetic 1,500-bar frames
(docs/MfhurstDh100Measured.md, "rho against companions"; NOT the 89-frame
real-data Gate E sweep, which the launcher runs separately): iid normal
0.2355 / 0.0764, student-t(3) 0.6428 / -0.4962, AR(1) latent-vol 0.5379 /
-0.1846. Positively associated with kurtosis on every frame tried and most
strongly so where returns are fat-tailed -- unsurprising, since both are
functions of how unevenly sized the window's moves are -- but far from
redundant (0.24 to 0.64, not >= 0.90) on any of the three.

Calculation:
    Default Inputs:
        length=100
    D       = {LAGS}
    x       = log(close)
    for each d in D, each q in (1, 3):
        diffs  = log(close[t+d] / close[t]) for t = 0 .. length - d
                 (within the window; exact-zero diffs dropped)
        c_q(d) = mean(|diffs|^q)
    s_q     = OLS slope of ln(c_q(d)) on ln(d), over the 7 lags
    H(q)    = s_q / q
    MFHURST_DH_100 = H(1) - H(3)

Args:
    close (pd.Series): Series of 'close's
    length (int): Returns per window, so `length + 1` closes. At least
        {MIN_LENGTH} -- the largest lag needs one pair with both ends
        inside the window -- and a smaller or missing value falls back to
        the default. The lag grid D is NOT recomputed from `length`: it is
        the issue's own fixed constant, derived for a ~100-point series.
        Default: 100
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: MFHURST_DH_{{length}}, dimensionless, 0 for a monofractal
        series, positive when large log-close moves scale differently from
        small ones
""".format(LAGS=LAGS, MIN_LENGTH=MIN_LENGTH)
