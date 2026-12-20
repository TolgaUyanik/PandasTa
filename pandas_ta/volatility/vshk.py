# -*- coding: utf-8 -*-
"""VSHK -- issue #671 (VSHK-11-63).

Source: Macrosynergy, "FX trades after volatility shocks" (2022-12-10):
"we calculate annualized standard deviations of returns based on an
exponential moving average of daily returns with a half-time of 11 active
trading days. Then we calculate the percent change of this volatility metric
at the end of each trading day versus its three-month moving average. Any
change of more than 1/3 (33%) is defined as a significant shock." The post
says the lookback and threshold are practitioner judgment, not optimised.
The 1/3 threshold is a trading rule and is NOT part of the column. This does
not test predictive value; existence, not evidence (the issue's own words).

Issue-writer's choices, not the post's (each one disclosed in the issue):
returns are log returns; the exponentially weighted standard deviation uses
reliability weights (the bias-corrected form pandas gives with
`ewm(halflife=11).std()`); the three-month average is a SIMPLE mean of 63
values of the volatility series including today (the post names neither the
mean type nor the day count); volatility is NaN for its first 22 returns
(two half-lives) and wherever the variance is 0.

GATE A -- the issue's own formula, read directly:

    r_t     = ln(close_t / close_(t-1))
    a       = 1 - exp(-ln 2 / 11);  w_k = (1 - a)^k   (k bars back)
    m_t     = sum(w_k r_(t-k)) / sum(w_k)
    var_t   = sum(w_k (r_(t-k) - m_t)^2) / (sum(w_k) - sum(w_k^2) / sum(w_k))
    sigma_t = sqrt(252) * sqrt(var_t)       NaN before 22 returns, NaN if var_t = 0
    VSHK_t  = sigma_t / mean(sigma_(t-62..t)) - 1

`r.ewm(halflife=11, min_periods=22).std()` is that recursion: pandas'
`adjust=True` weights are `(1 - alpha)^k` with `alpha = 1 - exp(-ln 2 /
halflife)` over every observation so far, and its `bias=False` variance
divides by `sum(w) - sum(w^2) / sum(w)`. `tests/test_vshk.py` checks the
vectorised column against a plain Python double loop over the formula above
(no `ewm`, no `rolling`).

The return is `close / close.shift(1)` then `log`, NOT `log(close).diff()`:
a power-of-two rescale leaves the ratio bit-identical, whereas a difference
of two logs picks up the rounding of `log(k)`.

NaN RULES. NaN until 22 returns exist and 63 sigmas exist: first value at bar
index 84 (warm-up 85 bars) at the shipped defaults. A NaN or non-positive
close makes the return of its own bar and of the next bar NaN; sigma is
masked wherever its own return is NaN (pandas' ewm would otherwise hold the
last value through the gap), so a gap poisons the 63-bar mean forward through
its window.

ZERO VARIANCE. The issue wants NaN where the variance is 0. An exact `> 0`
test is not enough: on a constant-growth close (`100 * 1.001**t`) the true
variance is 0 but float64 rounding leaves a std near 1e-16, and the ratio of
two such residues is noise. The un-annualised std must therefore exceed
`_STD_FLOOR` = 1e-12. Side effect: a real std at or below that is also read
as 0.

CAUSALITY. `ewm` is a forward recursion, the return reads `close[t-1..t]`,
and the mean is a trailing `rolling` window: bar T reads only bars <= T.
`tests/test_vshk.py` proves it with a future-perturbation probe and a mutant
(`.shift(-1)` inserted before the final name write): the real module leaks 0
bars; the mutant leaks.

SCALE-FREE. `close * k` leaves `close_t / close_(t-1)` unchanged (bit-
identical for a power-of-two `k`), so every downstream step is unchanged.
The annualisation `sqrt(252)` cancels in the ratio and is kept only so that
`sigma` is the post's quantity.
"""
import numpy as np

from pandas_ta.utils import get_offset, verify_series

_STD_FLOOR = 1e-12  # rounding residue of a zero-variance stretch is ~1e-16


def vshk(close, half_life=None, length=None, offset=None, **kwargs):
    """Indicator: Volatility Shock (VSHK)"""
    # Validate Arguments
    half_life = float(half_life) if half_life and float(half_life) > 0 else 11
    length = int(length) if length and int(length) > 0 else 63
    warm = int(round(2 * half_life))  # returns needed before sigma exists
    close = verify_series(close, length + warm)
    offset = get_offset(offset)

    if close is None:
        return

    # Calculate Result
    valid = close.where(close > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.log(valid / valid.shift(1))
    r = r.replace([np.inf, -np.inf], np.nan)
    std = r.ewm(halflife=half_life, min_periods=warm).std()
    # ewm holds its last value through a NaN return; the issue wants NaN.
    sigma = np.sqrt(252) * std.where(r.notna() & (std > _STD_FLOOR))
    mean = sigma.rolling(length, min_periods=length).mean()
    with np.errstate(invalid="ignore", divide="ignore"):
        result = sigma / mean - 1
    result = result.replace([np.inf, -np.inf], np.nan)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        method = kwargs["fill_method"]
        if method in ("ffill", "pad"):
            result = result.ffill()
        elif method in ("bfill", "backfill"):
            result = result.bfill()
        else:  # a silent bfill on a typo would be a look-ahead
            raise ValueError(f"fill_method must be ffill/pad or bfill/backfill, not {method!r}")

    # Name & Category
    hl = int(half_life) if float(half_life).is_integer() else half_life
    result.name = f"VSHK_{hl}_{length}"
    result.category = "volatility"

    return result


vshk.__doc__ = \
"""Volatility Shock (VSHK)

How far the current short-memory volatility stands above (positive) or below
(negative) its own three-month average, as a fraction of that average: 0.33
means 33 percent above. Macrosynergy, "FX trades after volatility shocks"
(2022-12-10). The post's 1/3 "significant shock" threshold is a trading rule
and does not ship. See docs/VshkMeasured.md for the measured numbers and the
issue-writer's own choices disclosed in the module source above.

Calculation:
    Default Inputs:
        half_life=11, length=63
    r      = ln(close / close[1])
    sigma  = sqrt(252) * EWMSTD(r, halflife=half_life)   (reliability weights;
             NaN until 2 * half_life returns exist, NaN where the variance is 0,
             read as a std of at most 1e-12)
    VSHK   = sigma / SMA(sigma, length) - 1              (current bar included)

Args:
    close (pd.Series): Series of 'close's
    half_life (float): Half-life of the exponential weights. Default: 11
    length (int): Window of the simple mean of sigma. Default: 63
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): 'ffill'/'pad' or 'bfill'/'backfill'

Returns:
    pd.Series: VSHK_{half_life}_{length}, >= -1, unbounded above, scale-free.
        NaN until bar index 84 (85 bars) at the defaults, and while a NaN or
        non-positive close sits in the mean's window.
"""
