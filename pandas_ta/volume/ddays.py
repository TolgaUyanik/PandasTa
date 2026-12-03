# -*- coding: utf-8 -*-
"""O'Neil Distribution Days (DDAYS) -- issue #466 (DDAYS-25).

Source: William J. O'Neil, *How to Make Money in Stocks: A Winning System in
Good Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 9, "How You Can Learn
to Identify Stock Market Tops": an index day counts as a distribution day
when the index falls by more than 0.2% on volume above the prior day's, and
five or six such days over any four- or five-week period signal a market
top. O'Neil states this for the MARKET INDEXES, with his market-direction
rules otherwise needing an index and not used here. Applying the rule to the
bars of ONE STOCK, counting over 25 bars (five weeks) rather than a calendar
span, and exposing the 0.2% loss threshold as a parameter are the
issue-writer's own choices, not O'Neil's. Nothing here tests predictive
value -- existence, not evidence (the issue's own words).

GATE A -- the issue's own formula, read bar-by-bar (its own instruction:
"Gate A starts from the formula in this body, not from any prototype"):

    dday_t  = 1 if (close_t / close_(t-1) - 1) < -loss and volume_t > volume_(t-1) else 0
    DDAYS_t = mean(dday_(t-24) .. dday_t)              (length=25, loss=0.002 at the default)

Both comparisons are STRICT, per the issue: a fall of exactly `loss` or an
equal volume is NOT a distribution day. `ret_t = close_t/close_(t-1) - 1` is
computed with `Series.pct_change(fill_method=None)`, which divides bar
`t`'s close by bar `t-1`'s and does NOT paper over a NaN in between -- the
issue's own ratio, not a re-derivation. (pandas' pre-2.x default,
`fill_method="pad"`, forward-fills a NaN close before dividing, which would
silently manufacture a 0%-return bar out of missing data; `fill_method=None`
is required for the issue's literal "NaN whenever close_t or close_(t-1) is
NaN" rule.) `volume_t > volume_(t-1)` is read with `Series.diff() > 0`, the
same backward-looking comparison.

CAUSALITY. `ret[t]` and `vol_diff[t]` are each pointwise functions of bars
`t` and `t-1` only (`pct_change`/`diff` with no `periods` argument default
to a 1-bar backward lag). `dday[t]` is a pointwise function of `ret[t]` and
`vol_diff[t]`. `DDAYS[t] = dday.rolling(length, min_periods=length).mean()`
reads the trailing `length`-bar window `[t-length+1, t]` only (pandas'
`rolling` with no `center` argument never reads a row after `t`). No step
reads an index greater than `t`. `tests/test_ddays.py` proves this with a
future-perturbation probe (one bar `j` is forced, deterministically, to
flip `dday[j]`; bars before `j` must stay bit-identical) and a mutant
(`.shift(-1)` inserted on the result before naming, reading one bar
ahead): the real module leaks 0 bars at every swept offset; the mutant is
live and leaks at every one.

NaN RULES, read directly from the issue's own "Definition" section:
`dday_t` is NaN on the first bar (no `t-1` to compare against) and whenever
`close_t`, `close_(t-1)`, `volume_t` or `volume_(t-1)` is NaN -- which is
exactly what `pct_change()`/`diff()` already produce as NaN, so `dday` is
masked by `ret.isna() | vol_diff.isna()` rather than re-deriving the four
individual NaN checks. `DDAYS_t` is NaN until 25 defined `dday` values exist
(26 bars of history) and while ANY of the trailing 25 is NaN. This is
exactly what `rolling(length, min_periods=length)` already does to a series
that itself contains NaNs: `min_periods` counts only NON-NULL observations
in the window, so a single NaN inside an otherwise-full window drops the
valid count below `length` and the window is NaN -- no separate "any NaN in
the last 25" check is written; `rolling(..., min_periods=length)` IS that
check. `tests/test_ddays.py::test_a_nan_close_poisons_exactly_the_bars_that_read_it`
and `::test_a_nan_volume_poisons_exactly_the_bars_that_read_it` pin this on
a planted NaN.

SCALE-FREE, exactly, not merely to a tolerance. For any `k > 0`:
`close_t/close_(t-1)` is a ratio of two closes, so `(k*close_t)/(k*close_(t-1))`
is mathematically identical to the unscaled ratio (the `k` cancels); the
SIGN of `volume_t - volume_{t-1}` is unchanged by multiplying both sides by
the same positive `k` (`k*volume_t > k*volume_{t-1}` iff `volume_t >
volume_{t-1}`). `dday` depends on `close` and `volume` ONLY through these
two scale-invariant comparisons -- a strict inequality against a fixed
constant (`-loss`) and a strict inequality between two same-scaled
quantities -- never through either series' own magnitude, so `DDAYS` (a
rolling mean of `dday`) is unaffected by rescaling `close` or `volume`
separately by any positive factor, up to the float64 rounding that a
real rescale multiply/divide introduces (measured, not merely argued, in
`tests/test_ddays.py` and `docs/measure_ddays.py`).
"""
import numpy as np

from pandas_ta.utils import get_offset, verify_series


def ddays(close, volume, length=None, loss=None, offset=None, **kwargs):
    """Indicator: O'Neil Distribution Days (DDAYS)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 25
    loss = float(loss) if loss is not None and loss >= 0 else 0.002
    min_length = length + 1
    close = verify_series(close, min_length)
    volume = verify_series(volume, min_length)
    offset = get_offset(offset)

    if close is None or volume is None:
        return

    # Calculate Result
    ret = close.pct_change(fill_method=None)
    vol_diff = volume.diff()
    undefined = ret.isna() | vol_diff.isna()
    dday = ((ret < -loss) & (vol_diff > 0)).astype(float).mask(undefined, np.nan)
    result = dday.rolling(length, min_periods=length).mean()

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
    # The issue's own "Output" field fixes the default name DDAYS_25; a non-default
    # `loss` is appended so two different thresholds never share a column (the same
    # convention `fve.py`'s `cutoff` uses).
    result.name = f"DDAYS_{length}" if loss == 0.002 else f"DDAYS_{length}_{loss}"
    result.category = "volume"

    return result


ddays.__doc__ = \
"""O'Neil Distribution Days (DDAYS)

The fraction of the last `length` bars that closed down by more than `loss`
on volume higher than the previous bar's -- O'Neil's "distribution day" rule
(2009, ch. 9), applied to one stock's own bars instead of a market index,
over a fixed 25-bar window instead of a calendar span. See
docs/DdaysMeasured.md for the measured numbers and the issue-writer's own
choices disclosed in the module source above.

Calculation:
    Default Inputs:
        length=25, loss=0.002
    ret[T]      = close[T] / close[T-1] - 1
    vol_diff[T] = volume[T] - volume[T-1]
    dday[T]     = 1 if ret[T] < -loss and vol_diff[T] > 0 else 0
    DDAYS[T]    = MEAN(dday, length)

Args:
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    length (int): Trailing window for the mean. Default: 25
    loss (float): The fractional decline strictly below which (in magnitude)
        a bar counts as down, e.g. 0.002 for 0.2%. 0.0 is honored as a valid
        threshold (every down-on-higher-volume bar counts); a negative value
        falls back to the default. Default: 0.002
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.Series: DDAYS_{length} at the default `loss` (0.002), else
        DDAYS_{length}_{loss} so two different thresholds never share a
        column. A scale-free fraction in [0, 1]. NaN for the first bar (no
        prior bar to compare), wherever a NaN close or volume poisons a
        bar-to-bar comparison, and until `length` consecutive defined
        `dday` values exist (`length + 1` bars of history, 26 at the
        shipped default).
"""
