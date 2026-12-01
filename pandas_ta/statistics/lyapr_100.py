# -*- coding: utf-8 -*-
"""LYAPR_100 -- issue #449 (LYAPR-100).

Source: M. T. Rosenstein, J. J. Collins, C. J. De Luca, "A practical method
for calculating largest Lyapunov exponents from small data sets", Physica D
65(1-2):117-134 (1993). Cited by nolds' `lyap_r` (MIT) as its own source, but
this column is NOT a call to that library -- the issue's own words: nolds'
defaults are adaptive (lag from the window's autocorrelation, Theiler window
from its mean frequency) and its fit is a random RANSAC line, so a straight
call to it would be neither fixed-parameter nor deterministic. This module
reimplements the paper's method with every parameter fixed by the issue
(`emb_dim=4`, `lag=1`, `min_tsep=5`, `trajectory_len=10`) and an ordinary
least squares fit, never importing or calling `nolds`.

GATE A -- source kind "math" (docs/ImplementingAnIndicator.md's weakest of
the four oracle kinds: no Pine line, no TA-Lib C function, no pinned library
call). The oracle is a hand-written, unvectorized, nested-loop transcription
of the formula below, kept in `tests/test_lyapr_100.py` and never imported by
this module; agreement between the two is this port's Gate A evidence.

FORMULA (the issue's own words, restated):
    r_t      = ln(close_t / close_(t-1))                        (log return)
    w        = [r_(T-length+1) .. r_T]                           (length returns)
    y_i      = [w_i, w_(i+1), ..., w_(i+EMB_DIM-1)]   i = 0 .. m-1, m = length - LEGS
    D(i, j)  = || y_i - y_j ||  (Euclidean)
    j(i)     = argmin_{j in 0..starts-1, |i-j| > MIN_TSEP} D(i, j)   i = 0 .. starts-1
    d(k)     = mean over i of ln D(i+k, j(i)+k), k = 0 .. TRAJ_LEN-1,
               skipping any (i, k) whose distance is exactly 0; a k with
               no surviving pair is dropped entirely
    LYAPR    = OLS slope of d(k) on k, over the k's kept (tau=1, no fit
               offset -- a plain two-parameter least-squares line over the
               actual k values retained, never renumbered)

`starts = m - TRAJ_LEN + 1` is the count of start vectors whose trajectory of
`TRAJ_LEN` points stays inside the `m` embedded vectors -- 88 at the default
`length=100` (`m=97`, `TRAJ_LEN=10`), matching the issue's own "the 88 start
vectors i = 0 .. M - K = 87" (an inclusive range of 0..87 is 88 values).

CAUSAL: bar T's window is closes [T-length .. T] (length+1 of them) and
returns [T-length+1 .. T]; nothing at or after T+1 is read.
Scale-free: every input is a log price RATIO. `ln((k*a)/(k*b)) = ln(a/b)`
exactly for an exactly-representable `k` (a x2**n rescale), so the column is
bit-identical under a x8/x64 price rescale; a non-power-of-two rescale (x10,
x3.7) perturbs each return in its last bit, carried through the Euclidean
distances and the OLS slope -- a tolerance, not a bit equality.
NaN until `length + 1` closes exist (bar `length` is the first with a
value), on a window holding a non-finite/non-positive/subnormal close (no
return defined), and on a window where fewer than 2 of the 10 `d(k)` survive
the all-zero-distance drop.

Cost: per bar, the full distance matrix is `m * m * EMB_DIM` subtractions and
squares, ~37,636 at the default -- the issue's own "about 38k flops, a 97 x
97 distance matrix". Bars are processed in chunks of `CHUNK_BARS` so the
`(chunk, m, m, EMB_DIM)` difference array stays a bounded tens of MB rather
than growing with the whole input.
"""
import warnings

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# Fixed by the issue, not parameters: "This issue fixes emb_dim = 4 ... lag =
# 1, min_tsep = 5, trajectory_len = 10 ... Nothing here tests predictive
# value." Only `length` varies and only `length` is in the column name --
# the same treatment this fork's `ts_perment_20` gives its own fixed
# DIMENSION/TAU.
EMB_DIM = 4
LAG = 1
MIN_TSEP = 5
TRAJ_LEN = 10                        # K
LEGS = (EMB_DIM - 1) * LAG           # 3: closes between an embedding's first and last leg
EXTRA_CLOSES = 1                     # `length` RETURNS need `length + 1` closes
# The issue's own floor, from nolds' minimum-data-length helper:
# (m-1)*lag + 1 + 2*min_tsep + K - 1.
MIN_LENGTH = LEGS + 1 + 2 * MIN_TSEP + TRAJ_LEN - 1   # 23

# Bounds the (chunk, m, m, EMB_DIM) difference array's memory: at the default
# m = 97 a chunk of 256 bars is a ~73 MB float64 array, not one sized to the
# whole input.
CHUNK_BARS = 256


def lyapr_100(close, length=None, offset=None, **kwargs):
    """Indicator: Rosenstein largest Lyapunov exponent of log returns (LYAPR)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 100
    close = verify_series(close, length + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    m = length - LEGS                  # embedded vectors per window (97 at the default)
    starts = m - TRAJ_LEN + 1          # start vectors i = 0 .. m - TRAJ_LEN (88 at the default)

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not a finite, normal, positive float (NaN, inf, zero,
    # negative, or subnormal such as 1e-310) is bad data: it has no return to
    # take, so it is missing.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)

    r = np.full(c.size, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        r[1:] = np.log(c[1:] / c[:-1])
    r = np.where(np.isfinite(r), r, np.nan)

    # (n - length + 1, length) causal windows of returns, oldest first. The
    # window ending at bar T holds r[T-length+1 .. T], so it reads closes
    # T - length .. T.
    windows = sliding_window_view(r, length)
    n_windows = windows.shape[0]

    out = np.full(c.size, np.nan)

    # The Theiler window: start i excludes j whenever |i - j| <= min_tsep.
    # Fixed for the whole series -- it depends only on `starts`, which
    # depends only on `length`, never on the window's own values.
    idx = np.arange(starts)
    theiler = np.abs(idx[:, None] - idx[None, :]) <= MIN_TSEP
    # A start whose exclusion zone covers every candidate has no real
    # neighbour; `argmin` over an all-+inf row would otherwise silently
    # return index 0. Only reachable below MIN_LENGTH's own margin -- never
    # at the default, where starts=88 >> 2*MIN_TSEP+1=11.
    no_neighbour = theiler.all(axis=1)
    k_arr = np.arange(TRAJ_LEN, dtype=float)

    for lo in range(0, n_windows, CHUNK_BARS):
        hi = min(lo + CHUNK_BARS, n_windows)
        w = windows[lo:hi]                                   # (b, length)
        bad = np.isnan(w).any(axis=1)
        safe = np.where(bad[:, None], 0.0, w)

        # Embedding: y_i = [w_i .. w_(i+EMB_DIM-1)] -- a second sliding
        # window, over the return axis this time (emb_dim=4, lag=1).
        emb = sliding_window_view(safe, EMB_DIM, axis=1)      # (b, m, EMB_DIM)
        diff = emb[:, :, None, :] - emb[:, None, :, :]        # (b, m, m, EMB_DIM)
        dist = np.sqrt(np.sum(diff * diff, axis=-1))          # (b, m, m) Euclidean

        sub = dist[:, :starts, :starts]
        masked = np.where(theiler, np.inf, sub)
        j_idx = masked.argmin(axis=-1)                         # (b, starts)

        b = hi - lo
        batch_idx = np.arange(b)[:, None]
        i_idx = idx[None, :]

        d_means = np.full((b, TRAJ_LEN), np.nan)
        for k in range(TRAJ_LEN):
            rows = i_idx + k
            cols = j_idx + k
            dk = dist[batch_idx, rows, cols]                   # (b, starts)
            # ln D(i+k, j(i)+k), skipping pairs whose distance is exactly 0
            # (treated as missing, never as log(0)) and starts with no
            # surviving neighbour at all.
            with np.errstate(divide="ignore", invalid="ignore"):
                ln_dk = np.log(np.where((dk > 0) & ~no_neighbour[None, :], dk, np.nan))
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", category=RuntimeWarning)
                d_means[:, k] = np.nanmean(ln_dk, axis=1)

        # OLS slope of d(k) on k, over the k's this window kept (at least 2
        # of them; tau=1, no fit offset -- a plain least-squares line over
        # the actual k values retained, never renumbered to 0 .. count-1).
        valid = ~np.isnan(d_means)
        n_valid = valid.sum(axis=1)
        k_b = np.broadcast_to(k_arr, d_means.shape)
        safe_n = np.where(n_valid >= 2, n_valid, 1)
        kbar = np.where(valid, k_b, 0.0).sum(axis=1) / safe_n
        dbar = np.where(valid, d_means, 0.0).sum(axis=1) / safe_n
        kc = np.where(valid, k_b - kbar[:, None], 0.0)
        dc = np.where(valid, d_means - dbar[:, None], 0.0)
        num = (kc * dc).sum(axis=1)
        den = (kc * kc).sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            slope = num / den
        slope = np.where((n_valid >= 2) & (den > 0), slope, np.nan)

        out[lo + length - 1: hi + length - 1] = np.where(bad, np.nan, slope)

    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = f"LYAPR_{length}"
    result.category = "statistics"

    return result


lyapr_100.__doc__ = \
"""Rosenstein largest Lyapunov exponent of log returns (LYAPR)

The average exponential rate at which nearby delay-embedded return patterns
diverge over the next `trajectory_len - 1` bars, estimated over a trailing
window of `length` log returns: positive means diverging (chaotic /
unstable), negative means converging (damped / stable), zero is the
boundary. Dimensionless and scale-free (a rate per bar in log-return space),
unbounded in either direction.

Source: M. T. Rosenstein, J. J. Collins, C. J. De Luca, "A practical method
for calculating largest Lyapunov exponents from small data sets", Physica D
65(1-2):117-134 (1993), as `lyap_r` in the nolds library (MIT) cites it.
**This is not a call to nolds.** nolds' own defaults are adaptive (the lag
comes from the window's autocorrelation, the Theiler window from its mean
frequency) and its fit is a random RANSAC line -- neither fixed-parameter
nor deterministic -- so PandasTa issue #449 (LYAPR-100) fixes every one of
those: `emb_dim=4` (nolds default 10), `lag=1`, `min_tsep=5`,
`trajectory_len=10` (nolds default 20), and an ordinary least squares fit.
"Nothing here tests predictive value. Existence, not evidence" -- the
issue's own words.

Method, for a window of `length` returns `w = [r_(T-length+1) .. r_T]`:
1. Embed: `y_i = [w_i, w_(i+1), w_(i+2), w_(i+3)]`, `m = length - 3` vectors.
2. For each of the `starts = m - 9` start vectors `i`, find its nearest
   neighbour `j(i)` among the same `starts` vectors by Euclidean distance,
   excluding every `j` with `|i - j| <= 5` (the Theiler window, which keeps
   the neighbour from being a point on the SAME trajectory rather than a
   genuinely nearby state).
3. For `k = 0 .. 9`, `d(k)` is the mean of `ln D(i+k, j(i)+k)` over the
   `starts` pairs, skipping any pair whose distance is exactly 0; if every
   pair at a given `k` is zero, that `d(k)` is dropped rather than kept at
   `ln(0) = -inf`.
4. The column is the ordinary-least-squares slope of the kept `d(k)` against
   their own `k` values (never renumbered).

⚠ **This is an EXISTENCE column, not a validated trading signal.** The issue
is explicit: "Nothing here tests predictive value." No backtest, no
out-of-sample check and no comparison against a known-chaotic or
known-stable reference series was run before shipping -- only that the
formula computes, is causal, is scale-free and fires on real data. Treat a
positive or negative reading as "the fitted slope came out that way on this
window", not as a calibrated measurement of chaos.

⚠ **It needs a genuinely nearby neighbour, and 100 returns may not supply
one.** Rosenstein's method is built for low-dimensional deterministic
systems with thousands of points; 97 embedded vectors in 4 dimensions is a
thin sample, so `j(i)` can be the "least far" point among a sparse cloud
rather than a point actually on a nearby trajectory. The column is shipped
as specified by the issue regardless -- the fixed parameters are the issue's
choice, not a tuned optimum -- and `docs/Lyapr100Measured.md` reports what
that produces on real data, not a claim that the 100-bar / 4-dim / 10-step
choice is the "right" scale for the phenomenon.

Causal: bar T's window is closes `T-length .. T` (`length+1` of them);
nothing at or after `T+1` is read.
Scale-free: every input is a log price ratio. A x2**n price rescale is
BIT-IDENTICAL (the ratio inside each `ln` cancels exactly); a x10/x3.7
rescale perturbs each return in its last bit, so the column agrees only to a
tolerance, carried through the Euclidean distances and the OLS fit.
NaN until `length + 1` closes exist (first value at bar `length`), on a
window holding a close that is NaN, infinite, zero, negative or subnormal,
and on a window whose kept `d(k)` count is below 2 (every `d(k)` dropped to
the all-zero-distance rule, or all but one).

Calculation:
    Default Inputs:
        length=100  (emb_dim=4, lag=1, min_tsep=5, trajectory_len=10, all fixed)
    r[t]     = ln(close[t] / close[t-1])
    w        = r[T-length+1 .. T]
    y_i      = [w_i, w_(i+1), w_(i+2), w_(i+3)],         i = 0 .. length-4
    j(i)     = argmin_{|i-j|>5} || y_i - y_j ||,          i = 0 .. length-13
    d(k)     = mean_i ln || y_(i+k) - y_(j(i)+k) ||,      k = 0 .. 9
               (skip pairs at distance exactly 0; drop k if all are 0)
    LYAPR    = OLS slope of d(k) on k, over the k's kept

Args:
    close (pd.Series): Series of 'close's
    length (int): Returns per window, so `length + 1` closes. At least
        `MIN_LENGTH` = 23 (the issue's own floor: `(emb_dim-1)*lag + 1 +
        2*min_tsep + trajectory_len - 1`); a smaller or missing value falls
        back to the default. Default: 100
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: LYAPR_{length}, a rate per bar, unbounded, signed
"""
