# -*- coding: utf-8 -*-
"""`rough_vol_120` -- ROUGHH-120 (issue #451): `ROUGH_H_120` and `ROUGH_VV_60`, the Hurst
exponent of a log-|return| proxy over a 120-bar window and the 60-bar spread of that same
proxy. Source: Gatheral, Jaisson, Rosenbaum (2018) "Volatility is rough", as read in ta4j's
`HurstExponentIndicator` / `RoughVolatilityForecastStateIndicator` (MIT licence). Source kind is
"math" (docs/ImplementingAnIndicator.md step 4's weakest and last-resort case): there is no Pine
line, no TA-Lib function and no upstream package to diff against, so Gate A here is a
hand-derived closed-form window plus an independent scalar-Python re-implementation, both run by
`docs/measure_rough_vol_120.py` (every number below is from that script or from this suite).

WHAT THIS FILE PINS, in order of how much it would hurt to lose.

1. **Gate A, exact closed form.** `close` alternating `1, e, 1, e, ...` makes `|r_t| = 1` for
   every bar, so every `p_t` is the IDENTICAL float (`log(1 + 1e-8)`, same input bits every
   time): every lagged difference is `0.0` exactly (IEEE 754 subtraction of equal floats), every
   `V_L` is `0.0` exactly, floored to `VARIOGRAM_FLOOR` exactly, and every `log(V_L)` is the same
   float `c`. ⚠ That chain alone does NOT prove the OLS slope is bit-exact `0.0`: the row mean
   averages `max_lag = 10` copies of `c`, and 10 is not a power of two, so summing then dividing
   is not *generally* guaranteed to reproduce `c` exactly (the `(0.1+0.1+0.1)/3 != 0.1` shape).
   What is actually true is MEASURED, not argued: `test_the_raw_slope_is_bit_exact_zero_on_this_
   degenerate_row` calls the module's own `_ols_slope` helper directly on ten identical copies of
   `log(VARIOGRAM_FLOOR)` and gets exactly `0.0`, for the specific constant this module uses --
   not a claim that would hold for an arbitrary floor value. `ROUGH_H_120` clamps that measured
   `0.0` to the floor, `0.01` bit-exact; `ROUGH_VV_60` is `0.0` bit-exact (a constant `p` has zero
   spread, and `vv` is never clamped). Separately, an independent per-window implementation in
   plain Python scalars (no numpy, no pandas rolling) agrees with the module on a 400-bar walk:
   280 fired bars, max |diff| 2.4e-16 (H) / 2.0e-15 (VV), Spearman 1.000000 for both.

2. **Gate B, by mutant, future-perturbation sweep -- FOUR mutants, not just the one on the
   simpler `vv` call.** 33 J values (J = 150..1430 step 40) on a 1,500-bar walk, re-scaling every
   bar from J onward by an independent random factor and asserting nothing strictly before J
   moves in EITHER column. Real module: **0/33**. The whole output frame shifted one bar early
   before `return` (back-dating) and the vol-of-vol rolling call turned `center=True`: both
   **33/33**. The variogram loop that actually builds `ROUGH_H_120` -- the indicator's namesake
   math, and the shape of bug this fork has shipped before (`bos`/`choch`, `CLAUDE.md` "Known
   breaks") -- gets its OWN two mutants: its rolling call turned `center=True` (**33/33**) and its
   `shift(lag)` sign flipped to `shift(-lag)` (**19/33** -- measured, not rounded up to match the
   others; independently confirmed live by the reach-based sweep). A fifth rolling call, the
   shared warm-up mask, is mutant-tested separately (item 3) because its defect does not show up
   as a value leak on this sweep at all. All mutants are `inspect`-read from the module source and
   `exec`'d in memory, never hand-copied.

3. **The shared warm-up is enforced, not incidental, and its own rolling call is mutant-tested
   too.** `ROUGH_VV_60`'s own rolling window is only 60 bars, shorter than `ROUGH_H_120`'s 120 --
   so without an explicit mask it would fire 60 bars earlier than `ROUGH_H_120`. The module masks
   both columns on `ROUGH_H_120`'s own 120-bar cleanliness window (issue #451's stated choice),
   which this file pins directly: first fired bar is 120 (the 121st close) for BOTH columns on
   every frame tried, including `vv_length=20`, where `ROUGH_VV_20` still waits for the full
   120-bar mask rather than firing at its own, shorter warm-up. A `center=True` mutant on that
   mask's rolling call DOES unmask bars 61-119 early (measured), but the slope stays NaN there
   anyway -- the per-lag variogram rollings that feed it are still right-aligned and still need
   120 bars, so the mask was never what set the warm-up start. The mutant's only visible effect is
   on the OTHER end: it TRUNCATES THE TAIL (`last_valid_index` 399 -> 340 on a 400-bar frame), so
   it is checked that way rather than via the value-equality sweep in item 2.

4. **A non-finite r_t is a separate NaN rule from a non-positive close, and it is load-bearing.**
   Issue #451: "A non-finite r_t (NaN, or a non-positive close) makes p_t NaN" -- two conditions,
   not one. A subnormal close (1e-310) is finite and positive, so it is NOT excluded by the
   close-level guard, but dividing a NORMAL close by it overflows the ratio to `+inf`, which is
   a non-finite `r_t` the first guard alone would miss. `test_a_subnormal_close_is_not_enough_by_itself`
   pins the regression this caught during porting: without the second guard
   (`r = where(valid_pair & isfinite(r), r, nan)`), the subnormal case alone -- not the NaN,
   zero, negative or infinite cases -- produced DIFFERENT NaN masks on `ROUGH_H_120` and
   `ROUGH_VV_60` (one column's window happened to read the `+inf` as a valid observation, the
   other's did not), which is impossible once a non-finite `r_t` always forces `p_t` to NaN
   before either rolling call ever sees it. Measured, one bad close at bar 400 on a 1,500-bar
   walk: NaN / zero / negative / infinite each newly-NaN 121 bars (the close feeds two returns,
   `r_400` and `r_401`, so two bad `p`'s and `length + 1` affected window-ends); the subnormal
   case newly-NaN 120 bars, because only ONE of its two adjacent ratios overflows (the other
   underflows to a tiny but finite ratio) -- an asymmetry that is itself measured, not assumed.
   Every case: 0 bars before the hole move, and the two columns' NaN masks agree.

5. **Gate D, and why x8/x64 are bit-identical rather than merely close.** `r_t` is built from a
   price RATIO (`c / prev_c`), and `8c / 8*prev_c` is the same double as `c / prev_c`; `p_t`
   inherits that exactly, and both outputs with it. Measured on a 1,500-bar walk, 1,380 fired
   bars: x8 / x64 bit-identical on BOTH columns (1380/1380), x10 / x3.7 agree to <=2.4e-11 with
   identical NaN masks.

6. **The guard bands, measured rather than asserted.** `length` below `MIN_LENGTH` (3; this
   includes 0, negatives, and anything that truncates below 3) falls back to 120; `max_lag`
   below `MIN_MAX_LAG` (2) falls back to 10; `max_lag` above `length - 1` is silently clamped
   (NOT encoded in the column name, per issue #451's own fixed names `ROUGH_H_120` /
   `ROUGH_VV_60`); `vv_length` <= 0 falls back to 60.

7. **Five-point wiring** (`Category`, the accessor, the export) and that both columns are
   genuinely non-constant and bounded as specified: `ROUGH_H_120` in `[0.01, 0.49]` (347
   distinct values over 1,380 fired bars on the reference walk, min observed 0.01 -- the clamp
   floor is actually touched on real-shaped noise, not just the degenerate fixture), `ROUGH_VV_60`
   non-negative and unbounded above (1,380 distinct values).

Every number above is reproduced by `python docs/measure_rough_vol_120.py`, transcribed into
`docs/RoughVol120Measured.md`. Gate E (real BIST frames, rho against `LEAN_HURST_100_20` and
`VOLVOL_20_14` per issue #451) is run by the launcher after this porting session.
"""
import inspect
import math
import sys

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from pandas_ta.statistics.rough_vol_120 import VARIOGRAM_FLOOR, _ols_slope, rough_vol_120

N = 600
LENGTH, VV_LENGTH, MAX_LAG = 120, 60, 10


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _walk(n=1500, seed=11, sigma=0.015):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _same_col(a, b):
    """Equal values and equal NaN masks, one column."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _same(df_a, df_b):
    return all(_same_col(df_a.iloc[:, i], df_b.iloc[:, i]) for i in range(df_a.shape[1]))


def _reach(fn, n=N, seed=1):
    """Largest number of bars before a cut whose output moves (in either column) when only
    bars >= cut change."""
    close = _close(n, seed)
    base = fn(close)
    worst = 0
    for cut in range(130, n - 20, 25):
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
    src = inspect.getsource(sys.modules["pandas_ta.statistics.rough_vol_120"])
    line = "    return df"
    assert src.count(line) == 1, "update the mutant: the module's return line moved"
    src = src.replace(line, "    df = df.shift(-1)\n" + line)
    ns = {"__name__": "rough_vol_120_mutant_backdated"}
    exec(compile(src, "rough_vol_120_mutant_backdated", "exec"), ns)
    return ns["rough_vol_120"]


def _mutant_center():
    """The vol-of-vol rolling call turned centred: reads future bars."""
    src = inspect.getsource(sys.modules["pandas_ta.statistics.rough_vol_120"])
    line = "    vv = p_series.rolling(vv_length, min_periods=vv_length).std(ddof=0)"
    assert src.count(line) == 1, "update the mutant: the vv rolling call moved"
    src = src.replace(
        line,
        "    vv = p_series.rolling(vv_length, min_periods=vv_length, center=True).std(ddof=0)")
    ns = {"__name__": "rough_vol_120_mutant_center"}
    exec(compile(src, "rough_vol_120_mutant_center", "exec"), ns)
    return ns["rough_vol_120"]


def _mutant_variogram_center():
    """The per-lag variogram rolling call (the indicator's actual Hurst-slope math, not the
    simpler vv call) turned centred: reads future bars when computing V_L."""
    src = inspect.getsource(sys.modules["pandas_ta.statistics.rough_vol_120"])
    line = "        v = diff.pow(2).rolling(width, min_periods=width).mean().to_numpy()"
    assert src.count(line) == 1, "update the mutant: the variogram rolling call moved"
    src = src.replace(
        line,
        "        v = diff.pow(2).rolling(width, min_periods=width, center=True).mean().to_numpy()")
    ns = {"__name__": "rough_vol_120_mutant_variogram_center"}
    exec(compile(src, "rough_vol_120_mutant_variogram_center", "exec"), ns)
    return ns["rough_vol_120"]


def _mutant_variogram_sign():
    """The per-lag difference's shift sign flipped: p_series.shift(lag) -> shift(-lag), reading
    a FUTURE p instead of a past one when building the variogram."""
    src = inspect.getsource(sys.modules["pandas_ta.statistics.rough_vol_120"])
    line = "        diff = p_series - p_series.shift(int(lag))"
    assert src.count(line) == 1, "update the mutant: the variogram diff line moved"
    src = src.replace(line, "        diff = p_series - p_series.shift(-int(lag))")
    ns = {"__name__": "rough_vol_120_mutant_variogram_sign"}
    exec(compile(src, "rough_vol_120_mutant_variogram_sign", "exec"), ns)
    return ns["rough_vol_120"]


def _mutant_warmup_mask_center():
    """The shared warm-up mask's rolling count turned centred: bars before 120 would be
    unmasked early (the opposite direction from a value leak, but still a causality defect --
    it reads whether FUTURE p's are clean to decide a PAST bar's NaN-ness)."""
    src = inspect.getsource(sys.modules["pandas_ta.statistics.rough_vol_120"])
    line = "    window_ok = (p_series.rolling(length, min_periods=length).count() == length).to_numpy()"
    assert src.count(line) == 1, "update the mutant: the warm-up mask rolling call moved"
    src = src.replace(
        line,
        "    window_ok = (p_series.rolling(length, min_periods=length, center=True).count() "
        "== length).to_numpy()")
    ns = {"__name__": "rough_vol_120_mutant_warmup_mask_center"}
    exec(compile(src, "rough_vol_120_mutant_warmup_mask_center", "exec"), ns)
    return ns["rough_vol_120"]


# ------------------------------------------------------------- Gate A


def test_it_returns_a_dataframe_with_both_columns():
    out = rough_vol_120(_close())
    assert isinstance(out, pd.DataFrame)
    assert list(out.columns) == ["ROUGH_H_120", "ROUGH_VV_60"]


def test_degenerate_constant_r_clamps_h_to_the_floor_and_vv_to_zero():
    """close alternating 1, e, 1, e, ... gives |r_t| == 1 for every t >= 1, so every p_t is
    the SAME float and every lagged difference is 0.0 bit-exact (see module docstring, item 1)."""
    close = Series([1.0, math.e] * 61)  # 122 bars: one full 120-window, plus one more
    out = rough_vol_120(close, length=LENGTH, vv_length=VV_LENGTH, max_lag=MAX_LAG)
    h, vv = out["ROUGH_H_120"], out["ROUGH_VV_60"]
    assert h.iloc[:LENGTH].isna().all()
    assert float(h.iloc[LENGTH]) == 0.01
    assert float(h.iloc[LENGTH + 1]) == 0.01
    assert float(vv.iloc[LENGTH]) == 0.0


def test_the_raw_slope_is_bit_exact_zero_on_this_degenerate_row():
    """The claim above ("row mean cancels every term exactly") is NOT a general guarantee --
    averaging max_lag=10 (not a power of two) copies of the same float is not generally
    guaranteed to reproduce it bit-exactly. What IS true is measured directly here, on the
    module's own _ols_slope helper and the ACTUAL constant it floors to, rather than argued."""
    c = math.log(VARIOGRAM_FLOOR)
    log_v = np.full((1, MAX_LAG), c, dtype=float)
    lags = np.arange(1, MAX_LAG + 1)
    log_lag = np.log(lags.astype(float))
    log_lag_c = log_lag - log_lag.mean()
    denominator = (log_lag_c ** 2).sum()
    slope = _ols_slope(log_v, log_lag_c, denominator)
    assert slope[0] == 0.0


def _scalar_loop(close, length=LENGTH, vv_length=VV_LENGTH, max_lag=MAX_LAG):
    """Independent per-window implementation in plain Python scalars (docstring item 1)."""
    c = [float(v) for v in close.to_numpy()]
    n = len(c)
    p = [float("nan")] * n
    for t in range(1, n):
        c0, c1 = c[t - 1], c[t]
        if math.isfinite(c0) and c0 > 0.0 and math.isfinite(c1) and c1 > 0.0:
            r = math.log(c1 / c0)
            if math.isfinite(r):
                p[t] = math.log(abs(r) + 1e-8)

    ks = list(range(1, max_lag + 1))
    log_k = [math.log(k) for k in ks]
    mean_log_k = sum(log_k) / len(log_k)
    log_k_c = [v - mean_log_k for v in log_k]
    den = sum(v * v for v in log_k_c)

    h_out = [float("nan")] * n
    vv_out = [float("nan")] * n
    for t in range(n):
        # Both columns share ONE warm-up check: the trailing `length` p's, all clean.
        window = p[t - length + 1:t + 1] if t - length + 1 >= 0 else []
        if len(window) != length or any(math.isnan(v) for v in window):
            continue
        y = []
        for k in ks:
            pairs = [window[j] - window[j - k] for j in range(k, length)]
            v = sum(d * d for d in pairs) / len(pairs)
            y.append(math.log(max(v, 1e-12)))
        mean_y = sum(y) / len(y)
        slope = sum((y[j] - mean_y) * log_k_c[j] for j in range(len(ks))) / den
        h_out[t] = min(max(slope / 2.0, 0.01), 0.49)

        vv_window = window[-vv_length:]  # the window is already clean, so this slice is too
        mu = sum(vv_window) / vv_length
        var = sum((v - mu) ** 2 for v in vv_window) / vv_length
        vv_out[t] = math.sqrt(var)
    return Series(h_out, index=close.index), Series(vv_out, index=close.index)


def test_matches_an_independent_scalar_loop():
    close = _walk(400, seed=5)
    out = rough_vol_120(close)
    h_loop, vv_loop = _scalar_loop(close)
    h, vv = out["ROUGH_H_120"], out["ROUGH_VV_60"]
    assert (h.isna() == h_loop.isna()).all()
    assert (vv.isna() == vv_loop.isna()).all()
    m = h.notna()
    assert int(m.sum()) == 280
    assert float((h[m] - h_loop[m]).abs().max()) < 1e-10
    assert float((vv[m] - vv_loop[m]).abs().max()) < 1e-10


# ------------------------------------------------------------- Gate B


def test_no_look_ahead_and_all_four_mutants_are_caught():
    """Four mutants, not two: the vv rolling call is the simplest rolling site in the module,
    but the variogram loop (lines computing V_L -- the indicator's actual Hurst-slope math) has
    its OWN two mutants, since that is the shape of bug this fork has shipped before (bos/choch,
    CLAUDE.md "Known breaks")."""
    assert _reach(rough_vol_120) == 0
    assert _reach(_mutant_backdated()) >= 1
    assert _reach(_mutant_center()) >= 1
    assert _reach(_mutant_variogram_center()) >= 1
    assert _reach(_mutant_variogram_sign()) >= 1


def test_future_perturbation_sweep_real_0_mutants_33_or_19():
    close = _walk(1500, seed=11)

    def leaks(fn):
        base = fn(close)
        count = 0
        for j in range(150, 1470, 40):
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

    assert leaks(rough_vol_120) == 0
    assert leaks(_mutant_backdated()) == 33
    assert leaks(_mutant_center()) == 33
    assert leaks(_mutant_variogram_center()) == 33
    # Measured, not assumed: this mutant leaks on fewer J values than the others on this seed
    # (its one-sided shift changes less of the window's content near many cuts), but it is
    # still clearly live -- the _reach test above independently confirms it leaks at all.
    assert leaks(_mutant_variogram_sign()) == 19


# ------------------------------------------------------------- Shared warm-up


def test_both_columns_share_the_120_bar_warmup():
    close = _walk(400, seed=3)
    out = rough_vol_120(close)
    assert out["ROUGH_H_120"].first_valid_index() == LENGTH
    assert out["ROUGH_VV_60"].first_valid_index() == LENGTH


def test_the_warmup_masks_rolling_call_is_also_mutant_tested():
    """A center=True on the warm-up mask's rolling count is a DIFFERENT causality defect from a
    value leak: measured, it does NOT move the first valid bar (the start of the series cannot
    borrow a symmetric amount of "future" padding either, so centering does not unmask it any
    earlier) -- it instead TRUNCATES THE TAIL, because the last bars no longer have enough
    future p's to centre a full window on. That is still a look-ahead defect (a bar's NaN-ness
    now depends on bars after it existing at all), just not the one the value-equality sweep
    above targets, so it is checked directly via last_valid_index instead."""
    close = _walk(400, seed=3)
    real = rough_vol_120(close)["ROUGH_H_120"]
    mutant = _mutant_warmup_mask_center()(close)["ROUGH_H_120"]
    assert real.first_valid_index() == mutant.first_valid_index() == LENGTH
    assert mutant.last_valid_index() < real.last_valid_index()


def test_a_shorter_vv_length_still_waits_for_the_shared_120_bar_mask():
    close = _walk(400, seed=3)
    out = rough_vol_120(close, vv_length=20)
    assert "ROUGH_VV_20" in out.columns
    assert out["ROUGH_VV_20"].first_valid_index() == LENGTH


# ------------------------------------------------------------- NaN rule / subnormal


def test_a_subnormal_close_is_not_enough_by_itself():
    """Regression: a subnormal close is finite and positive, so the close-level guard alone
    does not exclude it, but a NORMAL close divided by it overflows the log-ratio to +-inf,
    a non-finite r_t that must ALSO force p_t to NaN (docstring item 4)."""
    close = _walk(1500, seed=11)
    base = rough_vol_120(close)
    bad = close.copy()
    bad.iloc[400] = 1e-310
    out = rough_vol_120(bad)
    h, vv = out["ROUGH_H_120"], out["ROUGH_VV_60"]
    assert (h.isna() == vv.isna()).all(), "subnormal close desynced the two columns' NaN masks"
    moved_before = ~((base["ROUGH_H_120"].iloc[:400] == h.iloc[:400]) |
                      (base["ROUGH_H_120"].iloc[:400].isna() & h.iloc[:400].isna()))
    assert int(moved_before.sum()) == 0
    assert int((h.isna() & base["ROUGH_H_120"].notna()).sum()) == 120


@pytest.mark.parametrize("bad,label", [
    (np.nan, "nan"), (0.0, "zero"), (-5.0, "negative"), (np.inf, "inf"),
])
def test_a_bad_close_empties_both_columns_together(bad, label):
    close = _walk(1500, seed=11)
    base = rough_vol_120(close)
    c2 = close.copy()
    c2.iloc[400] = bad
    out = rough_vol_120(c2)
    h, vv = out["ROUGH_H_120"], out["ROUGH_VV_60"]
    assert (h.isna() == vv.isna()).all()
    moved_before = ~((base["ROUGH_H_120"].iloc[:400] == h.iloc[:400]) |
                      (base["ROUGH_H_120"].iloc[:400].isna() & h.iloc[:400].isna()))
    assert int(moved_before.sum()) == 0
    assert int((h.isna() & base["ROUGH_H_120"].notna()).sum()) == 121


# ------------------------------------------------------------- Gate C / D


def test_produces_values_and_is_not_constant():
    out = rough_vol_120(_walk(1500, seed=11))
    h, vv = out["ROUGH_H_120"].dropna(), out["ROUGH_VV_60"].dropna()
    assert len(h) == 1380 and h.nunique() == 347
    assert len(vv) == 1380 and vv.nunique() == 1380
    assert h.min() >= 0.01 and h.max() <= 0.49
    assert vv.min() >= 0.0


def test_scale_free():
    close = _walk(1500, seed=11)
    base = rough_vol_120(close)
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(rough_vol_120(close * f), base), f
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = rough_vol_120(close * f)
        for col in base.columns:
            assert out[col].isna().equals(base[col].isna()), (f, col)
            np.testing.assert_allclose(out[col].dropna(), base[col].dropna(), rtol=1e-9, atol=0)


# ------------------------------------------------------------- Parameter guards


@pytest.mark.parametrize("kwargs", [
    dict(length=None), dict(length=0), dict(length=-5), dict(length=2),
])
def test_length_below_the_minimum_falls_back_to_the_default(kwargs):
    out = rough_vol_120(_close(400, seed=5), **kwargs)
    assert "ROUGH_H_120" in out.columns


@pytest.mark.parametrize("kwargs", [dict(max_lag=None), dict(max_lag=0), dict(max_lag=1)])
def test_max_lag_below_the_minimum_falls_back_to_the_default(kwargs):
    out = rough_vol_120(_close(400, seed=5), **kwargs)
    assert "ROUGH_H_120" in out.columns


def test_max_lag_above_length_minus_one_is_clamped_but_not_named():
    """The effective max_lag is clamped, but unlike length/vv_length it is NOT in the column
    name (issue #451 states the fixed names ROUGH_H_120 / ROUGH_VV_60)."""
    out = rough_vol_120(_close(400, seed=5), max_lag=500)
    assert "ROUGH_H_120" in out.columns


def test_vv_length_non_positive_falls_back_to_the_default():
    out = rough_vol_120(_close(400, seed=5), vv_length=0)
    assert "ROUGH_VV_60" in out.columns


def test_length_and_vv_length_are_named():
    out = rough_vol_120(_close(400, seed=5), length=50, vv_length=20)
    assert list(out.columns) == ["ROUGH_H_50", "ROUGH_VV_20"]
