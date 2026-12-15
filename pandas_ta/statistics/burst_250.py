# -*- coding: utf-8 -*-
"""BURST_250 -- issue #492 (BURST-250). Source: Goh, K.-I. & Barabasi, A.-L.,
"Burstiness and memory in complex systems", EPL (Europhysics Letters)
81(4): 48002 (2008), DOI 10.1209/0295-5075/81/48002 (metadata confirmed in
Crossref). The paper defines B = (s - m) / (s + m) for the gaps BETWEEN
successive events, m and s the mean and population sd of those gaps -- found
in the description of hctsa's `DN_Burstiness` (GPL-3.0; Fulcher, Little &
Jones 2013, J. R. Soc. Interface 10(83): 20130048), read for its description
only, no code used. hctsa applies the statistic to the raw VALUES, ignoring
order; this module follows the paper's own definition instead, on the gaps
between events, as the issue instructs. The finite-size correction of Kim &
Jo (Phys. Rev. E 94, 032311, 2016, cited by hctsa) is NOT applied: its
formula and the meaning of its sample size could not be confirmed from the
paper, so this module skips it, per the issue.

Departures from the issue's wording, all the issue-writer's choice: input is
log returns over a fixed W = 250-return window (251 closes); an event is a
return at least k = 1.5 window sd from the window mean (about 13% of bars
under a normal law); at least 5 gaps (6 events) required; population sd
(ddof=0) of the gaps.

GATE A -- source kind "math": no Pine line, no TA-Lib C function, no pinned
library call to read; `hctsa`/`DN_Burstiness` was read for its description
only (GPL-3.0, no code used) per the issue. `tests/test_burst_250.py` checks
this module against an independent, module-free Python loop written
directly from the formula below (the unconditional CI oracle).

FORMULA (the issue's own words, restated):
    r_t      = LN(close_t / close_(t-1)), t = 1 .. n-1  (log return)
    window   = r_(T-W+1) .. r_T, W = 250 returns (251 closes)
    mu, sigma = mean, sample sd (ddof=1) of the window's returns
    event at t iff |r_t - mu| >= k * sigma, k = 1.5
    gaps     = differences in bar index between successive events (each >= 1)
    n        = number of gaps = events - 1
    m        = mean(gaps), s = population sd (ddof=0) of gaps
    BURST    = (s - m) / (s + m)
    NaN if n < 5 (fewer than 6 events), if sigma == 0, or if s + m == 0
    NaN until W + 1 = 251 closes exist

CAUSAL: bar T's window is returns T-W+1 .. T (closes T-W .. T), and `mu`,
`sigma` and every event flag inside it are pure functions of that window's
own returns -- nothing at or after T+1 is read. `tests/test_burst_250.py`
proves this with a future-perturbation sweep (bars before a perturbed offset
J stay bit-identical whether or not the frame's tail is replaced; the real
module leaks 0 of 9 swept offsets) and a write-index mutant (the
window-to-bar write moved one bar earlier): a one-bar-early write can only
ever move ONE row (J - 1) per swept offset, so detection is coincidence-prone
(both sides can tie at NaN or at the same discrete gap-derived ratio) --
measured leaking at 3 of 9 offsets, strictly positive and never all 9,
the same pattern `nm_mmi_250.py` documents for its own mutants.

SCALE-FREE: `r_t = LN(close_t / close_(t-1))` is a price RATIO's log:
`LN((k*a)/(k*b)) = LN(a/b)` is the identical double whenever `k` is an
exactly representable power of two (the multiply introduces no rounding, so
numerator and denominator are scaled by the same exact factor and the ratio,
hence its log, is bit-for-bit unchanged) -- the same argument `nm_mmi_250`
and `c22_high_fluctuation` already rely on. Every downstream step (mean, sd,
the event comparison, the gap statistic) is a pure function of that
bit-identical return array, so `BURST_{length}` is BIT-IDENTICAL under a
x8/x64 price rescale. A non-power-of-two rescale (x10, x3.7) is not exact at
the division/log step, so each return picks up independent last-bit rounding
noise; the column stays within a tiny tolerance except on the rare window
where the noise flips an event's `>=` comparison right at the k*sigma
boundary, which can move that window's gap set (and so its value) outright.
Measured in docs/measure_burst_250.py / docs/Burst250Measured.md, Gate D.

Cost: O(W) per bar. The event mask over every window of a chunk is built in
one broadcasted comparison (no per-bar Python loop); the mask is then turned
into each row's own ordered event-position list by sorting a
"column-index-or-sentinel" key per row (`np.argsort`, vectorised across every
row at once -- the same device `atten_100.py` uses for its "next extremum"
scan), and the gap mean/population-sd are read off that ordered list with a
single `np.diff` plus two masked sums per row, never a per-bar or per-event
Python loop.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

#: The issue's own event threshold, in window standard deviations. Fixed by
#: the issue's "Parameters" line, not a free parameter of this column.
K_SIGMA = 1.5
#: The issue's own floor on the number of GAPS (not events: a gap needs two
#: events, so this floor needs MIN_GAPS + 1 = 6 events in the window).
MIN_GAPS = 5
#: `length` returns need `length + 1` closes (the extra one gives `r[0]` a
#: predecessor, which is itself still NaN -- there is no close before bar 0
#: -- so the first window is automatically blanked by the NaN-window check
#: below, exactly matching "NaN until 251 closes exist" without a special
#: case). Mirrors `nm_mmi_250.py`'s `EXTRA_CLOSES`.
EXTRA_CLOSES = 1
#: True structural floor: `MIN_GAPS` gaps need `MIN_GAPS + 1` events, and an
#: event needs one return each, so a window shorter than this can NEVER
#: reach `MIN_GAPS` gaps regardless of data -- it would always be NaN. Also
#: at least 2 so the sample sd (ddof=1) of the window's returns is defined.
MIN_LENGTH = MIN_GAPS + 1


def burst_250(close, length=None, offset=None, **kwargs):
    """Indicator: Goh-Barabasi burstiness of 1.5-sigma-move gaps (BURST)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 250
    close = verify_series(close, length + EXTRA_CLOSES)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not finite and positive has no log return: it, and
    # every window touching it (as either endpoint of a ratio), is missing.
    c = np.where(np.isfinite(c) & (c > 0), c, np.nan)

    r = np.full(c.size, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        r[1:] = np.log(c[1:] / c[:-1])
    r = np.where(np.isfinite(r), r, np.nan)

    # (n - length + 1, length) causal windows of returns, oldest first. The
    # window ending at bar T holds r[T-length+1 .. T]; r[0] is always NaN
    # (no predecessor), so the very first window is caught by `bad` below.
    windows = sliding_window_view(r, length)
    n_windows = windows.shape[0]
    bad = np.isnan(windows).any(axis=1)
    # A `bad` row's own entries could hold NaN; substitute a harmless 0.0 so
    # the arithmetic below never raises or warns on a row this module's
    # output is about to blank out anyway.
    safe = np.where(bad[:, None], 0.0, windows)

    mu = safe.mean(axis=1, keepdims=True)
    sigma = safe.std(axis=1, ddof=1, keepdims=True)  # sample sd, per the issue
    zero_sigma = (sigma[:, 0] == 0.0)
    safe_sigma = np.where(sigma == 0.0, 1.0, sigma)  # avoid a 0-division below
    event = np.abs(safe - mu) >= K_SIGMA * safe_sigma

    # Ordered event positions per row, found by sorting a per-column key
    # that is the column index itself for an event and an unreachable
    # sentinel (`length`) otherwise -- events sort first, in their original
    # (increasing) column order, with no per-row Python loop.
    col = np.broadcast_to(np.arange(length), event.shape)
    key = np.where(event, col, length)
    order = np.argsort(key, axis=1, kind="stable")
    positions = np.take_along_axis(col, order, axis=1)

    n_events = event.sum(axis=1)
    n_gaps = n_events - 1
    safe_n_gaps = np.where(n_gaps > 0, n_gaps, 1)

    # `positions[:, :n_events]` holds each row's own sorted event columns;
    # `np.diff` over the WHOLE row is still correct where it matters, since
    # only the first `n_gaps` differences fall strictly inside that prefix
    # (`gap_idx < n_gaps` below) -- the entries past it are discarded by the
    # mask, not relied on.
    gaps = np.diff(positions, axis=1)
    gap_idx = np.broadcast_to(np.arange(length - 1), gaps.shape)
    valid_gap = gap_idx < n_gaps[:, None]
    gaps_safe = np.where(valid_gap, gaps, 0)

    m = gaps_safe.sum(axis=1) / safe_n_gaps
    mean_sq = (gaps_safe.astype(np.float64) ** 2).sum(axis=1) / safe_n_gaps
    # Clip guards only float rounding at the n_gaps==1 boundary (variance
    # exactly 0 there); gaps are always >= 1, so the true variance is >= 0.
    var = np.clip(mean_sq - m ** 2, 0.0, None)
    s = np.sqrt(var)

    denom = s + m
    # Structurally unreachable (every gap is >= 1, so m >= 1 whenever
    # n_gaps >= 1, hence s + m >= 1 > 0): guarded anyway because the issue's
    # own formula states the NaN case explicitly.
    zero_denom = (denom == 0.0)
    safe_denom = np.where(zero_denom, 1.0, denom)
    burst = (s - m) / safe_denom

    invalid = bad | zero_sigma | (n_gaps < MIN_GAPS) | zero_denom
    burst = np.where(invalid, np.nan, burst)

    out = np.full(c.size, np.nan)
    out[length - 1:length - 1 + n_windows] = burst
    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name & Category
    result.name = f"BURST_{length}"
    result.category = "statistics"

    return result


burst_250.__doc__ = \
"""Goh-Barabasi burstiness of 1.5-sigma-move gaps (BURST)

Whether big moves in the trailing `length`-return window arrive at regular
spacing (-1), like a Poisson process (about 0), or in bursts (toward +1).
An "event" is a log return at least `k = 1.5` window standard deviations
from the window's own mean -- about 13% of bars under a normal law; the
statistic reads the GAPS (bar-index differences) between successive events,
not the returns' own values.

Calculation:
    Default Inputs:
        length=250
    r_t    = LN(close_t / close_(t-1))
    window = r_(T-length+1) .. r_T
    mu, sigma = mean, sample sd (ddof=1) of window
    event at t iff |r_t - mu| >= 1.5 * sigma
    gaps   = bar-index differences between successive events
    n      = count(gaps); m = mean(gaps); s = population sd (ddof=0) of gaps
    BURST  = (s - m) / (s + m)

Source: Goh, K.-I. & Barabasi, A.-L., "Burstiness and memory in complex
systems", EPL 81(4): 48002 (2008), read via the description (not the code)
of hctsa's `DN_Burstiness` (GPL-3.0; Fulcher, Little & Jones 2013). hctsa
applies the statistic to raw values, ignoring order; this column follows the
paper's own definition on the gaps between events instead, per issue #492.
The Kim & Jo (2016) finite-size correction hctsa cites is NOT applied here:
its formula and sample-size meaning could not be confirmed from the paper.

Expect rank overlap with this fork's own `C22OUTLIERTIMINGPOS_100` (also an
outlier-timing statistic) and `TS_PEAKS_20_2` (also event-spacing-adjacent,
on a much shorter window) -- the issue's own two named comparators. See
docs/Burst250Measured.md for the measured rho against both.

Causal: bar T's window is returns T-length+1 .. T (closes T-length .. T),
measured by a future-perturbation sweep. Scale-free: every input is a log
price RATIO; a power-of-two price rescale (x8, x64) is an exact float
multiply, so the ratio and its log are bit-identical -- bit-identical
there. An arbitrary rescale (x10, x3.7) is NOT provably order- or
value-preserving at the event-threshold boundary, since the rescale and the
division/log each round independently; it is MEASURED within a tight
tolerance (and can occasionally move a window whose event sits exactly at
the k*sigma boundary) -- see docs/Burst250Measured.md, Gate D.
NaN until `length` + 1 closes exist, on any window holding a close that is
NaN, infinite, zero or negative, when the window's own return sd is 0, or
when fewer than `MIN_GAPS` = 5 gaps (6 events) are found in the window.

Nothing here tests predictive value. Existence, not evidence.

Args:
    close (pd.Series): Series of 'close's
    length (int): Log returns per window, so `length + 1` closes. At least
        `MIN_LENGTH` = 6 (the true floor to ever reach 5 gaps) -- a smaller
        or missing value falls back to the default. Default: 250
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: BURST_{length}, in [-1, 1], dimensionless and scale-free in
        both the returns and the time unit; see docs/Burst250Measured.md for
        the measured range and distribution.
"""
