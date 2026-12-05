# -*- coding: utf-8 -*-
"""Supremum/quantile/conditional ADF of log price (SADF) -- issue #435 (SADF-100).

Source: Lopez de Prado, *Advances in Financial Machine Learning* (Wiley 2018),
17.4.2, giving the backward-expanding supremum ADF of Phillips, Shi and Yu,
"Testing for multiple bubbles", International Economic Review 2015 (17.4.2
proper), plus the book's own quantile summary (17.4.2.4) and conditional
summary (17.4.2.5).

    ADF(t0, t) = beta_hat / se(beta_hat)
    dy_s = alpha + beta * y_{s-1} + gamma * dy_{s-1} + e_s,  y = ln(close)
    SADF_t  = max over t0 of ADF(t0, t)
    QADF_t  = quantile_q of the ADF(t0, t) set
    QADFD_t = quantile_{q+v} - quantile_{q-v} of the same set
    CADFZ_t = (SADF_t - mean) / population_std of the values >= QADF_t

W = length = 100 and tau = min_length = 20 are the owner's choice of 2026-11-29
(tau follows the Phillips-Shi-Yu rule r0 = 0.01 + 1.8/sqrt(T), 19 bars at
T = 100; 20 is this port's +1 for the regression's own two-row loss). q = 0.95
and v = 0.025 are fixed, per the issue, not exposed as parameters -- they do
not appear in the column names. The book's "nc" ("only a constant") option is
read literally as an intercept with no time trend; this is an intercept,
diverging on purpose from the book's own code, which fits no constant at all
(owner's decision, issue #435).
"""
import warnings

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import DataFrame
from pandas_ta.utils import get_offset, verify_series

_Q = 0.95
_V = 0.025


def _adf_t_stats(y, n_val):
    """ADF(t0, t) for every t with `n_val` closes back to t0, vectorized over t.

    Rows s = t0 + 2 .. t (m = n_val - 2 of them): OLS of dy_s on [1, y_{s-1},
    dy_{s-1}]. Solved from the X'X / X'Y sums (one rank-one update per added
    row, not a per-window loop) via a 3x3 batched solve; se^2 uses the
    (beta, beta) entry of (X'X)^-1 and e'e = Y'Y - beta_hat' X'Y. A singular
    X'X or e'e <= 0 is skipped (NaN), per the issue.

    Returns an array of length len(y) - n_val + 1: index i is the t-statistic
    for the window ending at y-index i + n_val - 1.
    """
    win = sliding_window_view(y, n_val)   # (rows, n_val): closes t0 .. t
    d = np.diff(win, axis=1)              # (rows, n_val - 1): dy, t0+1 .. t
    dep = d[:, 1:]                        # dy_s,     s = t0+2 .. t
    x1 = win[:, 1:-1]                     # y_{s-1},  s = t0+2 .. t
    x2 = d[:, :-1]                        # dy_{s-1}, s = t0+2 .. t
    m = n_val - 2

    a = float(m)
    b = x1.sum(axis=1)
    c = x2.sum(axis=1)
    dd = (x1 * x1).sum(axis=1)
    e = (x1 * x2).sum(axis=1)
    f = (x2 * x2).sum(axis=1)
    p = dep.sum(axis=1)
    q = (x1 * dep).sum(axis=1)
    r = (x2 * dep).sum(axis=1)
    syy = (dep * dep).sum(axis=1)

    rows = b.shape[0]
    xtx = np.empty((rows, 3, 3))
    xtx[:, 0, 0], xtx[:, 0, 1], xtx[:, 0, 2] = a, b, c
    xtx[:, 1, 0], xtx[:, 1, 1], xtx[:, 1, 2] = b, dd, e
    xtx[:, 2, 0], xtx[:, 2, 1], xtx[:, 2, 2] = c, e, f
    xty = np.stack([p, q, r], axis=1)

    with np.errstate(invalid="ignore"):  # a NaN-poisoned row's det is NaN, caught by `bad` below
        det = np.linalg.det(xtx)
    bad = (det == 0.0) | ~np.isfinite(det)
    xtx_safe = xtx.copy()
    xtx_safe[bad] = np.eye(3)
    inv = np.linalg.inv(xtx_safe)
    beta_hat = np.einsum("rij,rj->ri", inv, xty)
    rss = syy - np.einsum("ri,ri->r", beta_hat, xty)
    inv_bb = inv[:, 1, 1]

    with np.errstate(invalid="ignore", divide="ignore"):
        se2 = (rss / (m - 3)) * inv_bb
        adf = beta_hat[:, 1] / np.sqrt(se2)

    valid = (~bad) & (rss > 0) & (se2 > 0)
    return np.where(valid, adf, np.nan)


def sadf(close, length=None, min_length=None, offset=None, **kwargs):
    """Indicator: Supremum/Quantile/Conditional ADF of log price (SADF)"""
    # Validate Arguments
    # m = min_length - 2 regression rows must leave a residual degree of freedom (m > 3)
    length = int(length) if length and int(length) > 5 else 100
    # The 20 fallback must never exceed `length` (length can be as small as 6):
    # min(20, length) always satisfies 5 < min_length <= length since length > 5.
    min_length = int(min_length) if min_length and 5 < int(min_length) <= length else min(20, length)
    close = verify_series(close, length)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    n = c.size
    usable = c[np.isfinite(c) & (c > 0)]
    if usable.size == 0: return
    # Log of a ratio to a fixed anchor (the first usable close), not ln(close)
    # directly (kalman_trend's pattern): a constant price factor then cancels
    # in the division itself, so x8/x64 are bit-identical (power-of-two
    # scaling is exact in floating point).
    with np.errstate(divide="ignore", invalid="ignore"):
        y = np.log(c / usable[0])
    y[~np.isfinite(y)] = np.nan  # a non-positive or NaN close poisons every window through it

    mat = np.full((length - min_length + 1, n), np.nan)
    for k in range(min_length, length + 1):
        if n < k:
            continue
        mat[k - min_length, k - 1:] = _adf_t_stats(y, k)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)  # all-NaN columns, by design
        sadf_vals = np.nanmax(mat, axis=0)
        q_lo = np.nanquantile(mat, _Q - _V, axis=0)
        q_hi = np.nanquantile(mat, _Q + _V, axis=0)
        q_mid = np.nanquantile(mat, _Q, axis=0)
        tail = np.where(mat >= q_mid[None, :], mat, np.nan)
        c_t = np.nanmean(tail, axis=0)
        d_t = np.nanstd(tail, axis=0, ddof=0)

    qadfd_vals = q_hi - q_lo
    with np.errstate(invalid="ignore", divide="ignore"):
        cadfz_vals = np.where(d_t > 0, (sadf_vals - c_t) / d_t, np.nan)

    # NaN until `length` closes exist, even though a shorter window alone would suffice:
    # the 81-member (default) set is fixed size once valid, never a partial one.
    warm = length - 1
    sadf_vals[:warm] = np.nan
    q_mid[:warm] = np.nan
    qadfd_vals[:warm] = np.nan
    cadfz_vals[:warm] = np.nan

    _props = f"_{length}_{min_length}"
    df = DataFrame({
        f"SADF{_props}": sadf_vals,
        f"QADF{_props}": q_mid,
        f"QADFD{_props}": qadfd_vals,
        f"CADFZ{_props}": cadfz_vals,
    }, index=close.index)

    # Offset
    if offset != 0:
        df = df.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    df.name = f"SADF{_props}"
    df.category = "statistics"

    return df


sadf.__doc__ = \
"""Supremum/quantile/conditional ADF of log price (SADF)

How explosive (bubble-like) the log price has been over the last `length`
bars: the largest Augmented Dickey-Fuller t-statistic over every
backward-expanding start point, plus a quantile and a tail-conditional
summary of the same set.

Source: Lopez de Prado, Advances in Financial Machine Learning (2018),
17.4.2, giving the backward-expanding sup ADF of Phillips, Shi and Yu,
"Testing for multiple bubbles", International Economic Review 2015
(17.4.2 itself); the quantile summary (17.4.2.4, QADF/QADFD) and the
conditional summary (17.4.2.5, CADFZ) are the book's own additions.
PandasTa issue #435 (SADF-100).

For the end bar t and a start bar t0, the sub-sample holds closes t0..t:
n = t - t0 + 1 of them, `min_length` <= n <= `length`. Over rows
s = t0 + 2 .. t (m = n - 2 of them):

    dy_s = alpha + beta * y_{s-1} + gamma * dy_{s-1} + e_s,   y = ln(close)
    ADF(t0, t) = beta_hat / se(beta_hat)
    se^2 = (e'e / (m - 3)) * [(X'X)^-1]_(beta, beta)

SADF_t is the max of the ADF(t0, t) set (81 values at the defaults); QADF_t
its q = 0.95 quantile (linear interpolation, numpy's default); QADFD_t the
quantile(q + v) - quantile(q - v) spread, v = 0.025; CADFZ_t the z-score of
SADF_t against the mean and population standard deviation (ddof = 0) of the
values >= QADF_t, NaN when that population's spread is 0.

W = length = 100 and tau = min_length = 20 are the owner's choice of
2026-11-29 (tau follows the Phillips-Shi-Yu rule r0 = 0.01 + 1.8/sqrt(T), 19
bars at T = 100; 20 is this port's +1 for the regression's own two-row loss).
q and v are fixed at 0.95 and 0.025, per the issue, and are not parameters --
they do not appear in the column names. The book's "nc" ("only a constant")
option is read literally, as an intercept with no time trend; this diverges
on purpose from the book's own code, which fits no constant at all (owner's
decision, issue #435).

Causal: bar T reads closes T - length + 1 .. T only. Scale-free: the
intercept absorbs the log shift of close * k, so a constant price factor
leaves beta_hat, se and every t-statistic unchanged in exact arithmetic;
`y` is computed as ln(close / first usable close), not ln(close) directly,
so that cancellation is bit-exact in floating point too for a power-of-two
k (x8, x64 bit-identical; x10, x3.7 within ~1e-12). A start point whose
X'X is singular or whose e'e <= 0 is skipped (excluded from the set, not
counted as NaN among 81); the summaries use
whatever is left, NaN if nothing is. A close that is NaN or <= 0 poisons
every window it falls inside (NaN propagates through the window's sums).
Output is NaN until `length` closes exist, even on bars where a shorter
window alone would already be computable: the start-point set is a fixed
size once valid, never a partial one.

Cost: `length - min_length + 1` small regressions per bar (81 at the
defaults), solved from accumulated X'X / X'Y sums rather than a per-window
loop; each window length's set of regressions (one end bar each) is
vectorized across the whole series.

Calculation:
    Default Inputs:
        length=100, min_length=20
    y_i = ln(close_i)
    for n in min_length .. length:
        t0 = t - n + 1
        regress dy_s on [1, y_(s-1), dy_(s-1)], s = t0 + 2 .. t
        ADF(t0, t) = beta_hat / se(beta_hat)
    SADF  = max(ADF set)
    QADF  = quantile(ADF set, 0.95)
    QADFD = quantile(ADF set, 0.975) - quantile(ADF set, 0.925)
    CADFZ = (SADF - mean(v >= QADF for v in ADF set)) / std(v >= QADF for v in ADF set, ddof=0)

Args:
    close (pd.Series): Series of 'close's
    length (int): Longest backward-expanding window (W), > 5. Default: 100
    min_length (int): Shortest backward-expanding window (tau), 5 < min_length
        <= length. Default: 20
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.DataFrame: SADF, QADF, QADFD, CADFZ columns
"""
