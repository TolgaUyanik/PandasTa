# -*- coding: utf-8 -*-
"""INCREN_100_2_2 -- issue #498. Source: Liu, Jiang, Xu and Xue, "Increment
Entropy as a Measure of Complexity for Time Series", Entropy 18(1): 22 (2016),
as implemented in `entropy_increment` of the NeuroKit2 library (MIT); the
citation was confirmed against Crossref. Each word of consecutive increments
is coded by sign and by a size class measured against the WORD'S OWN spread
(not the window's, unlike `dispen_100_2_6` -- the issue's own contrast), then
the Shannon entropy of the word frequencies is taken:

    v_t     = y_(t+1) - y_t,  y_t = ln(close_t)                 (increments)
    w_j     = (v_j, v_(j+1))                                    (words, m = 2)
    s_j     = sample sd (ddof=1) of the two values in w_j
    size(v) = min(q, floor(|v| * q / s_j)),  sign(v) = sign(v)   (0 if v = 0)
    code(v) = sign(v) * size(v),  an integer in -q .. q
    INCREN  = -sum_w p(w) ln p(w) / (m - 1),  p(w) = count(w) / #words

Departures from NeuroKit2, each the issue-writer's own choice: input is a
FIXED window of 100 log closes (99 increments, 98 words); m = 2 and q = 2
(NeuroKit2's default q = 4 allows 81 words for 98 observed, too sparse; q = 2
allows 25); the library divisor (m - 1) equals 1 here, a no-op kept for
formula fidelity.

Neither NeuroKit2 nor web access is available in this worktree, so Gate A
here is the weakest of the four kinds in docs/ImplementingAnIndicator.md: a
fixture computed by hand from the definition above, cross-checked against an
INDEPENDENT per-window Python loop (no `sliding_window_view`, no vectorised
helper) rather than against a read of the library's own source
(docs/Incren10022Measured.md, Gate A).
"""
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# Window length (closes), embedding (m) and class bound (q), all fixed by
# issue #498 -- none is a keyword here, the same reasoning `dispen_100_2_6.py`
# and `sampen_60.py` give for their own fixed window/embedding constants: a
# keyword would let a caller emit an `INCREN_100_2_2`-shaped column that is
# not this window.
WINDOW_LEN = 100            # closes per window
M = 2                       # word length (elements per word)
Q = 2                       # size-class bound; codes range -Q .. Q
N_INCREMENTS = WINDOW_LEN - 1    # 99 increments per window
N_WORDS = WINDOW_LEN - M         # 98 consecutive-pair words per window, delay 1
CODE_SPAN = 2 * Q + 1             # 5 possible codes per element (-2 .. 2)
N_PATTERNS = CODE_SPAN ** M        # 25 possible (code_1, code_2) words
DIVISOR = M - 1                     # 1, a no-op kept for formula fidelity


def _incren_rows(block):
    """`block`: (rows, N_INCREMENTS) window of INCREMENTS (log returns),
    oldest first, already known to hold no bad (NaN) increment -- the caller
    masks those rows to NaN afterward. Returns one INCREN value per row;
    vectorised over the word axis (98 pairs per row), no per-bar or per-word
    Python loop.

    s_j, the sample sd (ddof=1) of the two values {a, b} in a word, has the
    closed form |a - b| / sqrt(2): mean = (a+b)/2, so each deviation has
    magnitude |a-b|/2 and ddof=1 variance = 2 * (|a-b|/2)**2 / 1 = (a-b)**2/2.
    This avoids stacking a (rows, N_WORDS, 2) array just to call `.std()`.
    """
    first, second = block[:, :N_WORDS], block[:, 1:1 + N_WORDS]  # v_j, v_(j+1)
    s = np.abs(first - second) / math.sqrt(2.0)
    s_zero = s == 0.0

    # |v| * q / s_j, computed ONCE per element before flooring (the issue's
    # own warning: flooring a value recomputed from scratch risks an
    # exact-integer boundary landing a floating-point hair below it).
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio_first = np.abs(first) * Q / s
        ratio_second = np.abs(second) * Q / s
        size_first = np.minimum(Q, np.floor(ratio_first).astype(np.int64))
        size_second = np.minimum(Q, np.floor(ratio_second).astype(np.int64))

    # s_j = 0 (v_j == v_(j+1)): the issue's own rule -- every size is 0,
    # regardless of sign, so the word's symbol is defined as (0, 0), not NaN.
    size_first = np.where(s_zero, 0, size_first)
    size_second = np.where(s_zero, 0, size_second)

    code_first = np.sign(first).astype(np.int64) * size_first
    code_second = np.sign(second).astype(np.int64) * size_second

    pattern_id = (code_first + Q) * CODE_SPAN + (code_second + Q)  # 0 .. 24

    rows = block.shape[0]
    ent = np.zeros(rows)
    for pid in range(N_PATTERNS):
        p = (pattern_id == pid).mean(axis=1)
        ent -= np.where(p > 0, p * np.log(np.where(p > 0, p, 1.0)), 0.0)
    return ent / DIVISOR


def incren_100_2_2(close, offset=None, **kwargs):
    """Indicator: Increment entropy of log closes (INCREN)"""
    # Validate Arguments
    close = verify_series(close, WINDOW_LEN)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    n = c.size

    # A close that is not finite, positive and normal has no log return: it
    # is missing, and it empties every window it would otherwise sit in via
    # the NaN it leaves in the increment.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)

    # v[t] = ln(close[t] / close[t-1]); v[0] has no earlier close, so it is
    # NaN by construction. Spelled as the RATIO under one `np.log` call, not
    # a difference of two separate `np.log` calls: `(k*a) / (k*b)` is the
    # same double as `a / b`, so this is exact under any power-of-two
    # rescale of the closes.
    v = np.empty(n)
    v[0] = np.nan
    with np.errstate(invalid="ignore", divide="ignore"):
        v[1:] = np.log(c[1:] / c[:-1])
    valid_v = np.isfinite(v)

    out = np.full(n, np.nan)
    if n >= WINDOW_LEN:
        v_filled = np.where(valid_v, v, 0.0)  # the sign/floor step rejects NaN
        windows = sliding_window_view(v_filled, N_INCREMENTS)               # (rows, 99)
        window_ok = sliding_window_view(valid_v, N_INCREMENTS).all(axis=1)  # (rows,)

        values = _incren_rows(windows)
        values = np.where(window_ok, values, np.nan)

        # Window k covers v[k : k + 99], ending at close index k + 98, which
        # reads closes (k - 1) .. (k + 98) (WINDOW_LEN = 100 of them) --
        # bars <= t only.
        out[N_INCREMENTS - 1:N_INCREMENTS - 1 + values.size] = values

    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = "INCREN_100_2_2"
    result.category = "statistics"

    return result


incren_100_2_2.__doc__ = \
"""Increment entropy of log closes (INCREN)

How varied the sign-and-relative-size shapes of consecutive pairs of daily
moves are, over 100 closes: low means the same few shapes repeat, high means
many shapes appear. Unlike `dispen_100_2_6`, the size class is LOCAL --
measured against each word's own spread, not the window's.

    y_t      = ln(close_t);  v_t = y_(t+1) - y_t, the window's 99 increments
    w_j      = (v_j, v_(j+1)),  j = 0 .. 97  (98 words, delay 1)
    s_j      = sample sd (ddof=1) of the two values in w_j
    size(v)  = min(2, floor(|v| * 2 / s_j)),  sign(v) = sign(v)  (0 if v = 0)
    code(v)  = sign(v) * size(v), an integer in -2 .. 2
    p(w)     = count(w) / 98, over the 25 possible (code, code) words
    INCREN_100_2_2 = -sum_w p(w) ln p(w) / (m - 1),  m - 1 = 1

Source: Liu, Jiang, Xu and Xue, "Increment Entropy as a Measure of Complexity
for Time Series", Entropy 18(1): 22 (2016), as implemented in
`entropy_increment` of the NeuroKit2 library (MIT); the citation was
confirmed against Crossref. PandasTa issue #498.
⚠ Neither NeuroKit2 nor web access is available in this worktree, so Gate A
here is the weakest of the four kinds in docs/ImplementingAnIndicator.md: a
fixture computed by hand from the definition, cross-checked against an
INDEPENDENT per-window Python loop (no `sliding_window_view`, no vectorised
helper) rather than against a read of the library's own source
(docs/Incren10022Measured.md, Gate A).

Departures from NeuroKit2, each the issue-writer's own choice: the input is
a FIXED window of 100 log closes (99 increments, 98 words), not an arbitrary
series or length; m = 2 and q = 2, held fixed rather than exposed as keywords
(NeuroKit2's default q = 4 would allow 81 words for only 98 observed, too
sparse -- the issue's own reasoning; q = 2 allows 25); the size class is
measured against each WORD's own two-value spread, not the window's (the
issue's own contrast with `dispen_100_2_6`, whose class is window-relative);
the library divisor `(m - 1)` is kept for formula fidelity though it equals 1
here, a no-op.

Bounded below by 0 (every word identical) and above by `ln(25)` ~= 3.2189
(all 25 words equally likely), by construction of a Shannon entropy over 25
outcomes -- NOT divided by its own maximum (contrast `dispen_100_2_6`, which
is), so the reported value is in NATS, not [0, 1]
(docs/Incren10022Measured.md, Bounds).

Causal: bar T reads only log closes T - 99 .. T (100 of them), via a plain
forward slide of `sliding_window_view` with no negative offset anywhere in
the write path -- measured by a future-perturbation mutant test in
`tests/test_incren_100_2_2.py`.
Scale-free: a close rescale by any constant k leaves every increment
algebraically identical (`ln(k*c_(t+1) / (k*c_t)) = ln(c_(t+1) / c_t)`), so
the whole column -- which reads only the increments and each word's own
two-value spread -- is unchanged in exact arithmetic under ANY constant
rescale, not merely a power of two. In floating point this is measured to be
bit-identical at x8 and x64 (the ratio `(k*a)/(k*b)` cancels exactly for a
power-of-two k) and within tolerance at x10 and x3.7, with matching NaN
masks (docs/Incren10022Measured.md, Gate D).
NaN until 100 closes exist (the first 99 bars); and on any window holding a
close that is NaN, infinite, zero, negative or subnormal (a bad close empties
every increment, and so every window, it touches). A word whose two
increments are EQUAL (s_j = 0) is NOT NaN -- it is the defined symbol
(0, 0), the issue's own rule; a window where every increment is identical
(a constant-return run) reads exactly 0, not NaN.

Cost: O(L) per bar (one elementwise sign/floor pass and a fixed 25-pattern
tally over the window's 98 consecutive-pair words), vectorised over a
sliding window view, no per-bar Python loop; see docs/Incren10022Measured.md,
Cost.

Calculation:
    Fixed Inputs:
        length=100 closes (99 increments), m=2, delay=1, q=2 -- none is a keyword
    v[t]           = ln(close[t+1] / close[t])
    s_j            = |v_j - v_(j+1)| / sqrt(2)          (sample sd, ddof=1, of the pair)
    code(v)        = sign(v) * min(2, floor(|v| * 2 / s_j))   (0 if s_j = 0)
    INCREN_100_2_2 = -sum_w p(w) ln p(w) / (m - 1)      (m - 1 = 1)

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: INCREN_100_2_2, dimensionless (nats), bounded in [0, ln(25)]
"""
