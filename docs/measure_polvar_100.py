# -*- coding: utf-8 -*-
"""Measurements for POLVAR_100 (issue #503). Run: `python docs/measure_polvar_100.py`.

Prints every number quoted in docs/Polvar100Measured.md, in order, each labelled with the section
it feeds. No assertions: this is a measurement script, not a test.
"""
import math
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pandas_ta.statistics.polvar_100 import polvar_100, W, N, D, THRESH_D
from pandas_ta.statistics.c22_stretch_decreasing import c22_stretch_decreasing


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
    sliding_window_view, no chunking, no _greedy_counts. Duplicated from
    tests/test_polvar_100.py's `_oracle` for a standalone measurement run."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    lo = np.full(n, np.nan)
    hi = np.full(n, np.nan)
    for t in range(W - 1, n):
        window = c[t - W + 1:t + 1]
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        x = [math.log(v) for v in window]
        r = [x[i] - x[i - 1] for i in range(1, W)]
        mean_r = sum(r) / len(r)
        var = sum((v - mean_r) ** 2 for v in r) / (len(r) - 1)
        if var <= 0.0:
            continue
        sigma = math.sqrt(var)
        thresh = THRESH_D * sigma
        code = [1 if abs(v) >= thresh else 0 for v in r]

        def scan(sym):
            i, count = 0, 0
            while i <= len(code) - D:
                if all(code[i + k] == sym for k in range(D)):
                    count += 1
                    i += D
                else:
                    i += 1
            return count

        lo[t] = scan(0) / len(r)
        hi[t] = scan(1) / len(r)
    idx = close.index
    return pd.Series(lo, index=idx), pd.Series(hi, index=idx)


def section_c_gate_a_fixture():
    print("\n--- C: Gate A, independent loop oracle ---")
    close = walk(300, seed=2)
    out = polvar_100(close)
    ref_lo, ref_hi = _oracle(close)
    for col, ref in (("POLVAR_100_LO", ref_lo), ("POLVAR_100_HI", ref_hi)):
        mine = out[col]
        both = mine.notna() & ref.notna()
        maxdiff = (mine[both] - ref[both]).abs().max()
        print(f"  {col}: nan_masks_match={mine.isna().equals(ref.isna())}, n={both.sum()}, max|diff|={maxdiff!r}")

    print("  hand-built fixture: 8 steps of 5.0 then 91 steps of 0.0 (window=100 closes)")
    r = np.array([5.0] * 8 + [0.0] * 91)
    sigma = r.std(ddof=1)
    thresh = THRESH_D * sigma
    code = (np.abs(r) >= thresh).astype(int)
    print(f"    sigma={sigma!r} thresh={thresh!r} code[:12]={code[:12].tolist()} code[-4:]={code[-4:].tolist()}")
    x = np.concatenate([[0.0], np.cumsum(r)])
    closes = 100.0 * np.exp(x)
    close_fix = pd.Series(closes)
    out_fix = polvar_100(close_fix)
    row = out_fix.iloc[-1]
    print(f"    POLVAR_100_LO={row['POLVAR_100_LO']!r} POLVAR_100_HI={row['POLVAR_100_HI']!r}")
    ref_lo_fix, ref_hi_fix = _oracle(close_fix)
    print(f"    oracle LO={ref_lo_fix.iloc[-1]!r} HI={ref_hi_fix.iloc[-1]!r}")


def section_d_causality_and_reach():
    print("\n--- D: causality (future-perturbation sweep) ---")
    for label, s in (("walk", walk(600)), ("tick_rounded", tick_rounded(600)),
                      ("ar1_phi_0.5", ar1_log_returns(600, 0.5))):
        base = polvar_100(s)
        worst = 0
        for cut in range(150, len(s) - 20, 25):
            pert = s.copy()
            pert.iloc[cut:] = pert.iloc[cut:] * 1.37
            moved = polvar_100(pert)
            for col in base.columns:
                head_b, head_m = base[col].iloc[:cut], moved[col].iloc[:cut]
                diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
                if diff.any():
                    worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
        print(f"  {label}: worst leak = {worst} bars")


def section_e_scale_free():
    print("\n--- E: scale-free (x8/x64 bit-identical?, x10/x3.7 tolerance) ---")
    for label, s in (("walk", walk(1500)), ("tick_rounded", tick_rounded(1500))):
        base = polvar_100(s)
        for f in (8.0, 64.0):
            out = polvar_100(s * f)
            for col in base.columns:
                bit_equal = base[col].dropna().equals(out[col].dropna())
                nan_match = base[col].isna().equals(out[col].isna())
                maxdiff = 0.0 if bit_equal else (out[col].dropna() - base[col].dropna()).abs().max()
                print(f"  {label} x{f} {col}: nan_mask_match={nan_match} bit_equal={bit_equal} max|diff|={maxdiff!r}")
        for f in (10.0, 3.7):
            out = polvar_100(s * f)
            for col in base.columns:
                nan_match = base[col].isna().equals(out[col].isna())
                maxdiff = (out[col].dropna() - base[col].dropna()).abs().max()
                print(f"  {label} x{f} {col}: nan_mask_match={nan_match} max|diff|={maxdiff!r}")


def section_f_reachability_real_shape():
    print("\n--- F: reachability on synthetic frames (fires / n, distinct) ---")
    for label, s in (("walk", walk(1500)), ("tick_rounded", tick_rounded(1500)),
                      ("ar1_phi_0.8", ar1_log_returns(1500, 0.8)),
                      ("ar1_phi_-0.8", ar1_log_returns(1500, -0.8))):
        out = polvar_100(s)
        for col in out.columns:
            o = out[col]
            fires = o.notna().sum()
            print(f"  {label} {col}: fires={fires} of {len(s)}, distinct={o.nunique()}, "
                  f"min={o.min():.6f}, median={o.median():.6f}, max={o.max():.6f}")

    first_fired = polvar_100(walk(300))["POLVAR_100_LO"].notna().idxmax()
    print(f"  first fired bar: {first_fired}")

    flat = pd.Series([100.0] * 150)
    out_flat = polvar_100(flat)
    print(f"  flat window (150 identical closes): fires={out_flat['POLVAR_100_LO'].notna().sum()} "
          f"of {len(flat)} (expect 0, sigma == 0 everywhere)")

    bad = walk(300)
    out_clean = polvar_100(bad)
    bad.iloc[150] = -5.0
    out_bad = polvar_100(bad)
    print(f"  one negative close at bar 150: fires={out_bad['POLVAR_100_LO'].notna().sum()} "
          f"(clean would be {out_clean['POLVAR_100_LO'].notna().sum()}, loss should be exactly {W})")


def section_g_mutant():
    print("\n--- G: mutant (one bar ahead) is caught ---")
    import inspect
    src = inspect.getsource(sys.modules["pandas_ta.statistics.polvar_100"])
    marker = '    df.name = "POLVAR_100"'
    assert src.count(marker) == 1, "mutant marker not found; module changed"
    mutated = src.replace(marker, "    df = df.shift(-1)\n" + marker)
    ns = {"__name__": "polvar_100_mutant"}
    exec(compile(mutated, "polvar_100_mutant", "exec"), ns)
    mutant = ns["polvar_100"]
    s = walk(600)
    base = polvar_100(s)
    mut = mutant(s)
    for col in base.columns:
        diff = ~((base[col] == mut[col]) | (base[col].isna() & mut[col].isna()))
        print(f"  {col}: mutant disagrees on {diff.sum()} of {len(s)} bars (expect > 0)")


def section_h_rho_against_named_comparator():
    print("\n--- H: Spearman rho against C22STRETCHDEC_100 (the issue's named comparator, NOT Gate E) ---")
    s = walk(3000)
    out = polvar_100(s)
    comp = c22_stretch_decreasing(s)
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
    out = polvar_100(s)
    dt = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"  n={n}: {dt * 1000:.1f} ms, peak {peak / 1e6:.1f} MB, "
          f"fires={out['POLVAR_100_LO'].notna().sum()}")


if __name__ == "__main__":
    section_c_gate_a_fixture()
    section_d_causality_and_reach()
    section_e_scale_free()
    section_f_reachability_real_shape()
    section_g_mutant()
    section_h_rho_against_named_comparator()
    section_i_cost()
