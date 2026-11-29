# -*- coding: utf-8 -*-
"""SMT -- issue #436. Source: Lopez de Prado, *Advances in Financial Machine
Learning* (Wiley 2018), section 17.4.3 (sub/super-martingale tests).

For every trailing window ending at the current bar, with length n between
`min_length` and `length`, fit one of four trend shapes by OLS and take the
largest normalised |t|-ratio of the trend's curvature/growth coefficient
over all 81 (default) start points -- how strongly the recent closes are
accelerating away from a flat or linear path, for a given shape.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import DataFrame
from pandas_ta.utils import get_offset, verify_series

#: (tag, uses_log, design-kind). s = 1..n is the bar's position inside the
#: window (purely positional, never the bar's price), so the design matrix
#: for a given (kind, n) is identical for every bar -- it is built and
#: inverted once per n, not once per window.
_SPECS = (("POLY1", False, "poly1"), ("POLY2", True, "poly2"),
          ("EXP", True, "exp"), ("POW", True, "pow"))


def _design(n, kind):
    """(X, index of the curvature/growth coefficient `b` in each row of X).

    Poly1/Poly2/Exp use s centred on its window mean, not raw s = 1..n: a
    shift of the regressor only reparametrises the lower-order terms of a
    polynomial (or a linear model's intercept) and leaves the TOP-degree
    coefficient -- `b` in every one of these specs -- and its standard
    error exactly as they were, because the fit, the residuals and (X'X)^-1's
    entry for `b` are all unchanged by an affine reparametrisation. What it
    fixes is conditioning: raw s^2 up to `length**2` next to a column of 1s
    makes the explicit (X'X)^-1 this module needs (one inverse serves every
    window of that length) numerically unstable -- measured against an
    independent `numpy.linalg.lstsq` oracle on n=30, un-centred disagreed by
    13 orders of magnitude (tests/test_smt.py's Gate A fixture caught this
    before centring was added). Power keeps raw s, since ln(s) is already
    well-scaled (ln(100) ~ 4.6) and centring s would only move it off its
    domain for s <= 0.
    """
    s = np.arange(1, n + 1, dtype=float)
    if kind == "pow":
        return np.column_stack([np.ones(n), np.log(s)]), 1  # c + b*ln(s)
    sc = s - (n + 1) / 2.0
    if kind in ("poly1", "poly2"):          # a + g*s + b*s^2
        return np.column_stack([np.ones(n), sc, sc * sc]), 2
    return np.column_stack([np.ones(n), sc]), 1              # exp: c + b*s


def _stat_for_n(y, n, phi, kind):
    """stat(t0, t) for every end bar t with a full n-bar window ending there.

    X does not depend on y, so (X'X)^-1 is computed once for this n; each
    window only needs X'y (one matmul against the sliding windows) and
    y'y, from which beta and e'e follow by the normal equations -- exact,
    not a rolling-update approximation (the issue's "any exact method is
    fine"). t - t0 == n - 1 for every window of this length, so (t-t0)^phi
    is the single scalar (n-1)**phi, not a per-window computation.
    """
    X, idx_b = _design(n, kind)
    k = X.shape[1]
    if n <= k:
        # n == k is an exact interpolation: e'e is analytically 0, but the
        # cancellation in `yty - (beta*moments).sum(...)` below can round to
        # a tiny POSITIVE float instead of exactly 0 -- which would slip
        # past the `sse > 0` skip test, and n - k == 0 would then divide by
        # zero. Masked structurally, before that arithmetic ever runs, so
        # the skip does not depend on which way a near-zero float rounds.
        return np.full(len(y) - n + 1, np.nan)
    try:
        inv_xtx = np.linalg.inv(X.T @ X)
    except np.linalg.LinAlgError:
        return np.full(len(y) - n + 1, np.nan)

    windows = sliding_window_view(y, n)              # (m, n), m = len(y) - n + 1
    moments = windows @ X                              # (m, k) == X'y per window
    beta = moments @ inv_xtx.T                          # (m, k)
    yty = (windows * windows).sum(axis=1)
    sse = yty - (beta * moments).sum(axis=1)            # e'e = y'y - beta'X'y

    with np.errstate(invalid="ignore", divide="ignore"):
        se_b = np.sqrt((sse / (n - k)) * inv_xtx[idx_b, idx_b])
        stat = np.abs(beta[:, idx_b]) / (se_b * (n - 1) ** phi)
    stat[~(sse > 0)] = np.nan   # e'e <= 0 (degenerate fit): skip, per the issue
    return stat


def _smt_spec(y, length, min_length, phi, kind):
    n_bars = len(y)
    best = np.full(n_bars, np.nan)
    for n in range(min_length, length + 1):
        if n > n_bars:
            continue
        stat_n = _stat_for_n(y, n, phi, kind)
        idx = np.arange(n - 1, n - 1 + len(stat_n))
        cur = best[idx]
        take = np.isfinite(stat_n) & (~np.isfinite(cur) | (stat_n > cur))
        cur[take] = stat_n[take]
        best[idx] = cur
    return best


def smt(close, length=None, min_length=None, phi=None, offset=None, **kwargs):
    """Indicator: Sub/Super-Martingale explosiveness tests (SMT)"""
    # Validate Arguments
    length = int(length) if length and int(length) > 0 else 100
    min_length = int(min_length) if min_length and int(min_length) > 0 else 20
    phi = 0.5 if phi is None else float(phi)
    if not (3 <= min_length <= length):
        raise ValueError(f"smt: need 3 <= min_length <= length; got min_length={min_length}, length={length}")
    if not (0.0 <= phi <= 1.0):
        raise ValueError(f"smt: need 0 <= phi <= 1; got {phi}")
    close = verify_series(close, length)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result. Poly1 fits raw close, so a close*k rescale scales its
    # coefficient and standard error together -- the ratio (and hence the bit
    # pattern under a power-of-two k) is untouched. The log-based specs fit
    # log(close / anchor), not log(close) directly: log(k*P) is not
    # bit-identical to log(P) + log(k) in floating point, but dividing by an
    # anchor that is itself scaled by k cancels k exactly before log ever
    # runs (the device trend_scan and kalman_trend use for the same reason).
    # Either way the shift lands only on the intercept, which both the
    # curvature/growth coefficient and its standard error ignore.
    vals = close.to_numpy(dtype=float)
    finite_pos = np.isfinite(vals) & (vals > 0)
    usable = vals[finite_pos]
    if len(usable) == 0: return
    anchor = usable[0]
    with np.errstate(divide="ignore", invalid="ignore"):
        y_log = np.log(vals / anchor)
    y_log = np.where(finite_pos, y_log, np.nan)

    cols = {}
    for tag, uses_log, kind in _SPECS:
        best = _smt_spec(y_log if uses_log else vals, length, min_length, phi, kind)
        best[: length - 1] = np.nan   # NaN until `length` closes exist, regardless of n
        cols[f"SMT_{tag}_{length}_{min_length}"] = best
    df = DataFrame(cols, index=close.index)

    # Offset
    if offset != 0:
        df = df.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    df.name = f"SMT_{length}_{min_length}"
    df.category = "statistics"

    return df


smt.__doc__ = \
"""Sub/Super-Martingale explosiveness tests (SMT)

For the end bar t and every start bar t0 with n = t - t0 + 1 between
`min_length` and `length` (81 start points at the defaults), fits one of
four trend shapes by OLS over the window's closes, s = 1..n the bar's
position inside the window:

    Poly1:  close_s = a + g*s + b*s^2
    Poly2:  ln(close_s) = a + g*s + b*s^2
    Exp:    ln(close_s) = c + b*s
    Power:  ln(close_s) = c + b*ln(s)

and emits, per shape, the largest normalised t-ratio of `b` over all start
points:

    stat(t0, t) = |b_hat| / (se(b_hat) * (t - t0)^phi)
    SMT_<SHAPE> = max over t0 of stat(t0, t)

se(b_hat)^2 = (e'e / (n - k)) * [(X'X)^-1]_(b,b), k = 3 for Poly1/Poly2,
k = 2 for Exp/Power. X depends only on n (s is positional, never price), so
(X'X)^-1 is built once per window length and reused by every bar; each
window then needs one X'y and one y'y, from which beta and e'e follow by
the normal equations (an exact method, not a rolling approximation).

Source: Lopez de Prado, *Advances in Financial Machine Learning* (Wiley
2018), section 17.4.3. The book sups over every start point back to the
series' start and lets phi range over [0, 1] (0.5 and 1 used in its text);
this port caps the start points to the last `length` bars (issue #436) and
fixes phi, length, min_length at the owner's chosen 0.5 / 100 / 20.

Causal: bar t's output reads only closes t0..t with t0 >= t - length + 1,
i.e. bars <= t. `tests/test_smt.py` mutates the module to shift its output
one bar into the future and shows the real module does not move under a
perturbation of only the tail, while the mutant does.

Scale-free: bit-identical under a close * 8 / * 64 rescale (Poly1 scales
its coefficient and SE together; the log specs ratio against an anchor
that scales the same way, so the shift it would otherwise add cancels
before `log` runs), within tolerance under close * 10 / * 3.7. NaN until
`length` closes exist; a start point is skipped (and a shape is NaN at bars
where every start point was skipped) when its fit has e'e <= 0, when
n == k (an exact interpolation, where e'e is analytically 0 but not
reliably exactly 0 after floating-point cancellation), or when X'X is
singular.

Calculation:
    Default Inputs:
        length=100, min_length=20, phi=0.5

Args:
    close (pd.Series): Series of 'close's
    length (int): The lookback cap on start points (W). Default: 100
    min_length (int): The minimum window length (tau). Default: 20
    phi (float): Exponent on (t - t0) in the denominator, in [0, 1];
        towards 0 favours long trends, towards 1 short noisy bursts.
        Default: 0.5
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.DataFrame: SMT_POLY1_100_20, SMT_POLY2_100_20, SMT_EXP_100_20,
        SMT_POW_100_20 columns (length, min_length in the names; phi is
        not, matching the issue's stated output names).
"""
