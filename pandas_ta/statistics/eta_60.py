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

#: At `length=2` the ratio is identically 2.0 on every fired bar (one diff `d`, and `ddof=1`
#: variance of two levels is `d**2 / 2`, so numerator/denominator = 2 regardless of `d`) -- a
#: constant column, the thing Gate D's `nunique > 1` exists to catch. Three is the floor that
#: keeps the column non-degenerate; the issue fixes the window at 60 and a smaller or missing
#: `length` falls back to that default, same convention as `ts_ac1_60`/`tf_autocorr_1e_60`.
MIN_LENGTH = 3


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
    good_c = np.where(good, c, np.nan)
    # `var(x + k)` and `(x_i - x_{i-1})` are both invariant to an additive shift `k` in REAL
    # arithmetic, so anchoring every close to the series' own first good one before taking the
    # log changes no window's numerator or denominator -- but it DOES make a price rescale cancel
    # to the BIT in float64: `(k*c) / (k*anchor)` cancels the rescale exactly before `log` is ever
    # called, whereas `log(k*c)` and `log(c) + log(k)` round differently per `c` and do not agree
    # to the bit. Same device as `hjorthmob_60.py` (shipped #459, same category, same construction
    # -- dispersion of a log-close diff over dispersion of the log-close level) and `kalman_trend`.
    first_valid = np.flatnonzero(good)
    anchor = good_c[first_valid[0]] if first_valid.size else np.nan
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        ratio = good_c / anchor
    x = np.log(ratio)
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
    # issue states and not a tolerance. The zero-denominator entries are masked to NaN BEFORE
    # dividing, not after, so a flat window (numerator and denominator both exactly 0.0) never
    # forms a literal 0.0/0.0 at the numpy level.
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
exact zero-variance window rather than surfacing as a spurious large negative ETA. Measured on the
89 frozen BIST frames (Gate E run `is495-eta_60-85f9d1c1`): `non_nan` 393,598 of 398,849 pooled
bars, short by exactly 89 * 59 -- the warm-up and nothing else, so no flat window or bad close
occurred anywhere in that cache; this clip is a defensive floor on a mathematical invariant, not a
fix for an observed bad value.

Causal: bar T reads closes T - length + 1 .. T, via `pandas.Series.rolling`'s own trailing window.
Measured by a future-perturbation sweep: 0 bars leak on a walk, a tick-rounded walk and an AR(1)
path (docs/Eta60Measured.md, section D).

Scale-free, bit-identical at x8/x64 and to a measured tolerance at x10/x3.7 -- same device as
`hjorthmob_60` and `kalman_trend`. Every close is converted to a ratio against the series' own
first good close BEFORE the logarithm is taken: `x = ln(close / anchor)`. In REAL arithmetic this
is the same quantity as `ln(close)` up to an additive constant (`var(x + k) == var(x)`, and the
constant cancels in every one-bar difference), but in float64 it is also bit-identical under a
price rescale, because `(k*close) / (k*anchor)` cancels the rescale exactly BEFORE `log` is ever
called -- unlike `log(k*c)` vs `log(c) + log(k)`, which round differently per `c` and do not agree
to the bit. Measured on a 1,500-bar walk and a tick-rounded frame: 0 bars differ at x8/x64
(`pandas.Series.equals`, exact), and max |diff| at x10/x3.7 stays at the same ~1e-12 floating-point
noise level as before anchoring (docs/Eta60Measured.md, section E).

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
    length (int): Log closes per window. At least 3 -- at `length=2` the ratio is identically 2.0
        on every fired bar, a constant column -- and a smaller or missing value falls back to the
        default. Default: 60
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: ETA_{length}, dimensionless, always >= 0
"""
