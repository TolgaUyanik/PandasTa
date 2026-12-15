# -*- coding: utf-8 -*-
import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# Fixed by issue #453 (HLZ-100), not tunable arguments: Wh = 100 (the half-life
# regression window) and Lmin = 5 (the lookback floor) are the issue-writer's
# choice, so the column name is the fixed string "HLZ_100" rather than built
# from a keyword, matching corrdim_100's pattern of baking a fixed number into
# the name.
WH = 100          # Wh: closes feeding the half-life regression
PAIRS = WH - 1    # 99 (y_(s-1), dy_s) pairs, s = t - 98 .. t
LMIN = 5          # Lmin: lookback floor


def _slope(c):
    """OLS slope of dy_s on y_(s-1) over each `PAIRS`-pair window of `c`,
    O(n): rolling cov / rolling var. NaN where the window is singular (every
    y_(s-1) in it bit-identical -- tested exactly, not by `var > 0`: a flat
    window followed by a move can leave a non-zero rounding residue in a
    rolling variance on some pandas versions, the defect this package's
    `halflife` module measured and fixed first)."""
    finite = c[np.isfinite(c)]
    # Shift-invariant, so subtracting the slice's first close changes nothing
    # but the size of the sums' rounding.
    x = Series(c - (finite[0] if finite.size else 0.0))
    prev = x.shift(1)
    change = x.diff()
    sxy = change.rolling(PAIRS, min_periods=PAIRS).cov(prev)
    sxx = prev.rolling(PAIRS, min_periods=PAIRS).var(ddof=1)
    flat = (prev.rolling(PAIRS, min_periods=PAIRS).max()
            == prev.rolling(PAIRS, min_periods=PAIRS).min())
    with np.errstate(divide="ignore", invalid="ignore"):
        return (sxy / sxx).where(~flat & (sxx > 0)).to_numpy()


def _lookback(close):
    """Lb_t: the rounded, clipped half-life of mean reversion fitted on the
    trailing `WH` closes (Chan 2013, ch. 2, Examples 2.4-2.5).

    dy_s = alpha + lam * y_(s-1) + e_s, fitted by OLS over the `PAIRS` pairs
    s = t - 98 .. t (y = close). lam is the rolling-window OLS slope,
    Cov(y_(s-1), dy_s) / Var(y_(s-1)); the window is singular or lam >= 0 ->
    NaN. Otherwise HL = -ln(2) / lam, always > 0 since lam < 0, rounded half
    up and clipped to [Lmin, Wh].

    An online rolling sum carries the rounding of every value that has left
    the window, so `_slope` is called in independent blocks of `4 * PAIRS`
    bars rather than once over the whole series: each block's slice starts
    `PAIRS` closes early (a warm-up discarded below) and is re-centered on
    its own first close, so a residue lasts at most to the next block --
    the same hazard and the same fix as this package's `halflife` module,
    reimplemented here rather than imported, since `hlz_100`'s NaN rule
    (lam >= 0) differs from `halflife`'s (outside -1 < lam < 0)."""
    c = close.to_numpy(dtype=float)
    block = 4 * PAIRS
    lam = np.full(c.size, np.nan)
    for start in range(0, c.size, block):
        lo = max(0, start - PAIRS)
        lam[start:start + block] = _slope(c[lo:start + block])[start - lo:]
    with np.errstate(divide="ignore", invalid="ignore"):
        hl = np.where(lam < 0, -np.log(2.0) / lam, np.nan)
        lb = np.floor(hl + 0.5)   # halves rounded up; hl > 0 throughout
    lb = np.clip(lb, LMIN, WH)
    return Series(lb, index=close.index)


def _window_stats(c, length):
    """Rolling mean/STD (ddof=1) of `c` over a window of `length`, in
    independent blocks of `4 * length` bars -- the same carried-rounding
    hazard and fix as `_slope`: an unblocked online rolling sum carries the
    rounding of every value that has left the window, which a large
    mid-series price move (not merely a hostile synthetic fixture -- a
    split or a redenomination) can make material. STD is exactly 0
    wherever the window is exactly flat, tested directly rather than
    trusted from the rolling algorithm's own residue."""
    block = 4 * length
    n = c.size
    mean = np.full(n, np.nan)
    std = np.full(n, np.nan)
    for start in range(0, n, block):
        lo = max(0, start - length)
        sl = c[lo:start + block]
        finite = sl[np.isfinite(sl)]
        base = finite[0] if finite.size else 0.0
        x = Series(sl - base)
        m = x.rolling(length, min_periods=length).mean().to_numpy()
        s = x.rolling(length, min_periods=length).std(ddof=1).to_numpy()
        flat = (x.rolling(length, min_periods=length).max().to_numpy()
                == x.rolling(length, min_periods=length).min().to_numpy())
        s = np.where(flat, 0.0, s)
        mean[start:start + block] = (m + base)[start - lo:]
        std[start:start + block] = s[start - lo:]
    return mean, std


def hlz_100(close, offset=None, **kwargs):
    """Indicator: Chan half-life mean-reversion Z-Score (HLZ)"""
    # Validate Arguments
    close = verify_series(close, WH)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    lb = _lookback(close)
    c = close.to_numpy(dtype=float)
    out = np.full(c.size, np.nan)
    live = lb.to_numpy()
    for length in np.unique(live[~np.isnan(live)]).astype(int):
        mask = live == length
        mean, std = _window_stats(c, length)
        with np.errstate(divide="ignore", invalid="ignore"):
            z = np.where(std != 0, (c - mean) / std, np.nan)
        out[mask] = z[mask]
    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = f"HLZ_{WH}"
    result.category = "statistics"

    return result


hlz_100.__doc__ = \
"""Chan half-life mean-reversion Z-Score (HLZ)

The z-score of price against its own moving average, where the averaging
length is re-fit every bar as the rounded half-life of mean reversion.

Source: Ernest P. Chan, "Algorithmic Trading: Winning Strategies and Their
Rationale" (Wiley, 2013), ch. 2 "The Basics of Mean Reversion", section
"Half-Life of Mean Reversion", Examples 2.4 and 2.5 -- the Ornstein-Uhlenbeck
half-life (dy_s = alpha + lam * y_(s-1) + e_s by OLS, HL = -ln(2) / lam) used
as a moving-average/standard-deviation lookback, per PandasTa issue #453
(HLZ-100). Chan fits the regression on the whole sample and trades the
NEGATIVE of the z-score, and flags the look-ahead of a whole-sample fit
himself; this port fits on a trailing window instead and ships the z-score
with its own sign, (close - mean) / std, not its negative -- the issue's own
choices, along with the window (Wh = 100), the lookback floor (Lmin = 5),
price level rather than log price, and a sample standard deviation (ddof = 1).
This indicator tests only that the column exists and is computed as defined,
not that it has any predictive value.

Causal: bar T's regression reads only closes T - 99 .. T (100 closes, 99
pairs), and its SMA/STD window reads only closes ending at T. No shift, no
`.shift(-k)`, measured by a future-perturbation mutant test in
`tests/test_hlz_100.py`.
Scale-free: both the regression slope (a ratio of a covariance and a
variance, each scaling by k^2 under close * k) and the z-score (a ratio of a
difference and a standard deviation, each scaling by k) are invariant under
rescaling; bit-identical under a power-of-two rescale (k = 8, 64) and within
tolerance otherwise (k = 10, 3.7) -- measured in `tests/test_hlz_100.py`.
NaN until `Wh` = 100 closes exist, when the regression window is singular
(every y_(s-1) in it bit-identical) or when its slope lam is >= 0 (not
mean-reverting -- expected to be frequent on trending names, the share of
NaN bars is reported in `docs/Hlz100Measured.md`), and when the resulting
SMA/STD window's standard deviation is exactly 0. Both halves' rolling sums
-- the regression's (`_lookback`, blocks of `4 * (Wh - 1)` bars) and the
SMA/STD's (`_window_stats`, blocks of `4 * Lb` bars) -- are computed in
independent blocks rather than once over the whole series, so a large
mid-series price move cannot leave a rounding residue past the block (or
blocks) close enough to span it: bars several block-widths later are
unaffected (measured at 1.97e-13 for a 5-order-of-magnitude collapse,
matching this package's `halflife` module's own disclosed figure for the
same hazard and magnitude), while a bar clear of the move but close enough
that its own block may still span it is bounded, not unbounded, but can
still be sizable at an extreme magnitude (0.67% measured at that same
5-order-of-magnitude
collapse -- real OHLCV data is adjusted for splits upstream of this
library and does not present a move that large; see
`docs/Hlz100Measured.md`, "Hostile input").

Calculation:
    Default Inputs:
        Wh=100, Lmin=5
    y_s      = close_s
    dy_s     = y_s - y_(s-1)
    lam      = rolling OLS slope of dy_s on y_(s-1), over s = t - 98 .. t
    HL       = -ln(2) / lam                       if lam < 0, else NaN
    Lb       = clip(round_half_up(HL), Lmin, Wh)
    HLZ_100  = (close_t - SMA(close, Lb)_t) / STD(close, Lb, ddof=1)_t

Args:
    close (pd.Series): Series of 'close's

Returns:
    pd.Series: HLZ_100, unbounded and scale-free
"""
