# -*- coding: utf-8 -*-
"""Zero-Crossing Period -- cycle length from interpolated zero crossings of a
highpassed close.

Source (issue #672, ZCPERIOD-A7): Dekalog, Dekalog Blog, "Zero Crossing
Frequency/Period Measuring Function" (2014-09-17; functions
`iq_zc_period_indicator_v1` and `_v1_1`) and "Inputs For Zero Crossing
Function" (2014-09-19; function `cycle_extractor`), C++ for Octave. (c)
Dekalog, no open licence: the mathematics is restated here with attribution
and NO code is copied. The code is the only definition the source gives, so
the definition below is the issue's restatement of it, line by line; the
choices the issue states as its own (not the source's) are marked "issue".
The source's "roofing filter" step is NOT done: the highpass runs
on the raw close (issue).
"""
import numpy as np
from pandas import DataFrame
from pandas_ta.utils import get_offset, verify_series

_DEFAULTS = (0.07, 50, 2.0, 100.0)


def _zc_period(x, alpha, warmup):
    """One stateful pass over `x`: returns the UNCLIPPED half- and
    quarter-cycle periods, NaN until the first value exists."""
    n = len(x)
    half = [np.nan] * n
    qtr = [np.nan] * n
    k_hp = (1.0 - alpha / 2.0) ** 2
    b1 = 2.0 * (1.0 - alpha)
    b2 = (1.0 - alpha) ** 2

    c1 = c2 = q1 = 0.0          # c[t-1], c[t-2], q[t-1]
    sgn_i = sgn_q = 0           # sign at t-1, once t >= warmup - 1
    prev = [None, None]         # time of the last crossing of I, of Q
    prev_any = None             # time of the last crossing of either
    h = k = np.nan              # the held period, half and quarter version

    for t in range(n):
        # Cycle (in-phase) signal and its bar-to-bar change (quadrature).
        c = 0.0 if t < 2 else k_hp * (x[t] - 2.0 * x[t - 1] + x[t - 2]) + b1 * c1 - b2 * c2
        q = c - c1

        if t == warmup - 1:
            sgn_i = (c > 0.0) - (c < 0.0)
            sgn_q = (q > 0.0) - (q < 0.0)
        elif t >= warmup:
            new_i = 1 if c >= 0.0 else -1
            new_q = 1 if q >= 0.0 else -1
            # First that applies: I up, I down, Q up, Q down. A sign of 0
            # (only possible at bar warmup - 1) is never a crossing.
            if new_i != sgn_i and sgn_i != 0:
                who, y0, y1 = 0, c1, c
            elif new_q != sgn_q and sgn_q != 0:
                who, y0, y1 = 1, q1, q
            else:
                who = -1
            sgn_i, sgn_q = new_i, new_q
            if who >= 0:
                # Linear interpolation between bars t-1 and t.
                ts = (t - 1) + y0 / (y0 - y1)
                if prev[who] is not None:
                    h = 2.0 * (ts - prev[who])
                prev[who] = ts
                if prev_any is not None:
                    k = 4.0 * (ts - prev_any)
                prev_any = ts
            half[t] = h
            qtr[t] = k

        c2, c1, q1 = c1, c, q

    return np.array(half), np.array(qtr)


def zcperiod(close, alpha=None, warmup=None, period_min=None, period_max=None, offset=None, **kwargs):
    """Indicator: Zero-Crossing Period (ZCPERIOD)"""
    # Validate Arguments
    alpha = float(alpha) if alpha and 0 < float(alpha) < 2 else _DEFAULTS[0]
    warmup = int(warmup) if warmup and int(warmup) >= 2 else _DEFAULTS[1]
    period_min = float(period_min) if period_min and float(period_min) > 0 else _DEFAULTS[2]
    period_max = float(period_max) if period_max else _DEFAULTS[3]
    if not period_min < period_max:  # an empty range would clip to a constant
        period_min, period_max = _DEFAULTS[2:]
    close = verify_series(close, warmup + 1)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    x = close.to_numpy(dtype=float)
    # The recursion carries its state forever, so a non-finite close would
    # poison every later bar: stop at the first one and leave the rest NaN.
    bad = np.flatnonzero(~np.isfinite(x))
    stop = int(bad[0]) if bad.size else len(x)
    half = np.full(len(x), np.nan)
    qtr = np.full(len(x), np.nan)
    half[:stop], qtr[:stop] = _zc_period(x[:stop].tolist(), alpha, warmup)

    suffix = f"A{alpha * 100:g}"
    if (warmup, period_min, period_max) != _DEFAULTS[1:]:
        suffix += f"_{warmup}_{period_min:g}_{period_max:g}"
    df = DataFrame({
        f"ZCPERIOD_HALF_{suffix}": np.clip(half, period_min, period_max),
        f"ZCPERIOD_QTR_{suffix}": np.clip(qtr, period_min, period_max),
    }, index=close.index)

    # Offset
    if offset != 0:
        df = df.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        df.fillna(method=kwargs["fill_method"], inplace=True)

    # Name and Categorize it
    df.name = f"ZCPERIOD_{suffix}"
    df.category = "cycles"

    return df


zcperiod.__doc__ = \
"""Zero-Crossing Period (ZCPERIOD)

The cycle period of the close, in bars, from how far apart the zero crossings
of a highpassed close and of its bar-to-bar change are, held between
crossings. Two columns: the half-cycle version (two trackers, one for the
in-phase signal and one for the quadrature signal) and the quarter-cycle
version (one tracker shared by both). Dekalog reports it is "a bit more
erratic" on real prices than on clean sine waves.

Sources:
    Dekalog, Dekalog Blog, "Zero Crossing Frequency/Period Measuring
    Function" (2014-09-17) and "Inputs For Zero Crossing Function"
    (2014-09-19). (c) Dekalog, no open licence; the mathematics is restated
    here, no code is copied. Issue #672.

Calculation:
    Default Inputs:
        alpha=0.07, warmup=50, period_min=2, period_max=100

    c[t] = (1 - a/2)^2 * (x[t] - 2 x[t-1] + x[t-2]) + 2 (1 - a) c[t-1]
           - (1 - a)^2 c[t-2],   c[0] = c[1] = 0,   x = close     (in-phase)
    q[t] = c[t] - c[t-1]                                          (quadrature)

    Sign from bar `warmup` on: +1 if the signal >= 0 else -1; the sign at bar
    warmup-1 is +1, -1 or 0 by > 0, < 0, == 0, and a 0 is never a crossing.
    A crossing at bar t is a sign different from the sign at t-1. Per bar
    only the first that applies is handled: I up, I down, Q up, Q down.
    Crossing time, y the signal that crossed:
        t* = (t - 1) + y[t-1] / (y[t-1] - y[t])
    HALF: P = 2 * (t* - previous crossing of the SAME signal).
    QTR:  P = 4 * (t* - previous crossing of EITHER signal).
    The first crossing of a tracker only records its time. With no usable
    crossing, P is held; NaN until the first value; then clipped to
    [period_min, period_max].

    Choices that are the issue's, not the source's: the highpass runs on the
    raw close (the source's "roofing filter" is not restated); NaN where the
    source fills a default period of 20 for its first 50 bars; the clip.

Args:
    close (pd.Series): Series of 'close's
    alpha (float): Highpass coefficient, 0 < alpha < 2. Default: 0.07
    warmup (int): First bar whose sign is read; bars before are NaN. Default: 50
    period_min (float): Lower clip, in bars. Default: 2
    period_max (float): Upper clip, in bars. Default: 100. If period_min is
        not below period_max, both fall back to their defaults
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.DataFrame: ZCPERIOD_HALF_A7 and ZCPERIOD_QTR_A7 (the suffix is alpha
        in hundredths; a non-default warmup / period bounds are appended
        to it). A count of bars, so invariant under a rescaling of price --
        an ML feature as shipped. NaN from the first non-finite close on.
"""
