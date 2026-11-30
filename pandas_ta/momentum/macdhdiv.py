# -*- coding: utf-8 -*-
import numpy as np
from pandas import DataFrame, Series

from pandas_ta.momentum.macd import macd as _macd
from pandas_ta.utils import get_offset, verify_series


def _macdhdiv_core(h_v, low_v, high_v, min_gap, max_gap, max_depth):
    """The whole recursion, on plain numpy arrays, isolated from the MACD
    computation so a test can drive it with a hand-picked `h_v` directly
    (real MACD-Histogram values are not something a human can derive by
    hand). Returns three float arrays of `len(h_v)`: signal (+1/-1/0,
    NaN while `h_v` is NaN), depth (ratio on a signal bar, NaN else),
    strict (+1/-1/0, same NaN rule as signal)."""
    n = len(h_v)
    sig = np.full(n, np.nan)
    depth = np.full(n, np.nan)
    strict = np.full(n, np.nan)

    valid = ~np.isnan(h_v)
    if valid.any():
        t0 = int(np.argmax(valid))
        sig[t0:] = 0.0
        strict[t0:] = 0.0
    else:
        t0 = n

    # Single forward pass. `run_sign` is the sign of the run bar `i`
    # belongs to (-1 negative, +1 positive, 0 a bar with H == 0, which
    # belongs to no run). `prev_neg` / `prev_pos` latch the (depth,
    # price-extreme, extreme-bar-index) of the most recently COMPLETED
    # run of each sign, so they describe the run that preceded whichever
    # run is currently open -- exactly Elder's "previous bottom/top".
    run_sign = 0
    run_min_h = run_max_h = np.nan
    run_min_idx = run_max_idx = -1
    run_low_ext = run_high_ext = np.nan
    prev_neg = None   # (B1, P1, bar_of_B1)
    prev_pos = None
    is_new_min = is_new_max = False

    for i in range(t0, n):
        h = h_v[i]
        if h < 0:
            if run_sign == -1:
                is_new_min = h < run_min_h
                if is_new_min:
                    run_min_h = h
                    run_min_idx = i
                if low_v[i] < run_low_ext:
                    run_low_ext = low_v[i]
            else:
                if run_sign == 1:
                    prev_pos = (run_max_h, run_high_ext, run_max_idx)
                run_sign = -1
                run_min_h = h
                run_min_idx = i
                run_low_ext = low_v[i]
                is_new_min = True
            is_new_max = False
        elif h > 0:
            if run_sign == 1:
                is_new_max = h > run_max_h
                if is_new_max:
                    run_max_h = h
                    run_max_idx = i
                if high_v[i] > run_high_ext:
                    run_high_ext = high_v[i]
            else:
                if run_sign == -1:
                    prev_neg = (run_min_h, run_low_ext, run_min_idx)
                run_sign = 1
                run_max_h = h
                run_max_idx = i
                run_high_ext = high_v[i]
                is_new_max = True
            is_new_min = False
        else:
            if run_sign == -1:
                prev_neg = (run_min_h, run_low_ext, run_min_idx)
            elif run_sign == 1:
                prev_pos = (run_max_h, run_high_ext, run_max_idx)
            run_sign = 0
            is_new_min = is_new_max = False

        t = i + 1
        if t >= n or np.isnan(h_v[t]):
            continue
        h_tm1, h_t = h, h_v[t]

        if run_sign == -1 and is_new_min and prev_neg is not None and i >= 1 and not np.isnan(h_v[i - 1]):
            if h_tm1 < h_v[i - 1] and h_t > h_tm1:
                b1, p1, b1_idx = prev_neg
                if abs(h_tm1) < abs(b1):
                    p2 = min(run_low_ext, low_v[t])
                    if p2 < p1:
                        ratio = abs(h_tm1) / abs(b1)
                        sig[t] = 1.0
                        depth[t] = ratio
                        gap = i - b1_idx
                        if min_gap <= gap <= max_gap and ratio <= max_depth:
                            strict[t] = 1.0

        elif run_sign == 1 and is_new_max and prev_pos is not None and i >= 1 and not np.isnan(h_v[i - 1]):
            if h_tm1 > h_v[i - 1] and h_t < h_tm1:
                b1, p1, b1_idx = prev_pos
                if abs(h_tm1) < abs(b1):
                    p2 = max(run_high_ext, high_v[t])
                    if p2 > p1:
                        ratio = abs(h_tm1) / abs(b1)
                        sig[t] = -1.0
                        depth[t] = ratio
                        gap = i - b1_idx
                        if min_gap <= gap <= max_gap and ratio <= max_depth:
                            strict[t] = -1.0

    return sig, depth, strict


def macdhdiv(high, low, close, fast=None, slow=None, signal=None,
             min_gap=None, max_gap=None, max_depth=None, offset=None, **kwargs):
    """Indicator: MACD-Histogram Divergence (MACDHDIV)"""
    fast = int(fast) if fast and fast > 0 else 12
    slow = int(slow) if slow and slow > 0 else 26
    signal = int(signal) if signal and signal > 0 else 9
    min_gap = int(min_gap) if min_gap and min_gap > 0 else 20
    max_gap = int(max_gap) if max_gap and max_gap > 0 else 40
    max_depth = float(max_depth) if max_depth and max_depth > 0 else 0.5

    min_len = max(fast, slow, signal)
    high = verify_series(high, min_len)
    low = verify_series(low, min_len)
    close = verify_series(close, min_len)
    offset = get_offset(offset)

    if high is None or low is None or close is None:
        return

    # `macd()` swaps fast/slow when slow < fast, so its column suffix can
    # differ from the arguments passed in -- select the histogram by
    # position (macd, histogram, signal is the dict insertion order
    # `macd.py` builds), never by a reconstructed name.
    macd_df = _macd(close, fast=fast, slow=slow, signal=signal)
    if macd_df is None:
        return
    hist = macd_df.iloc[:, 1]

    h_v = hist.to_numpy(dtype=float)
    low_v = low.to_numpy(dtype=float)
    high_v = high.to_numpy(dtype=float)

    sig, depth, strict = _macdhdiv_core(h_v, low_v, high_v, min_gap, max_gap, max_depth)

    sig_s = Series(sig, index=close.index)
    depth_s = Series(depth, index=close.index)
    strict_s = Series(strict, index=close.index)

    if offset != 0:
        sig_s = sig_s.shift(offset)
        depth_s = depth_s.shift(offset)
        strict_s = strict_s.shift(offset)

    _all = (sig_s, depth_s, strict_s)
    if "fillna" in kwargs:
        for s in _all:
            s.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        for s in _all:
            s.fillna(method=kwargs["fill_method"], inplace=True)

    sig_s.name = f"MACDHDIV_{fast}_{slow}_{signal}"
    depth_s.name = "MACDHDIV_DEPTH"
    strict_s.name = "MACDHDIV_STRICT"
    sig_s.category = depth_s.category = strict_s.category = "momentum"

    df = DataFrame({sig_s.name: sig_s, depth_s.name: depth_s, strict_s.name: strict_s})
    df.name = sig_s.name
    df.category = "momentum"
    return df


macdhdiv.__doc__ = \
"""MACD-Histogram Divergence (MACDHDIV)

A causal flag for Elder's classic MACD-Histogram divergence, the depth of
the second extreme relative to the first, and a strict variant that adds
Kerry Lovvorn's 20-40 bar spacing and half-depth filters.

Source: Alexander Elder, *The New Trading for a Living* (Wiley 2014),
ch. 23 "Moving Average Convergence-Divergence", the divergence passages
(the 20-40 bar / half-depth filters there are credited to Kerry
Lovvorn's research); and *Come Into My Trading Room* (Wiley 2002), ch. 6,
"MACD-Histogram" and "The Strongest Signal". Issue #443 (2026-11-29). The
books describe the pattern by eye; the operational pairing by negative/
positive RUNS, the strict inequalities, the one-bar uptick confirmation,
and the choice to ship three columns (no bars-since-signal column) are
the issue writer's own choices, not restated book text.

Elder's rule, as implemented:
    A NEGATIVE run is a maximal stretch of bars with H < 0 (H == 0
    belongs to no run); a POSITIVE run is the mirror. A run's DEPTH is
    its lowest H (highest for a positive run); its PRICE EXTREME is its
    lowest Low (highest High for a positive run) -- both taken over the
    WHOLE run for the run that just closed, and up to AND INCLUDING bar
    t for the run open at the confirmation bar t (the issue's own
    wording: "over the whole run for the previous run and up to bar t
    for the current one").

    Bullish signal at bar t (the confirmation bar):
        H_(t-1) < 0                                   (in a negative run)
        H_(t-1) < H_(t-2)
        H_t > H_(t-1)                                 (the uptick)
        H_(t-1) is strictly below every earlier H of its own run (so it
            is that run's running minimum SO FAR, i.e. candidate B2)
        a previous (now closed) negative run exists, with depth B1,
            price extreme P1 and B1's own bar index
        |H_(t-1)| < |B1|                              (shallower bottom)
        P2 < P1  strictly, where P2 is the CURRENT run's lowest Low up
            to and including bar t                    (lower price low)
    Bearish signal: the exact mirror on positive runs, Highs, and
        P2 > P1.

    MACDHDIV_{fast}_{slow}_{signal} = +1 / -1 on a signal bar, else 0 (0,
        not NaN, once the underlying histogram is warmed up).
    MACDHDIV_DEPTH = |H_(t-1)| / |B1| on a signal bar (bullish or
        bearish), NaN on every other bar, including when there is no
        previous run to compare against.
    MACDHDIV_STRICT = the same sign as MACDHDIV_{fast}_{slow}_{signal}
        where, ADDITIONALLY, the bar count between the bar of B1 and the
        bar of B2 (bar t-1) is in [min_gap, max_gap] (the issue's own
        reading of "bars between the two bottoms" as a plain bar-index
        difference between the two extreme bars, the same convention
        this package's own `rsi_divergence` uses for its lookback
        window) AND MACDHDIV_DEPTH <= max_depth; else 0.

WHY A SINGLE FORWARD PASS, NOT A ROLLING WINDOW
Elder's rule compares the CURRENT run's running minimum against the
PREVIOUS run's extreme -- an unbounded-length, stateful comparison (a
run can be any length), not a fixed lookback. `macd_area_divergence` and
`rsi_divergence` (this package's other two divergence ports) use the
same one-pass, `prev_*`-variables-updated-unconditionally-on-every-
structure-point shape for the same reason.

CAUSALITY
Every write at bar t reads only H, High and Low at bars <= t: `is_new_min`
/ `is_new_max` and the running run extremes are updated with bar i's own
value before the signal check for bar i+1 runs, and the only forward
read inside that check is `h_v[t]` and `low_v[t]` / `high_v[t]` -- bar t
itself, the confirmation bar, never a bar after it. `prev_neg` / `prev_pos`
are latched only when a run of that sign CLOSES, strictly before any
later run of the same sign can open, so a signal's `B1`/`P1` always
describes a run that finished in the past relative to the run supplying
B2/P2.

SCALE-FREE
MACD-Histogram is price-scaled, but every comparison here is a SIGN test
or a RATIO of two H magnitudes / two prices on the same instrument -- the
price scale cancels in exact arithmetic: multiplying High, Low and Close
by a common positive constant k scales every EMA (linear) and hence H by
k too, so no sign, run boundary, `is_new_min`/`is_new_max` flag or
`P2 </> P1` ordering changes, and MACDHDIV_DEPTH = |k*H|/|k*B1| =
|H|/|B1|. Under a POWER-OF-TWO k (8, 64) this is bit-identical: an
exponent shift introduces no rounding. Under an arbitrary k (10, 3.7)
floating rounding inside the EMA recursion means H(k*close) is only
*close* to k*H(close), not bit-equal, so in principle a bar whose H sits
within rounding noise of a sign boundary could classify into a different
run under a different k -- a risk this module shares with every sign- or
comparison-based indicator in the fork. `tests/test_macdhdiv.py` measures
the three columns exactly equal under k in {10, 3.7} on its fixtures (not
a general proof); MACDHDIV_DEPTH, a pure ratio, is asserted to
`rtol=1e-9` there, matching the convention `obtr`/`macd_area_divergence`
use for the same reason.

Args:
    high (pd.Series): Series of 'high's
    low (pd.Series): Series of 'low's
    close (pd.Series): Series of 'close's
    fast (int): MACD fast EMA length. Default: 12
    slow (int): MACD slow EMA length. Default: 26
    signal (int): MACD signal EMA length. Default: 9
    min_gap (int): Minimum bars between the two compared extremes, the
        strict column only (Lovvorn). Default: 20
    max_gap (int): Maximum bars between the two compared extremes, the
        strict column only (Lovvorn). Default: 40
    max_depth (float): The second extreme's depth ratio must be at most
        this for the strict column. Default: 0.5
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.DataFrame: MACDHDIV_{fast}_{slow}_{signal}, MACDHDIV_DEPTH,
        MACDHDIV_STRICT columns.
"""
