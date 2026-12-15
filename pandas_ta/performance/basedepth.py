# -*- coding: utf-8 -*-
"""O'Neil Base Depth (BASEDEPTH) -- issue #464 (BASEDEPTH-35).

Source: William J. O'Neil, *How to Make Money in Stocks: A Winning System in
Good Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 2, the base-pattern
sections (cup with handle, flat base, square box). O'Neil measures a base by
its depth from the peak to the low: a cup correction of roughly 12% to 15%
(up to 33%), a handle drop of 8% to 12%, and 10% to 15% for flat bases and
square boxes, with reliable bases needing at least seven to eight weeks of
consolidation (flat base five or six weeks, square box four to seven). Those
depth and duration thresholds are the book's own USE-TIME judgment calls on
top of the measurement, not part of the column shipped here -- this port
ships the depth measurement itself, existence rather than evidence.

GATE A -- the issue's own formula, read directly (its own instruction: "Gate
A starts from the formula in this body, not from any prototype"):

    BASEDEPTH_t = max over i <= j in t-34..t of (1 - low_j / high_i)

The window is the 35 bars ending at bar `t`, `t` included. The peak bar `i`
may equal the low bar `j` (a single bar's own range counts); the peak never
comes after the low (`i <= j`). The 35-bar window (seven weeks), measuring on
highs and lows, and allowing the peak and the low to be the same bar are the
issue-writer's choices, not O'Neil's -- O'Neil describes the pattern, not a
bar-count formula.

EQUIVALENT FORM, also stated by the issue, and what this module computes:
for a fixed low bar `j`, `1 - low_j / high_i` is LARGEST when `high_i` is
LARGEST (a bigger denominator, with `low_j` and the `1 -` fixed, makes the
subtracted fraction smaller, so the whole expression bigger) -- so the best
peak for a given `j` is simply the running maximum of `high` from the window
start through `j`:

    peak_j = max(high_{window_start}, ..., high_j)
    BASEDEPTH_t = max over j in window of (1 - low_j / peak_j)

`peak_j` is a per-window running maximum, restarted at each window's own
start (NOT a single global cummax): this module computes it with
`np.maximum.accumulate` along the window axis of a `sliding_window_view`,
one running max per window, matching the issue's "running maximum of high
from the window start" directly.

CAUSALITY. For bar `t`, `sliding_window_view(high, length)` and
`sliding_window_view(low, length)` produce ONLY contiguous backward-looking
slices: row `r` of the view is `arr[r : r + length]`, which lands at output
position `t = r + length - 1` -- the row ending at `t` reads only
`high[t-length+1 .. t]` and `low[t-length+1 .. t]`. `np.maximum.accumulate`
along that row's own axis never reads past the row's own entries, and the
final `max(axis=1)` reduces only within the same row. No step reads an index
greater than `t`. `tests/test_basedepth.py` proves this with a future-splice
probe (bars before a perturbation point stay bit-identical whether or not
the frame's tail is replaced, swept at several offsets) and a mutant
(`.shift(-1)` inserted on the raw result before naming, reading one bar
ahead): the real module leaks 0 bars at every swept offset; the mutant is
live and leaks at every one.

SCALE-FREE. For an exactly-representable positive rescale `k` (a power of
two): every element of the sliding windows scales to exactly `k * value`
(slicing performs no arithmetic), `np.maximum.accumulate` of exactly
`k`-scaled elements picks an existing, exactly `k`-scaled element (max never
computes a new value), and IEEE-754 division of two operands BOTH scaled by
the same exact power-of-two `k`, `(k*low_j) / (k*peak_j)`, returns a
bit-identical quotient to the unscaled `low_j / peak_j` (multiplying both
operands by a power of two only shifts their exponents; the mantissas and
the quotient are unchanged). `1 -` that quotient and the final `max(axis=1)`
(which also only picks an existing element) introduce no further rounding.
Measured bit-identical under x8/x64, and within a tight tolerance under the
non-power-of-two x10/x3.7 rescale, in `tests/test_basedepth.py` and
`docs/measure_basedepth_cpu.py` (see docs/BasedepthMeasured.md).

NaN RULES. A window is NaN when fewer than 35 bars exist yet (warm-up), when
any `high` or `low` inside the window is not finite (NaN or +-inf), when any
`high` inside the window is `<= 0` (a non-positive price makes the ratio
meaningless), or when any `low` inside the window is negative -- the fourth
check beyond the issue's stated three, and load-bearing rather than
cosmetic: the "equivalent form" optimality argument above (maximize
`1 - low_j/high_i` over `i` by maximizing `high_i`) holds only for
`low_j >= 0`. For `low_j < 0`, `low_j/high_i` is negative, and INCREASING
`high_i` pushes that negative ratio TOWARD zero, which DECREASES
`1 - low_j/high_i` -- the running-max shortcut would then pick the wrong
`i`. Counterexample on `high=[100,10,10]`, `low=[-5,-5,-5]` (length 3,
`low <= high` at every bar): the issue's literal double loop gives 1.5 (at
i=1, j=1, the SMALLEST high, not the largest), while the running-max
shortcut gives 1.05 (peak pinned at 100) -- a silent wrong answer, not a
style issue. Real OHLC lows are never negative, so this is a domain guard,
not a behaviour change on valid data; all four checks are `all`-reduced
across the window with `np.isfinite(...) & (window_high > 0) &
(window_low >= 0)`, matching the issue's three NaN rules plus this one.

NON-REDUNDANCY. The issue asks to also report rho against
`RD_DIP_DEPTH_10_25_10_25` (`pandas_ta/momentum/rd_dip_depth_10_25.py`):
both measure a kind of "how far below a trailing high", but
`RD_DIP_DEPTH_10_25` divides `HHV(high,10) - close` by a SEPARATE 25-bar
average range (a single global peak over a short window, normalised by a
different window's scale), while `BASEDEPTH` is the single largest DECLINE
from any in-window peak to a LATER in-window low, expressed as a fraction of
that peak's own level over a longer 35-bar window with no extra
normalisation window. Measured rho is reported in docs/BasedepthMeasured.md
once the Gate E run (owner-only, private harness) lands.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series


def basedepth(high, low, length=None, offset=None, **kwargs):
    """Indicator: O'Neil Base Depth (BASEDEPTH)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 35
    high = verify_series(high, length)
    low = verify_series(low, length)
    offset = get_offset(offset)

    if high is None or low is None: return

    # Calculate Result
    h = high.to_numpy(dtype=float)
    l = low.to_numpy(dtype=float)
    n = h.shape[0]

    out = np.full(n, np.nan)
    if n >= length:
        h_win = sliding_window_view(h, length)  # row r = h[r : r+length]
        l_win = sliding_window_view(l, length)
        valid = np.all(
            np.isfinite(h_win) & np.isfinite(l_win) & (h_win > 0) & (l_win >= 0), axis=1
        )
        peak = np.maximum.accumulate(h_win, axis=1)  # running max from each window's own start
        with np.errstate(divide="ignore", invalid="ignore"):
            decline = 1.0 - l_win / peak
        out[length - 1:] = np.where(valid, decline.max(axis=1), np.nan)

    result = Series(out, index=high.index)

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
    result.name = f"BASEDEPTH_{length}"
    result.category = "performance"

    return result


basedepth.__doc__ = \
"""O'Neil Base Depth (BASEDEPTH)

The largest decline from a high to a later low, as a fraction of that high,
inside the trailing `length`-bar window (the current bar included). The
peak bar may equal the low bar (a single bar's own range counts); the peak
never comes after the low.

Source: William J. O'Neil (2009), *How to Make Money in Stocks*, ch. 2 --
the base-pattern depth measurement (cup, handle, flat base, square box),
without the book's own depth/duration judgment thresholds, which are
use-time calls and not part of this column. PandasTa issue #464
(BASEDEPTH-35). See the module source above for the full Gate A derivation
and the causality/scale-free argument; docs/BasedepthMeasured.md has the
measured numbers.

Calculation:
    Default Inputs:
        length=35
    peak_j = max(high_{window_start}, ..., high_j)    (running max from the window's own start)
    BASEDEPTH = max over j in window of (1 - low_j / peak_j)
    (equivalently: max over i <= j in the window of (1 - low_j / high_i))

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    length (int): The lookback window in bars. Default: 35
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): 'ffill'/'pad' or 'bfill'/'backfill'

Returns:
    pd.Series: BASEDEPTH_{length}, a scale-free fraction, in [0, 1) on valid
        OHLC data (0 <= low <= high per bar), NaN for the first
        `length - 1` bars and wherever a high or low in the window is not
        finite, a high in the window is <= 0, or a low in the window is
        negative.
"""
