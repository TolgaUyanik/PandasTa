# -*- coding: utf-8 -*-
"""QUANTLG_250_10 / QUANTLG_250_90 / QUANTLG_250_ASYM -- issue #504. Linton, O. and Whang, Y.-J.,
"The quantilogram: With an application to evaluating directional predictability", Journal of
Econometrics 141(1): 250-282 (2007), DOI 10.1016/j.jeconom.2007.01.004 (metadata confirmed in
Crossref) -- the autocorrelation of the quantile-hit process. Found in the description of the
MATLAB operation `CO_Quantilogram` of the hctsa library (GPL-3.0; Fulcher, Little and Jones 2013,
J. R. Soc. Interface 10(83): 20130048), read for its description only, no hctsa code used:

    QUANTLG_a = sum_t (h_t - hbar)(h_(t+1) - hbar) / sum_t (h_t - hbar)^2
    h_t = 1 if r_t <= q_a else 0

Departures from hctsa's description, each the issue-writer's choice: a fixed W = 250-return window
(a 10% tail holds only 10 hits at 100 returns, too few for a lag-1 autocorrelation); the hit
process is centred at its own sample mean (hbar), as hctsa's description states, not at alpha; this
module's two alphas are 0.10 and 0.90 at lag 1; the asymmetry column (QUANTLG_250_ASYM) is new.

    r_t  = ln(close_t / close_(t-1)), the window's W = 250 returns, oldest to newest -- needs
           W + 1 = 251 closes.
    q_a  = the round-half-up(a*W)-th smallest return of the window (25th at alpha 0.10, 225th at
           alpha 0.90). h_t = 1 if r_t <= q_a else 0 (a tie at q_a is a hit).
    hbar = mean(h) over all W values of the window
    QUANTLG_250_a    = sum_{t=1}^{W-1} (h_t-hbar)(h_(t+1)-hbar) / sum_{t=1}^{W} (h_t-hbar)**2
    QUANTLG_250_10   = QUANTLG_250_a at alpha = 0.10
    QUANTLG_250_90   = QUANTLG_250_a at alpha = 0.90
    QUANTLG_250_ASYM = QUANTLG_250_10 - QUANTLG_250_90

Nothing here tests predictive value (the issue's own words): existence, not evidence.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import DataFrame

from pandas_ta.utils import get_offset, verify_series

W = 250                # window, in returns
ALPHA_LO = 0.10
ALPHA_HI = 0.90
#: round-half-up(alpha * W), the issue's own rule; W is fixed so a*W is already an integer at
#: both alphas (25.0, 225.0) and the rounding never actually breaks a tie here.
K_LO = int(np.floor(ALPHA_LO * W + 0.5))  # 25th smallest return
K_HI = int(np.floor(ALPHA_HI * W + 0.5))  # 225th smallest return
EXTRA_CLOSES = 1       # W returns need W + 1 closes

#: Window cells evaluated per chunk, bounding peak memory -- the device `otsu_60` / `polvar_100`
#: already use, applied here to the (n_windows, W) sliding view of returns.
CHUNK_CELLS = 1 << 18


def _lag1_autocorr(h):
    """Lag-1 autocorrelation of each row of a (rows, W) hit matrix, centred at its OWN row mean,
    numerator over t=1..W-1 and denominator over all W, exactly the issue's own two sums -- no
    `ddof`, no other scaling. NaN (via the caller's `nz` mask) where the denominator is 0."""
    hbar = h.mean(axis=1, keepdims=True)
    d = h - hbar
    num = (d[:, :-1] * d[:, 1:]).sum(axis=1)
    den = (d * d).sum(axis=1)
    out = np.full(h.shape[0], np.nan)
    nz = den > 0.0
    out[nz] = num[nz] / den[nz]
    return out


def quantlg_250(close, offset=None, **kwargs):
    """Indicator: lag-1 autocorrelation of the 10%/90% quantile-hit process over 250 returns (QUANTLG)"""
    # Validate Arguments
    close = verify_series(close, W + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not finite or not positive has no logarithm: bad data, poisons the return
    # that straddles it (same guard as `polvar_100`, `otsu_60`).
    bad = ~(np.isfinite(c) & (c > 0.0))
    c_safe = np.where(bad, np.nan, c)

    # r_t = ln(close_t / close_(t-1)), the RATIO taken before the logarithm: a power-of-two
    # rescale of every close multiplies numerator and denominator by the same exact factor, so the
    # ratio -- and therefore the log and everything built from it -- comes back bit-identical
    # (the `otsu_60` / `polvar_100` anchor device, here needing no separate anchor variable at all
    # since both operands of the ratio are already scaled identically).
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = c_safe[1:] / c_safe[:-1]
    r = np.log(ratio)  # length n - 1; r[k] = ln(close[k+1] / close[k])

    n = len(c)
    lo = np.full(n, np.nan)
    hi = np.full(n, np.nan)
    n_windows = len(r) - W + 1

    if n_windows > 0:
        step = max(1, CHUNK_CELLS // W)
        for start in range(0, n_windows, step):
            end = min(start + step, n_windows)
            # windows[i] = r[start+i : start+i+W], the window ending at close index
            # (start + i) + W (W returns need W + 1 closes: the oldest close of the window is at
            # close index start + i, the newest at start + i + W).
            windows = sliding_window_view(r, W)[start:end]  # (chunk, W)
            valid = np.isfinite(windows).all(axis=1)
            if not valid.any():
                continue

            rows = windows[valid]
            s = np.sort(rows, axis=1)  # ascending; np.partition would also do, sort is simpler
            q_lo = s[:, K_LO - 1:K_LO]
            q_hi = s[:, K_HI - 1:K_HI]

            h_lo = (rows <= q_lo).astype(np.float64)
            h_hi = (rows <= q_hi).astype(np.float64)

            lo_rows = _lag1_autocorr(h_lo)
            hi_rows = _lag1_autocorr(h_hi)

            abs_idx = W + start + np.flatnonzero(valid)
            lo[abs_idx] = lo_rows
            hi[abs_idx] = hi_rows

    df = DataFrame({
        "QUANTLG_250_10": lo,
        "QUANTLG_250_90": hi,
        "QUANTLG_250_ASYM": lo - hi,
    }, index=close.index)

    # Offset
    if offset != 0:
        df = df.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    df.name = "QUANTLG_250"
    df.category = "statistics"

    return df


quantlg_250.__doc__ = \
"""Lag-1 autocorrelation of the 10%/90% quantile-hit process over 250 returns (quantilogram)

Whether the worst (QUANTLG_250_10) or the bottom-90%/complement-of-best (QUANTLG_250_90) returns
of the last 250 cluster in time (positive) or alternate with other days (negative), plus their
difference (QUANTLG_250_ASYM).

Source: Linton, O. and Whang, Y.-J. (2007), "The quantilogram: With an application to evaluating
directional predictability", Journal of Econometrics 141(1): 250-282 (DOI
10.1016/j.jeconom.2007.01.004, metadata confirmed in Crossref); the quantilogram is the
autocorrelation of the quantile-hit process. Found in the description of hctsa's `CO_Quantilogram`
(GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc. Interface 10(83): 20130048), read for its
description only, no hctsa code used (issue #504):

    QUANTLG_a = sum_t (h_t - hbar)(h_(t+1) - hbar) / sum_t (h_t - hbar)^2,  h_t = 1(r_t <= q_a)

Departures from hctsa's description, each the issue-writer's choice: input is log returns over a
fixed 250-return window (a 10% tail holds only 10 hits at 100 returns, too few for a lag-1
autocorrelation); the hit process is centred at its sample mean (hbar), as hctsa's description
states, not at alpha (the difference is of order 1/W); alpha = 0.10 and 0.90 at lag 1; the
asymmetry column is new.

Because the lag-1 autocorrelation of a binary series and of its COMPLEMENT (1 - h) are identical
(the demeaned series only flips sign: `(1-h) - (1-hbar) = -(h-hbar)`, and the product of two
negated terms is unchanged, as is the sum of squares), `QUANTLG_250_90`'s hit process -- the
bottom 90% of returns, by the formula above -- reads the SAME autocorrelation as its complement,
the top 10% ("best") days. This is what makes alpha = 0.90 answer the "best 10%" half of the
issue's own question without a separate "r_t >= q_a" branch.

    r_t  = ln(close_t / close_(t-1)), the window's 250 returns, oldest to newest (needs 251
           closes)
    q_a  = the round-half-up(a*250)-th smallest return of the window (25th at alpha 0.10, 225th
           at alpha 0.90); a tie at q_a is a hit
    hbar = mean(h) over all 250 values of the window
    QUANTLG_250_10   = sum_{t=1}^{249} (h_t-hbar)(h_(t+1)-hbar) / sum_{t=1}^{250} (h_t-hbar)**2,
                       at alpha 0.10
    QUANTLG_250_90   = the same sum, at alpha 0.90
    QUANTLG_250_ASYM = QUANTLG_250_10 - QUANTLG_250_90

Under independence the value is near 0 with a standard error near 1/sqrt(250) = 0.063 (the issue's
own number, not used here as a test -- "existence, not evidence").

Causal: bar T reads only closes T - 250 .. T, via a trailing `sliding_window_view`.

Scale-free: every return is `r_t = ln(close_t / close_(t-1))`, a ratio of two values of the SAME
series taken before the logarithm -- under an exact power-of-two price rescale `f`,
`(f*close_t)/(f*close_(t-1))` is bit-identical to `close_t/close_(t-1)` (the `otsu_60` /
`polvar_100` anchor device, here with no separate anchor variable needed since both operands of
every ratio are already scaled identically). `h_t` depends only on where `r_t` sits among the
window's own order statistics, and both the numerator and denominator of QUANTLG are built purely
from `h` and its own mean, so the whole column is invariant under any strictly increasing
transform of returns in real arithmetic, and bit-identical under a power-of-two close rescale.
Autocorrelations, in `[-1, 1]`.

NaN until 251 closes exist; NaN when any close in the 251-close window is not finite or not
positive (no logarithm, poisoning the return that straddles it); NaN when the window's `h` values
are all equal (the denominator sum is 0) -- the issue's own rule, no epsilon floor.

Cost: O(W log W) per bar for the quantile (one `np.sort` per window), O(W) for the two sums;
vectorised over a sliding window view of the return series with `numpy.lib.stride_tricks.
sliding_window_view` and `np.sort` along the last axis, processed in fixed-size chunks to bound
memory (the device `otsu_60` / `polvar_100` already use) -- no per-bar Python loop.

Calculation:
    Fixed: W = 250 (returns), alpha_lo = 0.10, alpha_hi = 0.90, lag = 1
    r[t]   = ln(close[t] / close[t-1]), t = T-249 .. T   (250 returns of the window ending at T)
    q_a    = the round-half-up(a*250)-th smallest of r
    h_a[t] = 1 if r[t] <= q_a else 0
    hbar_a = MEAN(h_a)
    QUANTLG_250_a[T] = SUM_{t=1}^{249} (h_a[t]-hbar_a)*(h_a[t+1]-hbar_a)
                       / SUM_{t=1}^{250} (h_a[t]-hbar_a)**2
    QUANTLG_250_10[T]   = QUANTLG_250_a[T] at a = 0.10
    QUANTLG_250_90[T]   = QUANTLG_250_a[T] at a = 0.90
    QUANTLG_250_ASYM[T] = QUANTLG_250_10[T] - QUANTLG_250_90[T]

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.DataFrame: QUANTLG_250_10, QUANTLG_250_90, QUANTLG_250_ASYM -- autocorrelations in
        [-1, 1], scale-free
"""
