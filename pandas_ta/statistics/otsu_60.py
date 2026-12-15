# -*- coding: utf-8 -*-
"""OTSU_60 -- issue #502. Otsu, N. (1979), "A Threshold Selection Method from Gray-Level
Histograms", IEEE Transactions on Systems, Man, and Cybernetics 9(1): 62-66, DOI
10.1109/TSMC.1979.4310076 -- picks the threshold that maximises the between-class variance of a
two-way split. Read as `OtsuSplit` by feets (MIT, github.com/quatrope/feets, `ext_otsu_split.py`),
whose docstring describes the split, returns the lowest threshold on ties, and cites the same
paper; feets is not installed in this worktree and web access is unavailable, so the formula under
test is issue #502's own restatement of Otsu's paper, not feets' code (not copied).

    x_t      = ln(close_t) over the last N = 60 closes
    s_1 <= .. <= s_N = the window sorted ascending
    for k = 1 .. N-1 with s_k < s_(k+1) (a threshold cannot separate two equal values):
        lo = s_1 .. s_k, hi = s_(k+1) .. s_N
        B_k = (k * (N - k) / N**2) * (mean(hi) - mean(lo))**2
    k*  = argmax B_k, smallest k on a tie
    var_pop, sd_pop: ddof = 0 on the N window values
    OTSU_ETA2_60     = B_k* / var_pop         (in [0, 1])
    OTSU_GAP_60      = (mean(hi) - mean(lo)) at k* / sd_pop
    OTSU_LOWSHARE_60 = k* / N

The issue's own departures from feets, each the issue-writer's choice: the exact sorted-split
search (no histogram bins), a fixed 60-close window, these three scale-free outputs rather than
feets' raw magnitude threshold, the "cannot separate two equal values" rule, and NaN on a flat
window.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import DataFrame

from pandas_ta.utils import get_offset, verify_series

#: At `length=2` there is exactly one candidate, k=1: the split degenerates to "lowest vs
#: highest of two values", which is well-defined (unlike `eta_60`'s length=2 constant) but far
#: below the issue's fixed 60-close window, so 2 is the floor and a smaller or missing `length`
#: falls back to 60, the issue's own value.
MIN_LENGTH = 2

#: Window cells evaluated per chunk, bounding peak memory the way `level_shift_size` and
#: `level_shift_idx` do (same device, same constant) instead of materialising every sorted
#: 60-close window of a multi-hundred-thousand-bar frame at once.
CHUNK_CELLS = 1 << 18


def otsu_60(close, length=None, offset=None, **kwargs):
    """Indicator: Otsu two-level split of N log closes (OTSU)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 60
    close = verify_series(close, length)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not finite or not positive has no logarithm: bad data, dropped before the
    # log rather than let it raise or warn (same guard as `eta_60`, `trend_scan`).
    good = np.isfinite(c) & (c > 0.0)
    good_c = np.where(good, c, np.nan)
    # Every output below is built only from DIFFERENCES of x (mean_hi - mean_lo, var_pop, sd_pop),
    # which in REAL arithmetic are invariant to any additive shift of x -- but `ln(f*close)` is
    # NOT bit-identical to `ln(close) + ln(f)` under an exact power-of-two rescale `f` (the same
    # defect `eta_60` and `trend_scan` anchor against): the extra additive term rounds
    # differently per close. Dividing by the series' own first good close BEFORE the log, instead,
    # makes the ratio itself bit-identical under a power-of-two `f` (`(f*c)/(f*anchor)` cancels
    # the rescale exactly before `log` is ever called), so `x` -- and everything computed from it
    # -- is bit-identical too. Measured in docs/Otsu60Measured.md, Gate D.
    first_valid = np.flatnonzero(good)
    anchor = good_c[first_valid[0]] if first_valid.size else np.nan
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        ratio = good_c / anchor
    x = np.log(ratio)

    n = len(x)
    eta2 = np.full(n, np.nan)
    gap = np.full(n, np.nan)
    lowshare = np.full(n, np.nan)

    if n >= length:
        # Every window read once, sorted once (`np.sort`), summed once (`np.cumsum`): the
        # issue's own budget, O(N log N) per bar via the sort, no per-bar Python loop. Chunked
        # along the window axis only to bound peak memory; each chunk is still fully vectorised.
        windows = sliding_window_view(x, length)  # (n - length + 1, length), a zero-copy view
        m = windows.shape[0]
        step = max(1, CHUNK_CELLS // length)
        k = np.arange(1, length, dtype=float)  # k = 1 .. length - 1
        n2 = float(length) ** 2

        for start in range(0, m, step):
            chunk = windows[start:start + step]
            ok = ~np.isnan(chunk).any(axis=1)
            if not ok.any():
                continue
            rows = chunk[ok]
            s = np.sort(rows, axis=1)  # s_1 .. s_N ascending, per row
            cs = np.cumsum(s, axis=1)
            total = cs[:, -1:]
            cs_k = cs[:, :-1]                        # sum(s_1 .. s_k), k = 1 .. length - 1
            mean_lo = cs_k / k
            mean_hi = (total - cs_k) / (length - k)
            diff = mean_hi - mean_lo
            b_k = (k * (length - k) / n2) * diff ** 2

            # A threshold cannot separate two equal values: k is a candidate only where
            # s_k < s_(k+1) (strict). `np.argmax` returns the FIRST maximiser, and `k` is
            # ascending along this axis, so a tie among valid k's already keeps the smallest.
            valid_k = s[:, :-1] < s[:, 1:]
            has_valid = valid_k.any(axis=1)
            b_k_masked = np.where(valid_k, b_k, -np.inf)
            best = np.argmax(b_k_masked, axis=1)
            r = np.arange(rows.shape[0])
            k_star = k[best]
            b_star = b_k[r, best]
            diff_star = diff[r, best]
            # Population variance (ddof=0): a flat window (every log close identical) gives
            # exactly 0 and is the issue's own NaN case; distinguishing it is also what
            # `has_valid` already does (a non-flat sorted window always has at least one
            # strictly-increasing adjacent pair), kept as a second, independent guard.
            var_pop = s.var(axis=1, ddof=0)
            sd_pop = np.sqrt(var_pop)

            fire = has_valid & (var_pop > 0.0)
            eta2_rows = np.full(rows.shape[0], np.nan)
            gap_rows = np.full(rows.shape[0], np.nan)
            lowshare_rows = np.full(rows.shape[0], np.nan)
            eta2_rows[fire] = b_star[fire] / var_pop[fire]
            gap_rows[fire] = diff_star[fire] / sd_pop[fire]
            lowshare_rows[fire] = k_star[fire] / length

            abs_idx = (length - 1) + start + np.flatnonzero(ok)
            eta2[abs_idx] = eta2_rows
            gap[abs_idx] = gap_rows
            lowshare[abs_idx] = lowshare_rows

    df = DataFrame({
        f"OTSU_ETA2_{length}": eta2,
        f"OTSU_GAP_{length}": gap,
        f"OTSU_LOWSHARE_{length}": lowshare,
    }, index=close.index)

    # Offset
    if offset != 0:
        df = df.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    df.name = f"OTSU_{length}"
    df.category = "statistics"

    return df


otsu_60.__doc__ = \
"""Otsu two-level split of N log closes (OTSU)

How cleanly the last `length` log closes fall into a low group and a high group (a step or a
two-level range) versus one even spread. Sorts the window's log closes and searches every
threshold `k` for the one that maximises the between-class variance `B_k` (Otsu 1979);
reports that maximum as a fraction of the window's own total variance, the gap between the two
groups' means, and the share of bars that fall in the low group.

Source: Otsu (1979), "A Threshold Selection Method from Gray-Level Histograms", IEEE
Transactions on Systems, Man, and Cybernetics 9(1): 62-66 (DOI 10.1109/TSMC.1979.4310076); read
as `OtsuSplit` by feets (MIT), whose docstring describes the split and cites the same paper.
Issue #502's own choices, none from feets' code: ln(close) as the input (feets works in raw
magnitude units), the exact sorted-split search (no histogram bins), a fixed 60-close window,
these three scale-free outputs, the rule that a threshold cannot separate two equal values, and
NaN for a flat window.

    x_t = ln(close_t), the window's `length` values, sorted ascending to s_1 <= .. <= s_N
    for k = 1 .. N-1 with s_k < s_(k+1):
        B_k = (k * (N - k) / N**2) * (mean(s_(k+1)..s_N) - mean(s_1..s_k))**2
    k*  = the k with the largest B_k (smallest k on a tie)
    OTSU_ETA2_60     = B_k* / population_variance(x)       -- in [0, 1]
    OTSU_GAP_60      = (mean_hi - mean_lo at k*) / population_sd(x)
    OTSU_LOWSHARE_60 = k* / N

A window moving in a straight line gives OTSU_ETA2_60 about 0.75 and OTSU_LOWSHARE_60 about 0.5,
by construction (issue #502): the columns tell a step or a two-level range from a drift only by
sitting above that level.

Causal: bar T reads closes T - length + 1 .. T only, via a trailing `sliding_window_view`.

Scale-free: `x = ln(close / anchor)`, `anchor` the series' own first finite positive close --
same device as `eta_60` and `trend_scan`. `B_k`, the group means and the two variances are built
only from DIFFERENCES of `x` (`mean_hi - mean_lo`, `var_pop`, `sd_pop`), which in real arithmetic
are invariant to any additive shift of `x`; the ratio-before-log form additionally makes `x`
itself bit-identical under a power-of-two price rescale (`(f*c)/(f*anchor)` cancels the rescale
exactly before `log` is ever called, unlike `log(f*c)` vs `log(c) + log(f)`, which round
differently per `c`). Measured (docs/Otsu60Measured.md, Gate D): bit-identical at x8/x64 and
within tolerance at x10/x3.7 on a synthetic walk.

NaN until `length` closes exist; NaN when any close in the window is not finite or not positive
(no logarithm); NaN when no k qualifies (every close in the window is identical, so
`population_variance(x) == 0`).

Cost: O(length * log(length)) per bar (one sort plus cumulative sums over the sorted window);
vectorised with `numpy.lib.stride_tricks.sliding_window_view`, `np.sort` along the window axis
and `np.cumsum`, processed in fixed-size chunks to bound memory -- no per-bar Python loop.

Calculation:
    Default Inputs:
        length=60
    x[t]   = ln(close[t])
    s      = sorted(x[T-length+1 .. T])
    B_k    = (k*(length-k)/length**2) * (mean(s[k:]) - mean(s[:k]))**2, k = 1..length-1, s_k < s_(k+1)
    k*     = argmax(B_k), smallest k on a tie
    OTSU_ETA2_60[T]     = B_k* / var_pop(s)
    OTSU_GAP_60[T]      = (mean(s[k*:]) - mean(s[:k*])) / sd_pop(s)
    OTSU_LOWSHARE_60[T] = k* / length

Args:
    close (pd.Series): Series of 'close's
    length (int): Log closes per window. At least 2; a smaller or missing value falls back to
        the default. Default: 60
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.DataFrame: OTSU_ETA2_{length}, OTSU_GAP_{length}, OTSU_LOWSHARE_{length}
"""
