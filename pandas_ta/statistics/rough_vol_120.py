# -*- coding: utf-8 -*-
"""ROUGH_H_120 / ROUGH_VV_60 -- issue #451 (ROUGHH-120). Source: Gatheral, Jaisson and
Rosenbaum, "Volatility is rough" (Quantitative Finance, 2018), as read in ta4j's
`RoughVolatilityForecastStateIndicator` / `HurstExponentIndicator` (MIT licence): H from a
log-variogram regression on `ln(|r| + 1e-8)`, plus the spread of that same proxy. ta4j's EWMA
variance, forecast state and horizon term structure are NOT ported -- issue #451 takes only the
two standalone columns and their own NaN rule (a shared 120-bar warm-up, not ta4j's EWMA one).

    p_t          = ln(|r_t| + 1e-8), r_t = ln(close_t / close_(t-1))
    V_L[t]       = mean_i (p_i - p_(i-L))^2, i = t-length+1+L .. t (length - L pairs), L = 1..max_lag
    slope[t]     = OLS slope of ln(max(V_L[t], 1e-12)) on ln(L), ordinary least squares with intercept
    ROUGH_H_120  = clamp(slope / 2, 0.01, 0.49)
    ROUGH_VV_60  = population stdev (ddof=0) of p over the trailing vv_length values
"""
import numpy as np
from pandas import DataFrame, Series

from pandas_ta.utils import get_offset, verify_series

EPS = 1e-8  # the proxy's own additive floor inside |r_t| + EPS, ta4j's constant
VARIOGRAM_FLOOR = 1e-12  # V_L is floored at this before the log, ta4j's constant
H_MIN, H_MAX = 0.01, 0.49  # clamp band for slope / 2, ta4j's constants

MIN_MAX_LAG = 2  # a slope needs at least two (log L, log V_L) points
MIN_LENGTH = MIN_MAX_LAG + 1  # lag L needs `length - L` >= 1 pair, so length > max_lag


def _ols_slope(log_v, log_lag_c, denominator):
    """The per-row OLS slope of `log_v` (one column per lag) on the fixed, already-centred
    `log_lag_c`. Factored out so a test can inspect the RAW slope before the H clamp -- the row
    mean averages `max_lag` copies of the same float when every lag is degenerate, and for a
    non-power-of-two `max_lag` that average is not guaranteed to reproduce the input bit-exactly
    (the classic `(0.1+0.1+0.1)/3 != 0.1` shape), so the clamp, not a bit-exact zero, is what a
    degenerate-input test can actually rely on."""
    row_mean = log_v.mean(axis=1)
    return ((log_v - row_mean[:, None]) * log_lag_c).sum(axis=1) / denominator


def rough_vol_120(close, length=None, vv_length=None, max_lag=None, offset=None, **kwargs):
    """Indicator: Roughness of log-volatility (ROUGH_H_120 / ROUGH_VV_60)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 120
    vv_length = int(vv_length) if vv_length and int(vv_length) > 0 else 60
    max_lag = int(max_lag) if max_lag and int(max_lag) >= MIN_MAX_LAG else 10
    max_lag = min(max_lag, length - 1)  # the largest lag needs `length - max_lag` >= 1 pair
    close = verify_series(close, max(length, vv_length) + 1)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not a finite, positive float has no price ratio to take a logarithm of:
    # both it and the return that reads it are missing (issue's own rule, not just "non-finite r").
    valid_close = np.isfinite(c) & (c > 0)
    valid_pair = valid_close.copy()
    valid_pair[0] = False
    valid_pair[1:] &= valid_close[:-1]

    prev_c = np.empty_like(c)
    prev_c[0] = np.nan
    prev_c[1:] = c[:-1]
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        r = np.log(c / prev_c)
    # The issue's own rule: a non-finite r_t (not only a non-positive close) makes p_t NaN --
    # a subnormal close is not excluded by `valid_close` above, but a ratio of subnormals can
    # still overflow `c / prev_c` to +-inf, which this second guard catches.
    r = np.where(valid_pair & np.isfinite(r), r, np.nan)

    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.log(np.abs(r) + EPS)
    p_series = Series(p, index=close.index)

    lags = np.arange(1, max_lag + 1)
    log_lag = np.log(lags.astype(float))
    log_lag_c = log_lag - log_lag.mean()
    denominator = (log_lag_c ** 2).sum()

    log_v = np.empty((close.size, lags.size), dtype=float)
    for j, lag in enumerate(lags):
        diff = p_series - p_series.shift(int(lag))
        width = int(length - lag)  # pairs with both ends inside the window
        v = diff.pow(2).rolling(width, min_periods=width).mean().to_numpy()
        # np.maximum (not np.fmax) propagates NaN: a window touching a missing p stays NaN
        # rather than being read as "at the floor".
        log_v[:, j] = np.log(np.maximum(v, VARIOGRAM_FLOOR))

    # A plain (non-skipna) row mean inside _ols_slope: one NaN lag makes the whole row, and so
    # the slope, NaN.
    slope = _ols_slope(log_v, log_lag_c, denominator)

    h_values = np.where(np.isfinite(slope), np.clip(slope / 2.0, H_MIN, H_MAX), np.nan)
    h = Series(h_values, index=close.index)

    vv = p_series.rolling(vv_length, min_periods=vv_length).std(ddof=0)

    # Both columns share ROUGH_H_120's warm-up: NaN until `length` consecutive clean p's exist,
    # the issue-writer's choice over VOLVOL_60's own (shorter) warm-up.
    window_ok = (p_series.rolling(length, min_periods=length).count() == length).to_numpy()
    h = h.where(window_ok)
    vv = vv.where(window_ok)

    # Offset
    if offset != 0:
        h = h.shift(offset)
        vv = vv.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        h.fillna(kwargs["fillna"], inplace=True)
        vv.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        h.fillna(method=kwargs["fill_method"], inplace=True)
        vv.fillna(method=kwargs["fill_method"], inplace=True)

    # Name and Categorize it
    h.name = f"ROUGH_H_{length}"
    vv.name = f"ROUGH_VV_{vv_length}"
    h.category = vv.category = "statistics"

    df = DataFrame({h.name: h, vv.name: vv})
    df.name = f"ROUGHH_{length}_{vv_length}"
    df.category = "statistics"
    return df


rough_vol_120.__doc__ = \
"""Roughness of log-volatility (ROUGH_H_120, ROUGH_VV_60)

How rough the volatility path is over the last `length` bars, and how much that same
log-volatility proxy varies over the last `vv_length` bars.

`p_t = ln(|r_t| + eps)` is a proxy for log volatility, `r_t` the log return. Inside a rolling
window of `length` values of `p`, a log-variogram `V_L = mean (p_i - p_(i-L))^2` is built at every
lag `L = 1..max_lag`, floored at `VARIOGRAM_FLOOR` before taking its log (an exactly repeating `p`
stretch -- e.g. a run of identical closes, since `r_t = 0` makes every such `p_t` the same
`ln(eps)` -- has a mathematically zero variogram that is pure float rounding noise past this
floor, the same role `lean_hurst_100`'s `NOISE_FLOOR` plays on its own lagged differences). The
OLS slope of `ln(V_L)` on `ln(L)` is halved and clamped to `[H_MIN, H_MAX]` -- rough-volatility
theory (Gatheral, Jaisson, Rosenbaum 2018) reads this slope / 2 as the Hurst exponent of the
volatility path, which the paper measures at about 0.1 (far below a random walk's 0.5), hence the
narrow, low clamp band. `ROUGH_VV_60` is the population standard deviation of `p` itself over the
last `vv_length` bars: how much the log-volatility proxy has been moving, not its roughness.

Both columns are dimensionless: `p` is built from a log price RATIO, so a price rescale cancels
inside `r_t` before `p_t` is even formed.

Source: Gatheral, J., Jaisson, T., and Rosenbaum, M. (2018). "Volatility is rough." Quantitative
Finance, 18(6), 933-949, as read in ta4j (https://github.com/ta4j/ta4j, MIT licence) --
`HurstExponentIndicator` for the `ln(|r| + 1e-8)` proxy and the log-variogram / OLS-slope / clamp
construction, `RoughVolatilityForecastStateIndicator` for the 120-bar window, the 10-lag
variogram and the 1e-12 floor. ta4j wraps those two in a forecast state carrying an EWMA variance
and a multi-horizon term structure; none of that machinery, and none of its own (EWMA-driven)
warm-up, is ported here -- issue #451 takes H and the proxy spread as two standalone columns on a
single shared 120-bar warm-up, and chooses `ln|r|` as the roughness input (ta4j's fork-sibling
`lean_hurst_100` instead runs the same slope idea on log CLOSE). Neither the proxy nor the 10 lags
are fixed by the rough-volatility literature itself -- they are ta4j's modelling choices, carried
through as this port's parameters.

⚠ Existence, not evidence: issue #451 states plainly that nothing here tests whether `ROUGH_H_120`
or `ROUGH_VV_60` predicts anything. `docs/RoughVol120Measured.md` reports rho against
`LEAN_HURST_100_20` (for `ROUGH_H_120`) and `VOLVOL_20_14` (for `ROUGH_VV_60`), per the issue.

Causal: bar T reads closes T - length .. T only (`length` returns need `length` + 1 closes).
Scale-free: `r_t` is a log price ratio, bit-identical under a x8/x64 rescale (division cancels an
exact power-of-two factor); x10/x3.7 agree to a tight tolerance. NaN on the first `length` bars
and on any bar whose trailing `length` closes hold a close that is NaN, infinite, zero, negative
or subnormal -- a bad close takes out BOTH columns together, since `ROUGH_VV_60`'s own `vv_length`
window is deliberately widened to `ROUGH_H_120`'s.

Calculation:
    Default Inputs:
        length=120, vv_length=60, max_lag=10
    r_t         = ln(close_t / close_(t-1)); NaN if close_t or close_(t-1) is not a finite,
                  positive float
    p_t         = ln(|r_t| + 1e-8)
    V_L[t]      = mean_i (p_i - p_(i-L))^2, i = t - length + 1 + L .. t   (L = 1 .. max_lag)
    slope[t]    = OLS slope of ln(max(V_L[t], 1e-12)) on ln(L), L = 1 .. max_lag
    ROUGH_H     = clamp(slope / 2, 0.01, 0.49)
    ROUGH_VV    = population stdev (ddof=0) of p over the trailing vv_length values
    both NaN unless the trailing `length` values of p are all defined

Args:
    close (pd.Series): Series of 'close's
    length (int): The Hurst variogram window, and the shared warm-up for both columns. Must be
        greater than max_lag; a smaller or missing value falls back to the default. Default: 120
    vv_length (int): The vol-of-vol window for ROUGH_VV. Default: 60
    max_lag (int): The largest variogram lag. At least 2, and clamped to `length - 1` (the
        effective value is not in the column name, per issue #451's chosen names). A smaller or
        missing value falls back to the default. Default: 10
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.DataFrame: ROUGH_H_{length} in [0.01, 0.49], ROUGH_VV_{vv_length} >= 0, both dimensionless
"""
