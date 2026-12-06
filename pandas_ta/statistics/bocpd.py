# -*- coding: utf-8 -*-
"""BOCPD_P5 / BOCPD_RL -- issue #455 (BOCPD). Source: Adams, R. P. and MacKay, D. J. C. (2007),
"Bayesian Online Changepoint Detection" (arXiv:0710.3742) -- the run-length posterior recursion,
the constant-hazard model and the Normal-Inverse-Gamma / Student-t predictive -- as read in
ta4j's `OnlineChangePointForecastStateIndicator` (MIT licence), whose javadoc names the same
Adams-MacKay recursion. ta4j reports several outputs (including the raw run-0 mass, dropped here
per the issue since a constant hazard makes it always about `h`, and the mean/variance at the MAP
run length, also not asked for); issue #455 takes exactly two, in scale-free form:

    x_t      = ln(close_t / close_(t-1))                      a non-finite x_t resets the filter
    w_l      = log posterior weight of run length l, l = 0..K (K <= MAX_RUN = 252)
    f_l(x)   = Student-t predictive of run l (nu = 2*a_l, location m_l,
               s2 = b_l*(k_l+1)/(a_l*k_l))
    w_0'     = logsumexp_l(w_l + log f_l(x) + logH)            new run 0, prior parameters
    w_(l+1)' = (w_l + log f_l(x)) + logS                       grown run, NIG-updated parameters
    BOCPD_P5 = clip(SUM_{l=0..5} exp(w_l), 0, 1)
    BOCPD_RL = argmax_l(w_l) / MAX_RUN                         ties to the smaller l

Fixed by the issue, not exposed as call parameters (no column name carries them): hazard h =
1/100, truncation MAX_RUN = 252, recent window = 5 (BOCPD_P5 sums l = 0..5, six terms), minimum
observations = 20 (the warm-up), and the Normal-Inverse-Gamma prior mu0=0, kappa0=1e-4, alpha0=2,
beta0=1e-4 -- also the initial, single-run state before the first return.

Source kind is "math" (docs/ImplementingAnIndicator.md step 4's weakest and last-resort case, as
issue #455 itself states: "Source kind: math"): there is no Pine line, no TA-Lib function and no
upstream package to diff against, so Gate A is a hand-derived closed-form fixture plus an
independent scalar-Python re-implementation of the whole recursion, per `tests/test_bocpd.py`.
"""
import numpy as np
from pandas import DataFrame, Series

from pandas_ta.utils import get_offset, verify_series

HAZARD = 1.0 / 100.0
LOG_HAZARD = np.log(HAZARD)
LOG_SURVIVAL = np.log1p(-HAZARD)
MAX_RUN = 252  # largest run-length index kept
MAX_ENTRIES = MAX_RUN + 1  # at most 253 states (run lengths 0..252)
RECENT_WINDOW = 5  # BOCPD_P5 sums run lengths 0..RECENT_WINDOW inclusive (six terms)
MIN_OBS = 20  # consecutive valid returns needed before a bar is reported
MU0, KAPPA0, ALPHA0, BETA0 = 0.0, 1e-4, 2.0, 1e-4

# Lanczos approximation to log-gamma (g=7, n=9; the published Numerical Recipes coefficients,
# re-derived from the formula -- scipy.special.gammaln is a dev-only dependency in this fork
# and is never imported by shipped code).
_LANCZOS_G = 7
_LANCZOS_COEF = np.array([
    0.99999999999980993, 676.5203681218851, -1259.1392167224028,
    771.32342877765313, -176.61502916214059, 12.507343278686905,
    -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7,
])


def _lgamma(x):
    """Log-gamma via the Lanczos approximation above. Valid over this module's whole domain
    (x = a_l or (a_l + 0.5), a_l >= ALPHA0 = 2, so x >= 2.0 always): the x < 0.5 reflection
    branch Lanczos needs for the full real line is never reached and is not implemented."""
    xx = x - 1.0
    total = np.full_like(xx, _LANCZOS_COEF[0])
    for i in range(1, _LANCZOS_G + 2):
        total = total + _LANCZOS_COEF[i] / (xx + i)
    t = xx + _LANCZOS_G + 0.5
    return 0.5 * np.log(2.0 * np.pi) + (xx + 0.5) * np.log(t) - t + np.log(total)


def _logsumexp(a):
    """Stable log(sum(exp(a))) over a 1-D array, reduced to a scalar. An all -inf input (every
    run's mass skipped by a non-finite predictive, or truncated away) returns -inf, not NaN."""
    amax = np.max(a)
    safe_max = amax if np.isfinite(amax) else 0.0
    with np.errstate(divide="ignore"):
        return safe_max + np.log(np.sum(np.exp(a - safe_max)))


def _student_t_logpdf(x, nu, m, s2):
    """Student-t predictive log-density, issue #455's own closed form."""
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        z2 = (x - m) ** 2 / (nu * s2)
        return (_lgamma((nu + 1.0) / 2.0) - _lgamma(nu / 2.0)
                - 0.5 * (np.log(nu) + np.log(np.pi) + np.log(s2))
                - 0.5 * (nu + 1.0) * np.log1p(z2))


def _initial_state():
    """The run-length posterior before the first return: one run (l=0), at the prior -- also
    the state a reset returns to."""
    return (np.array([0.0]), np.array([MU0]), np.array([KAPPA0]), np.array([ALPHA0]),
            np.array([BETA0]))


def _bocpd_step(x, logw, m, k, a, b):
    """One Adams-MacKay update: every previous run l is scored by its own Student-t predictive,
    split into a new run 0 (prior parameters) and a grown run l+1 (NIG-updated parameters),
    truncated to MAX_ENTRIES and renormalised in log space. Returns the new state, or None if
    the total evidence is not finite (the issue's "bar unavailable" case)."""
    nu = 2.0 * a
    s2 = b * (k + 1.0) / (a * k)
    logpdf = _student_t_logpdf(x, nu, m, s2)
    finite = np.isfinite(logpdf)
    # A non-finite predictive log density: that run's mass is skipped (issue's own rule), not
    # propagated as NaN into the logsumexp or the grown entry below.
    pw = np.where(finite, logw + logpdf, -np.inf)

    new_w0 = _logsumexp(pw + LOG_HAZARD)
    grown_w = pw + LOG_SURVIVAL

    k_next = k + 1.0
    m_next = (k * m + x) / k_next
    a_next = a + 0.5
    b_next = b + (k / k_next) * (x - m) ** 2 / 2.0

    # Position i of the concatenation IS run length i: run 0 first, then each old run l grown
    # to l+1 in order. Slicing to MAX_ENTRIES is exactly "truncation drops the grown run 253"
    # once the array is already full -- no separate branch needed for the not-yet-full case.
    new_logw = np.concatenate(([new_w0], grown_w))[:MAX_ENTRIES]
    new_m = np.concatenate(([MU0], m_next))[:MAX_ENTRIES]
    new_k = np.concatenate(([KAPPA0], k_next))[:MAX_ENTRIES]
    new_a = np.concatenate(([ALPHA0], a_next))[:MAX_ENTRIES]
    new_b = np.concatenate(([BETA0], b_next))[:MAX_ENTRIES]

    total = _logsumexp(new_logw)
    if not np.isfinite(total):
        return None
    return new_logw - total, new_m, new_k, new_a, new_b


def bocpd(close, offset=None, **kwargs):
    """Indicator: Bayesian Online Changepoint Detection (BOCPD_P5, BOCPD_RL)"""
    # Validate Arguments
    close = verify_series(close, MIN_OBS + 1)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    n = c.size
    # A close that is not a finite, positive float has no price ratio to take a logarithm of.
    valid_close = np.isfinite(c) & (c > 0)
    valid_pair = np.zeros(n, dtype=bool)
    valid_pair[1:] = valid_close[1:] & valid_close[:-1]

    prev_c = np.empty(n, dtype=float)
    prev_c[0] = np.nan
    prev_c[1:] = c[:-1]
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        r = np.log(c / prev_c)
    # The issue's own rule: a non-finite x_t (not only a non-positive close) resets the filter --
    # a subnormal close is not excluded by valid_close alone, but the ratio it produces can still
    # overflow to +-inf.
    r_valid = valid_pair & np.isfinite(r)

    p5 = np.full(n, np.nan)
    rl = np.full(n, np.nan)

    state = _initial_state()
    warm = 0

    for t in range(n):
        if not r_valid[t]:
            state = _initial_state()
            warm = 0
            continue

        stepped = _bocpd_step(r[t], *state)
        if stepped is None:
            # Evidence that is not finite: this bar is unavailable, and the next valid bar
            # restarts from the initial state -- the same reset as a bad close.
            state = _initial_state()
            warm = 0
            continue

        state = stepped
        warm += 1
        if warm >= MIN_OBS:
            logw = state[0]
            p5[t] = min(1.0, max(0.0, float(np.exp(logw[:RECENT_WINDOW + 1]).sum())))
            rl[t] = float(np.argmax(logw)) / MAX_RUN

    p5 = Series(p5, index=close.index)
    rl = Series(rl, index=close.index)

    # Offset
    if offset != 0:
        p5 = p5.shift(offset)
        rl = rl.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        p5.fillna(kwargs["fillna"], inplace=True)
        rl.fillna(kwargs["fillna"], inplace=True)
    if "fill_method" in kwargs:
        p5.fillna(method=kwargs["fill_method"], inplace=True)
        rl.fillna(method=kwargs["fill_method"], inplace=True)

    # Name and Categorize it
    p5.name = "BOCPD_P5"
    rl.name = "BOCPD_RL"
    p5.category = rl.category = "statistics"

    df = DataFrame({p5.name: p5, rl.name: rl})
    df.name = "BOCPD"
    df.category = "statistics"
    return df


bocpd.__doc__ = \
"""Bayesian Online Changepoint Detection (BOCPD_P5, BOCPD_RL)

How likely a regime change just happened in the log-return series, and how long the current
regime has probably lasted, from Adams and MacKay's (2007) run-length posterior.

A hidden "run length" is the number of bars since the last changepoint. Each bar, every live run
length is scored by its own Student-t predictive density of the observed log return (a
Normal-Inverse-Gamma conjugate model, so the predictive integrates out the unknown mean and
variance), then the posterior over run lengths is updated under a constant hazard `h` (the prior
probability of a changepoint on any bar): each run either survives and grows by one, or the chain
restarts at run length 0. `BOCPD_P5` is the posterior mass on the most recent six run lengths
(0..5) -- how likely the current regime started within roughly the last week of bars. `BOCPD_RL`
is the single most likely (MAP) run length, as a fraction of the truncation `MAX_RUN` -- how long,
scaled to [0, 1], the current regime has probably lasted.

Both columns are scale-free by construction: the only input is a log price RATIO, so a price
rescale cancels before the recursion ever sees it.

Source: Adams, R. P., and MacKay, D. J. C. (2007). "Bayesian Online Changepoint Detection."
arXiv:0710.3742, as read in ta4j (https://github.com/ta4j/ta4j, MIT licence) --
`OnlineChangePointForecastStateIndicator`'s javadoc names the same recursion, constant hazard and
Normal-Inverse-Gamma / Student-t predictive. ta4j reports several further outputs (the raw run-0
mass, and the mean/variance at the MAP run length); issue #455 asks for exactly `BOCPD_P5` and
`BOCPD_RL`, dropping the raw run-0 mass because a constant hazard makes it always about `h`
(ta4j itself sums a window instead, which is this port's `BOCPD_P5`).

Causal: bar T's state is built only from bars <= T, one bar at a time (a sequential filter, not a
rolling window) -- a non-finite return (NaN, or a non-positive close) resets the filter to the
single-run prior state and restarts the 20-bar warm-up.

Calculation:
    Fixed parameters (not exposed as call arguments; no column name carries them):
        hazard h = 1/100, MAX_RUN = 252, recent window = 5, minimum observations = 20,
        prior mu0 = 0, kappa0 = 1e-4, alpha0 = 2, beta0 = 1e-4
    x_t        = ln(close_t / close_(t-1)); resets the filter if not a finite, positive ratio
    f_l(x)     = Student-t(nu=2*a_l, loc=m_l, scale^2=b_l*(k_l+1)/(a_l*k_l)) predictive density
    w_0'       = logsumexp_l(w_l + log f_l(x) + ln(h))                 new run 0, prior params
    w_(l+1)'   = w_l + log f_l(x) + ln(1 - h)                          grown run, NIG update
    BOCPD_P5   = clip(SUM_{l=0..5} exp(w_l), 0, 1)
    BOCPD_RL   = argmax_l(w_l) / MAX_RUN, ties to the smaller l

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)
    fill_method (value, optional): Type of fill method

Returns:
    pd.DataFrame: BOCPD_P5 in [0, 1], BOCPD_RL in [0, 1], both dimensionless
"""
