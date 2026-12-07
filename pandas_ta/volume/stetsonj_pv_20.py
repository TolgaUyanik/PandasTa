# -*- coding: utf-8 -*-
"""Stetson J on (log return, log volume change) pairs, 20-bar window
(STETSONJ_PV_20) -- issue #506. Source: Stetson, P.B. (1996), "On the
Automatic Determination of Light-Curve Parameters for Cepheid Variables",
Publications of the Astronomical Society of the Pacific 108(728): 851-876
(Crossref DOI 10.1086/133808; cited by the feets `StetsonK` docstring).
Formula read as `StetsonJ` in feets (MIT, `ext_stetson.py`, docstring citing
Richards et al. 2011, ApJ 733(1): 10) and as `stetson_j` in cesium (BSD-3,
`cesium/features/stetson.py`). The index was defined for two simultaneous
brightness series of one star; the issue reapplies it to one price series'
own two derived "bands": the bar-to-bar log return of close and the
bar-to-bar change of log volume. "Existence, not evidence" (the issue's own
words) -- nothing here tests whether this coincidence predicts anything.

GATE A -- the issue's own restated formula, read line by line:

    a_t = ln(close_t / close_(t-1));  b_t = ln(volume_t / volume_(t-1))
    d_a,k = sqrt(N/(N-1)) * (a_k - mean(a)) / sd(a)     (same for d_b,k)
    P_k = d_a,k * d_b,k
    STETSONJ_PV_N = (1/N) * sum_k sign(P_k) * sqrt(|P_k|),  sign(0) = 0
    N = 20 pairs, mean/sd taken over the CURRENT N-pair window.

Three departures, each the issue's own explicit instruction, not a choice
made here:
* the libraries divide by per-point measurement ERRORS (feets/cesium read
  two photometric error arrays); prices carry none, so the window's own
  sample standard deviation (`ddof=1`, pandas' default) stands in for each
  error, for BOTH series.
* the plain window MEAN replaces the error-weighted mean; cesium's
  iterative robust mean (`stetson.py`'s `_mean`, a signal/noise-weighted
  loop) is explicitly not used.
* a FIXED 20-pair window (not a free `length` parameter in the libraries'
  sense) -- kept here as a `length` argument defaulting to 20, this fork's
  standing convention for a fixed-suffix port (see `pvcorr`,
  `rd_corr_c_obv_20`): the column name always carries the window that
  produced it, whatever the caller passes.

CAUSALITY. `a_t` and `b_t` read only `close`/`volume` at `t` and `t-1`.
STETSONJ_PV_20 at bar `t` uses the window of pairs `a_(t-19..t)`,
`b_(t-19..t)` -- i.e. raw bars `t-20..t` -- and nothing later. The window
statistics (`mean`, `sd`) are computed from that SAME window, not from any
later data, matching the issue's "mean/sd of each series" read as the
current window's own mean/sd (the only reading consistent with "a window of
N=20 pairs needs 21 closes and 21 volumes" -- a running or whole-series
mean/sd would need no such fixed span). Verified by future-perturbation
(`tests/test_stetsonj_pv_20.py`) and by an `exec`'d in-memory mutant that
shifts the final write one bar early.

NaN RULES, read from the issue's own list:
* NaN until 21 closes and 21 volumes exist -- the first defined bar is index
  `length` (0-indexed), the 21st bar.
* NaN when `sd(a) == 0` or `sd(b) == 0` in the current window (a constant
  series inside the window makes every `d` a `0/0`, which is already NaN by
  IEEE754 and already propagates through `sign`/`sqrt`/the window mean with
  no `nanmean`/`nanstd` anywhere in this module; the explicit mask below is
  a visible assertion of this NaN rule, not a correction to different
  arithmetic).
* NaN when any volume in the 21-bar span is `<= 0` or NaN, or any close in
  that span is not positive. Enforced per PAIR, not as one block-level flag:
  `a_k`/`b_k` is masked to NaN whenever either of the two raw bars it reads
  (`k` or `k-1`) fails the close-positive / volume-positive-and-not-NaN
  test. A single bad raw bar then poisons every pair that touches it (one or
  two of the window's 20 pairs), which poisons the window's `mean`/`sd`
  (`numpy.mean`/`numpy.std` of an array containing NaN is NaN, no
  `nanmean`/`nanstd` anywhere in this module), which poisons
  STETSONJ_PV_20 for that `t` -- the issue's "any ... in the 21-bar span"
  reached by ordinary NaN propagation, not a second explicit span check.

SCALE-FREE. Both `a` and `b` are logs of RATIOS of one input to itself one
bar back, so a constant positive rescale of `close` (or `volume`) cancels
inside every ratio before the log ever runs: `log((k*close_t)/(k*close_(t-1)))
== log(close_t/close_(t-1))` in exact arithmetic, and bit-identical in
float64 for a power-of-two `k` (the same reasoning `pvcorr` and `pfe` use for
their own ratio-based steps). The whole pipeline downstream of `a`/`b`
(z-scoring, products, signed square roots, the window mean) never reads
`close` or `volume` again, so STETSONJ_PV_20 is invariant to any positive
rescale of either input, independently or together -- measured in
`docs/StetsonjPv20Measured.md`.

BOUND. `sum_k d_a,k^2 == N` and `sum_k d_b,k^2 == N` by construction (the
`sqrt(N/(N-1))` factor is exactly what turns a population-normalised z-score
into one whose SQUARED sum over the window equals `N`, the standard
Stetson-index scaling). Cauchy-Schwarz then bounds `sum_k |P_k| <= N`, and
the triangle/Cauchy-Schwarz argument in Stetson (1996) extends to bound
`|sum_k sign(P_k)*sqrt(|P_k|)| <= N`, so `|STETSONJ_PV_20| <= 1`. Not
clipped here, per the issue; checked to a numeric tolerance in the test
module.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series


def stetsonj_pv_20(close, volume, length=None, offset=None, **kwargs):
    """Indicator: Stetson J on (log return, log volume change) pairs (STETSONJ_PV)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 1 else 20
    close = verify_series(close, length + 1)
    volume = verify_series(volume, length + 1)
    offset = get_offset(offset)
    if close is None or volume is None:
        return

    if not close.index.equals(volume.index):
        raise ValueError(
            "stetsonj_pv_20: `close` and `volume` are indexed differently. "
            "Pairing mismatched bars would silently garble every window."
        )

    n = close.shape[0]
    out = np.full(n, np.nan)

    if n - 1 >= length:
        c = close.to_numpy(dtype=float)
        v = volume.to_numpy(dtype=float)

        close_bad = ~(c > 0)            # non-positive or NaN
        vol_bad = ~(v > 0)              # non-positive or NaN

        pair_close_bad = close_bad[1:] | close_bad[:-1]
        pair_vol_bad = vol_bad[1:] | vol_bad[:-1]

        with np.errstate(divide="ignore", invalid="ignore"):
            a_raw = np.log(c[1:] / c[:-1])
            b_raw = np.log(v[1:] / v[:-1])
        a = np.where(pair_close_bad, np.nan, a_raw)  # a[i] == a_(i+1) in Gate A's subscripts
        b = np.where(pair_vol_bad, np.nan, b_raw)

        wins_a = sliding_window_view(a, length)      # shape (n - length, length)
        wins_b = sliding_window_view(b, length)

        mean_a = wins_a.mean(axis=1)
        mean_b = wins_b.mean(axis=1)
        sd_a = wins_a.std(axis=1, ddof=1)
        sd_b = wins_b.std(axis=1, ddof=1)
        scale = np.sqrt(length / (length - 1))

        with np.errstate(divide="ignore", invalid="ignore"):
            d_a = scale * (wins_a - mean_a[:, None]) / sd_a[:, None]
            d_b = scale * (wins_b - mean_b[:, None]) / sd_b[:, None]
            p = d_a * d_b
            contrib = np.sign(p) * np.sqrt(np.abs(p))
        j = contrib.mean(axis=1)
        # already NaN by IEEE754 0/0 above (see module docstring); kept as a
        # visible assertion of the rule, not a correction to the arithmetic.
        j = np.where((sd_a == 0) | (sd_b == 0), np.nan, j)

        out[length:] = j

    result = Series(out, index=close.index)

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
    result.name = f"STETSONJ_PV_{length}"
    result.category = "volume"

    return result


stetsonj_pv_20.__doc__ = \
"""Stetson J on (log return, log volume change) pairs (STETSONJ_PV)

Whether big price moves coincide with big volume changes in the last 20
bars, with each pair's contribution square-rooted so one extreme pair
cannot dominate. Positive means moves and volume surges go together.
Adapted from Stetson's (1996) light-curve index (feets `StetsonJ`, cesium
`stetson_j`) to one price series' own two derived bands: the bar-to-bar log
return of close and the bar-to-bar change of log volume. "Existence, not
evidence" -- nothing here tests predictive value. See
docs/StetsonjPv20Measured.md for the measured numbers.

Calculation:
    Default Inputs:
        length=20
    a_t = LN(close_t / close_(t-1))
    b_t = LN(volume_t / volume_(t-1))
    Over the trailing `length`-pair window [t-length+1, t]:
        d_a,k = SQRT(length/(length-1)) * (a_k - MEAN(a)) / STDEV(a, ddof=1)
        d_b,k = SQRT(length/(length-1)) * (b_k - MEAN(b)) / STDEV(b, ddof=1)
        P_k   = d_a,k * d_b,k
    STETSONJ_PV = (1/length) * SUM(SIGN(P_k) * SQRT(|P_k|))   (SIGN(0) = 0)

Args:
    close (pd.Series): Series of 'close's
    volume (pd.Series): Series of 'volume's
    length (int): Number of (return, volume-change) pairs per window.
        Default: 20
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): 'ffill'/'pad' or 'bfill'/'backfill'

Returns:
    pd.Series: STETSONJ_PV_{length}, bounded in [-1, 1] (not clipped). NaN
        for the first `length` bars, whenever the window's sd(a) or sd(b)
        is 0, or whenever any close/volume in the 21-bar span is
        non-positive or NaN.
"""
