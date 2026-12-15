# -*- coding: utf-8 -*-
"""Measurements for OTSU_60 (issue #502). Run: `python docs/measure_otsu_60.py`.

Prints every number quoted in docs/Otsu60Measured.md, in order, each labelled with the section it
feeds. No assertions: this is a measurement script, not a test.
"""
import math
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pandas_ta.statistics.otsu_60 import otsu_60
from pandas_ta.statistics.level_shift_size import level_shift_size
from pandas_ta.statistics.c22_mode_10 import c22_mode_10
from pandas_ta.volatility.nm_price_density_10 import nm_price_density_10


def walk(n, seed=0, sigma=0.02, drift=0.0):
    rng = np.random.default_rng(seed)
    r = rng.normal(drift, sigma, n)
    return pd.Series(100 * np.exp(np.cumsum(r)), index=pd.RangeIndex(n))


def tick_rounded(n, seed=0, sigma=0.02, tick=0.01):
    s = walk(n, seed, sigma)
    return (s / tick).round() * tick


def ar1_log_returns(n, phi, seed=0, sigma=0.01):
    rng = np.random.default_rng(seed)
    eps = rng.normal(0, sigma, n)
    r = np.zeros(n)
    for i in range(1, n):
        r[i] = phi * r[i - 1] + eps[i]
    return pd.Series(100 * np.exp(np.cumsum(r)), index=pd.RangeIndex(n))


def step_series(n, low=100.0, high=110.0, split=0.5, seed=0):
    rng = np.random.default_rng(seed)
    k = int(n * split)
    levels = np.concatenate([np.full(k, low), np.full(n - k, high)])
    noise = rng.normal(0, 0.1, n)
    return pd.Series(levels + noise, index=pd.RangeIndex(n))


def _oracle(close, length=60):
    """Independent per-bar Python loop oracle, straight from the issue's own formula --
    duplicated from tests/test_otsu_60.py's `_oracle` for a standalone measurement run."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    eta2 = np.full(n, np.nan)
    gap = np.full(n, np.nan)
    low = np.full(n, np.nan)
    for t in range(length - 1, n):
        window = c[t - length + 1:t + 1]
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        xw = sorted(math.log(v) for v in window)
        mean_all = sum(xw) / length
        var_pop = sum((v - mean_all) ** 2 for v in xw) / length
        if var_pop == 0.0:
            continue
        best_b = best_k = best_diff = None
        for k in range(1, length):
            if xw[k - 1] == xw[k]:
                continue
            lo, hi = xw[:k], xw[k:]
            mean_lo, mean_hi = sum(lo) / k, sum(hi) / (length - k)
            diff = mean_hi - mean_lo
            b = (k * (length - k) / (length * length)) * diff ** 2
            if best_b is None or b > best_b:
                best_b, best_k, best_diff = b, k, diff
        if best_b is None:
            continue
        sd_pop = math.sqrt(var_pop)
        eta2[t] = best_b / var_pop
        gap[t] = best_diff / sd_pop
        low[t] = best_k / length
    idx = close.index
    return pd.Series(eta2, index=idx), pd.Series(gap, index=idx), pd.Series(low, index=idx)


def section_c_gate_a_fixture():
    print("\n--- C: Gate A, hand fixture against the independent loop oracle ---")
    close = walk(300, seed=2)
    out = otsu_60(close, length=60)
    ref_eta2, ref_gap, ref_low = _oracle(close, length=60)
    for col, ref in (("OTSU_ETA2_60", ref_eta2), ("OTSU_GAP_60", ref_gap), ("OTSU_LOWSHARE_60", ref_low)):
        mine = out[col]
        both = mine.notna() & ref.notna()
        maxdiff = (mine[both] - ref[both]).abs().max()
        print(f"  {col}: nan_masks_match={mine.isna().equals(ref.isna())}, n={both.sum()}, max|diff|={maxdiff!r}")

    print("  tie-break fixture: ln(close) = -1, 0, 1 (arithmetic progression), length=3")
    close3 = pd.Series([50.0] * 10 + [math.exp(-1.0), math.exp(0.0), math.exp(1.0)])
    row = otsu_60(close3, length=3).iloc[-1]
    print(f"    OTSU_LOWSHARE_3={row['OTSU_LOWSHARE_3']!r} (expect 1/3, the smaller tied k)")
    print(f"    OTSU_ETA2_3={row['OTSU_ETA2_3']!r} OTSU_GAP_3={row['OTSU_GAP_3']!r}")


def section_d_causality_and_reach():
    print("\n--- D: causality (future-perturbation sweep) ---")
    for label, s in (("walk", walk(600)), ("tick_rounded", tick_rounded(600)),
                      ("ar1_phi_0.5", ar1_log_returns(600, 0.5))):
        base = otsu_60(s)
        worst = 0
        for cut in range(100, len(s) - 20, 25):
            pert = s.copy()
            pert.iloc[cut:] = pert.iloc[cut:] * 1.37
            moved = otsu_60(pert)
            for col in base.columns:
                head_b, head_m = base[col].iloc[:cut], moved[col].iloc[:cut]
                diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
                if diff.any():
                    worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
        print(f"  {label}: worst leak = {worst} bars")


def section_e_scale_free():
    print("\n--- E: scale-free (x8/x64 bit-identical?, x10/x3.7 tolerance) ---")
    for label, s in (("walk", walk(1500)), ("tick_rounded", tick_rounded(1500))):
        base = otsu_60(s)
        for f in (8.0, 64.0):
            out = otsu_60(s * f)
            for col in base.columns:
                bit_equal = base[col].dropna().equals(out[col].dropna())
                nan_match = base[col].isna().equals(out[col].isna())
                maxdiff = 0.0 if bit_equal else (out[col].dropna() - base[col].dropna()).abs().max()
                print(f"  {label} x{f} {col}: nan_mask_match={nan_match} bit_equal={bit_equal} max|diff|={maxdiff!r}")
        for f in (10.0, 3.7):
            out = otsu_60(s * f)
            for col in base.columns:
                nan_match = base[col].isna().equals(out[col].isna())
                maxdiff = (out[col].dropna() - base[col].dropna()).abs().max()
                print(f"  {label} x{f} {col}: nan_mask_match={nan_match} max|diff|={maxdiff!r}")


def section_f_reachability_real_shape():
    print("\n--- F: reachability on synthetic frames (fires / n, not-all-equal) ---")
    for label, s in (("walk", walk(1500)), ("tick_rounded", tick_rounded(1500)),
                      ("ar1_phi_0.8", ar1_log_returns(1500, 0.8)),
                      ("ar1_phi_-0.8", ar1_log_returns(1500, -0.8)),
                      ("step_50_50", step_series(1500))):
        out = otsu_60(s)
        for col in out.columns:
            o = out[col]
            fires = o.notna().sum()
            print(f"  {label} {col}: fires={fires} of {len(s)}, distinct={o.nunique()}, "
                  f"min={o.min():.6f}, median={o.median():.6f}, max={o.max():.6f}")

    first_fired = otsu_60(walk(600))["OTSU_ETA2_60"].notna().idxmax()
    print(f"  first fired bar: {first_fired}")

    flat = pd.Series([100.0] * 120)
    out_flat = otsu_60(flat)
    print(f"  flat window: fires={out_flat['OTSU_ETA2_60'].notna().sum()} of {len(flat)} (expect 0)")

    bad = walk(600)
    out_clean = otsu_60(bad)
    bad.iloc[300] = -5.0
    out_bad = otsu_60(bad)
    print(f"  one negative close at bar 300: fires={out_bad['OTSU_ETA2_60'].notna().sum()} "
          f"(clean would be {out_clean['OTSU_ETA2_60'].notna().sum()}, loss should be exactly 60)")

    # The issue's own worked example: a straight-line drift gives ETA2 ~ 0.75, LOWSHARE ~ 0.5.
    drift = walk(1500, seed=5, sigma=0.0005, drift=0.001)
    out_drift = otsu_60(drift)
    print(f"  straight-line drift: median OTSU_ETA2_60={out_drift['OTSU_ETA2_60'].median():.4f} "
          f"(issue says ~0.75), median OTSU_LOWSHARE_60={out_drift['OTSU_LOWSHARE_60'].median():.4f} "
          f"(issue says ~0.5)")


def section_g_mutant():
    print("\n--- G: mutant (one bar ahead) is caught ---")
    import inspect
    src = inspect.getsource(sys.modules["pandas_ta.statistics.otsu_60"])
    marker = '    df.name = f"OTSU_{length}"'
    assert src.count(marker) == 1, "mutant marker not found; module changed"
    mutated = src.replace(marker, "    df = df.shift(-1)\n" + marker)
    ns = {"__name__": "otsu_60_mutant"}
    exec(compile(mutated, "otsu_60_mutant", "exec"), ns)
    mutant = ns["otsu_60"]
    s = walk(600)
    base = otsu_60(s)
    mut = mutant(s)
    for col in base.columns:
        diff = ~((base[col] == mut[col]) | (base[col].isna() & mut[col].isna()))
        print(f"  {col}: mutant disagrees on {diff.sum()} of {len(s)} bars (expect > 0)")


def section_h_rho_against_named_columns():
    print("\n--- H: Spearman rho against LEVELSHIFTSIZE_100, C22MODE10_100, NM_PRICE_DENSITY_10 ---")
    s = walk(3000)
    out = otsu_60(s)
    high = s * 1.002
    low = s * 0.998
    comparators = {
        "LEVELSHIFTSIZE_100": level_shift_size(s),
        "C22MODE10_100": c22_mode_10(s),
        "NM_PRICE_DENSITY_10": nm_price_density_10(high, low),
    }
    for otsu_col in out.columns:
        for name, col in comparators.items():
            df = pd.concat([out[otsu_col], col], axis=1).dropna()
            rho = df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman")
            print(f"  rho({otsu_col}, {name}) = {rho!r} (n={len(df)})")


def section_i_cost():
    print("\n--- I: cost ---")
    n = 400_000
    s = walk(n)
    tracemalloc.start()
    t0 = time.perf_counter()
    out = otsu_60(s)
    dt = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"  n={n}: {dt * 1000:.1f} ms, peak {peak / 1e6:.1f} MB, "
          f"fires={out['OTSU_ETA2_60'].notna().sum()}")


if __name__ == "__main__":
    section_c_gate_a_fixture()
    section_d_causality_and_reach()
    section_e_scale_free()
    section_f_reachability_real_shape()
    section_g_mutant()
    section_h_rho_against_named_columns()
    section_i_cost()
