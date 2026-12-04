# -*- coding: utf-8 -*-
"""SIDERUN_50 -- issue #474. Source: William J. O'Neil, *How to Make Money in Stocks: A Winning
System in Good Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 11, section "Breaking Support",
item 5: after a long advance, consider selling when the stock closes below its 10-week moving
average and lives below it for eight or nine consecutive weeks. O'Neil states the rule on WEEKLY
closes; the 50-bar daily proxy for the 10-week line, the 45-bar scale (nine weeks, his upper
figure, counted in daily bars) and signing the run are the issue-writer's choices, not O'Neil's.

GATE A -- the issue's own formula, read literally:

    s_t       = sign(close_t - SMA(close, 50)_t)
    RUN_t     = RUN_{t-1} + s_t   if s_t != 0 and s_t == sign(RUN_{t-1})
              = s_t               otherwise (a flip, a zero, or the first valid bar)
    SIDERUN_50_t = RUN_t / 45

`sign(RUN_{t-1})` always equals the immediately preceding `s_{t-1}` by induction: RUN starts at
`s` on the first valid bar (so `sign(RUN) == s` there), and every later step either extends RUN by
`s_t` while `s_t` already equals `sign(RUN_{t-1})` (so the sign is unchanged) or resets RUN to
`s_t` outright (so the sign becomes `s_t`); a zero `s_t` sets `RUN_t = s_t = 0` directly, matching
`sign(0) = 0`. The issue's own recursion therefore collapses to a same-sign streak count:

    RUN_t = RUN_{t-1} + s_t   if s_t == s_{t-1} and s_t != 0
          = s_t               otherwise

computed below as `s_t * (1-indexed run length of consecutive equal s-values ending at t)`: the
multiply is `0` automatically when `s_t == 0`, reproducing the "close exactly equal to the mean
gives s = 0 and RUN = 0" branch with no extra code.

NaN handling (issue's own words): "NaN until the SMA exists (bar index 49, the 50th bar). A NaN
close gives NaN for that bar; the run restarts at the next valid bar as if RUN_(t-1) were 0."
`close.rolling(50).mean()` (default `min_periods=50`) already reads that way with no extra code: a
NaN anywhere in a 50-bar window -- the warm-up, or a NaN close sitting in it -- makes that window's
mean NaN, which makes `s_t` NaN there; the FIRST bar whose window is clean again (`s_t` defined)
is "the next valid bar", and the run-length-since-last-sign-change counter below always treats a
preceding NaN `s` as a forced break (`NaN != anything` is `True` under IEEE 754, including
`NaN != NaN`), so that bar's count resets to 1 -- exactly "as if RUN_(t-1) were 0" -- regardless of
whether the sign on the far side of the gap matches the sign before it.

CAUSALITY. `sma` reads `close.rolling(50).mean()`, a plain backward window (bar T reads
close[T-49..T], never T+1 or later). `boundary = s.ne(s.shift(1))`, `s.shift(1)` is backward-only.
`group_id = boundary.cumsum()` and `cumcount = s.groupby(group_id).cumcount()` are both evaluated by
pandas strictly in row order, so bar T's group id and position within it depend only on
`s[0..T]`, never on `s[T+1..]`. `tests/test_siderun_50.py` proves this with a mutant that reads
`s.shift(-1)` in place of `s.shift(1)` and a future-perturbation probe.

SCALE-FREE. `s_t = sign(close_t - SMA_t)` is invariant under any POSITIVE constant rescale `k`:
both `close_t` and `SMA_t` (a linear, hence scale-equivariant, function of `close`) scale by the
same `k`, so `sign(k*close_t - k*SMA_t) = sign(k) * sign(close_t - SMA_t) = sign(close_t - SMA_t)`
for `k > 0`, in exact arithmetic. For an exactly-representable `k` (a power of two), the rescale
introduces no rounding (only an exponent shift), so the comparison is bit-identical at every bar,
and the downstream integer bookkeeping (`cumsum`/`cumcount`/`*`/`/45`) reproduces an identical
`SIDERUN_50` series exactly -- measured bit-identical at x8 and x64 in `tests/test_siderun_50.py`.
A non-power-of-two rescale (x10, x3.7) rounds `close*k` and the rolling mean of `close*k`
independently of the unscaled computation, which could in principle flip a bar that was an exact
tie (`diff == 0`) into a strict sign, or vice versa -- measured count of such flips and the
resulting tolerance match in `tests/test_siderun_50.py` / `docs/Siderun50Measured.md`.
"""
import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

LENGTH = 50
SCALE = 45


def siderun_50(close, offset=None, **kwargs):
    """Indicator: Signed Run Length vs 50-bar Mean (SIDERUN_50)"""
    # Validate Arguments
    close = verify_series(close, LENGTH)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    sma = close.rolling(LENGTH).mean()
    diff = close - sma
    s = Series(np.sign(diff.to_numpy()), index=close.index)

    boundary = s.ne(s.shift(1))
    group_id = boundary.cumsum()
    streak = s.groupby(group_id).cumcount() + 1
    run = s * streak
    run = run.where(s.notna())

    result = run / SCALE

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

    # Name and Categorize it
    result.name = "SIDERUN_50"
    result.category = "trend"

    return result


siderun_50.__doc__ = \
"""Signed Run Length vs 50-bar Mean (SIDERUN_50)

How many consecutive bars the close has stayed on the same side of its own 50-bar simple mean,
signed positive above and negative below, scaled into units of 45 bars (nine weeks at O'Neil's
upper figure, counted here in daily bars). A daily proxy for O'Neil's own weekly rule -- "close
below its 10-week moving average and live below it for eight or nine consecutive weeks" -- ships
as EXISTENCE (causal, scale-free, reachable on real data), not evidence that it predicts anything;
nothing here is tested for predictive value.

Source:
    William J. O'Neil, "How to Make Money in Stocks: A Winning System in Good Times and Bad"
    (4th ed., McGraw-Hill, 2009), ch. 11, "Breaking Support", item 5. The 50-bar daily mean (for
    O'Neil's 10-week line), the 45-bar scale (his upper figure of nine weeks, in daily bars) and
    signing the run are the issue-writer's choices (issue #474), not O'Neil's own words.

Calculation:
    Default Inputs:
        length=50, scale=45 (both fixed, not keywords)
    s_t       = sign(close_t - SMA(close, 50)_t)
    RUN_t     = RUN_{t-1} + s_t if s_t == s_{t-1} and s_t != 0, else s_t
                (equivalent to the issue's own
                `RUN_t = RUN_{t-1} + s_t if s_t != 0 and s_t == sign(RUN_{t-1}) else s_t`;
                see the module source above for the equivalence argument)
    SIDERUN_50 = RUN_t / 45
    RUN_0 (first valid bar) = s_0; a NaN close or an undefined SMA gives SIDERUN_50 = NaN for that
    bar, and the run restarts at the next valid bar as if RUN_{t-1} were 0 (module source above).

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): 'ffill'/'pad' or 'bfill'/'backfill'

Returns:
    pd.Series: SIDERUN_50, real-valued, scale-free, signed, |value| growing by 1/45 per bar within
        a run; NaN for the first 49 bars and wherever the 50-bar window holds a NaN close.
"""
