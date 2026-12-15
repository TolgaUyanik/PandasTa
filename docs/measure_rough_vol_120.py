# -*- coding: utf-8 -*-
"""Reproduce every number in docs/RoughVol120Measured.md for `rough_vol_120`
(PandasTa issue #451, ROUGHH-120).

Run from the repository root:

    python docs/measure_rough_vol_120.py

Gates A-D and the synthetic reachability only. Gate E needs the private Backtesting engine and
the 89 frozen ALTPORT-1 BIST frames, which are not in this worktree; the launcher runs it after
this porting session.
"""
import importlib
import math

import numpy as np
import pandas as pd
from pandas import Series

from pandas_ta.statistics.lean_hurst_100 import lean_hurst_100
from pandas_ta.statistics.rough_vol_120 import _ols_slope, rough_vol_120
from pandas_ta.volatility.volvol import volvol

LENGTH, VV_LENGTH, MAX_LAG = 120, 60, 10
EPS = 1e-8
VARIOGRAM_FLOOR = 1e-12


def head(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def walk(n=1500, seed=11, sigma=0.015, drift=0.0):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(drift, sigma, n))))


def ohlc(n=1500, seed=11):
    close = walk(n, seed)
    rng = np.random.default_rng(seed + 1)
    spread = close * rng.uniform(0.005, 0.02, n)
    high = close + spread * rng.uniform(0.3, 1.0, n)
    low = close - spread * rng.uniform(0.3, 1.0, n)
    return high, low, close


def compare(name, a, b):
    masks_agree = bool((a.isna() == b.isna()).all())
    m = a.notna() & b.notna()
    x, y = a[m], b[m]
    diff = (x - y).abs()
    bit = int((x == y).sum())
    rho = float(x.corr(y, method="spearman")) if len(x) > 2 else float("nan")
    print(f"  {name}: n={int(m.sum())} max|diff|={diff.max():.6e} "
          f"bit-equal={bit}/{int(m.sum())} spearman={rho:.6f} "
          f"nan-masks-agree={masks_agree}")
    return diff.max(), bit, rho, masks_agree


# ----------------------------------------------------------------- Gate A


def scalar_loop(close, length=LENGTH, vv_length=VV_LENGTH, max_lag=MAX_LAG):
    """Independent per-window implementation in plain Python scalars: no numpy, no pandas
    rolling, every sum written out. The module's own numpy/pandas path is NOT reused."""
    c = [float(v) for v in close.to_numpy()]
    n = len(c)
    p = [float("nan")] * n
    for t in range(1, n):
        c0, c1 = c[t - 1], c[t]
        if not (math.isfinite(c0) and c0 > 0.0 and math.isfinite(c1) and c1 > 0.0):
            continue
        r = math.log(c1 / c0)
        if not math.isfinite(r):
            continue
        p[t] = math.log(abs(r) + EPS)

    ks = list(range(1, max_lag + 1))
    log_k = [math.log(k) for k in ks]
    mean_log_k = sum(log_k) / len(log_k)
    log_k_c = [v - mean_log_k for v in log_k]
    den = sum(v * v for v in log_k_c)

    h_out = [float("nan")] * n
    vv_out = [float("nan")] * n
    for t in range(n):
        window = p[t - length + 1:t + 1] if t - length + 1 >= 0 else []
        if len(window) < length or any(math.isnan(v) for v in window):
            continue
        y = []
        for k in ks:
            # window[i] == p[t - length + 1 + i]; a pair at lag k inside the window is
            # window[j] - window[j - k] for j = k .. length - 1 (length - k pairs).
            pairs = [window[j] - window[j - k] for j in range(k, length)]
            v = sum(d * d for d in pairs) / len(pairs)
            y.append(math.log(max(v, VARIOGRAM_FLOOR)))
        mean_y = sum(y) / len(y)
        slope = sum((y[j] - mean_y) * log_k_c[j] for j in range(len(ks))) / den
        h_out[t] = min(max(slope / 2.0, 0.01), 0.49)

        vv_window = p[t - vv_length + 1:t + 1] if t - vv_length + 1 >= 0 else []
        if len(vv_window) == vv_length and not any(math.isnan(v) for v in vv_window):
            mu = sum(vv_window) / len(vv_window)
            var = sum((v - mu) ** 2 for v in vv_window) / len(vv_window)
            vv_out[t] = math.sqrt(var)
    return (Series(h_out, index=close.index), Series(vv_out, index=close.index))


def gate_a():
    head("GATE A -- the issue's own formula (source kind: math)")
    print("""p_t = ln(|r_t| + 1e-8), r_t = ln(close_t/close_(t-1)).
V_L = mean of (p_i - p_(i-L))^2 over the window, L = 1..10, floored at 1e-12.
slope = OLS slope of ln(V_L) on ln(L). ROUGH_H = clamp(slope/2, 0.01, 0.49).
ROUGH_VV = population stdev (ddof=0) of p over the trailing 60 values.
Shared warm-up: both NaN unless the trailing 120 p's are all defined.""")

    print("\nA1. Degenerate case: |r_t| CONSTANT for every t, closed form.")
    print("""  close alternates 1, e, 1, e, ... so |r_t| = 1 for every t >= 1 (ratio e or 1/e).
  Every p_t is then the SAME float (log(1 + 1e-8)), computed from identical bits, so every
  lagged difference p_i - p_(i-L) is EXACTLY 0.0 (IEEE 754 subtraction of equal floats), every
  V_L is exactly 0.0, every V_L is floored to exactly 1e-12, every log(V_L) is the SAME float c.
  That alone does NOT prove the row mean (of max_lag=10, not a power of two, copies of c) and
  the OLS slope built from it reproduce 0.0 bit-exactly -- averaging non-power-of-two counts of
  an identical float is not generally guaranteed to round-trip. A1b below checks the actual
  slope directly rather than assuming it. H = clamp(slope/2, 0.01, 0.49) = 0.01 if slope <= 0.02.""")
    close = Series([1.0, math.e] * 61)  # 122 bars: one full 120-window plus one more
    out = rough_vol_120(close, length=LENGTH, vv_length=VV_LENGTH, max_lag=MAX_LAG)
    h, vv = out.iloc[:, 0], out.iloc[:, 1]
    print(f"  first fired H: {h.dropna().iloc[0]!r} (bit-exact 0.01: "
          f"{h.dropna().iloc[0] == 0.01})")
    print(f"  VV at the same bar: {vv.dropna().iloc[0]!r} (0.0 bit-exact: "
          f"{vv.dropna().iloc[0] == 0.0})")

    print("\n  A1b. The RAW slope, before the clamp (the row-mean averages max_lag=10 copies")
    print("  of the SAME float -- not a power of two, so bit-exactness of the slope itself is")
    print("  not guaranteed by the argument above and must be checked, not assumed):")
    c = math.log(VARIOGRAM_FLOOR)
    log_v = np.full((1, MAX_LAG), c, dtype=float)
    lags = np.arange(1, MAX_LAG + 1)
    log_lag = np.log(lags.astype(float))
    log_lag_c = log_lag - log_lag.mean()
    denom = (log_lag_c ** 2).sum()
    slope = _ols_slope(log_v, log_lag_c, denom)
    print(f"    slope = {slope[0]!r}  (bit-exact 0.0: {slope[0] == 0.0})")

    print("\nA2. Against an independent per-window loop in plain Python scalars, 400 bars.")
    short = walk(400, seed=5)
    hbase_df = rough_vol_120(short, length=LENGTH, vv_length=VV_LENGTH, max_lag=MAX_LAG)
    hbase, vvbase = hbase_df.iloc[:, 0], hbase_df.iloc[:, 1]
    hloop, vvloop = scalar_loop(short)
    compare("ROUGH_H vs scalar loop", hbase, hloop)
    compare("ROUGH_VV vs scalar loop", vvbase, vvloop)


# ----------------------------------------------------------------- Gate B

_REAL = importlib.import_module("pandas_ta.statistics.rough_vol_120")


def mutant_backdated():
    """The DataFrame shifted one bar EARLIER before return: a real non-causal implementation."""
    import inspect
    src = inspect.getsource(_REAL)
    line = "    return df"
    assert src.count(line) == 1, "update the mutant: the module's return line moved"
    src = src.replace(line, "    df = df.shift(-1)\n" + line)
    ns = {"__name__": "rough_vol_120_mutant_backdated"}
    exec(compile(src, "rough_vol_120_mutant_backdated", "exec"), ns)
    return ns["rough_vol_120"]


def mutant_center():
    """The vol-of-vol rolling call turned centred: reads future bars."""
    import inspect
    src = inspect.getsource(_REAL)
    line = "    vv = p_series.rolling(vv_length, min_periods=vv_length).std(ddof=0)"
    assert src.count(line) == 1, "update the mutant: the vv rolling call moved"
    src = src.replace(
        line,
        "    vv = p_series.rolling(vv_length, min_periods=vv_length, center=True).std(ddof=0)")
    ns = {"__name__": "rough_vol_120_mutant_center"}
    exec(compile(src, "rough_vol_120_mutant_center", "exec"), ns)
    return ns["rough_vol_120"]


def future_perturbation_sweep(fn, n=1500, seed=11, js=range(150, 1470, 40)):
    close = walk(n, seed)
    base = fn(close)
    leaks = 0
    for j in js:
        pert = close.copy()
        rng = np.random.default_rng(j)
        pert.iloc[j:] = pert.iloc[j:] * np.exp(rng.normal(0, 0.05, n - j))
        moved = fn(pert)
        for col in range(base.shape[1]):
            a, b = base.iloc[:j, col], moved.iloc[:j, col]
            same = (a == b) | (a.isna() & b.isna())
            if not same.all():
                leaks += 1
                break
    return leaks, len(list(js))


def mutant_variogram_center():
    import inspect
    src = inspect.getsource(_REAL)
    line = "        v = diff.pow(2).rolling(width, min_periods=width).mean().to_numpy()"
    assert src.count(line) == 1
    src = src.replace(
        line,
        "        v = diff.pow(2).rolling(width, min_periods=width, center=True).mean().to_numpy()")
    ns = {"__name__": "rough_vol_120_mutant_variogram_center"}
    exec(compile(src, "rough_vol_120_mutant_variogram_center", "exec"), ns)
    return ns["rough_vol_120"]


def mutant_variogram_sign():
    import inspect
    src = inspect.getsource(_REAL)
    line = "        diff = p_series - p_series.shift(int(lag))"
    assert src.count(line) == 1
    src = src.replace(line, "        diff = p_series - p_series.shift(-int(lag))")
    ns = {"__name__": "rough_vol_120_mutant_variogram_sign"}
    exec(compile(src, "rough_vol_120_mutant_variogram_sign", "exec"), ns)
    return ns["rough_vol_120"]


def mutant_warmup_mask_center():
    import inspect
    src = inspect.getsource(_REAL)
    line = "    window_ok = (p_series.rolling(length, min_periods=length).count() == length).to_numpy()"
    assert src.count(line) == 1
    src = src.replace(
        line,
        "    window_ok = (p_series.rolling(length, min_periods=length, center=True).count() "
        "== length).to_numpy()")
    ns = {"__name__": "rough_vol_120_mutant_warmup_mask_center"}
    exec(compile(src, "rough_vol_120_mutant_warmup_mask_center", "exec"), ns)
    return ns["rough_vol_120"]


def gate_b():
    head("GATE B -- causality, by mutant, future-perturbation sweep")
    for name, fn in (("real module", rough_vol_120),
                      ("mutant: df.shift(-1) before return", mutant_backdated()),
                      ("mutant: vv rolling center=True", mutant_center()),
                      ("mutant: variogram rolling center=True", mutant_variogram_center()),
                      ("mutant: variogram shift sign flipped", mutant_variogram_sign())):
        leaks, total = future_perturbation_sweep(fn)
        print(f"  {name}: leaks at {leaks}/{total} J values")

    head("WARM-UP MASK MUTANT -- first/last valid index, not the value sweep")
    close = walk(400, seed=3)
    real = rough_vol_120(close)["ROUGH_H_120"]
    mutant = mutant_warmup_mask_center()(close)["ROUGH_H_120"]
    print(f"  real:   first_valid={real.first_valid_index()} last_valid={real.last_valid_index()}")
    print(f"  mutant: first_valid={mutant.first_valid_index()} last_valid={mutant.last_valid_index()}")


# ----------------------------------------------------------------- Gate C/D


def gate_c_and_d():
    head("GATE C -- reachability (synthetic; real-data counts come from the launcher's Gate E)")
    close = walk(1500, seed=11)
    out = rough_vol_120(close)
    h, vv = out.iloc[:, 0], out.iloc[:, 1]
    print(f"  columns: {list(out.columns)}")
    print(f"  first valid index: H={h.first_valid_index()} VV={vv.first_valid_index()} "
          f"(both should be bar {LENGTH}, the 121st close)")
    print(f"  fired bars: H={int(h.notna().sum())}/{len(h)} distinct={h.dropna().nunique()} "
          f"VV={int(vv.notna().sum())}/{len(vv)} distinct={vv.dropna().nunique()}")
    print(f"  H range: [{h.min():.6f}, {h.max():.6f}]  VV range: [{vv.min():.6f}, {vv.max():.6f}]")

    head("GATE D -- scale-free")
    for f in (8.0, 64.0, 10.0, 3.7):
        out_f = rough_vol_120(close * f)
        for i, label in enumerate(("ROUGH_H", "ROUGH_VV")):
            compare(f"x{f} {label}", out.iloc[:, i], out_f.iloc[:, i])

    head("WARM-UP / NaN propagation: one bad close")
    for bad, label in ((np.nan, "NaN"), (0.0, "zero"), (-5.0, "negative"),
                       (np.inf, "infinite"), (1e-310, "subnormal")):
        c2 = close.copy()
        c2.iloc[400] = bad
        out2 = rough_vol_120(c2)
        h2 = out2.iloc[:, 0]
        moved_before = int((~((h.iloc[:400] == h2.iloc[:400]) |
                               (h.iloc[:400].isna() & h2.iloc[:400].isna()))).sum())
        newly_nan = int((h2.isna() & h.notna()).sum())
        both_nan_together = bool((out2.iloc[:, 0].isna() == out2.iloc[:, 1].isna()).all())
        print(f"  {label} close at bar 400: moved-before={moved_before} "
              f"newly-NaN={newly_nan} H/VV NaN masks identical={both_nan_together}")

    head("PARAMETER GUARDS (400-bar frame)")
    short = walk(400, seed=5)
    for kwargs in (dict(), dict(length=0), dict(length=-5), dict(length=2),
                   dict(length=50), dict(max_lag=0), dict(max_lag=1), dict(max_lag=3),
                   dict(max_lag=500), dict(vv_length=0), dict(vv_length=20)):
        out3 = rough_vol_120(short, **kwargs)
        h3 = out3.iloc[:, 0]
        print(f"  {kwargs!r}: columns={list(out3.columns)} fires={int(h3.notna().sum())}")


# ----------------------------------------------------------------- Attribution sanity (synthetic)


def attribution_sanity():
    head("ATTRIBUTION SANITY -- SYNTHETIC ONLY, not Gate E (issue asks to report rho vs these two)")
    close = walk(1500, seed=11)
    high, low, _ = ohlc(1500, seed=11)
    out = rough_vol_120(close)
    h, vv = out.iloc[:, 0], out.iloc[:, 1]
    lh = lean_hurst_100(close)
    vvol = volvol(high, low, close)
    compare("ROUGH_H_120 vs LEAN_HURST_100_20 (synthetic walk)", h, lh)
    compare("ROUGH_VV_60 vs VOLVOL_20_14 (synthetic walk)", vv, vvol)
    print("  Gate E (real BIST frames, 687 comparators including both of the above) is run by "
          "the launcher; this is a one-frame synthetic sanity check only.")


def wiring():
    head("WIRING -- counts re-read from the package, not retyped by hand")
    import pandas_ta as ta
    total = sum(map(len, ta.Category.values()))
    stats = len(ta.Category["statistics"])
    print(f"  Category total: {total}  statistics: {stats}")
    print(f"  'rough_vol_120' in Category['statistics']: "
          f"{'rough_vol_120' in ta.Category['statistics']}")
    print(f"  df.ta.rough_vol_120 accessor exists: {hasattr(ta.AnalysisIndicators, 'rough_vol_120')}")


if __name__ == "__main__":
    gate_a()
    gate_b()
    gate_c_and_d()
    attribution_sanity()
    wiring()
