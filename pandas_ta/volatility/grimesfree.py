# -*- coding: utf-8 -*-
"""GRIMESFREE -- issue #467.

Source: Adam Grimes, *The Art and Science of Technical Analysis* (Wiley,
2012), ch. 3 "Using Indicators" and ch. 7, the Keltner channel discussion
and Table 7.1: a 20-period EMA +/- 2.25x the average true range, and a
"free bar" is a bar whose low is strictly above the upper band or whose
high is strictly below the lower band -- the whole bar lies outside the
channel. The channel descends from Chester Keltner; the free-bar flag is
Grimes's. The book states no ATR length: 20, the simple mean of true
range, and the EMA's SMA seed are the issue-writer's own choices, not
Grimes's. Table 7.1 reports a mean of 3.4% free bars for 496 large-cap
stocks -- this does not test predictive value; existence, not evidence
(the issue's own words).

GATE A -- the issue's own formula, read bar-by-bar:

    mid_t  = EMA(close, 20)_t
    band_t = 2.25 * ATR(20)_t
    free_t = +1 if low_t > mid_t + band_t
             -1 if high_t < mid_t - band_t
             0 otherwise

`EMA` is the fork's own `ema` (`pandas_ta.overlap.ema`): alpha = 2 /
(length + 1), seeded with the simple mean of the first `length` closes
(its own defaults, `adjust=False`, `sma=True`), first value at bar index
`length - 1` -- exactly the issue's own seeding rule.

`ATR(20)_t` is the SIMPLE mean of `TR_(t-19)..TR_t` (bar `t` included),
via `true_range(...).rolling(length, min_periods=length).mean()`. This is
explicitly NOT the fork's `atr()`, whose default `mamode="rma"` is a
pandas `ewm` smoothing -- the issue's own words. `true_range` (this
fork's `pandas_ta.volatility.true_range`) computes
`max(|high-low|, |high-close_(t-1)|, |close_(t-1)-low|)`, which is the
textbook identity for the issue's own `TR_t = max(high_t, close_(t-1)) -
min(low_t, close_(t-1))`: for `L <= H` and any `C`, `max(H, C) -
min(L, C)` equals the three-term max in every case (`L <= C <= H` gives
`H-L` both ways; `C > H` gives `C-L` both ways; `C < L` gives `H-C` both
ways). `true_range` is NaN on the first bar (no `close_(t-1)`), matching
the issue exactly. One caveat: `true_range`'s `high-low` term is actually
`non_zero_range(high, low)`, which adds `sys.float_info.epsilon` to the
WHOLE series the moment any single bar is flat (`high == low`) -- the
identity above is exact only up to that `2.2e-16`, below the ULP of
`band` at any realistic price (argued from float64 ULP math, not
separately measured with a flat-bar fixture).

Both comparisons are STRICT, per the issue.

CAUSALITY. `mid[t]` is `EMA`'s own seeded recursion, a function of
`close[<=t]` only. `ATR[t]` is a trailing `length`-bar rolling mean of
`true_range[<=t]`, itself a pointwise function of bars `t` and `t-1`. No
step reads an index greater than `t`. `tests/test_grimesfree.py` proves
this with a future-perturbation probe and a mutant (`.shift(-1)` on the
named result): the real module leaks 0 bars at every swept cut; the
mutant leaks 1 bar, the largest distance a `.shift(-1)` mutant can leak,
at the checkpoints the probe is sensitive to.

NaN RULES, per the issue's "Definition": NaN until both `mid` and `ATR`
exist -- bar index 20 (the 21st bar) at the shipped default -- and while
any input in either window is NaN. Getting there needs more than
`rolling(..., min_periods=length)`: `true_range`'s three terms are
combined with `concat(...).abs().max(axis=1)`, whose default
`skipna=True` drops a NaN gap term (`high - prev_close` /
`prev_close - low`) and returns the finite `non_zero_range(high, low)`
term instead, so a NaN `close` at `t-1` would otherwise leave `TR[t]`
finite and `min_periods` would never see a NaN to reject. This module
masks that itself -- `tr.where(high.notna() & low.notna() &
close.shift(1).notna())` before the rolling mean -- so a NaN `close`
DOES poison `ATR` forward through its `length`-bar window, as the issue
requires. `EMA`'s own `close.ewm(..., adjust=False).mean()` does the
OPPOSITE: pandas holds the last weighted average through a missing
observation and catches up, rather than propagating NaN forward
(measured in `docs/ElderEnvelopeMeasured.md`), so `mid` alone cannot
carry the rule for a NaN close after the seed -- the output mask adds
`close.isna()` directly, covering the one bar `ATR`'s window does not
yet reach on its own. One exception, inherited from `ema()` rather than
written here: a NaN among the first `length` closes -- inside the seed
window itself -- is skipped by `ema`'s SMA seed
(`close[0:length].mean()`, pandas default `skipna=True`) rather than
propagated, so the seed averages fewer than `length` closes; the column
is still NaN at bar `length - 1` via the ATR window regardless.

SCALE-FREE. For any `k > 0`: `EMA(k*close) = k*EMA(close)` (EMA is a
linear combination of closes); `true_range(k*high, k*low, k*close) =
k*true_range(high, low, close)` (every term inside the `max`/`min` is a
difference of two `k`-scaled prices); so `mid` and `band` both scale by
`k`, and `low_t > mid_t + band_t` is equivalent to `k*low_t > k*mid_t +
k*band_t` for `k > 0`. The flag depends on `high`, `low`, `close` only
through these `k`-invariant strict inequalities, up to the float64
rounding a real rescale multiply introduces (measured, not merely
argued, in `tests/test_grimesfree.py` and `docs/measure_grimesfree_cpu.py`).
"""
import numpy as np
import pandas as pd

from pandas_ta.overlap.ema import ema
from pandas_ta.volatility.true_range import true_range
from pandas_ta.utils import get_offset, verify_series


def grimesfree(high, low, close, length=None, scalar=None, offset=None, **kwargs):
    """Indicator: Grimes Free Bar Flag (GRIMESFREE)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 20
    scalar = float(scalar) if scalar and float(scalar) > 0 else 2.25
    high = verify_series(high, length)
    low = verify_series(low, length)
    close = verify_series(close, length)
    offset = get_offset(offset)

    if high is None or low is None or close is None:
        return

    # Calculate Result
    mid = ema(close, length=length)
    # true_range's concat(...).max(axis=1) is skipna=True, so a NaN prev_close
    # would otherwise leave TR finite (see the module docstring); force it NaN.
    tr = true_range(high, low, close)
    tr = tr.where(high.notna() & low.notna() & close.shift(1).notna())
    atr = tr.rolling(length, min_periods=length).mean()
    band = scalar * atr
    upper, lower = mid + band, mid - band

    free = np.where(low > upper, 1.0, np.where(high < lower, -1.0, 0.0))
    result = pd.Series(free, index=close.index)
    # ema()'s ewm holds its last value through a NaN close instead of
    # propagating it forward, so the current bar is masked directly too.
    result[mid.isna() | atr.isna() | close.isna()] = np.nan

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
    result.name = f"GRIMESFREE_{length}_{scalar}"
    result.category = "volatility"

    return result


grimesfree.__doc__ = \
"""Grimes Free Bar Flag (GRIMESFREE)

A bar lying entirely above (+1) or entirely below (-1) a 20-period EMA
Keltner channel, 2.25x the simple-mean average true range, 0 otherwise --
Adam Grimes's "free bar" (2012, ch. 3 and ch. 7), applied to the channel
originated by Chester Keltner. See docs/GrimesfreeMeasured.md for the
measured numbers and the issue-writer's own choices disclosed in the
module source above.

Calculation:
    Default Inputs:
        length=20, scalar=2.25
    MID[T]   = EMA(close, length)[T]
    BAND[T]  = scalar * ATR(length)[T]       (ATR = simple mean of TR, not this fork's atr())
    FREE[T]  =  1 if low[T]  > MID[T] + BAND[T]
             = -1 if high[T] < MID[T] - BAND[T]
             =  0 otherwise

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    length (int): EMA and ATR period. Default: 20
    scalar (float): ATR multiplier for the channel half-width. Default: 2.25
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.Series: GRIMESFREE_{length}_{scalar}, in {-1, 0, +1}, scale-free.
        NaN until both the EMA and the ATR exist (bar index `length`, the
        `length + 1`-th bar, at the shipped default) and while any input
        in either window is NaN: this module masks `true_range`'s output
        itself (`high`/`low`/a NaN gap in `close` all poison `ATR` forward
        through its rolling window) rather than relying on `true_range`'s
        own default `skipna=True`, and a NaN `close` at the current bar is
        masked directly, since `ema`'s `ewm` holds its last value through a
        missing observation instead of propagating NaN forward. One
        exception, inherited from `ema()` rather than written here: a NaN
        among the first `length` closes, inside the EMA's own seed window,
        is skipped by its SMA seed (pandas default `skipna=True`) rather
        than propagated; see pandas_ta/volatility/grimesfree.py's
        module-level docstring, or docs/GrimesfreeMeasured.md (Decision 7),
        for the full NaN-rule disclosure.
"""
