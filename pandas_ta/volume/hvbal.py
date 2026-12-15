# -*- coding: utf-8 -*-
"""Heavy-Volume Balance (HVBAL) -- issue #469. Source: William J. O'Neil,
*How to Make Money in Stocks: A Winning System in Good Times and Bad*
(4th ed., McGraw-Hill, 2009), ch. 2, the passage after "Big Volume Clues Are
Valuable": it is constructive when the number of weeks closing up on
above-average weekly volume outnumbers the number of weeks closing down on
above-average volume while the stock is in its base.

O'Neil states this on weekly bars and gives no averaging length. The daily
version, the 50-bar average volume, the 25-bar count window and the
division by 25 are the issue writer's choices, not O'Neil's -- the issue's
own words: "Nothing here tests predictive value. Existence, not evidence."

GATE A -- the issue's own formula, read literally (its "What" line, verbatim):

    heavy_t  = volume_t > mean(volume_(t-50) .. volume_(t-1))
    HVBAL_t  = (sum(heavy_i and close_i > close_(i-1))
                - sum(heavy_i and close_i < close_(i-1))) / 25
               over i in t-24..t

The average volume is the simple mean of the 50 bars strictly BEFORE bar t
(`volume.shift(1).rolling(adv).mean()`): bar t itself never enters its own
threshold, so a volume spike cannot raise the bar it is compared against.
The comparison is strict (`>`, not `>=`). An unchanged close
(`close_i == close_(i-1)`) counts as neither up nor down. A light-volume day
(`heavy_i` false) counts for nothing regardless of its close direction.

NaN propagation, per the issue's own words: `heavy_t` is NaN until 50 prior
volumes exist, and whenever a volume in that 50-bar window, `close_t` or
`close_(t-1)` is NaN -- even though the heavy-volume test itself never reads
`close`, a day whose up/down direction cannot be determined contributes
nothing countable, so it is treated the same as a day whose heaviness cannot
be determined. The 25-bar sum is NaN until 25 valid (non-NaN) daily
contributions exist AND while any of the 25 is NaN: the window requires 50
(`adv`) prior volumes plus 25 (`length`) bars of contributions, so the first
valid output is bar index `adv + length - 1` -- `74` at the defaults (the
75th bar), matching the issue's own worked number.

CAUSALITY. `avg_volume` at bar `t` reads `volume[t-50:t]` (via `.shift(1)`,
so it never includes bar `t`'s own volume); `heavy_t` compares `volume[t]`
against that already-causal average; the up/down read is `close.diff()`,
bar `t` against bar `t-1`. No step reads a bar after `t`.
`tests/test_hvbal.py` proves this with a future-perturbation probe (bars
before a cut stay bit-identical regardless of what the frame's tail past the
cut is changed to) and a look-ahead mutant (`importlib`-read source, the
final result shifted one bar toward the future, `exec`'d in memory).

SCALE-FREE. The up/down read is the SIGN of `close.diff()`, invariant to any
positive rescale of `close` (a positive scale cannot flip a diff's sign, and
cannot turn a genuine zero diff into a nonzero one or a nonzero diff into
exactly zero, for any price-realistic magnitude). The heavy read is
`volume_t > mean(volume window)`: scaling `volume` by any positive constant
`k` scales both sides of that comparison by the same `k` in REAL arithmetic
(mean is linear), so the boolean outcome is unchanged for any positive `k`
mathematically. In FLOATING POINT this is exact only for a power-of-two `k`
(an exponent shift, no mantissa rounding, for every term of the sum behind
the mean, and for the comparison itself); for an arbitrary `k` the 50-term
sum behind the mean is not bit-associative with scaling the sum
(`sum(k*x_i) != k*sum(x_i)` in general float arithmetic), so a `volume_t`
sitting within roughly one ULP of its own 50-bar mean could in principle
flip the strict `>` under a non-power-of-two rescale -- the same
rounding risk `rd_obv_dev5.py` documents for its own SMA-linearity scale
claim, not something this formula is exempt from. `HVBAL` is therefore a
count ratio bounded in `[-1, 1]` with no price or volume magnitude in it at
all. `tests/test_hvbal.py` measures price-only and volume-only rescales
separately: bit-identical at x8/x64 (power of two, exact), within tolerance
at x10/x3.7 (not bit-exact by construction, matching house convention).

Gate E (comparators `VSUMD_20`, `G191_040_26`, `RD_OBV_DEV5_5_20`, named by
the issue) and the fork's own Gate E ledger run are owed; see
docs/HvbalMeasured.md.
"""
import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series


def hvbal(close, volume, length=None, adv=None, offset=None, **kwargs):
    """Indicator: Heavy-Volume Balance (HVBAL)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 25
    adv = int(adv) if adv and int(adv) > 0 else 50
    min_bars = adv + length
    close = verify_series(close, min_bars)
    volume = verify_series(volume, min_bars)
    offset = get_offset(offset)

    if close is None or volume is None: return

    if not close.index.equals(volume.index):
        raise ValueError(
            "hvbal: `close` and `volume` are indexed differently. An "
            "up/down-day read built off two misaligned series is a silent "
            "nonsense number."
        )

    # Calculate Result
    diff = close.diff()
    avg_volume = volume.shift(1).rolling(window=adv, min_periods=adv).mean()

    known = diff.notna() & avg_volume.notna() & volume.notna()
    heavy = volume > avg_volume  # strict; bar t excluded from its own threshold

    contrib = np.where(
        known,
        np.where(heavy & (diff > 0), 1.0, np.where(heavy & (diff < 0), -1.0, 0.0)),
        np.nan,
    )
    contrib = Series(contrib, index=close.index)

    result = contrib.rolling(window=length, min_periods=length).sum() / length

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        result.fillna(method=kwargs["fill_method"], inplace=True)

    # Name & Category
    result.name = f"HVBAL_{length}_{adv}"
    result.category = "volume"

    return result


hvbal.__doc__ = \
"""Heavy-Volume Balance (HVBAL)

Over the last `length` (default 25) bars, the count of up-closing days on
above-average volume minus the count of down-closing days on above-average
volume, divided by `length` -- in `[-1, 1]`, scale-free. "Above-average"
means strictly greater than the simple mean of the `adv` (default 50) bars
immediately before the day, so a day's own volume never raises its own bar.
An unchanged close and a light-volume day both count for nothing.

Source: William J. O'Neil, *How to Make Money in Stocks: A Winning System
in Good Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 2, "Big Volume
Clues Are Valuable" -- stated there on weekly bars with no averaging
length; the daily form, the 50-bar average, the 25-bar window and the
division by 25 are the issue's own choices (issue #469). See the module
source above for the full Gate A / B / D derivation.
`docs/HvbalMeasured.md` has the measured numbers.

Calculation:
    Default Inputs:
        length=25, adv=50
    diff        = close.diff()                      # close_t - close_(t-1)
    avg_volume  = SMA_excl_t(volume, adv)            # mean of the adv bars before t
    heavy_t     = volume_t > avg_volume_t            # strict
    contrib_t   = +1 if heavy_t and diff_t > 0
                  -1 if heavy_t and diff_t < 0
                   0 otherwise
    HVBAL       = SUM(contrib, length) / length

Args:
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    length (int): The trailing count window. Default: 25
    adv (int): The trailing average-volume window, excluding the current
        bar. Default: 50
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.Series: HVBAL_<length>_<adv>. NaN until `adv + length` bars exist
        (bar index 74 at the defaults, the 75th bar) and while any of the
        `length` daily contributions is NaN.
"""
