# -*- coding: utf-8 -*-
"""`bocpd` -- issue #455 (BOCPD): `BOCPD_P5` and `BOCPD_RL`, a Bayesian online change-point
run-length posterior on the log-return series. Source: Adams, R. P. and MacKay, D. J. C. (2007),
"Bayesian Online Changepoint Detection" (arXiv:0710.3742), as read in ta4j's
`OnlineChangePointForecastStateIndicator` (MIT licence). Source kind is "math"
(docs/ImplementingAnIndicator.md step 4's weakest and last-resort case, as issue #455 itself
states: "Source kind: math"): no Pine line, no TA-Lib function, no upstream package to diff
against. Every number below is reproduced by `python docs/measure_bocpd.py` (transcribed into
`docs/BocpdMeasured.md`).

WHAT THIS FILE PINS, in order of how much it would hurt to lose.

1. **Gate A, exact closed form after the first observation.** Before any return there is
   exactly ONE run (`l=0`, `logw=0.0` bit-exact). After the first update the posterior has
   exactly two entries, `pw_0 + logH` and `pw_0 + logS` where `pw_0 = 0.0 + logpdf_0(x)`, and the
   normalising logsumexp factors as `pw_0 + logsumexp([logH, logS])` -- `logH` and `logS`'s
   exponentials sum to EXACTLY `h + (1-h) = 1`, so `pw_0` cancels regardless of what `x` is.
   `test_after_the_first_observation_the_posterior_is_hazard_vs_survival` measured this via the
   module's own `_bocpd_step` helper for five very different finite `x` (0, +-0.0137, +-5.0):
   every one lands within `9e-16` of `[LOG_HAZARD, LOG_SURVIVAL]`, independent of `x`, as the
   derivation predicts. Separately, an independent re-implementation in plain Python scalars and
   lists (its own `math.lgamma`-based Student-t logpdf, its own logsumexp, none of the module's
   numpy) agrees with the module on a 1,500-bar walk: 1,480 fired bars, max |diff| 1.75e-14
   (`BOCPD_P5`) and bit-exact 0.0 (`BOCPD_RL` -- a discrete `argmax`-index ratio, no rounding to
   disagree on). `BOCPD_RL`'s "ties to the smaller l" rule is pinned directly too, not just
   assumed from `np.argmax`'s documented behaviour:
   `test_an_exact_tie_breaks_to_the_smaller_run_length` feeds `_bocpd_step` -- the same function
   `bocpd()` calls every bar -- a two-run state with bit-identical parameters, so the two grown
   weights come out bit-exact equal, a REAL tie on the function's actual execution path, and
   confirms the smaller index wins.

2. **Gate B, by mutant, future-perturbation sweep -- THREE mutants, none of them a rolling
   `center=True` (this is a plain sequential loop, not a vectorised rolling call, so the
   look-ahead shapes are different).** 26 J values (J = 100..1350 step 50) on a 1,500-bar walk,
   re-scaling every bar from J onward and asserting nothing strictly before J moves in either
   column. Real module: **0/26**. `df.shift(-1)` before `return` (the generic back-dating
   mutant): **26/26**. `prev_c` built to read TOMORROW's close instead of yesterday's (a
   future-looking return, the same bug *class* this fork has hit before on `rough_vol_120`'s
   guard, now on this module's own guard): **26/26**. The per-bar output written to `t - 1`
   instead of `t` (a back-dating bug specific to a SEQUENTIAL LOOP rather than a rolling window --
   a new mutant *shape* for this fork, since `bocpd` is its first per-bar-state port): **26/26**.
   All three are `inspect`-read from the module source and `exec`'d in memory, never hand-copied.

3. **The 20-bar warm-up and the 19-bar-after-reset rule, with the asymmetric subnormal case.**
   `BOCPD_P5`/`BOCPD_RL` first fire at bar 20 (the 21st close), measured directly. A bad close
   (NaN, zero, negative, or infinite) at bar 500 of a 1,000-bar walk invalidates BOTH the return
   that reads it as the later price (`r_500`) AND the one that reads it as the earlier price
   (`r_501`) -- two resets back to back -- so bars 500..520 (21 bars) are NaN and bar 521 is the
   first to resume. A SUBNORMAL close (`1e-310`) is different, and asymmetric, measured rather
   than assumed: it is finite and positive, so `r_500` (subnormal / normal) is itself a finite,
   if extreme, return -- NOT a reset -- and the module reports `BOCPD_P5 ~ 1.0` there (an
   enormous standardised residual collapses the posterior onto "a change just happened", which is
   exactly what the column is for). `r_501` (normal / subnormal) is what overflows to `+-inf`,
   so the single reset lands one bar LATER than the other four cases, giving only 20 NaN bars
   (501..520) -- but resuming at the SAME bar 521, since the subnormal case saves one bar of
   invalidity at the front and loses it back to the one-bar-later reset.

4. **Gate D, and why x8/x64 are bit-identical rather than merely close.** The only input is a log
   price RATIO (`x_t = ln(close_t/close_(t-1))`), and `8*close_t / 8*close_(t-1)` is the same
   double as `close_t/close_(t-1)`. Measured on the 1,500-bar walk, 1,480 fired bars: x8/x64
   bit-identical on BOTH columns, x10/x3.7 agree to <=3.5e-15 with identical NaN masks.

5. **Gate C: non-constant and bounded.** `BOCPD_P5` in `[0.010287, 0.740510]` over 1,480 fired
   bars, 1,480 distinct values (continuous); `BOCPD_RL` in `[0.0, 1.0]` (the MAP run length does
   hit the `MAX_RUN=252` truncation ceiling on this walk and stays there), 249 distinct values
   (its own `argmax / 252` is necessarily discrete).

6. **Five-point wiring** (`Category`, the accessor, the export) is NOT pinned by this file -- every
   test here calls `bocpd` or `_bocpd_step` directly. The generic guard is
   `tests/test_wiring_accessors.py::test_every_registered_indicator_has_an_accessor`.

Every number above is reproduced by `python docs/measure_bocpd.py`, transcribed into
`docs/BocpdMeasured.md`. Gate E (real BIST frames, rho against `CUSUM_100`, `LEVELSHIFTIDX_100`
and `KPSS_100` per issue #455) ran there; see `docs/BocpdMeasured.md`'s Gate E section.
"""
import inspect
import math
import sys

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from pandas_ta.statistics.bocpd import (
    ALPHA0, BETA0, KAPPA0, LOG_HAZARD, LOG_SURVIVAL, MAX_RUN, MIN_OBS, MU0, RECENT_WINDOW,
    _bocpd_step, _initial_state, bocpd,
)

_REAL = sys.modules["pandas_ta.statistics.bocpd"]


def _walk(n=1500, seed=11, sigma=0.015):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _same_col(a, b):
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _same(df_a, df_b):
    return all(_same_col(df_a.iloc[:, i], df_b.iloc[:, i]) for i in range(df_a.shape[1]))


def _reach(fn, n=1500, seed=1):
    """Largest number of bars before a cut whose output moves (in either column) when only
    bars >= cut change."""
    close = _walk(n, seed)
    base = fn(close)
    worst = 0
    for cut in range(100, n - 20, 50):
        rng = np.random.default_rng(cut)
        pert = close.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * np.exp(rng.normal(0, 0.1, n - cut))
        moved = fn(pert)
        for col in range(base.shape[1]):
            head_b, head_m = base.iloc[:cut, col], moved.iloc[:cut, col]
            diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant_backdated():
    """The result DataFrame shifted one bar EARLY before return: reads future bars."""
    src = inspect.getsource(_REAL)
    line = "    df = DataFrame({p5.name: p5, rl.name: rl})"
    assert src.count(line) == 1, "update the mutant: the module's frame construction moved"
    src = src.replace(line, line + "\n    df = df.shift(-1)")
    ns = {"__name__": "bocpd_mutant_backdated"}
    exec(compile(src, "bocpd_mutant_backdated", "exec"), ns)
    return ns["bocpd"]


def _mutant_prevclose_direction():
    """prev_c reads TOMORROW's close instead of yesterday's -- a future-looking return, the
    same bug class this fork hit before on rough_vol_120's own close-pair guard."""
    src = inspect.getsource(_REAL)
    block = ("    prev_c = np.empty(n, dtype=float)\n"
              "    prev_c[0] = np.nan\n"
              "    prev_c[1:] = c[:-1]\n")
    assert src.count(block) == 1, "update the mutant: the prev_c block moved"
    mutated = ("    prev_c = np.empty(n, dtype=float)\n"
               "    prev_c[-1] = np.nan\n"
               "    prev_c[:-1] = c[1:]\n")
    src = src.replace(block, mutated)
    ns = {"__name__": "bocpd_mutant_prevclose_direction"}
    exec(compile(src, "bocpd_mutant_prevclose_direction", "exec"), ns)
    return ns["bocpd"]


def _mutant_write_index():
    """The per-bar output written to t - 1 instead of t -- a back-dating bug specific to a
    SEQUENTIAL LOOP (this fork's first per-bar-state port), not a rolling-window call."""
    src = inspect.getsource(_REAL)
    block = ("            p5[t] = min(1.0, max(0.0, float(np.exp(logw[:RECENT_WINDOW + 1]).sum())))\n"
              "            rl[t] = float(np.argmax(logw)) / MAX_RUN\n")
    assert src.count(block) == 1, "update the mutant: the output-write lines moved"
    mutated = ("            p5[t - 1] = min(1.0, max(0.0, float(np.exp(logw[:RECENT_WINDOW + 1]).sum())))\n"
               "            rl[t - 1] = float(np.argmax(logw)) / MAX_RUN\n")
    src = src.replace(block, mutated)
    ns = {"__name__": "bocpd_mutant_write_index"}
    exec(compile(src, "bocpd_mutant_write_index", "exec"), ns)
    return ns["bocpd"]


# ------------------------------------------------------------- Gate A


def test_it_returns_a_dataframe_with_both_columns():
    out = bocpd(_walk())
    assert isinstance(out, pd.DataFrame)
    assert list(out.columns) == ["BOCPD_P5", "BOCPD_RL"]


@pytest.mark.parametrize("x", [0.0, 0.0137, -0.025, 5.0, -5.0])
def test_after_the_first_observation_the_posterior_is_hazard_vs_survival(x):
    """Docstring item 1: the normalisation cancels pw_0 exactly, for ANY finite x, after the
    very first update from the single-run prior."""
    logw, m, k, a, b = _bocpd_step(x, *_initial_state())
    assert logw.size == 2
    assert abs(logw[0] - LOG_HAZARD) < 1e-12
    assert abs(logw[1] - LOG_SURVIVAL) < 1e-12
    # The grown run (index 1) is the NIG update of the prior with this x; the new run 0 is the
    # untouched prior.
    assert m[0] == MU0 and k[0] == KAPPA0 and a[0] == ALPHA0 and b[0] == BETA0
    assert k[1] == KAPPA0 + 1.0 and a[1] == ALPHA0 + 0.5


def test_an_exact_tie_breaks_to_the_smaller_run_length():
    """Issue #455: "ties to the smaller l". Two runs with bit-identical (logw, m, k, a, b) feed
    bit-identical predictive log densities for the same x, so their grown weights are bit-exact
    equal -- a real tie from `_bocpd_step`, the same function `bocpd()` calls every bar, not a
    synthetic numpy fact about argmax in isolation."""
    old_state = (np.array([0.0, 0.0]), np.array([0.0, 0.0]), np.array([1e-4, 1e-4]),
                 np.array([2.0, 2.0]), np.array([1e-4, 1e-4]))
    logw, m, k, a, b = _bocpd_step(0.3, *old_state)
    assert logw.size == 3
    # Indices 1 and 2 are the grown versions of the two identical old runs: bit-exact tie.
    assert logw[1] == logw[2]
    # The tie is the array's actual maximum (survival mass dominates a single-run hazard split),
    # so np.argmax genuinely has to choose between the tied indices, not merely sit above them.
    assert logw[1] > logw[0]
    assert int(np.argmax(logw)) == 1  # the SAME call bocpd() makes for BOCPD_RL


def _scalar_bocpd(close, min_obs=MIN_OBS):
    """Independent re-implementation in plain Python scalars and lists: no numpy, no module
    helpers (its own math.lgamma-based Student-t logpdf and its own logsumexp)."""
    hazard = 1.0 / 100.0
    logh, logs = math.log(hazard), math.log1p(-hazard)

    def initial():
        return [0.0], [MU0], [KAPPA0], [ALPHA0], [BETA0]

    c = [float(v) for v in close.to_numpy()]
    n = len(c)
    p5 = [float("nan")] * n
    rl = [float("nan")] * n
    logw, m, k, a, b = initial()
    warm = 0
    prev = None
    for t in range(n):
        cur = c[t]
        x = None
        valid = (prev is not None and math.isfinite(prev) and prev > 0.0
                 and math.isfinite(cur) and cur > 0.0)
        if valid:
            r = math.log(cur / prev)
            valid = math.isfinite(r)
            if valid:
                x = r
        prev = cur
        if not valid:
            logw, m, k, a, b = initial()
            warm = 0
            continue

        K = len(logw)
        pw = [0.0] * K
        for l in range(K):
            nu = 2.0 * a[l]
            s2 = b[l] * (k[l] + 1.0) / (a[l] * k[l])
            z2 = (x - m[l]) ** 2 / (nu * s2)
            logpdf = (math.lgamma((nu + 1.0) / 2.0) - math.lgamma(nu / 2.0)
                      - 0.5 * (math.log(nu) + math.log(math.pi) + math.log(s2))
                      - 0.5 * (nu + 1.0) * math.log1p(z2))
            pw[l] = logw[l] + logpdf if math.isfinite(logpdf) else float("-inf")

        terms = [v + logh for v in pw]
        tmax = max(terms)
        new_w0 = (tmax + math.log(sum(math.exp(v - tmax) for v in terms))
                  if math.isfinite(tmax) else float("-inf"))
        grown_w = [v + logs for v in pw]
        k_next = [k[l] + 1.0 for l in range(K)]
        m_next = [(k[l] * m[l] + x) / k_next[l] for l in range(K)]
        a_next = [a[l] + 0.5 for l in range(K)]
        b_next = [b[l] + (k[l] / k_next[l]) * (x - m[l]) ** 2 / 2.0 for l in range(K)]

        new_logw = ([new_w0] + grown_w)[:MAX_RUN + 1]
        new_m = ([MU0] + m_next)[:MAX_RUN + 1]
        new_k = ([KAPPA0] + k_next)[:MAX_RUN + 1]
        new_a = ([ALPHA0] + a_next)[:MAX_RUN + 1]
        new_b = ([BETA0] + b_next)[:MAX_RUN + 1]

        tmax2 = max(new_logw)
        total = (tmax2 + math.log(sum(math.exp(v - tmax2) for v in new_logw))
                 if math.isfinite(tmax2) else float("-inf"))
        if not math.isfinite(total):
            logw, m, k, a, b = initial()
            warm = 0
            continue

        logw = [v - total for v in new_logw]
        m, k, a, b = new_m, new_k, new_a, new_b
        warm += 1
        if warm >= min_obs:
            p5[t] = min(1.0, max(0.0, sum(math.exp(v) for v in logw[:RECENT_WINDOW + 1])))
            rl[t] = max(range(len(logw)), key=lambda i: logw[i]) / MAX_RUN
    return Series(p5, index=close.index), Series(rl, index=close.index)


def test_matches_an_independent_scalar_loop():
    close = _walk(1500, seed=11)
    out = bocpd(close)
    p5_loop, rl_loop = _scalar_bocpd(close)
    p5, rl = out["BOCPD_P5"], out["BOCPD_RL"]
    assert (p5.isna() == p5_loop.isna()).all()
    assert (rl.isna() == rl_loop.isna()).all()
    m = p5.notna()
    assert int(m.sum()) == 1480
    assert float((p5[m] - p5_loop[m]).abs().max()) < 1e-9
    assert float((rl[m] - rl_loop[m]).abs().max()) < 1e-9


# ------------------------------------------------------------- Gate B


def test_no_look_ahead_and_all_three_mutants_are_caught():
    assert _reach(bocpd) == 0
    assert _reach(_mutant_backdated()) >= 1
    assert _reach(_mutant_prevclose_direction()) >= 1
    assert _reach(_mutant_write_index()) >= 1


def test_future_perturbation_sweep_real_0_mutants_26():
    close = _walk(1500, seed=11)

    def leaks(fn):
        base = fn(close)
        count = 0
        for j in range(100, 1400, 50):
            rng = np.random.default_rng(j)
            pert = close.copy()
            pert.iloc[j:] = pert.iloc[j:] * np.exp(rng.normal(0, 0.05, len(close) - j))
            moved = fn(pert)
            leaked = False
            for col in range(base.shape[1]):
                a, b = base.iloc[:j, col], moved.iloc[:j, col]
                same = (a == b) | (a.isna() & b.isna())
                if not same.all():
                    leaked = True
            count += int(leaked)
        return count

    assert leaks(bocpd) == 0
    assert leaks(_mutant_backdated()) == 26
    assert leaks(_mutant_prevclose_direction()) == 26
    assert leaks(_mutant_write_index()) == 26


# ------------------------------------------------------------- Warm-up / reset


def test_first_value_is_on_the_21st_close():
    out = bocpd(_walk(100, seed=2))
    assert out["BOCPD_P5"].first_valid_index() == MIN_OBS
    assert out["BOCPD_RL"].first_valid_index() == MIN_OBS


@pytest.mark.parametrize("bad,label", [
    (np.nan, "nan"), (0.0, "zero"), (-5.0, "negative"), (np.inf, "inf"),
])
def test_a_bad_close_resets_the_filter_for_21_bars(bad, label):
    """A bad close at bar 500 invalidates BOTH r_500 (reads it as the later price) and r_501
    (reads it as the earlier price) -- two resets back to back, so bars 500..520 (21 bars) are
    NaN and bar 521 is the first to resume (docstring item 3)."""
    close = _walk(1000, seed=11)
    base = bocpd(close)
    bad_close = close.copy()
    bad_close.iloc[500] = bad
    out = bocpd(bad_close)
    p5 = out["BOCPD_P5"]
    moved_before = ~((base["BOCPD_P5"].iloc[:500] == p5.iloc[:500]) |
                      (base["BOCPD_P5"].iloc[:500].isna() & p5.iloc[:500].isna()))
    assert int(moved_before.sum()) == 0
    assert p5.iloc[500:521].isna().all()
    assert p5.iloc[500:521].size == 21
    assert p5.iloc[521] == p5.iloc[521]  # not NaN


def test_a_subnormal_close_is_a_different_asymmetric_case():
    """Regression, docstring item 3: a subnormal close is finite and positive, so r_500 (reading
    it as the later price, divided into a normal previous close) is itself finite -- not a
    reset -- and BOCPD_P5 there is ~1.0 (an extreme standardised residual, correctly read as
    "a change just happened"). r_501 (normal / subnormal) is what overflows, so the reset lands
    one bar LATER (only 20 NaN bars, 501..520) but still resumes at bar 521."""
    close = _walk(1000, seed=11)
    base = bocpd(close)
    bad_close = close.copy()
    bad_close.iloc[500] = 1e-310
    out = bocpd(bad_close)
    p5 = out["BOCPD_P5"]
    moved_before = ~((base["BOCPD_P5"].iloc[:500] == p5.iloc[:500]) |
                      (base["BOCPD_P5"].iloc[:500].isna() & p5.iloc[:500].isna()))
    assert int(moved_before.sum()) == 0
    assert p5.iloc[500] == p5.iloc[500]  # NOT NaN: r_500 is finite
    assert float(p5.iloc[500]) > 0.999
    assert p5.iloc[501:521].isna().all()
    assert p5.iloc[501:521].size == 20
    assert p5.iloc[521] == p5.iloc[521]  # resumes at the same bar as the other bad-close cases


# ------------------------------------------------------------- Gate C / D


def test_produces_values_and_is_not_constant():
    out = bocpd(_walk(1500, seed=11))
    p5, rl = out["BOCPD_P5"].dropna(), out["BOCPD_RL"].dropna()
    assert len(p5) == 1480 and p5.nunique() == 1480
    assert len(rl) == 1480 and rl.nunique() == 249
    assert p5.min() >= 0.0 and p5.max() <= 1.0
    assert rl.min() >= 0.0 and rl.max() <= 1.0


def test_scale_free():
    close = _walk(1500, seed=11)
    base = bocpd(close)
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(bocpd(close * f), base), f
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = bocpd(close * f)
        for col in base.columns:
            assert out[col].isna().equals(base[col].isna()), (f, col)
            np.testing.assert_allclose(out[col].dropna(), base[col].dropna(), rtol=1e-9, atol=0)


def test_too_short_a_series_returns_none():
    assert bocpd(_walk(MIN_OBS, seed=0)) is None
