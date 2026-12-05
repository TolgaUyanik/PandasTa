# -*- coding: utf-8 -*-
"""ATTEN_100 -- issue #490 (ATTEN-100). Source: Yang, Choudhary, Rahardja &
Franti, "Classification of Interbeat Interval Time-Series Using Attention
Entropy", IEEE Transactions on Affective Computing 14(1): 321-330 (2023)
(metadata confirmed in Crossref), as read in NeuroKit2's `entropy_attention`
(MIT), which states its own code follows the EntropyHub library. Neither
library is installed in this worktree (`setup.py` names neither, not even as
a dev extra) and web access is unavailable, so this module is built from the
formula in the issue body directly, per Gate A's own instruction, not from
either library's source or from any screen prototype.

Departures from the issue's wording, all the issue-writer's choice: input is
a fixed window of 100 log closes; no free parameter beyond the window length
itself; a window whose spacing set is empty is NaN.

GATE A -- source kind "math": no Pine line, no TA-Lib C function, no pinned
library call to read. `tests/test_atten_100.py` checks this module against
an independent, module-free Python loop written directly from the formula
below (the unconditional CI oracle) and, where it is installed,
`scipy.signal.find_peaks` as a second, flat-top-aware oracle for the extrema
themselves (`scipy` is a dev-only dependency of this fork and is never
imported by this module).

FORMULA (the issue's own words, restated):
    y_t       = ln(close_t),  t = 1 .. length               (log close)
    maxima    = {t in 2..length-1 : y_(t-1) < y_t > y_(t+1)}, a flat top
                (a run of equal consecutive y between two strictly lower
                neighbours) counted once, at its middle index -- the lower
                middle for an even-length run, scipy `find_peaks`' own rule
    minima    = the same rule applied to -y
    MM        = gaps between consecutive maxima
    NN        = gaps between consecutive minima
    MN        = for each maximum, the gap to the next minimum after it
                (a maximum with no later minimum is skipped)
    NM        = for each minimum, the gap to the next maximum after it
                (a minimum with no later maximum is skipped)
    p(g)      = share of each integer gap length g, within one spacing set
    H(set)    = -SUM_g p(g) * ln(p(g))
    ATTEN     = mean(H(MM), H(NN), H(MN), H(NM))

CAUSAL: bar T's window is closes T-length+1 .. T; an extremum is decided
only by closes already inside that window, so nothing at or after T+1 is
read.
Scale-free: every input is `ln(close)`, and only comparisons between log
closes are read, so a price rescale that does not disturb their ORDER
leaves the column unchanged. A power-of-two rescale (x8, x64) is an exact
float multiply -- it provably cannot reorder or tie two distinct closes --
so the column is bit-identical there. An arbitrary rescale (x10, x3.7)
multiplies and takes a log of its own, each step with its own rounding;
that is NOT provably order-preserving for every possible pair of closes,
only measured to be so (bit-identical) on the walks checked here -- see
docs/AttenMeasured.md, Gate D.
NaN until `length` closes exist, and NaN whenever any of the four spacing
sets is empty: fewer than 2 maxima, fewer than 2 minima, no maximum followed
by a later minimum, or no minimum followed by a later maximum.

Cost: O(length) per bar. Extrema are found by comparing shifted copies of
each window (a forward and a reverse running-max over an equality mask locate
every flat run's start and end at once; no per-window loop); the spacing
gaps are found the same way (a one-column shift of a "nearest following
extremum" array); and all four gap histograms for every window in a chunk
are built with a SINGLE `np.bincount` call each, by folding the window index
into the bin index, rather than one `bincount` call per window. Windows are
evaluated in chunks so peak memory does not grow with n * length (the same
device as `adnorm_100.py`).
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

MIN_LENGTH = 3            # smallest window with an interior position at all
                          # (position 1 needs a close on each side, 0 and 2)
CHUNK_CELLS = 1 << 14     # window cells per evaluation chunk; smaller than
                          # adnorm_100.py's 1 << 16 because this module keeps
                          # several same-shaped (chunk, length) arrays alive
                          # at once (run bounds, two "next extremum" arrays,
                          # four gap arrays) rather than one


def _run_bounds(w):
    """For every column of every row of `w` (shape (rows, L)), the first and
    last column of the maximal run of equal consecutive values it belongs
    to -- found by a forward running max (the start) and the same on the
    row reversed (the end), i.e. by comparing `w` against itself shifted one
    column, never by a per-row or per-column Python loop."""
    rows, L = w.shape
    col = np.broadcast_to(np.arange(L), w.shape)

    change = np.empty(w.shape, dtype=bool)
    change[:, 0] = True
    change[:, 1:] = w[:, 1:] != w[:, :-1]
    start = np.where(change, col, -1)
    np.maximum.accumulate(start, axis=1, out=start)

    wr = w[:, ::-1]
    change_r = np.empty(w.shape, dtype=bool)
    change_r[:, 0] = True
    change_r[:, 1:] = wr[:, 1:] != wr[:, :-1]
    start_r = np.where(change_r, col, -1)
    np.maximum.accumulate(start_r, axis=1, out=start_r)
    end = (L - 1 - start_r)[:, ::-1]

    return start, end


def _maxima_mask(w):
    """Interior local maxima of every row of `w`: a maximal run of equal
    values, strictly below neighbours on BOTH outer sides, counted once at
    its midpoint (the lower middle index for an even-length run) -- scipy
    `find_peaks`' own flat-top rule, re-derived here without calling it."""
    rows, L = w.shape
    col = np.broadcast_to(np.arange(L), w.shape)
    start, end = _run_bounds(w)
    mid = start + (end - start) // 2

    left = np.take_along_axis(w, np.clip(start - 1, 0, L - 1), axis=1)
    right = np.take_along_axis(w, np.clip(end + 1, 0, L - 1), axis=1)
    val = np.take_along_axis(w, start, axis=1)

    left_ok = (start > 0) & (left < val)
    right_ok = (end < L - 1) & (right < val)
    return (col == mid) & left_ok & right_ok


def _next_after(mask, L):
    """For every column `i` of every row of `mask`, the smallest column
    `j > i` with `mask[j]` True, or `L` (an unreachable sentinel) if none --
    a suffix minimum of the column index over a right-shifted copy of
    itself, not a per-column scan."""
    rows = mask.shape[0]
    col = np.broadcast_to(np.arange(L), mask.shape)
    cand = np.where(mask, col, L)
    suffix_min = np.minimum.accumulate(cand[:, ::-1], axis=1)[:, ::-1]
    nxt = np.empty_like(suffix_min)
    nxt[:, :-1] = suffix_min[:, 1:]
    nxt[:, -1] = L
    return nxt


def _gap_entropy(gap, valid, rows, nbins):
    """Shannon entropy (nats) of the distribution of integer gap lengths
    `gap[valid]` within each row, one histogram per row built with a SINGLE
    `np.bincount` call across the whole chunk (the row index folded into the
    bin index), not one `bincount` call per row. NaN for a row with no valid
    gap at all."""
    row = np.broadcast_to(np.arange(rows)[:, None], gap.shape)
    flat = (row[valid] * nbins + (gap[valid] - 1)).astype(np.int64)
    counts = np.bincount(flat, minlength=rows * nbins).reshape(rows, nbins)
    counts = counts.astype(np.float64)
    total = counts.sum(axis=1)
    safe_total = np.where(total > 0, total, 1.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = counts / safe_total[:, None]
        terms = np.where(p > 0, p * np.log(p), 0.0)
    h = -terms.sum(axis=1)
    return np.where(total > 0, h, np.nan)


def atten_100(close, length=None, offset=None, **kwargs):
    """Indicator: Attention Entropy of log-close extrema spacings (ATTEN)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 100
    close = verify_series(close, length)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not finite and positive has no log: it, and every
    # window touching it, is missing.
    c = np.where(np.isfinite(c) & (c > 0), c, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        y = np.log(c)

    n = c.size
    nbins = length - 1  # reachable gap lengths are 1 .. length - 1

    win = sliding_window_view(y, length)
    n_windows = win.shape[0]
    step = max(1, CHUNK_CELLS // length)

    values = np.full(n, np.nan)
    for start in range(0, n_windows, step):
        chunk = win[start:start + step]
        rows = chunk.shape[0]
        bad = np.isnan(chunk).any(axis=1)
        # NaN rows would otherwise poison `_run_bounds`'s equality test
        # (NaN != NaN is True, fracturing every run); a finite stand-in is
        # safe here because `bad` blanks those rows' output below.
        safe = np.where(bad[:, None], 0.0, chunk)

        is_max = _maxima_mask(safe)
        is_min = _maxima_mask(-safe)
        nxt_max = _next_after(is_max, length)
        nxt_min = _next_after(is_min, length)
        col = np.broadcast_to(np.arange(length), safe.shape)

        gap_mm = nxt_max - col
        gap_nn = nxt_min - col
        gap_mn = nxt_min - col
        gap_nm = nxt_max - col

        h_mm = _gap_entropy(gap_mm, is_max & (nxt_max < length), rows, nbins)
        h_nn = _gap_entropy(gap_nn, is_min & (nxt_min < length), rows, nbins)
        h_mn = _gap_entropy(gap_mn, is_max & (nxt_min < length), rows, nbins)
        h_nm = _gap_entropy(gap_nm, is_min & (nxt_max < length), rows, nbins)

        stacked = np.stack([h_mm, h_nn, h_mn, h_nm], axis=1)
        any_empty = np.isnan(stacked).any(axis=1)
        atten = np.where(bad | any_empty, np.nan, stacked.mean(axis=1))

        lo = length - 1 + start
        values[lo:lo + rows] = atten

    atten = Series(values, index=close.index)

    # Offset
    if offset != 0:
        atten = atten.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        atten.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    atten.name = f"ATTEN_{length}"
    atten.category = "statistics"

    return atten


atten_100.__doc__ = \
"""Attention Entropy of log-close extrema spacings (ATTEN)

How irregular the spacing between swing highs and swing lows is, over the
trailing `length` log closes: low when swings arrive at a few fixed
lengths, high when their lengths vary widely. Nats, at most `ln` of the
number of distinct spacing lengths actually used, dimensionless and
scale-free (it depends only on the ORDER of values, never their size).

Calculation:
    Default Inputs:
        length=100
    y_t    = LN(close_t), t = 1 .. length
    maxima = interior t with y_(t-1) < y_t > y_(t+1); a flat run between two
             strictly lower neighbours counts once, at its (lower) middle
    minima = the same rule on -y
    MM = gaps between consecutive maxima
    NN = gaps between consecutive minima
    MN = gap from each maximum to the next minimum after it (skip if none)
    NM = gap from each minimum to the next maximum after it (skip if none)
    H(set) = -SUM_g p(g) * LN(p(g)), p(g) = share of gap length g in `set`
    ATTEN = MEAN(H(MM), H(NN), H(MN), H(NM))

Source: Yang, J., Choudhary, G. I., Rahardja, S., & Franti, P.,
"Classification of Interbeat Interval Time-Series Using Attention Entropy",
IEEE Transactions on Affective Computing 14(1): 321-330 (2023); read via
NeuroKit2's `entropy_attention` (MIT), which states its own code follows the
EntropyHub library -- neither library is installed in this worktree, so this
module is built from the formula above, per Gate A's own instruction, and
not from either library's source. PandasTa issue #490.

Expect rank overlap with this fork's own `TFZEROCROSS_20` and
`TS_PEAKS_20_2`: the extrema this column reads are fixed by the same sign
sequence of returns those two columns read. See docs/AttenMeasured.md for
the measured rho against those two and against `ENTLZ_20`, which the issue
also asks for.

Causal: bar T's window is closes T-length+1 .. T, measured by a
future-perturbation sweep. Scale-free: every input is `ln(close)`, and only
comparisons between log closes are read. A power-of-two price rescale (x8,
x64) is an exact float multiply, so it provably cannot reorder or tie two
distinct closes -- bit-identical there. An arbitrary rescale (x10, x3.7)
is NOT provably order-preserving for every possible pair of closes, since
the rescale and the log each round independently; it is MEASURED
bit-identical on the walks checked here, not guaranteed for an arbitrary
multiplier -- see docs/AttenMeasured.md, Gate D.
NaN until `length` closes exist, on any window holding a close that is NaN,
infinite, zero or negative, and whenever any of the four spacing sets is
empty: fewer than 2 maxima, fewer than 2 minima, no maximum with a later
minimum, or no minimum with a later maximum.

Many ties, coarse resolution: a spacing is an integer on 1 .. length - 1,
so this column takes at most `ln(length - 1)` nats and is heavily tied by
construction -- see docs/AttenMeasured.md for the measured distinct-value
count and histogram on real data.

Cost: O(length) per bar; extrema and gaps are both found by comparing a
window against shifted copies of itself (no per-window Python loop), and
each of the four gap histograms is built with one `np.bincount` call across
a whole chunk of windows, by folding the window index into the bin index
rather than calling `bincount` once per window.

Args:
    close (pd.Series): Series of 'close's
    length (int): Log closes per window. At least 3 -- a shorter window has
        no interior position at all -- so a smaller or missing value falls
        back to the default. Default: 100
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: ATTEN_{length}, nats, >= 0, at most ln(length - 1); see
        docs/AttenMeasured.md for the measured range
"""
