# -*- coding: utf-8 -*-
"""Measurements for QUANTLG_250 (issue #504). Run: `python docs/measure_quantlg_250.py`.

Prints every number quoted in docs/QuantilogramMeasured.md, in order, each labelled with the
section it feeds. No assertions: this is a measurement script, not a test.
"""
import math
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pandas_ta.statistics.quantlg_250 import quantlg_250, W, K_LO, K_HI, ALPHA_LO, ALPHA_HI
from pandas_ta.statistics.ts_aggac_60 import ts_aggac_60
from pandas_ta.statistics.c22_outlier_timing_pos import c22_outlier_timing_pos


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


def _oracle(close):
    """Independent per-bar Python loop oracle, straight from the issue's own formula -- no
    sliding_window_view, no chunking, no np.sort on a window batch. Duplicated from
    tests/test_quantlg_250.py's `_oracle` for a standalone measurement run."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    lo = np.full(n, np.nan)
    hi = np.full(n, np.nan)
    for t in range(W, n):
        window = c[t - W:t + 1]
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        r = [math.log(window[i] / window[i - 1]) for i in range(1, W + 1)]

        def quantlg(k):
            s = sorted(r)
            q = s[k - 1]
            h = [1.0 if v <= q else 0.0 for v in r]
            hbar = sum(h) / len(h)
            num = sum((h[i] - hbar) * (h[i + 1] - hbar) for i in range(len(h) - 1))
            den = sum((v - hbar) ** 2 for v in h)
            return num / den if den > 0.0 else math.nan

        lo[t] = quantlg(K_LO)
        hi[t] = quantlg(K_HI)
    idx = close.index
    return pd.Series(lo, index=idx), pd.Series(hi, index=idx)


def section_c_gate_a_fixture():
    print("\n--- C: Gate A, independent loop oracle + hand-built fixtures ---")
    close = walk(400, seed=2)
    out = quantlg_250(close)
    ref_lo, ref_hi = _oracle(close)
    for col, ref in (("QUANTLG_250_10", ref_lo), ("QUANTLG_250_90", ref_hi)):
        mine = out[col]
        both = mine.notna() & ref.notna()
        maxdiff = (mine[both] - ref[both]).abs().max()
        print(f"  {col}: nan_masks_match={mine.isna().equals(ref.isna())}, n={both.sum()}, max|diff|={maxdiff!r}")

    print(f"  K_LO={K_LO} (round-half-up({ALPHA_LO}*{W})), K_HI={K_HI} (round-half-up({ALPHA_HI}*{W}))")

    print("  block fixture: sorted window, K lowest returns contiguous at the oldest edge")
    r = (np.arange(W, dtype=float) - 225.0) / 10_000.0
    x = np.concatenate([[0.0], np.cumsum(r)])
    close_fix = pd.Series(100.0 * np.exp(x))
    out_fix = quantlg_250(close_fix)
    row = out_fix.iloc[-1]

    def closed_form(k, w):
        hbar = k / w
        num = (k - 1) * (1 - hbar) ** 2 + (w - k - 1) * hbar ** 2 - hbar * (1 - hbar)
        den = k * (1 - hbar) ** 2 + (w - k) * hbar ** 2
        return num / den

    exp_lo, exp_hi = closed_form(K_LO, W), closed_form(K_HI, W)
    print(f"    closed-form: LO={exp_lo!r} HI={exp_hi!r}")
    print(f"    module:      LO={row['QUANTLG_250_10']!r} HI={row['QUANTLG_250_90']!r} ASYM={row['QUANTLG_250_ASYM']!r}")
    ref_lo_fix, ref_hi_fix = _oracle(close_fix)
    print(f"    oracle:      LO={ref_lo_fix.iloc[-1]!r} HI={ref_hi_fix.iloc[-1]!r}")

    print("  alternating fixture: 25 lowest returns alternate with 25 filler values over 50 bars")
    scale = 100_000.0
    low = np.arange(25.0) / scale
    filler = (1000.0 + np.arange(25.0)) / scale
    tail = (2000.0 + np.arange(200.0)) / scale
    r_alt = np.empty(W, dtype=float)
    r_alt[0:50:2] = low
    r_alt[1:50:2] = filler
    r_alt[50:] = tail
    h = (r_alt <= low.max()).astype(float)
    hbar = h.mean()
    num = sum((h[t] - hbar) * (h[t + 1] - hbar) for t in range(W - 1))
    den = sum((v - hbar) ** 2 for v in h)
    expected_alt = num / den
    x_alt = np.concatenate([[0.0], np.cumsum(r_alt)])
    close_alt = pd.Series(100.0 * np.exp(x_alt))
    out_alt = quantlg_250(close_alt)
    print(f"    hand count:  LO={expected_alt!r}")
    print(f"    module:      LO={out_alt['QUANTLG_250_10'].iloc[-1]!r}")


def section_d_causality_and_reach():
    print("\n--- D: causality (future-perturbation sweep) ---")
    for label, s in (("walk", walk(700)), ("tick_rounded", tick_rounded(700)),
                      ("ar1_phi_0.5", ar1_log_returns(700, 0.5))):
        base = quantlg_250(s)
        worst = 0
        for cut in range(W + 10, len(s) - 20, 25):
            pert = s.copy()
            pert.iloc[cut:] = pert.iloc[cut:] * 1.37
            moved = quantlg_250(pert)
            for col in base.columns:
                head_b, head_m = base[col].iloc[:cut], moved[col].iloc[:cut]
                diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
                if diff.any():
                    worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
        print(f"  {label}: worst leak = {worst} bars")


def section_e_scale_free():
    print("\n--- E: scale-free (x8/x64 bit-identical?, x10/x3.7 tolerance) ---")
    for label, s in (("walk", walk(700)), ("tick_rounded", tick_rounded(700))):
        base = quantlg_250(s)
        for f in (8.0, 64.0):
            out = quantlg_250(s * f)
            for col in base.columns:
                bit_equal = base[col].dropna().equals(out[col].dropna())
                nan_match = base[col].isna().equals(out[col].isna())
                maxdiff = 0.0 if bit_equal else (out[col].dropna() - base[col].dropna()).abs().max()
                print(f"  {label} x{f} {col}: nan_mask_match={nan_match} bit_equal={bit_equal} max|diff|={maxdiff!r}")
        for f in (10.0, 3.7):
            out = quantlg_250(s * f)
            for col in base.columns:
                nan_match = base[col].isna().equals(out[col].isna())
                maxdiff = (out[col].dropna() - base[col].dropna()).abs().max()
                print(f"  {label} x{f} {col}: nan_mask_match={nan_match} max|diff|={maxdiff!r}")


def section_f_reachability_real_shape():
    print("\n--- F: reachability on synthetic frames (fires / n, distinct) ---")
    for label, s in (("walk", walk(1500)), ("tick_rounded", tick_rounded(1500)),
                      ("ar1_phi_0.8", ar1_log_returns(1500, 0.8)),
                      ("ar1_phi_-0.8", ar1_log_returns(1500, -0.8))):
        out = quantlg_250(s)
        for col in out.columns:
            o = out[col]
            fires = o.notna().sum()
            print(f"  {label} {col}: fires={fires} of {len(s)}, distinct={o.nunique()}, "
                  f"min={o.min():.6f}, median={o.median():.6f}, max={o.max():.6f}")

    first_fired = quantlg_250(walk(400))["QUANTLG_250_10"].notna().idxmax()
    print(f"  first fired bar: {first_fired}")

    flat = pd.Series([100.0] * (W + 51))
    out_flat = quantlg_250(flat)
    print(f"  flat window ({W + 1} identical closes then 50 more): fires={out_flat['QUANTLG_250_10'].notna().sum()} "
          f"of {len(flat)} (expect 0, every h equal -> denominator 0)")

    clean = walk(600, seed=9)
    out_clean = quantlg_250(clean)
    bad = clean.copy()
    bad.iloc[300] = -5.0
    out_bad = quantlg_250(bad)
    print(f"  one bad close at bar 300: fires={out_bad['QUANTLG_250_10'].notna().sum()} "
          f"(clean would be {out_clean['QUANTLG_250_10'].notna().sum()}, "
          f"loss={out_clean['QUANTLG_250_10'].notna().sum() - out_bad['QUANTLG_250_10'].notna().sum()}, "
          f"expect exactly {W + 1})")


def section_g_mutant():
    print("\n--- G: mutant (one bar ahead) is caught ---")
    import inspect
    src = inspect.getsource(sys.modules["pandas_ta.statistics.quantlg_250"])
    marker = '    df.name = "QUANTLG_250"'
    assert src.count(marker) == 1, "mutant marker not found; module changed"
    mutated = src.replace(marker, "    df = df.shift(-1)\n" + marker)
    ns = {"__name__": "quantlg_250_mutant"}
    exec(compile(mutated, "quantlg_250_mutant", "exec"), ns)
    mutant = ns["quantlg_250"]
    s = walk(700)
    base = quantlg_250(s)
    mut = mutant(s)
    for col in base.columns:
        diff = ~((base[col] == mut[col]) | (base[col].isna() & mut[col].isna()))
        print(f"  {col}: mutant disagrees on {diff.sum()} of {len(s)} bars (expect > 0)")


def section_h_rho_against_named_comparators():
    print("\n--- H: Spearman rho against the issue's named comparators (NOT Gate E) ---")
    s = walk(3000)
    out = quantlg_250(s)
    aggac = ts_aggac_60(s)
    outlier = c22_outlier_timing_pos(s)
    for comp in (aggac, outlier):
        for col in out.columns:
            df = pd.concat([out[col], comp], axis=1).dropna()
            rho = df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman")
            print(f"  rho({col}, {comp.name}) = {rho!r} (n={len(df)})")


def section_i_cost():
    print("\n--- I: cost ---")
    n = 400_000
    s = walk(n)
    tracemalloc.start()
    t0 = time.perf_counter()
    out = quantlg_250(s)
    dt = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"  n={n}: {dt * 1000:.1f} ms, peak {peak / 1e6:.1f} MB, "
          f"fires={out['QUANTLG_250_10'].notna().sum()}")


if __name__ == "__main__":
    section_c_gate_a_fixture()
    section_d_causality_and_reach()
    section_e_scale_free()
    section_f_reachability_real_shape()
    section_g_mutant()
    section_h_rho_against_named_comparators()
    section_i_cost()
