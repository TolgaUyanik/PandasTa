# -*- coding: utf-8 -*-
import numpy as np

from pandas_ta.utils import get_offset, verify_series


def tsmomv(close, length1=None, length2=None, length3=None, offset=None, **kwargs):
    """Indicator: Time-Series Momentum Vote (TSMOMV)"""
    # Validate Arguments
    length1 = int(length1) if length1 and int(length1) > 0 else 63
    length2 = int(length2) if length2 and int(length2) > 0 else 126
    length3 = int(length3) if length3 and int(length3) > 0 else 252
    longest = max(length1, length2, length3)
    close = verify_series(close, longest + 1)
    offset = get_offset(offset)

    if close is None:
        return

    # TSMOMV_t = (1/3) * sum(sign(close_t / close_(t-h) - 1) for h in (length1, length2,
    # length3)). Issue #475 also states the comparison may be read directly off the two
    # closes ("only whether the ratio is above, equal to or below 1 matters"): for a
    # positive price, close_t / close_(t-h) - 1 and close_t - close_(t-h) share the same
    # sign (the ratio form's denominator, close_(t-h), is always > 0), so the difference
    # form is used here -- no division. A positive rescale of both operands cannot REVERSE
    # a sign (IEEE-754 multiplication is correctly rounded and monotonic), so this is
    # scale-free; see Gate D below for why that is not the same as an unconditional
    # bit-identical guarantee at every scale.
    s1 = np.sign(close - close.shift(length1))
    s2 = np.sign(close - close.shift(length2))
    s3 = np.sign(close - close.shift(length3))
    tsmomv = (s1 + s2 + s3) / 3

    # Offset
    if offset != 0:
        tsmomv = tsmomv.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        tsmomv.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        tsmomv.fillna(method=kwargs["fill_method"], inplace=True)

    # Name and Categorize it
    tsmomv.name = f"TSMOMV_{length1}_{length2}_{length3}"
    tsmomv.category = "momentum"

    return tsmomv


tsmomv.__doc__ = \
"""Time-Series Momentum Vote (TSMOMV)

Issue #475. Equal-weighted vote of the sign of the 3-, 6- and 12-trading-month
(63-, 126- and 252-bar) returns, after the trend-following construction in
Quantpedia's "Trend-Following in the Times of Crisis" (2022-06-10) and
"100-Years of Multi-Asset Trend-Following" (2022-05-27), which the issue
attributes from memory to the time-series momentum of Moskowitz, Ooi and
Pedersen (Crossref returned only the 2011 SSRN record for that paper, so no
journal details are stated). Only the sign vote is taken from those posts;
their weighting, risk parity and rebalancing are not built here, nor is
Alpha Architect's related 50/50 moving-average/return-sign mix ("Trend
Following: The Epitome of No Pain, No Gain"), which is a different vote.
Horizons 63/126/252, no skipped month, equal weights and requiring all three
horizons before any value are the issue's own stated choices, not re-derived
from the Quantpedia posts (which this worktree cannot re-read; web access is
unavailable here).

Gate A. Source kind is `math`: the issue states the formula directly,
`s_h = sign(close_t / close_(t-h) - 1)`,
`TSMOMV_t = (1/3) * (s_63 + s_126 + s_252)`, so this is ported from that
formula, not from a prototype. `sign` is -1, 0 or +1 with `sign(0) = 0` (a
flat price over a horizon scores 0, not NaN) -- the issue's own explicit
rule, matched here because `numpy.sign(0.0) == 0.0`. The module computes the
equivalent difference form `sign(close_t - close_(t-h))` (see the inline
comment above): for a positive close, `close_t / close_(t-h) - 1` and
`close_t - close_(t-h)` have the same sign, since dividing by the positive
`close_(t-h)` never flips it, and the issue itself permits exactly this
direct comparison ("Compare close_t with close_(t-h) directly: only whether
the ratio is above, equal to or below 1 matters").

ASSUMPTION: the issue fixes the shipped defaults at 63/126/252 but does not
say whether the port must hard-code them. `length1`/`length2`/`length3` are
kept overridable, matching this repo's own convention for every neighbouring
math-sourced momentum port (`osap_intmom`, `osap_lrrev`, `osap_mrrev`), which
all ship overridable lengths with the issue's own values as defaults; the
column name still encodes whatever lengths are used.

Gate D: a positive rescale cannot reverse a sign (see the inline comment
above), so this is scale-free. That rules out a sign flip, not a rescaled
near-zero difference rounding to an exact tie under one scale and not
another -- a case not excluded in principle, though not observed on any
frame measured here. Bit-identical is asserted (and measured) for the
power-of-two scales, where the float multiply is exact; a tolerance is used
for the other scales, per `tests/test_tsmomv.py` and `docs/TsmomvMeasured.md`.

Calculation:
    Default Inputs:
        length1=63, length2=126, length3=252
    s_h = sign(close - close.shift(h)), h in (length1, length2, length3)
    TSMOMV = (s_length1 + s_length2 + s_length3) / 3

Args:
    close (pd.Series): Series of 'close's
    length1 (int): First lookback, in bars. Default: 63
    length2 (int): Second lookback, in bars. Default: 126
    length3 (int): Third lookback, in bars. Default: 252
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.Series: TSMOMV_{length1}_{length2}_{length3}, scale-free, a multiple
        of 1/3 between -1 and 1 (seven possible values: -1, -2/3, -1/3, 0,
        1/3, 2/3, 1). NaN until all three lookbacks have data (NaN for the
        first max(length1, length2, length3) bars), and NaN at any bar where
        close or any of the three lagged closes is NaN -- all three horizons
        are required for every value.
"""
