# -*- coding: utf-8 -*-
"""CLMX -- O'Neil Climax Records -- issue #465 (CLMX-120). Source: William J.
O'Neil, *How to Make Money in Stocks: A Winning System in Good Times and
Bad* (4th ed., McGraw-Hill, 2009), ch. 11, "Climax Tops" (item 2, the
heaviest daily volume since the advance began). O'Neil describes this
record by eye and gives no window; "since the beginning of the whole move
up" cannot be known to a per-bar column, so the 120-bar window and the
ratio form are the issue-writer's choices, not O'Neil's. Existence, not
evidence.

GATE E -- `CLMX_UP`/`CLMX_DN` were ported and measured alongside `CLMX_VOL`
(the issue's full formula, read literally, is reproduced in
docs/ClmxMeasured.md's history), but the real-data Gate E run (89 BIST
frames, 687 comparators, 2026-12-03) STRUCK both: pooled |rho| 0.9808 vs
`log_return` (`compute_all`) and 0.9791 vs the same, per-frame median
0.9841/0.9822 against `Ret_1d_pct` on 100% of frames -- both over the 0.90
strike band in CLAUDE.md's Gate E row. Removed here per that rule; the
full numbers and the reverted formula are kept in docs/ClmxMeasured.md as
the receipt. `CLMX_VOL` shipped (pooled |rho| 0.6809 vs `vol_at_low_ratio`,
under the 0.76 ship line) and is what remains below.

GATE A -- the issue's own formula for the surviving column, read literally:

    r_t          = close_t / close_(t-1) - 1
    CLMX_VOL_t   = volume_t / max(volume_(t-120) .. volume_(t-1))

`r_t` is kept only to gate `CLMX_VOL`'s warm-up (see the NaN rules below),
not as an output. The window is the 120 bars BEFORE bar t; bar t itself is
excluded (the issue's own range, `t-120 .. t-1`). This module reads that
window directly with `Series.shift(1).rolling(length)`: shifting by one bar
moves `volume_(t-1)` to output position `t`, so `rolling(length)` ending at
position `t` covers exactly `volume_(t-120) .. volume_(t-1)`.

A value above 1 is a record: `CLMX_VOL` above 1 means today is the
heaviest-volume day of the trailing 120-bar window.

NaN RULES, read directly from the issue: `r_t` is NaN on the first bar (no
prior close -- `Series.pct_change()`'s own rule). `CLMX_VOL` is NaN when
the window maximum volume is 0. The issue ties the warm-up for all three of
its columns to "120 prior returns exist" (bar index 121, the 122nd bar,
0-based), not to each column's own data: `CLMX_VOL`'s own inputs (`volume`
only) would naturally be ready one bar earlier than that (`r` needs one
extra prior close than `volume` does), so `CLMX_VOL` is additionally masked
by the same return-based readiness signal (`prior_max_r` non-NaN) the
issue states, instead of being allowed to start a bar early on its own --
this is why `close` and `r` are still read here even though `CLMX_UP`/
`CLMX_DN` are gone. `CLMX_VOL` is also NaN whenever today's volume or any
value in its window is NaN -- this falls out of `rolling`'s own default
`min_periods` (a window containing even one NaN has fewer than `length`
finite observations, so the reduction itself is NaN) and of dividing by a
NaN numerator or denominator; nothing extra is coded for it.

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

SCALE-FREE. `CLMX_VOL` is a ratio of two `volume`-scaled quantities
(`volume_t / max(...)`), so it is bit-identical under an exact rescale of
`volume` alone, and within a tight tolerance under a non-power-of-two
one. It reads `close` only through `prior_max_r.notna()`, a NaN/not-NaN
mask, never through `r`'s magnitude, so that mask -- and `CLMX_VOL` itself
-- is bit-identical under ANY finite positive price rescale, dyadic or
not. Measured in `tests/test_clmx.py` and `docs/measure_clmx_cpu.py` (see
docs/ClmxMeasured.md).

NON-REDUNDANCY. The issue asks to also report rho against
`MAXVOLADV_14_50` for the volume column; docs/ClmxMeasured.md has a
synthetic sanity figure plus the bound the real Gate E run implies
(`vol_at_low_ratio`, not `MAXVOLADV_14_50`, was the pooled max comparator).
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
    prior_max_vol = volume.shift(1).rolling(length).max()
    # The issue ties the warm-up to "120 prior returns exist", not to
    # CLMX_VOL's own data: its window (volume only) would otherwise be
    # ready one bar earlier than that (r needs one extra prior close) --
    # `returns_ready` holds it to the same return-based floor the issue
    # states for all three of its original columns.
    returns_ready = prior_max_r.notna()

    with np.errstate(divide="ignore", invalid="ignore"):
        vol = (volume / prior_max_vol).where(prior_max_vol > 0).where(returns_ready)

    df = DataFrame({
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

Today's volume against the largest prior volume, over the trailing
`length` bars before today (today excluded from the window).

Source: William J. O'Neil (2009), *How to Make Money in Stocks*, ch. 11,
"Climax Tops" (item 2) -- described by eye, with no window of its own; the
120-bar window and the ratio form are the issue-writer's choices. PandasTa
issue #465 (CLMX-120). The issue's companion price columns, CLMX_UP and
CLMX_DN, were ported and measured but Gate E STRUCK both on real data
(pooled |rho| 0.9808 / 0.9791 vs `log_return`) and they were removed; see
the module source above and docs/ClmxMeasured.md for the full numbers and
the reverted formula.

Calculation:
    Default Inputs:
        length=120
    r_t        = close_t / close_(t-1) - 1   (kept only to gate the warm-up)
    CLMX_VOL   = volume_t / max(volume_(t-length) .. volume_(t-1))

    A value above 1 is a record (heaviest-volume day of the trailing
    window).

Args:
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    length (int): The lookback window in bars, today excluded. Default: 120
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): 'ffill'/'pad' or 'bfill'/'backfill'

Returns:
    pd.DataFrame: CLMX_VOL_{length} -- a real ratio, scale-free, NaN for
        the first `length + 1` bars and wherever today's volume or any
        value in the relevant window is NaN, or the window maximum volume
        is 0.
"""
