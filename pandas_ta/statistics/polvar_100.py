# -*- coding: utf-8 -*-
"""POLVAR_100_LO / POLVAR_100_HI -- issue #503. Wessel, Ziehmann, Kurths, Meyerfeldt, Schirdewan
and Voss, "Short-term forecasting of life-threatening cardiac arrhythmias based on symbolic
dynamics and finite-time growth rates", Physical Review E 61(1): 733-739 (2000), DOI
10.1103/PhysRevE.61.733 (metadata confirmed in Crossref) -- the probability of a run of
consecutive low-variability steps in a binarised series of absolute differences of heartbeat
intervals ("POLVAR"). Cited to this paper by the description of the MATLAB operation `MD_PolVar`
of the hctsa library (GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc. Interface 10(83):
20130048), which hedges that this "may be" the first mention; read for its description only, no
hctsa code used:

    POLVAR_s = (number of non-overlapping runs of D steps all coded s) / N,  s in {0, 1}
    step coded 1 if |r_t| >= d * sd(r)

hctsa counts runs of zeros and of ones in one scan; here they are two separate columns, each a
single-symbol measure (issue's own choice).

    x_i    = ln(close_i), the last W = 100 closes
    r_t    = x_t - x_(t-1), t = 1 .. N = 99, oldest to newest
    sigma  = sample sd (ddof=1) of the 99 signed steps r_t
    c_t    = 1 if |r_t| >= d * sigma else 0, d = 1.0
    scan for symbol s, anchored at the oldest step (i = 1 is one-indexed in the issue's own
    pseudocode; 0-indexed below): i = 0; while i <= N-D: if c_i .. c_(i+D-1) all equal s, count
    one match and set i = i + D; else i = i + 1.
    POLVAR_s = matches / N

Departures from hctsa's description, each the issue-writer's choice: the series is log close, so
steps are absolute log returns (hctsa reads raw millisecond RR-interval differences); the
threshold is d = 1.0 times the window sd of the returns (hctsa/the paper use a fixed millisecond
threshold); run length D = 4, not the classical 6 ("the classical 6 gives few matches in 99
steps"); the greedy non-overlapping scan from the oldest step, as hctsa's description states;
POLVAR_s as a share of N rather than hctsa's un-normalised run count (hctsa already divides by N
too, matching the issue's `POLVAR_s = matches / N`).
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import DataFrame

from pandas_ta.utils import get_offset, verify_series

W = 100      # window, in closes
N = W - 1    # steps per window
D = 4        # run length
THRESH_D = 1.0  # threshold multiplier on the window's own step sd

#: Window cells evaluated per chunk, bounding peak memory -- the device `otsu_60` and
#: `level_shift_size` already use, applied here to the (n_windows, W) sliding view of closes.
CHUNK_CELLS = 1 << 18


def _greedy_counts(run_start):
    """Count of non-overlapping matches per row, from a (rows, N-D+1) boolean "a run of D equal
    symbols starts here" matrix. Equivalent to the issue's own position-by-position greedy scan
    (i += D on a match, i += 1 otherwise) restricted to its own True positions: between two
    candidate starts the real scan only ever increments i by 1 without ever matching, so it is
    always the first True position at or after the current pointer that gets taken next -- the
    loop below walks only those True positions (`np.flatnonzero`), at most N/D = 24 of which can
    ever be counted, per the issue's own cost note."""
    out = np.zeros(run_start.shape[0], dtype=np.int64)
    for row_idx in range(run_start.shape[0]):
        next_allowed = 0
        count = 0
        for pos in np.flatnonzero(run_start[row_idx]):
            if pos >= next_allowed:
                count += 1
                next_allowed = pos + D
        out[row_idx] = count
    return out


def polvar_100(close, offset=None, **kwargs):
    """Indicator: share of 4-step runs of calm or large log-return moves in the last 99 steps (POLVAR)"""
    # Validate Arguments
    close = verify_series(close, W)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    bad = ~(np.isfinite(c) & (c > 0.0))
    c_safe = np.where(bad, np.nan, c)

    n = len(c_safe)
    lo = np.full(n, np.nan)
    hi = np.full(n, np.nan)
    n_windows = n - W + 1

    if n_windows > 0:
        step = max(1, CHUNK_CELLS // W)
        for start in range(0, n_windows, step):
            end = min(start + step, n_windows)
            # raw[k] = close[start+k : start+k+W], the window ending at close index
            # start + k + W - 1. Logging the ratio to the window's OWN first close (not a shared
            # global log(close)) is the `mpdisc_250` / `otsu_60` device: under a power-of-two
            # price rescale, the numerator and the window's own first close scale by the same
            # exactly-representable factor, so the ratio -- and every diff/sd built from it --
            # comes back bit-identical, not merely invariant in real-number arithmetic. Diffing
            # cancels any additive shift exactly either way, so this is the same `r_t = x_t -
            # x_(t-1)` the docstring formula describes.
            raw = sliding_window_view(c_safe, W)[start:end]  # (chunk, W)
            with np.errstate(divide="ignore", invalid="ignore"):
                rel = np.log(raw / raw[:, :1])
            r = np.diff(rel, axis=1)  # (chunk, N); NaN propagates from any bad close in the window

            sigma = r.std(axis=1, ddof=1)
            valid = np.isfinite(sigma) & (sigma > 0.0)
            thresh = THRESH_D * sigma
            with np.errstate(invalid="ignore"):
                code = np.abs(r) >= thresh[:, None]  # bool (chunk, N); comparisons against a NaN
                                                      # threshold are False, harmless since such
                                                      # rows are discarded via `valid` below

            code_windows = sliding_window_view(code, D, axis=1)  # (chunk, N-D+1, D)
            run_sum = code_windows.sum(axis=2)
            run_lo = run_sum == 0  # a run of D steps all coded 0 (calm)
            run_hi = run_sum == D  # a run of D steps all coded 1 (large)

            cnt_lo = _greedy_counts(run_lo)
            cnt_hi = _greedy_counts(run_hi)

            abs_idx = (W - 1) + start + np.arange(end - start)
            lo[abs_idx] = np.where(valid, cnt_lo / N, np.nan)
            hi[abs_idx] = np.where(valid, cnt_hi / N, np.nan)

    df = DataFrame({
        "POLVAR_100_LO": lo,
        "POLVAR_100_HI": hi,
    }, index=close.index)

    # Offset
    if offset != 0:
        df = df.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    df.name = "POLVAR_100"
    df.category = "statistics"

    return df


polvar_100.__doc__ = \
"""Share of 4-step runs of calm or large moves in the last 99 steps (POLVAR)

The probability of a run of D=4 consecutive "calm" steps (POLVAR_100_LO) or D=4 consecutive
"large" steps (POLVAR_100_HI) in the last 99 absolute-log-return steps of a 100-close window,
coded against the window's own step size.

Source: Wessel, Ziehmann, Kurths, Meyerfeldt, Schirdewan and Voss (2000), "Short-term forecasting
of life-threatening cardiac arrhythmias based on symbolic dynamics and finite-time growth rates",
Physical Review E 61(1): 733-739 (DOI 10.1103/PhysRevE.61.733). The measure is cited to this paper
by the description of hctsa's `MD_PolVar` (GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc.
Interface 10(83): 20130048), which hedges that this "may be" the first mention; read for its
description only, no hctsa code used (issue #503).

    x_i   = ln(close_i), the last 100 closes
    r_t   = x_t - x_(t-1), t = 1 .. 99, oldest to newest
    sigma = sample sd (ddof=1) of the 99 steps r_t
    c_t   = 1 if |r_t| >= 1.0 * sigma else 0
    scan from the oldest step, greedy and non-overlapping: i = 1; while i <= 96: if c_i..c_(i+3)
        all equal s, count a match and set i = i + 4; else i = i + 1.
    POLVAR_100_LO = (matches, s=0) / 99
    POLVAR_100_HI = (matches, s=1) / 99

Departures from hctsa's description, each the issue-writer's choice: steps are absolute LOG
returns on close, not raw millisecond RR-interval differences; the threshold is the window's own
step sd (hctsa/the source paper use a fixed millisecond threshold); run length D = 4, not the
classical 6 ("the classical 6 gives few matches in 99 steps"); hctsa counts both symbols in one
scan, here each is its own column. The scan can change by one match when the window slides one
bar (it is anchored at the oldest step of each window, not globally) -- accepted, per the issue;
an overlapping count is not proposed.

Causal: bar T reads only closes T - 99 .. T, via a trailing `sliding_window_view`.

Scale-free: every step is `r_t = ln(close_t / anchor) - ln(close_(t-1) / anchor)`, `anchor` the
window's own first close -- the `mpdisc_250` / `otsu_60` device. Diffing cancels any additive
shift of the logs exactly in real arithmetic; the ratio-before-log form additionally makes each
log itself bit-identical under a power-of-two price rescale (`(f*c)/(f*anchor)` cancels the
rescale exactly before `log` runs), so the coded steps -- and both columns -- are bit-identical
too. Both columns are dimensionless proportions in [0, 1/D] = [0, 0.25] regardless of price scale.

NaN until 100 closes exist; NaN when any close in the 100-close window is not finite or not
positive (no logarithm); NaN when the window's 99 steps have sd == 0 (every log close in the
window identical, so no step can ever qualify as "large" and the threshold for "calm" is
degenerate too) -- the issue's own rule, no epsilon floor.

Cost: O(W) per bar. The per-window step array and threshold comparison are built with
`numpy.lib.stride_tricks.sliding_window_view`, processed in fixed-size chunks to bound memory (the
device `otsu_60` / `level_shift_size` already use); the greedy non-overlapping scan is resolved
with a loop over each window's own run-start candidates only, not every one of the 96 positions
(see `_greedy_counts`), bounded by the issue's own N/D = 24 matches per window at D = 4.

Calculation:
    Fixed: W = 100 (closes), N = 99 (steps), D = 4 (run length), d = 1.0 (threshold multiplier)
    x[t]   = ln(close[t])
    r[t]   = x[t] - x[t-1], t = T-98 .. T   (99 steps of the window ending at T)
    sigma  = STDEV(r, ddof=1)
    c[t]   = 1 if abs(r[t]) >= d * sigma else 0
    POLVAR_100_LO[T] = (non-overlapping runs of 4 steps all coded 0, scanned oldest-first) / 99
    POLVAR_100_HI[T] = (non-overlapping runs of 4 steps all coded 1, scanned oldest-first) / 99

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.DataFrame: POLVAR_100_LO, POLVAR_100_HI -- proportions in [0, 0.25], scale-free
"""
