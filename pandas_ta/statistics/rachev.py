# -*- coding: utf-8 -*-
"""RACHEV -- issue #472 (RACHEV-252). Source: Stoyanov, Rachev and Fabozzi (2005), as cited
by Quantpedia's "Avoid Equity Bear Markets with a Market Timing Strategy - Part 1" (not
looked up at Stoyanov/Rachev/Fabozzi itself -- Crossref was rate-limited when the issue was
written). That post uses alpha = beta = 0.5 on 200 days and reports a 0.987 correlation
between that RR(0.5, 0.5) signal and RSI(200) -- at 0.5 the ratio is close to a long RSI.
This port ships the issue's OWN choice, alpha = beta = 0.05 on 252 bars (12 observations per
tail), to get a real tail ratio rather than an RSI twin.

    r_t  = close_t / close_(t-1) - 1                      (simple return, risk-free rate 0)
    RR_t = mean(n_a largest of r_(t-L+1..t)) / abs(mean(n_b smallest of r_(t-L+1..t)))
    n_a  = max(1, floor(alpha * L)),  n_b = max(1, floor(beta * L))

Gate A (math source, no Pine/TA-Lib oracle): `tests/test_rachev.py` checks this module
against an independent `sorted(...)[:n]/[-n:]` loop and two hand-built windows, not a line
citation -- the same pattern as `ie_asym` (`docs/IeAsymMeasured.md`) and `pfe`
(`docs/PfeMeasured.md`).
"""
import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# A window of one return has no distinct "best" and "worst" tail to split --
# `n_a`/`n_b` would both collapse to that single return and the ratio would
# always read 1.0 (or NaN, since one return cannot be both >= 0 and < 0). Two
# is the smallest window where the best and worst fraction can differ.
MIN_LENGTH = 2
EXTRA_CLOSES = 1  # `length` returns need `length + 1` closes


def rachev(close, length=None, alpha=None, beta=None, offset=None, **kwargs):
    """Indicator: Rachev ratio (RACHEV)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 252
    alpha = float(alpha) if alpha and 0 < alpha <= 1 else 0.05
    beta = float(beta) if beta and 0 < beta <= 1 else 0.05
    close = verify_series(close, length + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # The issue's own floor: at least 1 observation per tail, so a short
    # window or a tiny alpha/beta still reads the single most extreme return
    # rather than an empty mean.
    n_a = max(1, int(np.floor(alpha * length)))
    n_b = max(1, int(np.floor(beta * length)))

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not a finite, normal, positive float (NaN, inf, zero,
    # negative, or subnormal such as 1e-310) is bad data: it has no return to
    # take, so it is missing -- the same discipline as `ts_q05_60`/`ts_kurt_60`.
    c = np.where(np.isfinite(c) & (c >= np.finfo(float).tiny), c, np.nan)
    px = Series(c, index=close.index)

    # Simple return, spelled as a price RATIO minus one: `8a / 8b` is the same
    # double as `a / b`, so a x2^k rescale cancels exactly rather than to
    # rounding. The one float failure left once both ends are finite, normal
    # and positive is OVERFLOW (1e-300 then 1e50 is an infinite ratio); such a
    # pair has no return to take, so it is silenced here and dropped next.
    with np.errstate(over="ignore"):
        r = px / px.shift(1) - 1.0
    r = r.where(np.isfinite(r))

    def _rachev_window(w):
        # `w` is the fixed-size (length,) raw window pandas hands `apply`;
        # `min_periods=length` below already means this is only ever called
        # once every one of its `length` entries is non-NaN -- a single
        # missing return in the window gets NaN from pandas without this
        # function running at all, which is the "missing return" NaN rule.
        s = np.sort(w)
        lower_mean = s[:n_b].mean()
        upper_mean = s[-n_a:].mean()
        # A non-losing lower tail has no loss to divide by -- the ratio has
        # no meaning there, so it is NaN rather than a sign flip or a huge
        # number from a near-zero denominator.
        if lower_mean >= 0:
            return np.nan
        return upper_mean / abs(lower_mean)

    rr = r.rolling(length, min_periods=length).apply(_rachev_window, raw=True)

    # Offset
    if offset != 0:
        rr = rr.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        rr.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    rr.name = f"RACHEV_{length}_{alpha}_{beta}"
    rr.category = "statistics"

    return rr


rachev.__doc__ = \
"""Rachev ratio (RACHEV)

The average of the best `alpha`-fraction of trailing returns divided by the size (absolute
value) of the average of the worst `beta`-fraction, over a rolling window of `length` simple
returns. Above 1: the window's right tail outweighs its left. Devised by Svetlozar Rachev,
defined as a ratio of two Conditional Value at Risk figures in Stoyanov, Rachev and Fabozzi
(2005) as cited by Quantpedia (that citation is not independently verified here -- Crossref
was rate-limited when PandasTa issue #472 was written).

Quantpedia's "Avoid Equity Bear Markets with a Market Timing Strategy - Part 1" describes the
same ratio at alpha = beta = 0.5 on 200 days and reports a 0.987 correlation between that
signal and RSI(200) -- at 0.5 the ratio is close to a long RSI rather than a tail statistic.
Issue #472 instead ships alpha = beta = 0.05 on 252 bars (12 observations per tail, the
issue-writer's own choice) to read the genuine tails rather than restate RSI. See
`docs/RachevMeasured.md` for the measured Spearman against `IEASYM_260_2.0`, `TS_Q05_60` and
`TS_KURT_60` -- the three comparators the issue names -- and against `RSI_14`.

Calculation:
    Default Inputs:
        length=252, alpha=0.05, beta=0.05
    r[t]        = close[t] / close[t-1] - 1
    n_a         = max(1, floor(alpha * length))
    n_b         = max(1, floor(beta * length))
    window      = r[t-length+1 .. t]
    upper_mean  = mean of the n_a LARGEST values in window
    lower_mean  = mean of the n_b SMALLEST values in window
    RACHEV[t]   = upper_mean / abs(lower_mean)   -- NaN if lower_mean >= 0

Args:
    close (pd.Series): Series of 'close's
    length (int): Returns per window. At least 2 -- a 1-return window cannot
        hold distinct best/worst tails. Default: 252
    alpha (float): Fraction of the window averaged for the upper (best)
        tail, in (0, 1]. `n_a = max(1, floor(alpha * length))`. Default: 0.05
    beta (float): Fraction of the window averaged for the lower (worst)
        tail, in (0, 1]. `n_b = max(1, floor(beta * length))`. Default: 0.05
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: RACHEV_{length}_{alpha}_{beta}, dimensionless and scale-free
        (a ratio of two return means); NaN until `length + 1` closes exist,
        NaN on any window holding a missing return (NaN, zero or negative
        close), and NaN whenever the window's worst `beta`-fraction is not,
        on average, a loss.
"""
