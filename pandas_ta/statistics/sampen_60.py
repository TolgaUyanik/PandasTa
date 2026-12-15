# -*- coding: utf-8 -*-
"""SAMPEN_60 -- issue #473. Source: Richman and Moorman, "Physiological time-series analysis
using approximate entropy and sample entropy", American Journal of Physiology - Heart and
Circulatory Physiology 278(6): H2039-H2049 (2000); as implemented in `sample_entropy` of the
antropy library (BSD-3-Clause) and `sampen` of the nolds library (MIT):

    SampEn = -ln(A / B)
    B = number of template pairs of length m within Chebyshev distance < r (self-matches excluded)
    A = the same for length m + 1

PandasTa issue #473 departs from both libraries on four points, each the issue-writer's choice:
the input is LOG RETURNS over a fixed 60-return window, not the raw series; m = 2 and r = 0.2
times the window's sample standard deviation (ddof = 1) are the library defaults, not swept; a
match needs distance STRICTLY below r (both libraries already do this); and A = 0 or B = 0 reads
NaN here (antropy returns inf when only A = 0, nolds returns +-inf -- a bounded ML column needs
NaN instead).

TODO(port): none left -- formula, Gate A and the causality argument are in `sampen_60.__doc__`
below.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# Window length (N) and template length (m), both fixed by issue #473 at the antropy / nolds
# library defaults -- neither is a parameter here, the same reasoning `corrdim_100.py` and
# `svdent_60.py` give for their own fixed window/embedding constants: a keyword would let a
# caller emit a `SAMPEN_60`-shaped column that is not this window.
WINDOW_LEN = 60
M = 2
R_MULT = 0.2  # tolerance = R_MULT * sd(window, ddof=1), the library default
EXTRA_CLOSES = 1  # WINDOW_LEN returns need WINDOW_LEN + 1 closes
# Both template lengths are read over the SAME index set i = 0 .. T-1 (0-based), the bound the
# length-(m+1) templates impose (i + m <= WINDOW_LEN - 1): T = WINDOW_LEN - M. The length-m
# templates would naturally admit one more (i up to WINDOW_LEN - M), which is dropped because it
# has no length-(m+1) partner -- see the module docstring below.
T = WINDOW_LEN - M                 # 58 templates per length
N_PAIRS = T * (T - 1) // 2         # 1,653 unordered pairs i < j
_IU = np.triu_indices(T, k=1)
# Bars per batch for the O(T^2) pairwise-distance step, so memory stays O(chunk * N_PAIRS * m)
# rather than O(all_bars * N_PAIRS * m) -- the same chunking `corrdim_100.py` uses for its own
# O(n^2) per-bar distance pass.
CHUNK = 200


def _sampen_rows(block):
    """`block`: (rows, WINDOW_LEN) window of LOG RETURNS, oldest first, already known to hold no
    bad (NaN) return -- the caller masks those rows to NaN afterward. Returns one SampEn value per
    row, vectorised over the pair axis by broadcasting; no per-bar Python loop."""
    sd = block.std(axis=1, ddof=1)
    r = R_MULT * sd

    embed_m = sliding_window_view(block, M, axis=1)[:, :T, :]        # (rows, T, M)
    embed_m1 = sliding_window_view(block, M + 1, axis=1)[:, :T, :]   # (rows, T, M+1)

    diff_m = embed_m[:, _IU[0], :] - embed_m[:, _IU[1], :]           # (rows, N_PAIRS, M)
    dist_m = np.abs(diff_m).max(axis=-1)                             # Chebyshev distance
    b_count = (dist_m < r[:, None]).sum(axis=1)                      # (rows,)

    diff_m1 = embed_m1[:, _IU[0], :] - embed_m1[:, _IU[1], :]        # (rows, N_PAIRS, M+1)
    dist_m1 = np.abs(diff_m1).max(axis=-1)
    a_count = (dist_m1 < r[:, None]).sum(axis=1)

    live = (a_count > 0) & (b_count > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = a_count / np.where(b_count > 0, b_count, 1)
        out = np.where(live, -np.log(ratio), np.nan)
    return out


def sampen_60(close, offset=None, **kwargs):
    """Indicator: Sample entropy of log returns (SAMPEN)"""
    # Validate Arguments
    close = verify_series(close, WINDOW_LEN + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    n = c.size

    # A close that is not finite, positive and normal has no log return: it is missing, and it
    # empties every window it would otherwise sit in via the NaN it leaves in the return.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)

    # r[t] = ln(close[t] / close[t-1]); r[0] has no earlier close, so it is NaN by construction.
    # Spelled as the RATIO under one `np.log` call, not a difference of two separate `np.log`
    # calls: `(k*a) / (k*b)` is the same double as `a / b`, so this is exact under any
    # power-of-two rescale of the closes.
    r = np.empty(n)
    r[0] = np.nan
    r[1:] = np.log(c[1:] / c[:-1])
    valid_r = np.isfinite(r)

    out = np.full(n, np.nan)
    if n >= WINDOW_LEN + EXTRA_CLOSES:
        r_filled = np.where(valid_r, r, 0.0)  # the pairwise-distance step rejects NaN
        windows = sliding_window_view(r_filled, WINDOW_LEN)               # (rows, WINDOW_LEN)
        window_ok = sliding_window_view(valid_r, WINDOW_LEN).all(axis=1)  # (rows,)

        rows = windows.shape[0]
        values = np.full(rows, np.nan)
        for start in range(0, rows, CHUNK):
            block = windows[start:start + CHUNK]
            values[start:start + CHUNK] = _sampen_rows(block)
        values = np.where(window_ok, values, np.nan)

        # Window j covers r[j : j + WINDOW_LEN], ending at close index j + WINDOW_LEN - 1, which
        # reads closes (j - 1) .. (j + WINDOW_LEN - 1) (WINDOW_LEN + 1 of them) -- bars <= t only.
        out[WINDOW_LEN - 1:WINDOW_LEN - 1 + rows] = values

    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = "SAMPEN_60"
    result.category = "statistics"

    return result


sampen_60.__doc__ = \
"""Sample entropy of log returns (SAMPEN)

How rarely a return pattern that repeats for 2 bars (within a tolerance) keeps repeating for a
3rd, over a trailing 60-return window: low means regular, high means irregular.

    r            = ln(close / close.shift(1)), the window's 60 log returns
    sd           = std(r, ddof=1);  tol = 0.2 * sd
    u_i (m=2)    = (r_i, r_(i+1))               i = 0 .. 57   (58 templates)
    v_i (m=3)    = (r_i, r_(i+1), r_(i+2))      i = 0 .. 57   (58 templates)
    B            = #{(i, j), i < j : max_k |u_i[k] - u_j[k]| < tol}
    A            = #{(i, j), i < j : max_k |v_i[k] - v_j[k]| < tol}
    SAMPEN_60    = -ln(A / B)

Source: Richman and Moorman, "Physiological time-series analysis using approximate entropy and
sample entropy", American Journal of Physiology - Heart and Circulatory Physiology 278(6):
H2039-H2049 (2000), as implemented in `sample_entropy` of the antropy library (BSD-3-Clause) and
`sampen` of the nolds library (MIT); both library docstrings cite this paper, and the page range
above is the one nolds' docstring gives.
⚠ Neither antropy nor nolds is installed in this worktree and web access is unavailable, so Gate A
here is the weakest of the four kinds in docs/ImplementingAnIndicator.md: a fixture computed by
hand from the definition, cross-checked against an INDEPENDENT brute-force double-loop
reimplementation (no `sliding_window_view`, no `np.triu_indices`) rather than against a read of
either library's own source (docs/Sampen60Measured.md, Gate A).

Departures from the libraries, each the issue-writer's own choice (issue #473): the input is LOG
RETURNS over a FIXED 60-return window, not the raw price series or an arbitrary length; m = 2 and
the tolerance r = 0.2 * sd are the libraries' own defaults, held fixed rather than exposed as
keywords; a match needs distance STRICTLY below r (both libraries already use `<`, not `<=`); and
A = 0 or B = 0 reads NaN (antropy returns `inf` when only A = 0 and leaves B = 0 undefined; nolds
returns `inf` or `-inf` -- neither is a value a bounded ML column can carry, so this port reads
NaN instead).

Templates of the two lengths share the SAME index set i = 0 .. 57 (58 templates each), not the
"natural" i = 0 .. 58 (59 templates) a length-2 template alone would admit: the length-3 template
at i = 58 would need returns 58, 59, 60 of a 0-indexed 60-return window, which do not exist, so
that bound (i <= WINDOW_LEN - M - 1 = 57) is forced onto the length-2 templates too, dropping
their own 59th template (index 58) because it has no length-3 partner.

Every matching length-3 pair is automatically a matching length-2 pair (the length-3 Chebyshev
distance is a max over a superset of the length-2 coordinates, so it can only be >= the length-2
distance), so A <= B always and SAMPEN_60 is bounded BELOW by 0 and attains it (A == B, a
perfectly periodic window -- measured on a hand-built alternating-return fixture,
docs/Sampen60Measured.md). It is not bounded above in general, though A > 0 is required to fire.

Causal: bar T reads only log returns T - 59 .. T (60 of them, i.e. closes T - 60 .. T), via a
plain forward slide of `sliding_window_view` with no negative offset anywhere in the write path --
measured by a future-perturbation mutant test in `tests/test_sampen_60.py`.
Scale-free: a close rescale by any constant k leaves every log return algebraically identical
(`ln(k*c_t / (k*c_(t-1))) = ln(c_t / c_(t-1))`), so the whole column -- which reads only the
returns and their own standard deviation -- is unchanged in exact arithmetic under ANY constant
rescale, not merely a power of two. In floating point this is measured to be bit-identical at x8
and x64 (the ratio `(k*a)/(k*b)` cancels exactly for a power-of-two k) and within tolerance at x10
and x3.7, with matching NaN masks (docs/Sampen60Measured.md, Gate D).
NaN until 61 closes exist (the first 60 bars); on any window holding a close that is NaN, infinite,
zero, negative or subnormal (a bad close empties every return, and so every window, it touches);
and when A = 0 or B = 0 -- which includes an all-equal window, where sd = 0 makes tol = 0 and no
pair's distance (always >= 0) can be strictly below it.

Cost: O(T^2) per bar, T = 58 templates per length (1,653 pair comparisons per length, 3,306
total), vectorised over a sliding window view with broadcasting across the pair axis; bars are
processed in chunks of 200 so the per-chunk distance arrays stay O(chunk * N_PAIRS * m) rather than
O(all_bars * N_PAIRS * m) -- the same chunking `corrdim_100.py` uses for its own O(n^2) per-bar
pass. See docs/Sampen60Measured.md, Cost.

Calculation:
    Fixed Inputs:
        length=60 returns (61 closes), m=2, r=0.2*sd(window, ddof=1) -- none is a keyword
    r[t]       = ln(close[t] / close[t-1])
    sd, tol    = std(window, ddof=1), 0.2 * sd
    B, A       = pair counts at template length 2 and 3 (Chebyshev distance < tol)
    SAMPEN_60  = -ln(A / B)

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: SAMPEN_60, dimensionless, bounded below by 0 and unbounded above
"""
