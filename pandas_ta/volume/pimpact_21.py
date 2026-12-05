# -*- coding: utf-8 -*-
"""Kyle's and Hasbrouck's price-impact lambda, as rolling t-values on OHLCV
bars (PIMPACT-21, issue #438). Source: Marcos Lopez de Prado, Advances in
Financial Machine Learning (Wiley 2018), sections 19.4.1 (Kyle's lambda) and
19.4.3 (Hasbrouck's lambda); Kyle, "Continuous auctions and insider
trading", Econometrica 53(6), 1985; Hasbrouck, "Trading costs and returns
for US equities", Journal of Finance 64(3), 2009.

Both lambdas are defined for TRADES, with the trade's own sign. A bar has no
trade sign, so this ships two bar-level proxies as SEPARATE columns rather
than picking one -- the owner's 2026-11-29 choice:

    tick sign: b_t = sign(close_t - close_(t-1)); carried forward through a
    zero change (b_t = b_(t-1)); 0 before the first non-zero change. This is
    the book's own proxy (the "tick rule"), read off bars instead of trades.
    bar sign:  b_t = sign(close_t - open_t); 0 when close_t == open_t. No
    carry-forward: a doji is just 0, not the previous bar's sign.

Kyle (19.4.1):      dp_t = close_t - close_(t-1) = lambda_K * (b_t * volume_t) + e_t
Hasbrouck (19.4.3):  r_t  = ln(close_t) - ln(close_(t-1)) = lambda_H * (b_t * sqrt(close_t * volume_t)) + e_t

Both are fit OLS THROUGH THE ORIGIN (no intercept -- the book's own form)
over the trailing `length` bars; `length=21` is the owner's choice (the
fork's `amihud` default, issue #10 LIQ). One regressor has a closed form, no
solver needed:

    lambda_hat          = sum(x * y) / sum(x^2)
    se(lambda_hat)^2    = (sum((y - lambda_hat * x)^2) / (length - 1)) / sum(x^2)
    column              = lambda_hat / se(lambda_hat)

`sum(x*y)`, `sum(x^2)` and `sum(y^2)` are three rolling sums; the residual
sum reduces algebraically to `sum(y^2) - lambda_hat * sum(x*y)` (the same
shortcut this fork's `sdfc_100` uses for its own single-regressor
OLS-through-origin, AFML 17.4.1) -- so no per-window Python loop is needed
here, unlike `sdfc_100`'s per-break-point search.

The book estimates Hasbrouck's lambda with a Gibbs sampler (19.4.3); this
ships the closed-form OLS estimator instead -- the issue-writer's choice,
not the book's.

MECHANICAL SIGN NOTE (the issue's own observation). With the tick sign,
sign(b_t) == sign(dp_t) whenever b_t != 0 (b_t is built from the sign of
dp_t itself, or carried forward from a bar where it was), so every term
`x_t * y_t = b_t * volume_t * dp_t` in `sum(x*y)` is `>= 0`: it equals
`volume_t * |dp_t|` when b_t != 0 (volume_t >= 0), and 0 whenever b_t == 0
(the product then has a 0 factor). The whole sum, and hence `lambda_hat`,
cannot go negative -- `KYLET_TICK` is mechanically non-negative. `ln` is
monotonic and close_t, close_(t-1) are both > 0 wherever `r_t` is defined,
so sign(r_t) == sign(dp_t) too, and the identical argument makes
`HASBT_TICK` mechanically non-negative as well. `KYLET_BAR`/`HASBT_BAR` use
the bar sign instead, which is built from close_t - open_t, an unrelated
comparison, so they carry no such guarantee. Nothing here tests predictive
value: existence, not evidence. See docs/Pimpact21Measured.md.

NaN until `length + 1` closes exist: the first `dp`/`r` value needs
close_(t-1), so a `length`-bar OLS window needs `length + 1` closes, which
the rolling sums enforce on their own (any NaN inside a `min_periods=length`
window poisons that window's sum). Also NaN when `sum(x^2) == 0` for that
window, or when the residual sum is not strictly positive -- the same
NaN-propagation device `sdfc_100` relies on: `lambda_hat = 0 / 0` is NaN
when `sum(x^2) == 0`, and that NaN poisons the residual-sum shortcut rather
than producing a spurious finite value.
"""
import numpy as np
from pandas import DataFrame

from pandas_ta.utils import get_offset, verify_series


def _tick_sign(close):
    """sign(close_t - close_(t-1)); carried forward through a zero change;
    0 before the first non-zero change (including bar 0, which has no prior
    close). Reads only close_t and close_(t-1) -- causal by construction."""
    raw = np.sign(close.diff())
    return raw.replace(0.0, np.nan).ffill().fillna(0.0)


def _rolling_t_stat(x, y, length):
    """lambda_hat / se(lambda_hat) for the OLS-through-origin fit of `y` on
    `x` over the trailing `length` bars, off three rolling sums (closed
    form, AFML 19.4.1/19.4.3 read literally). NaN where sum(x^2) == 0 or
    the algebraic residual sum is not strictly positive."""
    sum_xy = (x * y).rolling(length, min_periods=length).sum()
    sum_x2 = (x * x).rolling(length, min_periods=length).sum()
    sum_y2 = (y * y).rolling(length, min_periods=length).sum()

    with np.errstate(divide="ignore", invalid="ignore"):
        lambda_hat = sum_xy / sum_x2
        rss = sum_y2 - lambda_hat * sum_xy
        se2 = (rss / (length - 1)) / sum_x2
        t_stat = lambda_hat / np.sqrt(se2)

    valid = (sum_x2 > 0) & (rss > 0)
    return t_stat.where(valid)


def pimpact_21(close, open_, volume, length=None, offset=None, **kwargs):
    """Indicator: Kyle's & Hasbrouck's lambda t-values (PIMPACT)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 1 else 21
    close = verify_series(close, length + 1)
    open_ = verify_series(open_, length + 1)
    volume = verify_series(volume, length + 1)
    offset = get_offset(offset)

    if close is None or open_ is None or volume is None:
        return

    # Calculate Result
    dp = close.diff()
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.log(close / close.shift(1))

    b_tick = _tick_sign(close)
    b_bar = np.sign(close - open_)

    with np.errstate(invalid="ignore"):
        root_cv = np.sqrt(close * volume)

    kylet_tick = _rolling_t_stat(b_tick * volume, dp, length)
    kylet_bar = _rolling_t_stat(b_bar * volume, dp, length)
    hasbt_tick = _rolling_t_stat(b_tick * root_cv, r, length)
    hasbt_bar = _rolling_t_stat(b_bar * root_cv, r, length)

    df = DataFrame({
        f"KYLET_TICK_{length}": kylet_tick,
        f"KYLET_BAR_{length}": kylet_bar,
        f"HASBT_TICK_{length}": hasbt_tick,
        f"HASBT_BAR_{length}": hasbt_bar,
    }, index=close.index)

    # Offset
    if offset != 0:
        df = df.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    df.name = f"PIMPACT_{length}"
    df.category = "volume"

    return df


pimpact_21.__doc__ = \
"""Kyle's & Hasbrouck's Price-Impact Lambda T-Values (PIMPACT)

Price impact per unit of signed trading on bars: the rolling t-value of
Kyle's lambda (AFML 19.4.1) and of Hasbrouck's lambda (AFML 19.4.3), each
fit twice -- once with the tick-rule sign, once with the bar's own
open/close sign -- since an OHLCV bar carries no trade sign of its own.
Lopez de Prado notes the t-value is often more informative than the
lambda estimate itself; this ships only the t-value.

Sources:
    Marcos Lopez de Prado, Advances in Financial Machine Learning (Wiley
    2018), 19.4.1 and 19.4.3.
    Albert S. Kyle, "Continuous Auctions and Insider Trading",
    Econometrica 53(6), 1985.
    Joel Hasbrouck, "Trading Costs and Returns for US Equities: Estimating
    Effective Costs from Daily Data", Journal of Finance 64(3), 2009.

Two trade-sign proxies, both causal (bar T reads only closes/opens <= T):
    tick sign: b_t = SIGN(close_t - close_(t-1)); b_t = b_(t-1) where that
        is 0; 0 before the first non-zero change. The book's own proxy.
    bar sign:  b_t = SIGN(close_t - open_t); 0 where close_t == open_t.

Over the trailing `length` bars, OLS through the origin (no intercept):
    Kyle:      dp_t = close_t - close_(t-1), x_t = b_t * volume_t
    Hasbrouck: r_t  = LN(close_t) - LN(close_(t-1)), x_t = b_t * SQRT(close_t * volume_t)
    lambda_hat = SUM(x * y) / SUM(x^2)
    se^2       = (SUM((y - lambda_hat * x)^2) / (length - 1)) / SUM(x^2)
    t-value    = lambda_hat / se

With the tick sign, b_t and dp_t (and b_t and r_t) always share a sign, so
KYLET_TICK and HASBT_TICK are mechanically non-negative -- see the module
source for the proof. KYLET_BAR/HASBT_BAR carry no such guarantee. Nothing
here tests predictive value: existence, not evidence. Scale-free: unchanged
under close * k and volume * k. KYLET_TICK/KYLET_BAR (x = b * volume, never
through a sqrt) are measured bit-identical at EVERY power-of-two k, both
axes. HASBT_TICK/HASBT_BAR (x = b * SQRT(close * volume)) are measured
bit-identical only at a PERFECT-SQUARE power of two (x64 = 8^2): sqrt(8*X)
= sqrt(8) * sqrt(X) and sqrt(8) is irrational, so x8 (2^3, an odd power of
two) is not a clean IEEE754 exponent shift -- measured max|diff| 1.07e-14
at x8 (HASBT_TICK; 3.11e-15 for HASBT_BAR), both axes, not literally 0.0.
See docs/Pimpact21Measured.md for the
measured numbers, including rho against AMIHUD_21 (issue #10 LIQ) in Gate E.

Calculation:
    Default Inputs:
        length=21
    dp = close - close[1]
    r  = LN(close / close[1])
    b_tick = SIGN(close - close[1]) carried forward through 0, 0 before the first change
    b_bar  = SIGN(close - open)
    For (y, x) in [(dp, b_tick*volume), (dp, b_bar*volume),
                   (r, b_tick*SQRT(close*volume)), (r, b_bar*SQRT(close*volume))]:
        lambda_hat = SUM(x*y, length) / SUM(x^2, length)
        se^2 = (SUM((y - lambda_hat*x)^2, length) / (length - 1)) / SUM(x^2, length)
        column = lambda_hat / se

Args:
    close (pd.Series): Series of 'close's
    open_ (pd.Series): Series of 'open's
    volume (pd.Series): Series of 'volume's
    length (int): Rolling OLS window, > 1. Default: 21
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.DataFrame: KYLET_TICK_{length}, KYLET_BAR_{length}, HASBT_TICK_{length},
        HASBT_BAR_{length}; t-statistic units, scale-free. NaN until
        `length + 1` closes exist, when sum(x^2) == 0, or when the residual
        sum is not strictly positive.
"""
