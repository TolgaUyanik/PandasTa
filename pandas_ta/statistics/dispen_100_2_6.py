# -*- coding: utf-8 -*-
"""DISPEN_100_2_6 -- issue #493. Source: Rostaghi and Azami, "Dispersion
Entropy: A Measure for Time-Series Analysis", IEEE Signal Processing Letters
23(5): 610-614 (2016), as implemented in `entropy_dispersion` (method "NCDF"
of its symbolisation helper) of the NeuroKit2 library (MIT) and in
`EN_DispEn` of the hctsa library (GPL-3.0; only its header was read, no code
is copied). Both readings agree on the math: amplitude classes from a
normal-CDF map of the window, patterns of consecutive classes, Shannon
entropy of the pattern frequencies; they differ only in the default
embedding (NeuroKit2 m = 3, hctsa m = 2).

    class(x)    = min(c, floor(c * Phi((x - mu) / s)) + 1),  Phi = standard normal CDF
    v_j         = (class(x_j), class(x_(j+1)), ..., class(x_(j+m-1))),  delay = 1
    DISPEN      = -sum_p p * ln(p) / ln(c^m),  p = pattern share, 0 * ln 0 = 0

Departures from both libraries, each the issue-writer's own choice: input is
log returns over a FIXED 100-return window; m = 2 (hctsa's default, not
NeuroKit2's 3 -- the issue's own reasoning: m = 3 gives 216 states for 98
vectors, nearly every vector unique, so the value saturates) with c = 6
classes; the entropy is divided by ln(c^m) (neither library's raw form);
the class rule is the FLOOR form (NeuroKit2), which equals the paper's
rounding form except on exact class edges; a flat window (s = 0) is NaN.

Neither NeuroKit2 nor hctsa is installed in this worktree and web access is
unavailable, so Gate A here is the weakest of the four kinds in
docs/ImplementingAnIndicator.md: a fixture computed by hand from the
definition above, cross-checked against an INDEPENDENT per-window Python
loop (plain `math.erf`, no `sliding_window_view`, no module code) rather
than against a read of either library's own source
(docs/Dispen10026Measured.md, Gate A).
"""
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# Window length (L), embedding (m) and class count (c), all fixed by issue
# #493 -- none is a keyword here, the same reasoning `sampen_60.py` gives for
# its own fixed window/embedding constants: a keyword would let a caller emit
# a `DISPEN_100_2_6`-shaped column that is not this window.
WINDOW_LEN = 100
M = 2
C = 6
EXTRA_CLOSES = 1          # `WINDOW_LEN` returns need `WINDOW_LEN + 1` closes
N_VECTORS = WINDOW_LEN - M + 1   # 99 length-m vectors per window, delay = 1
N_PATTERNS = C ** M               # 36 possible (k_j, k_(j+1)) patterns
_LOG_N_PATTERNS = math.log(N_PATTERNS)

# `scipy` is a DEV-ONLY dependency in this fork (setup.py extras_require
# ["dev"]) and must never be imported by shipped code -- the same rule
# CLAUDE.md states for `talib`, and for the same reason: the parent repo
# installs this package without it. The issue names `scipy.special.ndtr`;
# the standard normal CDF is Phi(x) = 0.5 * (1 + erf(x / sqrt(2))), and
# `math.erf` (stdlib, libm-backed, the same accuracy class as `ndtr`)
# replaces it. `np.frompyfunc` applies it elementwise over the whole window
# matrix at once -- there is no per-bar (or per-window) Python loop, only
# this one elementwise dispatch, same as using any other numpy ufunc.
_ERF = np.frompyfunc(math.erf, 1, 1)
_SQRT2 = math.sqrt(2.0)


def _ndtr(z):
    """Standard normal CDF, elementwise, matching `scipy.special.ndtr`."""
    return (0.5 * (1.0 + _ERF(z / _SQRT2))).astype(np.float64)


def _dispen_rows(block):
    """`block`: (rows, WINDOW_LEN) window of LOG RETURNS, oldest first,
    already known to hold no bad (NaN) return and a nonzero sample sd -- the
    caller masks those rows to NaN afterward. Returns one DISPEN value per
    row; the only loop is over the 36 fixed pattern ids, not over bars."""
    mu = block.mean(axis=1)
    sd = block.std(axis=1, ddof=1)

    # sd == 0 (a flat row) divides to NaN/inf here; the caller masks those
    # rows out afterward, so the warning that would otherwise fire is
    # silenced rather than acted on.
    with np.errstate(invalid="ignore", divide="ignore"):
        z = _ndtr((block - mu[:, None]) / sd[:, None])
        # class(x) = min(c, floor(c * z) + 1), an integer in 1..C. A NaN z
        # (from a flat row) casts to an undefined int, which is why the
        # caller's `sd_zero` mask drops that row's result before it is used.
        k = np.minimum(C, np.floor(C * z).astype(np.int64) + 1)

    first, second = k[:, :N_VECTORS], k[:, 1:1 + N_VECTORS]
    pattern_id = (first - 1) * C + (second - 1)   # 0 .. 35

    rows = block.shape[0]
    ent = np.zeros(rows)
    for pid in range(N_PATTERNS):
        p = (pattern_id == pid).mean(axis=1)
        ent -= np.where(p > 0, p * np.log(np.where(p > 0, p, 1.0)), 0.0)
    return ent / _LOG_N_PATTERNS


def dispen_100_2_6(close, offset=None, **kwargs):
    """Indicator: Dispersion entropy of log returns (DISPEN)"""
    # Validate Arguments
    close = verify_series(close, WINDOW_LEN + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    n = c.size

    # A close that is not finite, positive and normal has no log return: it
    # is missing, and it empties every window it would otherwise sit in via
    # the NaN it leaves in the return.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)

    # r[t] = ln(close[t] / close[t-1]); r[0] has no earlier close, so it is
    # NaN by construction. Spelled as the RATIO under one `np.log` call, not
    # a difference of two separate `np.log` calls: `(k*a) / (k*b)` is the
    # same double as `a / b`, so this is exact under any power-of-two
    # rescale of the closes.
    r = np.empty(n)
    r[0] = np.nan
    with np.errstate(invalid="ignore", divide="ignore"):
        r[1:] = np.log(c[1:] / c[:-1])
    valid_r = np.isfinite(r)

    out = np.full(n, np.nan)
    if n >= WINDOW_LEN + EXTRA_CLOSES:
        r_filled = np.where(valid_r, r, 0.0)  # the std/CDF step rejects NaN
        windows = sliding_window_view(r_filled, WINDOW_LEN)               # (rows, WINDOW_LEN)
        window_ok = sliding_window_view(valid_r, WINDOW_LEN).all(axis=1)  # (rows,)

        values = _dispen_rows(windows)
        sd_zero = windows.std(axis=1, ddof=1) == 0.0
        values = np.where(window_ok & ~sd_zero, values, np.nan)

        # Window j covers r[j : j + WINDOW_LEN], ending at close index
        # j + WINDOW_LEN - 1, which reads closes (j - 1) .. (j + WINDOW_LEN - 1)
        # (WINDOW_LEN + 1 of them) -- bars <= t only.
        out[WINDOW_LEN - 1:WINDOW_LEN - 1 + values.size] = values

    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = "DISPEN_100_2_6"
    result.category = "statistics"

    return result


dispen_100_2_6.__doc__ = \
"""Dispersion entropy of log returns (DISPEN)

How evenly consecutive pairs of Gaussian-mapped return sizes spread over 36
amplitude-class pairs, over a trailing 100-return window: low means the
returns sit in a few size pairs, high means all 36 pairs are used.

    r             = ln(close / close.shift(1)), the window's 100 log returns
    mu, s         = mean, std(r, ddof=1) of the window
    z_i           = Phi((r_i - mu) / s), Phi = standard normal CDF
    class(x)      = min(c, floor(c * z) + 1), c = 6, an integer in 1..6
    v_j           = (class(r_j), class(r_(j+1))),  j = 0 .. 98  (99 vectors, delay 1)
    p(pattern)    = count(v == pattern) / 99, over the 36 possible (k, k') patterns
    DISPEN_100_2_6 = -sum_pattern p * ln(p) / ln(36)

Source: Rostaghi and Azami, "Dispersion Entropy: A Measure for Time-Series
Analysis", IEEE Signal Processing Letters 23(5): 610-614 (2016); as
implemented in `entropy_dispersion` (method "NCDF") of the NeuroKit2 library
(MIT) and in `EN_DispEn` of the hctsa library (GPL-3.0; only its header was
read, no code is copied). PandasTa issue #493.
⚠ Neither NeuroKit2 nor hctsa is installed in this worktree and web access is
unavailable, so Gate A here is the weakest of the four kinds in
docs/ImplementingAnIndicator.md: a fixture computed by hand from the
definition, cross-checked against an INDEPENDENT per-window Python loop
(plain `math.erf`, no `sliding_window_view`, no module code) rather than
against a read of either library's own source (docs/Dispen10026Measured.md,
Gate A).

Departures from both libraries, each the issue-writer's own choice: the
input is LOG RETURNS over a FIXED 100-return window, not the raw series;
m = 2 (hctsa's default, not NeuroKit2's m = 3 -- the issue's own reasoning:
m = 3 would give 6^3 = 216 states for only 98 vectors, nearly every vector
unique, so the value saturates near its ceiling) with c = 6 classes (held
fixed, not exposed as keywords); the entropy is divided by `ln(c^m)` (a
normalisation neither library's raw statistic carries); the class rule is
the FLOOR form `min(c, floor(c * Phi) + 1)` (NeuroKit2's), which equals the
paper's own ROUNDING form everywhere except on an exact class edge (a `z`
that lands precisely on a `k / c` boundary); and a flat window (s = 0, so
`z` is undefined) reads NaN.

`scipy` is a DEV-ONLY dependency in this fork (setup.py `extras_require`
`["dev"]`) and is never imported by this module, the same rule CLAUDE.md
states for `talib` -- the parent repo installs this package without it. The
issue names `scipy.special.ndtr`; `Phi(x) = 0.5 * (1 + erf(x / sqrt(2)))`
with the stdlib's `math.erf` (libm-backed, the same accuracy class as
`ndtr`) replaces it, applied once elementwise over the whole window matrix
via `np.frompyfunc` -- not a per-bar Python loop.

Bounded in [0, 1] by construction: `DISPEN` is a Shannon entropy over 36
outcomes divided by its own maximum, `ln(36)` (reached when all 36 patterns
are equally likely) -- 0 is reached when every pattern in a window is
identical (measured on a hand-built fixture, docs/Dispen10026Measured.md).

Causal: bar T reads only log returns T - 99 .. T (100 of them, i.e. closes
T - 100 .. T), via a plain forward slide of `sliding_window_view` with no
negative offset anywhere in the write path -- measured by a
future-perturbation mutant test in `tests/test_dispen_100_2_6.py`.
Scale-free: a close rescale by any constant k leaves every log return
algebraically identical (`ln(k*c_t / (k*c_(t-1))) = ln(c_t / c_(t-1))`), so
the whole column -- which reads only the returns and their own mean and
standard deviation -- is unchanged in exact arithmetic under ANY constant
rescale, not merely a power of two. In floating point this is measured to be
bit-identical at x8 and x64 (the ratio `(k*a)/(k*b)` cancels exactly for a
power-of-two k) and within tolerance at x10 and x3.7, with matching NaN
masks (docs/Dispen10026Measured.md, Gate D).
NaN until 101 closes exist (the first 100 bars); on any window holding a
close that is NaN, infinite, zero, negative or subnormal (a bad close
empties every return, and so every window, it touches); and when the
window's 100 returns are all equal (s = 0, a flat or holiday-copy window,
the issue's own example).

Cost: O(L) per bar (one mean/std pass, one elementwise CDF call and a fixed
36-pattern tally over the window), vectorised over a sliding window view;
see docs/Dispen10026Measured.md, Cost.

Calculation:
    Fixed Inputs:
        length=100 returns (101 closes), m=2, delay=1, c=6 -- none is a keyword
    r[t]           = ln(close[t] / close[t-1])
    mu, s          = mean(window), std(window, ddof=1)
    z_i            = Phi((r_i - mu) / s)
    class_i        = min(6, floor(6 * z_i) + 1)
    DISPEN_100_2_6 = -sum_pattern p * ln(p) / ln(36)

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: DISPEN_100_2_6, dimensionless, in [0, 1]
"""
