# -*- coding: utf-8 -*-
"""SHOCKSTATE -- issue #445. Source: Perry Kaufman, *Trading Systems and Methods*
(5th ed., Wiley 2013), ch. 14 "Behavioral Techniques", section "Conditional
Analysis of Shocks" (math source; no Pine/earlier author cited by the issue).

GATE A -- the issue's formula, verbatim, bar T the current bar:
    up shock:   close[T] - close[T-1] > k * ATR[T-30]
    down shock: close[T-1] - close[T] > k * ATR[T-30]
    loc[T] = (close[T] - low[T]) / (high[T] - low[T])
    ATR[s] = mean(TR[s-59] .. TR[s])          (60-bar simple mean, NOT this fork's
                                                Wilder-smoothed `atr`; the issue's
                                                explicit choice, citing #9)
    TR[T]  = max(high[T], close[T-1]) - min(low[T], close[T-1])
k=1.5 (`k`), zone=0.2 (`zone`), atr_length=60, atr_lag=30 are the issue's
parameters. SHOCKSTATE_UP_HI = up shock AND loc >= 1 - zone; SHOCKSTATE_UP_LO =
up shock AND loc <= zone; SHOCKSTATE_DN_HI / SHOCKSTATE_DN_LO mirror those for
a down shock. The shock-size comparison is strict (`>`); the zone comparison
is inclusive (`>=`, `<=`), both exactly as the issue states.

TR[T] is NaN on the first bar (no close[T-1]): `close.shift(1)` is NaN there,
and `np.maximum`/`np.minimum` propagate that NaN into TR[T] without any extra
masking. ATR[s] is the trailing 60-bar mean of TR, so it is NaN until TR has
60 non-NaN values behind it, i.e. s >= 60 (0-based: TR[1..60] all real).
ATR[T-30] = `atr.shift(30)`, so all four columns are NaN until T - 30 >= 60,
i.e. T >= 90 -- the 91st bar (0-based bar 90), matching the issue's "91 bars".
If ATR[T-30] == 0 there is no special case: the comparison is made exactly as
written, so any nonzero close move in the shock's direction is a shock (the
issue's explicit instruction).

When high[T] == low[T], `loc` is 0/0 and undefined; `rng > 0` gates every zone
test false in that case, so all four flags come out 0 (not NaN) on such a bar,
per the issue. Because up/down shock are mutually exclusive (a close move
cannot exceed `k * ATR` in both directions at once, for ATR >= 0) and the HI
/ LO zone tests are mutually exclusive (`loc` cannot be both >= 0.8 and <=
0.2), at most one of the four flags can be 1 on a given bar -- a direct
consequence of the formula, not separate code enforcing it.

CAUSALITY. Every term (`close[T]`, `close[T-1]`, `high[T]`, `low[T]`, and the
60-bar window feeding `ATR[T-30]`, which itself only reaches back from T-30)
reads bars <= T. `tests/test_shockstate.py` proves this with a
future-perturbation probe per column and a mutant that appends a one-bar
look-ahead (`.shift(-1)`) to the module's final write.

SCALE-FREE. Every comparison is a like-for-like price term against another
price term (a close-to-close move against `k` times a mean of true ranges;
`loc` is a ratio of price differences), so multiplying `high`/`low`/`close`
by one positive constant leaves every comparison's truth value unchanged --
a discrete {0, 1} output has no rounding to tolerate at the dyadic scales,
and `tests/test_shockstate.py` checks non-dyadic scales too.
"""
import numpy as np
import pandas as pd
from pandas import DataFrame
from pandas_ta.utils import get_offset, verify_series


def shockstate(high, low, close, k=None, zone=None, atr_length=None,
                atr_lag=None, offset=None, **kwargs):
    """Indicator: Kaufman Shock State (SHOCKSTATE)"""
    # Validate Arguments
    k = float(k) if k is not None and float(k) > 0 else 1.5
    zone = float(zone) if zone is not None and 0 < float(zone) < 0.5 else 0.2
    atr_length = int(atr_length) if atr_length and int(atr_length) > 0 else 60
    atr_lag = int(atr_lag) if atr_lag is not None and int(atr_lag) >= 0 else 30
    min_length = atr_length + atr_lag + 1
    high = verify_series(high, min_length)
    low = verify_series(low, min_length)
    close = verify_series(close, min_length)
    offset = get_offset(offset)

    if high is None or low is None or close is None:
        return

    # True Range: NaN on bar 0 (no prior close), via NaN's propagation through
    # np.maximum/np.minimum -- no separate masking needed.
    prior_close = close.shift(1)
    tr = pd.Series(
        np.maximum(high.to_numpy(), prior_close.to_numpy())
        - np.minimum(low.to_numpy(), prior_close.to_numpy()),
        index=close.index,
    )
    atr = tr.rolling(atr_length).mean()
    atr_lagged = atr.shift(atr_lag)
    valid = atr_lagged.notna()

    close_diff = close.diff()
    up_shock = close_diff > k * atr_lagged
    down_shock = (-close_diff) > k * atr_lagged

    rng = high - low
    has_range = rng > 0
    loc = (close - low) / rng
    hi_zone = has_range & (loc >= 1 - zone)
    lo_zone = has_range & (loc <= zone)

    up_hi = (valid & up_shock & hi_zone).astype(float)
    up_lo = (valid & up_shock & lo_zone).astype(float)
    dn_hi = (valid & down_shock & hi_zone).astype(float)
    dn_lo = (valid & down_shock & lo_zone).astype(float)
    for flag in (up_hi, up_lo, dn_hi, dn_lo):
        flag[~valid] = np.nan

    df = DataFrame({
        "SHOCKSTATE_UP_HI": up_hi,
        "SHOCKSTATE_UP_LO": up_lo,
        "SHOCKSTATE_DN_HI": dn_hi,
        "SHOCKSTATE_DN_LO": dn_lo,
    }, index=close.index)

    # Offset
    if offset != 0:
        df = df.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        df.fillna(method=kwargs["fill_method"], inplace=True)

    # Name & Category
    df.name = "SHOCKSTATE"
    df.category = "candles"

    return df


shockstate.__doc__ = \
"""Kaufman Shock State (SHOCKSTATE)

Four 0/1 flags for a close-to-close move larger than `k` times a lagged
60-bar simple-mean True Range ("a shock"), split by direction (up/down) and
refined by where the close sits in the day's high-low range (top/bottom
`zone`). From Perry Kaufman, *Trading Systems and Methods* (5th ed., Wiley
2013), ch. 14, "Conditional Analysis of Shocks" -- existence only, not a
claim of predictive value (issue #445).

Sources:
    Kaufman, Perry J. "Trading Systems and Methods", 5th ed., Wiley, 2013,
    ch. 14 "Behavioral Techniques" / "Conditional Analysis of Shocks".

Calculation:
    Default Inputs:
        k=1.5, zone=0.2, atr_length=60, atr_lag=30
    TR[T]  = max(high[T], close[T-1]) - min(low[T], close[T-1])
    ATR[s] = mean(TR[s - atr_length + 1] .. TR[s])     (simple mean, not Wilder's)
    up shock[T]   = close[T] - close[T-1] > k * ATR[T - atr_lag]
    down shock[T] = close[T-1] - close[T] > k * ATR[T - atr_lag]
    loc[T] = (close[T] - low[T]) / (high[T] - low[T])
    SHOCKSTATE_UP_HI = up shock   AND loc >= 1 - zone
    SHOCKSTATE_UP_LO = up shock   AND loc <= zone
    SHOCKSTATE_DN_HI = down shock AND loc >= 1 - zone
    SHOCKSTATE_DN_LO = down shock AND loc <= zone

    NaN until ATR[T - atr_lag] exists (91 bars at the default parameters).
    When high[T] == low[T], loc is undefined and all four flags are 0.

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    k (float): shock-size multiple of ATR. Default: 1.5
    zone (float): close-location-in-range threshold. Default: 0.2
    atr_length (int): bars averaged into the True Range mean. Default: 60
    atr_lag (int): bars the ATR is lagged before comparison. Default: 30
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.DataFrame: SHOCKSTATE_UP_HI, SHOCKSTATE_UP_LO, SHOCKSTATE_DN_HI,
        SHOCKSTATE_DN_LO -- each 0.0/1.0, scale-free, NaN during warm-up.
"""
