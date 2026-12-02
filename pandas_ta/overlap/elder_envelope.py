# -*- coding: utf-8 -*-
"""Elder auto-calibrated EMA envelope -- issue #456 (ENVK-22). Source: Alexander Elder,
*The New Trading for a Living* (Wiley 2014) ch. 22 "Moving Averages" ("Moving Averages
and Channels": a well-drawn channel around an EMA should hold ~95% of the past 100
bars' prices) and ch. 41 ("Autoenvelope"); *Come Into My Trading Room* (Wiley 2002)
ch. 6 "Channels" (same 95% rule, `EMA +/- EMA * coefficient`). Neither book gives an
algorithm, so every step below -- the excursion definition, the percentile window, the
seeding, the position formula -- is the issue's choice, not Elder's.
"""
import numpy as np
from pandas import DataFrame, Series

from pandas_ta.overlap.ema import ema
from pandas_ta.utils import get_offset, verify_series


def elder_envelope(high, low, close, length=None, window=None, coverage=None, offset=None, **kwargs):
    """Indicator: Elder Auto-Calibrated EMA Envelope (ENV)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 22
    window = int(window) if window and int(window) > 0 else 100
    coverage = float(coverage) if coverage is not None else 0.95
    if not (0.0 < coverage < 1.0):
        raise ValueError(f"elder_envelope: coverage must be in (0, 1); got {coverage}")
    _min = length + window - 1
    high = verify_series(high, _min)
    low = verify_series(low, _min)
    close = verify_series(close, _min)
    offset = get_offset(offset)

    if high is None or low is None or close is None: return

    # E_t: EMA(close, length), seeded at bar length-1 (zero-based) with the simple
    # mean of the first `length` closes; NaN before that (pandas_ta.overlap.ema's
    # `sma=True` default is exactly this seeding).
    e = ema(close, length=length)

    # dev_i: the larger of the high/low excursions from E, as a fraction of E.
    # np.maximum propagates NaN, so a bar with a missing high/low or an
    # undefined E (before bar length-1) stays NaN, not silently skipped.
    with np.errstate(divide="ignore", invalid="ignore"):
        dev = Series(
            np.maximum(np.abs(high.to_numpy() / e.to_numpy() - 1.0),
                       np.abs(low.to_numpy() / e.to_numpy() - 1.0)),
            index=close.index,
        )

    # ENVK_t: the `coverage` quantile (linear interpolation, numpy/pandas default)
    # of the trailing `window` dev values, bar t included. pandas' rolling
    # min_periods defaults to the window size and counts only non-NaN values, so
    # this is NaN until `window` dev values exist -- bar length+window-2 (zero-
    # based), e.g. bar 121 (1-based) at length=22, window=100 -- with no look-ahead:
    # only dev_(t-window+1..t) is read.
    envk = dev.rolling(window).quantile(coverage, interpolation="linear")

    # ENVPOS_t: scale-free position of close inside the band. NaN when ENVK_t is
    # exactly 0 (a flat band); ENVK itself keeps the value 0 in that case.
    with np.errstate(divide="ignore", invalid="ignore"):
        envpos = Series((close.to_numpy() - e.to_numpy()) / (e.to_numpy() * envk.to_numpy()),
                         index=close.index)
    envpos[envk == 0] = np.nan

    # Offset
    if offset != 0:
        envpos = envpos.shift(offset)
        envk = envk.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        envpos.fillna(kwargs["fillna"], inplace=True)
        envk.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        envpos.fillna(method=kwargs["fill_method"], inplace=True)
        envk.fillna(method=kwargs["fill_method"], inplace=True)

    # Name and Categorize it. Column names encode only length and window, matching
    # the issue's stated output names (`ENVPOS_22_100`, `ENVK_22_100`): `coverage`
    # is not part of the name, so two calls differing only in `coverage` collide
    # under the same column names -- the issue's naming, not an oversight.
    _props = f"_{length}_{window}"
    envpos.name = f"ENVPOS{_props}"
    envk.name = f"ENVK{_props}"

    df = DataFrame({envpos.name: envpos, envk.name: envk})
    df.name = f"ENV{_props}"
    df.category = "overlap"

    return df


elder_envelope.__doc__ = \
"""Elder Auto-Calibrated EMA Envelope (ENV)

Where the close sits inside an empirically calibrated EMA envelope (about -1 to
1 inside the band, `ENVPOS`), and how wide that envelope is as a fraction of
price (`ENVK`). The envelope's half-width is not a fixed multiple: it is the
95th percentile of each bar's own high/low excursion from the EMA, over the
trailing 100 bars -- re-calibrated every bar from recent volatility.

Sources: Alexander Elder, *The New Trading for a Living* (Wiley 2014) ch. 22
"Moving Averages", section "Moving Averages and Channels" (a well-drawn
channel around an EMA should hold about 95% of the past 100 bars' prices;
ch. 41 "Autoenvelope" describes a programmer add-on that draws such a channel,
with no algorithm given); *Come Into My Trading Room* (Wiley 2002) ch. 6
"Channels" (same 95% rule, `EMA +/- EMA * coefficient`). Neither book gives an
algorithm: the excursion definition (larger of the high/low distance),
the percentile window, the EMA seeding, and the position formula below are
the issue's choices, not Elder's.

Calculation:
    Default Inputs:
        length=22 (Elder's slower 22/11 daily EMA pair), window=100,
        coverage=0.95
    E_t      = EMA(close, length), alpha = 2 / (length + 1), seeded at bar
               length-1 (zero-based) with the simple mean of the first
               `length` closes; NaN before that
    dev_i    = max(abs(high_i / E_i - 1), abs(low_i / E_i - 1))
    ENVK_t   = the `coverage` quantile (linear interpolation) of
               dev_(t-window+1 .. t), bar t included; NaN until `window`
               dev values exist
    ENVPOS_t = (close_t - E_t) / (E_t * ENVK_t); NaN when ENVK_t = 0
               (ENVK itself keeps 0 in that case)

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    length (int): EMA period. Default: 22
    window (int): Trailing bars the percentile is taken over. Default: 100
    coverage (float): Percentile the half-width targets, in (0, 1). Default: 0.95
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.DataFrame: ENVPOS_length_window, ENVK_length_window columns. Column
    names encode only `length` and `window`, not `coverage` (the issue's
    stated output names).
"""
