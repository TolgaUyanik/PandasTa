# -*- coding: utf-8 -*-
"""CLMX -- O'Neil Climax Records -- issue #465 (CLMX-120). Source: William J.
O'Neil, *How to Make Money in Stocks: A Winning System in Good Times and
Bad* (4th ed., McGraw-Hill, 2009), ch. 11, "Climax Tops" (item 1, the
largest daily price run-up since the advance began; item 2, the heaviest
daily volume since the advance began) and "Breaking Support" (item 2, the
greatest one-day price drop since the move began). O'Neil describes these
records by eye and gives no window; "since the beginning of the whole move
up" cannot be known to a per-bar column, so the 120-bar window and the
ratio form are the issue-writer's choices, not O'Neil's. His relative-
strength and group rules need an index or a cross-section and are not used
here. Existence, not evidence.

GATE A -- the issue's own formula, read literally:

    r_t          = close_t / close_(t-1) - 1
    CLMX_UP_t    = r_t / max(r_(t-120) .. r_(t-1))
    CLMX_DN_t    = r_t / min(r_(t-120) .. r_(t-1))
    CLMX_VOL_t   = volume_t / max(volume_(t-120) .. volume_(t-1))

All three windows are the 120 bars BEFORE bar t; bar t itself is excluded
from every window (the issue's own range, `t-120 .. t-1`). This module
reads that window directly with `Series.shift(1).rolling(length)`: shifting
by one bar moves `r_(t-1)` to output position `t`, so `rolling(length)`
ending at position `t` covers exactly `r_(t-120) .. r_(t-1)` -- the same
window, by construction, for the volume column.

A value above 1 is a record: `CLMX_UP` above 1 means today is the largest
up day of the trailing 120-bar window, `CLMX_DN` above 1 means today is the
largest down day (the window minimum is negative and a down day's `r_t` is
negative, so the ratio is positive), `CLMX_VOL` above 1 means today is the
heaviest-volume day. On a day of the OTHER sign, `CLMX_UP` or `CLMX_DN` is
negative -- the issue states this is intended, so no sign-clamping is
applied anywhere in this module.

NaN RULES, read directly from the issue: `r_t` is NaN on the first bar (no
prior close -- `Series.pct_change()`'s own rule). `CLMX_UP` is NaN when the
window maximum of `r` is <= 0; `CLMX_DN` is NaN when the window minimum of
`r` is >= 0; `CLMX_VOL` is NaN when the window maximum volume is 0. All
three columns are NaN until 120 prior returns exist (bar index 121, the
122nd bar, 0-based) and whenever today's input or any value in a window is
NaN -- the last clause falls out of `rolling`'s own default `min_periods`
(a window containing even one NaN has fewer than `length` finite
observations, so the reduction itself is NaN) and of dividing by a NaN
numerator or denominator; nothing extra is coded for it. The issue's "120
prior returns exist" warm-up is stated for ALL THREE columns, not per
column: `CLMX_VOL`'s own inputs (`volume` only) would naturally be ready
one bar earlier than `CLMX_UP`/`CLMX_DN`'s (`r` needs one extra prior
close than `volume` does), so `CLMX_VOL` is additionally masked by the
same return-based readiness signal (`prior_max_r` non-NaN) that already
gates `CLMX_UP`/`CLMX_DN`, instead of being allowed to start a bar early
on its own.

CAUSALITY. `r = close.pct_change()` reads only `close_t` and `close_(t-1)`.
`r.shift(1)` moves every value one bar later, so position `t` there holds
`r_(t-1)`; `.rolling(length)` ending at `t` then covers `r_(t-length) ..
r_(t-1)` -- strictly `< t`, never `t` itself. The same shift-then-rolling
shape is used for `volume`. No step in this module reads an index `> t-1`
for the window terms or `> t` for `r_t`/`volume_t` themselves.
`tests/test_clmx.py` proves this with a future-splice probe (bars before a
perturbation point stay bit-identical whether or not the frame's tail is
replaced) and a mutant (`.shift(-1)` inserted on the result DataFrame
before naming, reading one bar ahead): the real module leaks 0 bars at
every swept offset; the mutant is live and leaks at every one.

SCALE-FREE. `r_t = close_t/close_(t-1) - 1` is itself a ratio: for an
exactly-representable positive rescale `k` of `close` (a power of two),
`(k*close_t)/(k*close_(t-1))` returns a bit-identical quotient to the
unscaled division (multiplying both operands by the same power of two only
shifts their exponents), so `r` itself is bit-identical under such a
rescale, and so is every `CLMX_UP`/`CLMX_DN` value built only from ratios
of `r`. `CLMX_VOL` is the same argument one level down: `volume_t /
max(...)` is a ratio of two `volume`-scaled quantities, so it is
bit-identical under an exact rescale of `volume` alone. Measured
bit-identical under x8/x64 price and volume rescales, and within a tight
tolerance under the non-power-of-two x10/x3.7 rescale, in
`tests/test_clmx.py` and `docs/measure_clmx_cpu.py` (see
docs/ClmxMeasured.md).

NON-REDUNDANCY. The issue asks to also report rho against
`MAXVOLADV_14_50` for the volume column; that measurement is reported in
docs/ClmxMeasured.md once the Gate E run (owner-only, private harness)
lands.
"""
import numpy as np
from pandas import DataFrame

from pandas_ta.utils import get_offset, verify_series


def clmx(close, volume, length=None, offset=None, **kwargs):
    """Indicator: O'Neil Climax Records (CLMX)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 120
    min_length = length + 2  # r_t needs 1 prior close; the window needs `length` prior returns
    close = verify_series(close, min_length)
    volume = verify_series(volume, min_length)
    offset = get_offset(offset)

    if close is None or volume is None:
        return

    # Calculate Result
    r = close.pct_change(fill_method=None)
    prior_max_r = r.shift(1).rolling(length).max()
    prior_min_r = r.shift(1).rolling(length).min()
    prior_max_vol = volume.shift(1).rolling(length).max()
    # The issue ties ALL THREE columns' warm-up to "120 prior returns exist",
    # not to each column's own data: CLMX_VOL's window (volume only) would
    # otherwise be ready one bar earlier than CLMX_UP/CLMX_DN's (r needs one
    # extra prior close) -- `returns_ready` holds every column to the same
    # return-based floor the issue states.
    returns_ready = prior_max_r.notna()

    with np.errstate(divide="ignore", invalid="ignore"):
        up = (r / prior_max_r).where(prior_max_r > 0)
        dn = (r / prior_min_r).where(prior_min_r < 0)
        vol = (volume / prior_max_vol).where(prior_max_vol > 0).where(returns_ready)

    df = DataFrame({
        f"CLMX_UP_{length}": up,
        f"CLMX_DN_{length}": dn,
        f"CLMX_VOL_{length}": vol,
    }, index=close.index)

    # Offset
    if offset != 0:
        df = df.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        method = kwargs["fill_method"]
        if method in ("ffill", "pad"):
            df = df.ffill()
        elif method in ("bfill", "backfill"):
            df = df.bfill()
        else:  # a silent bfill on a typo would be a look-ahead
            raise ValueError(f"fill_method must be ffill/pad or bfill/backfill, not {method!r}")

    # Name & Category
    df.name = "CLMX"
    df.category = "statistics"

    return df


clmx.__doc__ = \
"""O'Neil Climax Records (CLMX)

Today's close-to-close return against the largest prior up return and the
largest prior down return, and today's volume against the largest prior
volume, each over the trailing `length` bars before today (today excluded
from every window).

Source: William J. O'Neil (2009), *How to Make Money in Stocks*, ch. 11,
"Climax Tops" (items 1-2) and "Breaking Support" (item 2) -- described by
eye, with no window of its own; the 120-bar window and the ratio form are
the issue-writer's choices. PandasTa issue #465 (CLMX-120). See the module
source above for the full Gate A derivation and the causality/scale-free
argument; docs/ClmxMeasured.md has the measured numbers.

Calculation:
    Default Inputs:
        length=120
    r_t        = close_t / close_(t-1) - 1
    CLMX_UP    = r_t / max(r_(t-length) .. r_(t-1))
    CLMX_DN    = r_t / min(r_(t-length) .. r_(t-1))
    CLMX_VOL   = volume_t / max(volume_(t-length) .. volume_(t-1))

    A value above 1 is a record (largest up/down/volume day of the trailing
    window). CLMX_UP/CLMX_DN read negative on a day of the opposite sign --
    intended, per the issue, not clamped.

Args:
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    length (int): The lookback window in bars, today excluded. Default: 120
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): 'ffill'/'pad' or 'bfill'/'backfill'

Returns:
    pd.DataFrame: CLMX_UP_{length}, CLMX_DN_{length}, CLMX_VOL_{length} --
        real ratios, scale-free, NaN for the first `length + 1` bars and
        wherever today's input or any value in the relevant window is NaN,
        the window maximum of r is <= 0 (CLMX_UP), the window minimum of r
        is >= 0 (CLMX_DN), or the window maximum volume is 0 (CLMX_VOL).
"""
