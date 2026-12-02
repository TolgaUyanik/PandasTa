# -*- coding: utf-8 -*-
# Volume Flow Indicator (VFI)
from typing import Any, Optional
from numpy import log, nan, where
from pandas import Series
from pandas_ta.overlap.ma import ma
from pandas_ta.utils import get_offset, verify_series

# Fixed by the published formula, not parameters: Stdev(INTER,30) and Mov(VFI,3,E).
_VOL_LENGTH = 30
_SMOOTH_LENGTH = 3


def vfi(
    high: Series,
    low: Series,
    close: Series,
    volume: Series,
    length: Optional[int] = None,
    coef: Optional[float] = None,
    vcoef: Optional[float] = None,
    mamode: Optional[str] = None,
    offset: Optional[int] = None,
    **kwargs: Any,
) -> Optional[Series]:
    """Indicator: Volume Flow Indicator (VFI)"""
    # Validate arguments
    length = int(length) if length and length > 0 else 130
    coef = float(coef) if coef and coef > 0 else 0.2
    vcoef = float(vcoef) if vcoef and vcoef > 0 else 2.5
    mamode = mamode.lower() if mamode and isinstance(mamode, str) else "ema"
    high = verify_series(high, length)
    low = verify_series(low, length)
    close = verify_series(close, length)
    volume = verify_series(volume, length)
    offset = get_offset(offset)

    if high is None or low is None or close is None or volume is None:
        return None

    # Calculate Result (Katsanos, TASC June 2004; the MetaStock code line by line)
    typical = (high + low + close) / 3.0
    # INTER:=Log(Typical())-Log(Ref(Typical(),-1)); VINTER:=Stdev(INTER,30)
    inter = log(typical) - log(typical.shift(1))
    vinter = inter.rolling(_VOL_LENGTH, min_periods=_VOL_LENGTH).std(ddof=0)
    # CUTOFF:=COEF*VINTER*C
    cutoff = coef * vinter * close
    # VAVE:=Ref(Mov(V,PERIOD,S),-1); VMAX:=VAVE*VCOEF; VC:=If(V<VMAX,V,VMAX)
    vave = volume.rolling(length, min_periods=length).mean().shift(1)
    vc = volume.where(volume < vave * vcoef, vave * vcoef).where(volume.notna())  # NaN volume stays NaN
    # MF:=Typical()-Ref(Typical(),-1)
    mf = typical - typical.shift(1)
    # If(MF>CUTOFF,+VC,If(MF<-CUTOFF,-VC,0)); NaN until every input exists
    vcp = Series(where(mf > cutoff, vc, where(mf < -cutoff, -vc, 0.0)), index=close.index)
    vcp[mf.isna() | cutoff.isna() | vc.isna()] = nan
    # VFI:=Sum(...,PERIOD)/VAVE
    raw = vcp.rolling(length, min_periods=length).sum() / vave.where(vave > 0)

    # Mov(VFI,3,E), started at the first defined bar (as macd seeds its signal)
    first = raw.first_valid_index()
    vfi = Series(nan, index=close.index, dtype=float)
    if first is not None:
        smooth = ma(mamode, raw.loc[first:], length=_SMOOTH_LENGTH)
        if smooth is not None:
            # NaN wherever the raw VFI is NaN: the EMA would carry its last value across a gap
            vfi = smooth.reindex(close.index).where(raw.notna())

    # Offset
    if offset != 0:
        vfi = vfi.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        vfi.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        if kwargs["fill_method"] == "ffill":
            vfi.ffill(inplace=True)
        elif kwargs["fill_method"] == "bfill":
            vfi.bfill(inplace=True)

    # Name and Categorize it
    vfi.name = f"VFI_{length}"
    vfi.category = "volume"

    return vfi


vfi.__doc__ = """Volume Flow Indicator (VFI)

Markos Katsanos' Volume Flow Indicator: a running sum of signed, capped volume over
`length` bars, divided by the average volume. A bar counts only when its typical price
moved by more than a volatility cutoff, so small moves add nothing.

Sources:
    Markos Katsanos, "Using Money Flow To Stay With The Trend", Technical Analysis of
    Stocks & Commodities, June 2004 (MetaStock code in the article). Code reprinted at
    https://forum.metastock.com/posts/t151133-Jun-2004--Using-Money-Flow-to-Stay-with-the-Trend

Calculation:
    Default Inputs:
        length=130, coef=0.2, vcoef=2.5, mamode='ema'

    TYP = (high + low + close) / 3
    INTER = log(TYP) - log(TYP[1])
    VINTER = STDEV(INTER, 30)            # population (ddof=0); MetaStock's form not verified here
    CUTOFF = coef * VINTER * close
    VAVE = SMA(volume, length)[1]        # lagged one bar
    VC = min(volume, vcoef * VAVE)
    MF = TYP - TYP[1]
    VCP = +VC if MF > CUTOFF, -VC if MF < -CUTOFF, else 0
    VFI = EMA(SUM(VCP, length) / VAVE, 3)

    The 30-bar volatility window and the 3-bar EMA are fixed by the article. The EMA
    starts at the first defined bar, as `macd` seeds its signal line. VAVE = 0 gives NaN.
    The output is NaN wherever the raw VFI is NaN. After such a gap the EMA is not
    re-seeded: pandas `ewm(adjust=False)` keeps the pre-gap value with its weight decayed
    over the gap, so the first value after it is not (1 - a) * prev + a * x.

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    length (int): The period. Default: 130
    coef (float): Cutoff as a multiple of the 30-bar log-return volatility. Default: 0.2
    vcoef (float): Volume cap as a multiple of the average volume. Default: 2.5
    mamode (str): Moving average for the final 3-bar smoothing. Default: 'ema'
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.Series: New feature generated.
"""
