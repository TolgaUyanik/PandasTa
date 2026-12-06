# -*- coding: utf-8 -*-
"""ETA_60 -- issue #495.

Source: von Neumann, J. (1941), "Distribution of the Ratio of the Mean Square Successive
Difference to the Variance", Annals of Mathematical Statistics 12(4): 367-395; read as `Eta` by
feets (MIT, github.com/quatrope/feets, `ext_eta.py`), whose docstring gives the formula and cites
Kim et al. (2014), "The EPOCH Project: I." Astronomy & Astrophysics 566: A43; restated (not copied)
by PandasTa issue #495 as a window on LOG CLOSE rather than feets' magnitude series, with a fixed
60-close window and no output transform.

TODO(port): nothing left -- this is the implementation, not the scaffold.
"""
import numpy as np
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

#: A window of two closes gives exactly one diff and `ddof=1` variance needs at least two levels
#: to be defined at all, so two is the floor; the issue fixes the window at 60 and a smaller or
#: missing `length` falls back to that default, same convention as `ts_ac1_60`/`tf_autocorr_1e_60`.
MIN_LENGTH = 2


def eta_60(close, length=None, offset=None, **kwargs):
    """Indicator: von Neumann's ratio on log close (ETA)"""
    # Validate Arguments
    length = int(length) if length and int(length) >= MIN_LENGTH else 60
    close = verify_series(close, length)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    # A close that is not finite or not positive has no logarithm, so it is bad data and is
    # dropped before the log rather than let `log` raise or warn on it. This is narrower than the
    # issue's own words ("not positive or is NaN") only in also catching +inf, which is
    # "positive" by that literal reading but whose log is +inf -- a value the column's own stated
    # range (">= 0", a finite ratio) cannot hold, and which no real price feed produces; the same
    # guard this fork already applies to every other log-price or log-return column
    # (`tf_autocorr_1e_60`, `ts_ac1_60`).
    good = np.isfinite(c) & (c > 0.0)
    x = np.log(np.where(good, c, np.nan))
    xs = Series(x, index=close.index)

    # `rolling(window=length, min_periods=length)` only reports a bar whose window holds `length`
    # NON-NaN values -- and a window of exactly `length` values can only reach `length` non-NaN
    # members by having ALL of them non-NaN, so this is "every close in the window is good",
    # exactly the issue's NaN rule, with no separate scan needed.
    rolling = xs.rolling(length, min_periods=length)
    # The sample variance (ddof=1) of the window's `length` log closes -- the denominator.
    # `rolling.var` accumulates ONLINE (added on window-entry, subtracted on exit, same
    # mechanism `ts_ac1_60`'s own docstring flags for its variance/sum accumulators), so a
    # window that is flat except for rounding can round to a TINY NEGATIVE number on some
    # numpy/CPU dispatch path rather than exactly 0 -- a sample variance is never negative in
    # real arithmetic, so `clip(lower=0.0)` folds that residue into the same "zero variance"
    # case the issue's own NaN rule already covers, instead of letting a sign flip divide a
    # positive numerator into a large, spurious NEGATIVE eta.
    denominator = rolling.var(ddof=1).clip(lower=0.0)

    # The numerator is the mean squared one-bar difference. `xs.diff()` is NaN wherever either of
    # the pair is NaN, so `rolling(length - 1, min_periods=length - 1).mean()` on its square is
    # NaN unless the window's `length - 1` diffs are ALL present -- which, since each one needs
    # both its closes, is implied by (and here checked independently of) the level window's own
    # all-good test above; the two windows are aligned so that both end on the same bar `T` and
    # read the same `length` closes, T - length + 1 .. T.
    # Same online-accumulation residue risk as the denominator above, on a sum of squares this
    # time: clipped for the same reason.
    sq_diff = xs.diff() ** 2
    numerator = sq_diff.rolling(length - 1, min_periods=length - 1).mean().clip(lower=0.0)

    # A window whose `length` log closes are identical has zero variance: the issue's own rule is
    # "zero", not "near zero" (unlike this fork's usual epsilon floor on a dimensionless quantity,
    # e.g. `ts_ac1_60`'s `NOISE_FLOOR` on return variance), so the test is the exact equality the
    # issue states and not a tolerance. A flat window makes numerator and denominator BOTH exactly
    # 0.0 (every diff inside it is 0.0 too), so dividing first and masking after -- the previous
    # form of this line -- computed 0.0/0.0 at the numpy level on every flat window, raising
    # `RuntimeWarning: invalid value encountered in true_divide` before `.where()` ever ran; a
    # strict warnings-as-errors numpy environment turns that into a crash. Replacing the
    # zero-denominator entries with NaN BEFORE dividing means the division is NaN/x or x/NaN,
    # which numpy propagates silently with no warning, for the identical NaN result.
    eta = numerator / denominator.where(denominator != 0.0)

    # Offset
    if offset != 0:
        eta = eta.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        eta.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    eta.name = f"ETA_{length}"
    eta.category = "statistics"

    return eta


eta_60.__doc__ = \
"""Von Neumann's ratio on log close (ETA)

How jumpy the last `length` log closes are step to step compared with how widely they spread
around their own mean: the mean squared one-bar difference of the window's log closes, divided by
their own sample variance.

    x              = ln(close), the window's `length` values
    numerator      = mean over the `length - 1` one-bar differences of (x[i] - x[i-1])**2
    denominator    = sample variance (ddof=1) of the `length` x values
    ETA            = numerator / denominator

Source: von Neumann (1941); read as `Eta` by feets (MIT), whose docstring cites Kim et al. (2014);
restated by PandasTa issue #495, not copied from feets' own code (feets is not installed in this
worktree and web access is unavailable, so the formula under test is the issue's restatement of
the cited papers' quantity, and anything feets' implementation does beyond that -- NaN handling,
the magnitude-vs-log-close input, its optional output transforms -- is unverified here and nothing
in this module describes it).

The issue's own departures from feets, each the issue-writer's choice:
* a FIXED 60-close window, not a parameter feets exposes freely;
* the input is the LOG CLOSE (the level), not a return, because on returns the ratio is
  `2 * (1 - rho1)` and duplicates `TS_AC1_60`;
* a window whose variance is exactly zero gives NaN, not a tolerance band;
* feets' optional output transforms (its `Eta_e` variants) are not applied.

Reads near 0 for a smooth trend (consecutive closes close to each other relative to the window's
own spread) and about 2 for an uncorrelated (iid) log-close path -- von Neumann's own asymptotic
result for an uncorrelated series. Always >= 0 by construction (both the numerator and the
denominator are sums of squares) -- enforced with `clip(lower=0.0)` on both rolling results before
the division, because `pandas.Series.rolling`'s `.var`/`.mean` accumulate ONLINE (added on
window-entry, subtracted on exit) and can round a near-flat window to a tiny NEGATIVE value on some
numpy/CPU dispatch path instead of exactly 0; such a residue now collapses to the same NaN as an
exact zero-variance window rather than surfacing as a spurious large negative ETA. Added after the
launcher's Gate E run on real BIST data failed with no further detail surfaced to the session that
measured Gates A-D (docs/Eta60Measured.md, 'Gate E'); not reproduced by a dedicated sweep over nine
price levels and five sigmas on this machine's pandas 2.3.3, so this is a defensive floor on a
mathematical invariant, not a fix for an observed bad value.

Round 2 (Gate E re-failed, again with no detail surfaced): a flat window makes numerator AND
denominator both exactly 0.0 by construction, so computing `numerator / denominator` and masking
the zero-variance case afterward -- the previous spelling -- divides 0.0 by 0.0 at the numpy level
on every flat window, raising `RuntimeWarning: invalid value encountered in true_divide` before the
mask ever runs. Silent here (this repo's default pytest config does not turn warnings into
failures), but a crash under a warnings-as-errors numpy environment -- plausible for the private
Gate E harness, and real BIST data (halted or limit-frozen stocks) hits an exactly flat 60-bar
window far more often than this module's synthetic random-walk tests do. Fixed by masking the
zero-denominator entries to NaN BEFORE dividing, so the division is NaN/x rather than 0.0/0.0, for
the identical NaN result with no warning (`tests/test_eta_60.py::test_flat_window_divides_with_no_runtime_warning`).

Causal: bar T reads closes T - length + 1 .. T, via `pandas.Series.rolling`'s own trailing window.
Measured by a future-perturbation sweep: 0 bars leak on a walk, a tick-rounded walk and an AR(1)
path (docs/Eta60Measured.md, section D).

Scale-free, but to a measured TOLERANCE, not bit-identical at x8/x64 -- unlike this fork's
ratio-built columns (`ts_ac1_60`, `tf_autocorr_1e_60`). A rescaled price shifts every log close by
the same additive constant in REAL arithmetic (`log(k*c) = log(k) + log(c)`), which cancels
exactly in both the one-bar differences and the variance of a real number. In float64 it does not
cancel to the bit, because `log`'s own rounding error is a function of its argument, so
`log(k*c) - log(c)` is not bit-identically the same constant for every `c` in the window. Measured
on a 1,500-bar walk: max |diff| 3.53e-12 at x8 and 1.21e-11 at x64 (both well inside the module's
own `rtol=1e-9` test, and the same order as the x10/x3.7 deltas, 2.70e-12 and 1.20e-12), with NaN
masks matching exactly at all four factors (docs/Eta60Measured.md, section E).

NaN on the first `length - 1` bars; NaN on any window holding a close that is not finite or not
positive (NaN, infinite, zero, or negative); NaN on any window whose `length` log closes have a
sample variance of exactly 0 (a perfectly flat window).

Cost: two O(n) rolling passes (one on the log closes for the variance, one on their squared
one-bar differences for the numerator), each internally O(1) per bar; no per-window Python loop.

Calculation:
    Default Inputs:
        length=60
    x[t]    = ln(close[t])
    ETA[T]  = (mean over i in (T-length+2)..T of (x[i] - x[i-1])**2)
              / sample_variance(x[T-length+1 .. T], ddof=1)

Args:
    close (pd.Series): Series of 'close's
    length (int): Log closes per window. At least 2 -- fewer leaves no sample variance to divide
        by -- and a smaller or missing value falls back to the default. Default: 60
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: ETA_{length}, dimensionless, always >= 0
"""
