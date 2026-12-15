# -*- coding: utf-8 -*-
"""SEASON -- issue #439. Source: Alexander Elder, *The New Trading for a
Living* (Wiley, 2014), chapter "Indicator Seasons", crediting Martin Pring:

    season_t = 1 if X rising and X <= 0      (spring)
               2 if X rising and X > 0       (summer)
               3 if X falling and X > 0      (autumn)
               4 if X falling and X <= 0     (winter)

with X = the MACD histogram (12, 26, 9). The book leaves a flat bar
(X_t == X_(t-1)) and an exact zero unassigned; per the issue, a flat bar
carries the season over from t-1 (NaN if there is none to carry) and
X_t <= 0 counts as below.
"""
import numpy as np
from pandas import Series
from pandas_ta.momentum.macd import macd
from pandas_ta.utils import get_offset, verify_series


def _season_codes(x):
    """season_t from X_t, X_(t-1) only -- bars <= t, so the recursion into
    season[t-1] (the flat-bar carry-over) stays causal. `x` is a 1-D array;
    returns a same-length float array (NaN where unassigned)."""
    n = len(x)
    season = np.full(n, np.nan)
    for t in range(1, n):
        prev_x, cur_x = x[t - 1], x[t]
        if np.isnan(prev_x) or np.isnan(cur_x):
            continue
        if cur_x > prev_x:
            season[t] = 1.0 if cur_x <= 0 else 2.0
        elif cur_x < prev_x:
            season[t] = 3.0 if cur_x > 0 else 4.0
        else:
            season[t] = season[t - 1]  # flat: carry over, NaN if nothing to carry
    return season


def seasons(close, fast=None, slow=None, signal=None, offset=None, **kwargs):
    """Indicator: Indicator Seasons (SEASON), after Elder/Pring"""
    # Validate arguments
    fast = int(fast) if fast and int(fast) > 0 else 12
    slow = int(slow) if slow and int(slow) > 0 else 26
    signal = int(signal) if signal and int(signal) > 0 else 9
    if slow < fast:
        fast, slow = slow, fast
    close = verify_series(close, max(fast, slow, signal))
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result: X = MACD histogram; rising/falling from X_t vs X_(t-1),
    # above/below from X_t's own sign. A flat bar carries the prior season
    # over (bars <= t only: season[t-1] was itself built the same way).
    hist = macd(close, fast=fast, slow=slow, signal=signal)[f"MACDh_{fast}_{slow}_{signal}"]
    season = _season_codes(hist.to_numpy())
    result = Series(season, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = f"SEASON_{fast}_{slow}_{signal}"
    result.category = "momentum"

    return result


seasons.__doc__ = \
"""Indicator Seasons (SEASON)

Alexander Elder's four-phase read of an oscillator's slope and side of its
centre line, from *The New Trading for a Living* (Wiley, 2014), chapter
"Indicator Seasons", crediting Martin Pring. Applied here to the MACD
histogram (12, 26, 9), the book's own example; Elder notes most centre-line
indicators admit the same reading. This is existence, not evidence: no claim
of predictive value is made or tested.

Calculation:
    Default Inputs:
        fast=12, slow=26, signal=9
    X = MACD histogram(fast, slow, signal)
    rising:  X[t] >  X[t-1]
    falling: X[t] <  X[t-1]
    flat:    X[t] == X[t-1]  -> season[t] = season[t-1] (carried over)
    above:   X[t] >  0
    below:   X[t] <= 0       (the book leaves exact zero unassigned; this
                               is the issue's choice)

    season = 1 (spring: rising, below) | 2 (summer: rising, above)
           | 3 (autumn: falling, above) | 4 (winter: falling, below)

Args:
    close (pd.Series): Series of 'close's
    fast (int): The MACD's short period. Default: 12
    slow (int): The MACD's long period. Default: 26
    signal (int): The MACD's signal period. Default: 9
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: integer code in {1, 2, 3, 4} (NaN during the MACD histogram's
    own warm-up, and on a flat first bar with no earlier season to carry). A
    cyclic phase label, not an ordinal scale.
"""
