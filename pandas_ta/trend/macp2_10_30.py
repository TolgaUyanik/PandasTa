# -*- coding: utf-8 -*-
from pandas_ta.utils import get_offset, verify_series


def macp2_10_30(close, fast=None, slow=None, offset=None, **kwargs):
    """Indicator: Moving Average Projected Crossover 2 (MACP2)"""
    # Validate arguments
    fast = int(fast) if fast and int(fast) > 0 else 10
    slow = int(slow) if slow and int(slow) > 0 else 30
    if fast >= slow:
        return
    close = verify_series(close, slow - 1)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result: A_t/B_t are the last fast-1/slow-1 closes, bar t included;
    # p_t is the close tomorrow's close needs for tomorrow's fast- and slow-SMA to
    # be equal. Both numerator terms are linear in close, so this is bit-identical
    # under power-of-two rescaling of close.
    a_t = close.rolling(fast - 1).sum()
    b_t = close.rolling(slow - 1).sum()
    p_t = (fast * b_t - slow * a_t) / (slow - fast)
    macp2 = p_t / close - 1

    # Offset
    if offset != 0:
        macp2 = macp2.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        macp2.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    macp2.name = f"MACP2_{fast}_{slow}"
    macp2.category = "trend"

    return macp2


macp2_10_30.__doc__ = \
"""Moving Average Projected Crossover 2 (MACP2)

A. Solodukhin's projected-crossover price, as given in Perry Kaufman,
*Trading Systems and Methods* (5th ed., Wiley 2013), ch. 8, "Moving Average
Projected Crossovers": how far tomorrow's close would have to move, as a
fraction of today's close, for the fast- and slow-bar SMAs to be equal
tomorrow. Kaufman's printed formula is garbled; the one below is derived
fresh from his stated definition and has the printed shape.

Derivation (Gate A): let A_t be the sum of the last fast-1 closes and B_t the
sum of the last slow-1 closes, bar t included. Tomorrow's close p added to
each gives tomorrow's SMAs, (A_t + p) / fast and (B_t + p) / slow. Setting
them equal and solving for p:
    (A_t + p) / fast = (B_t + p) / slow
    slow * (A_t + p) = fast * (B_t + p)
    p * (slow - fast) = fast * B_t - slow * A_t
    p = (fast * B_t - slow * A_t) / (slow - fast)
which is `p_t` in the issue. The shipped column divides by today's close to
make it scale-free: `p_t / close - 1`.

fast and slow have no values in Kaufman's text; 10 and 30 are the issue's
choice, and dividing by close is the issue's scale-free form, not Kaufman's.
Kaufman warns the value is useful only while the two averages are converging
and is extreme when fast is close to slow -- by construction, since
`slow - fast` is the denominator. No clipping: it grows without bound as
fast approaches slow, as warned. See docs/Macp21030Measured.md.

Calculation:
    Default Inputs:
        fast=10, slow=30
    A_t = SUM(close, fast - 1)
    B_t = SUM(close, slow - 1)
    p_t = (fast * B_t - slow * A_t) / (slow - fast)
    MACP2 = p_t / close - 1

Args:
    close (pd.Series): Series of 'close's
    fast (int): The short SMA period, m in the issue. Default: 10
    slow (int): The long SMA period, n in the issue. Default: 30
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: New feature generated, NaN until slow - 1 closes exist,
        unbounded.
"""
