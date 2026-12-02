# -*- coding: utf-8 -*-
"""Force Index Spike (FISPIKE) -- issue #452.

Source: Alexander Elder, *Come Into My Trading Room* (Wiley 2002), ch. 6,
"Force Index" and "Force Index -- Two-Day EMA"; Elder, *The New Trading for
a Living* (Wiley 2014), ch. 30, "Force Index", rule 5. Elder describes
spikes of the 2-day EMA of Force Index that exceed the "normal height" by a
multiple, without defining "normal height" and without the two books
agreeing on the threshold. This ships the ratio itself: the 2-bar EMA of
Force Index divided by the mean of its own same-sign values over the last
44 bars, so a spike reads as a multiple of its own recent same-direction
moves. No flag, no cap, no threshold -- those choices are the issue's, not
Elder's.

Formula (issue #452 body):
    FI_t = (close_t - close_(t-1)) * volume_t
    F2 = EMA(FI, 2), alpha = 2 / (2 + 1), seeded with the mean of FI's first
         two values, so F2 exists from the third bar (index 2) on
    FISPIKE_t = F2_t / mean(F2_s over the last 44 bars where F2_s > 0),  if F2_t > 0
              = F2_t / mean(|F2_s| over the last 44 bars where F2_s < 0), if F2_t < 0
              = 0,                                                       if F2_t == 0

The EMA is the plain recursive definition, not pandas' `.ewm`: a NaN input
(a NaN close or volume) poisons that bar's F2 and, through the recursion,
every F2 after it -- there is no reseed. That is also how "a NaN close or
volume inside the window gives NaN" (the issue's rule) falls out for free:
once a bar's F2 is NaN, every later 44-bar window that includes it is NaN
too, with no separate case to write.
"""
from collections import deque

import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series


def fispike(close, volume, ema_length=None, window=None, offset=None, **kwargs):
    """Indicator: Force Index Spike (FISPIKE)"""
    # Validate Arguments
    ema_length = int(ema_length) if ema_length and int(ema_length) > 0 else 2
    window = int(window) if window and int(window) > 0 else 44
    min_length = ema_length + window
    close = verify_series(close, min_length)
    volume = verify_series(volume, min_length)
    offset = get_offset(offset)
    if close is None or volume is None:
        return

    n = len(close)
    c = close.to_numpy(dtype=float)
    v = volume.to_numpy(dtype=float)

    # FI_t exists from bar 1 on (needs a previous close); NaN close/volume
    # propagates into FI through plain arithmetic.
    fi = np.full(n, np.nan)
    fi[1:] = (c[1:] - c[:-1]) * v[1:]

    alpha = 2.0 / (ema_length + 1)
    f2 = np.full(n, np.nan)
    valid = np.flatnonzero(~np.isnan(fi))
    if len(valid) >= ema_length:
        seed_pos = valid[ema_length - 1]
        f2[seed_pos] = fi[valid[:ema_length]].mean()
        prev = f2[seed_pos]
        for t in range(seed_pos + 1, n):
            x = fi[t]
            prev = np.nan if (np.isnan(prev) or np.isnan(x)) \
                else alpha * x + (1.0 - alpha) * prev
            f2[t] = prev

    # Sliding 44-bar window over F2: running sums of the positive values,
    # the negative magnitudes, and a count of NaNs currently inside it.
    out = np.full(n, np.nan)
    dq = deque()
    sum_pos = cnt_pos = sum_neg = cnt_neg = nan_cnt = 0.0
    for t in range(n):
        val = f2[t]
        dq.append(val)
        if np.isnan(val):
            nan_cnt += 1
        elif val > 0:
            sum_pos += val
            cnt_pos += 1
        elif val < 0:
            sum_neg += -val
            cnt_neg += 1

        if len(dq) > window:
            old = dq.popleft()
            if np.isnan(old):
                nan_cnt -= 1
            elif old > 0:
                sum_pos -= old
                cnt_pos -= 1
            elif old < 0:
                sum_neg -= -old
                cnt_neg -= 1

        if len(dq) == window:
            if nan_cnt > 0:
                continue  # stays NaN
            if val > 0:
                out[t] = val / (sum_pos / cnt_pos)
            elif val < 0:
                out[t] = val / (sum_neg / cnt_neg)
            else:
                out[t] = 0.0

    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = f"FISPIKE_{ema_length}_{window}"
    result.category = "volume"
    return result


fispike.__doc__ = \
"""Force Index Spike (FISPIKE)

Elder's Force Index, `FI = (close - close[1]) * volume`, 2-bar EMA'd, read
in units of its own typical same-direction height over the last 44 bars.
Source: Alexander Elder, *Come Into My Trading Room* (Wiley 2002), ch. 6;
*The New Trading for a Living* (Wiley 2014), ch. 30, rule 5. Elder's own
spike thresholds (8x/4x in 2002, 5x in 2014, both "for the past N bars")
disagree with each other and are never shipped here -- only the ratio.

Calculation:
    Default Inputs:
        ema_length=2, window=44
    FI = (close - close[1]) * volume
    F2 = EMA(FI, ema_length), alpha = 2 / (ema_length + 1), seeded with the
         mean of FI's first `ema_length` values (no further smoothing of
         that seed)
    for each bar t where F2 has `window` consecutive non-NaN values ending
    at t:
        FISPIKE[t] = F2[t] / mean(F2[s] for s in window if F2[s] > 0)   if F2[t] > 0
                   = F2[t] / mean(-F2[s] for s in window if F2[s] < 0)  if F2[t] < 0
                   = 0                                                 if F2[t] == 0

Args:
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    ema_length (int): Force Index EMA period. Default: 2
    window (int): Same-sign averaging window. Default: 44
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: New feature generated, signed, scale-free, NaN until
        `ema_length + window` bars exist (46 at the defaults).
"""
