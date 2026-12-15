# -*- coding: utf-8 -*-
"""Measurements for VISGR_100 (issue #507). Run: `python docs/measure_visgr_100.py`.

Prints every number quoted in docs/Visgr100Measured.md, in order, each labelled with the section
it feeds. No assertions: this is a measurement script, not a test.
"""
import inspect
import math
import sys
import time
import tracemalloc
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pandas_ta.statistics.visgr_100 import (
    visgr_100, WINDOW_LEN, N_RET, ENTROPY_DIVISOR,
)
from pandas_ta.statistics.ts_perment_20 import ts_perment_20
from pandas_ta.statistics.rd_quadfit_resid_20 import rd_quadfit_resid_20

NVG, HVG = "VISGR_100_NVG", "VISGR_100_HVG"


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


def _oracle_nvg_newest_degree(y):
    """Independent brute-force loop over the issue's LITERAL line inequality -- no slope-record
    scan, no numpy. Duplicated from tests/test_visgr_100.py for a standalone measurement run."""
    j = len(y) - 1
    degree = 0
    for i in range(j):
        ok = True
        for k in range(i + 1, j):
            line_val = y[j] + (y[i] - y[j]) * (j - k) / (j - i)
            if not (y[k] < line_val):
                ok = False
                break
        if ok:
            degree += 1
    return degree


def _oracle_hvg_entropy_scaled(y):
    """Independent brute-force double loop over the horizontal adjacency rule -- no monotonic
    stack, no masked-cummax matrix."""
    r = [y[t] - y[t - 1] for t in range(1, len(y))]
    n = len(r)
    degree = [0] * n
    for i in range(n):
        for jj in range(i + 1, n):
            if jj == i + 1:
                linked = True
            else:
                linked = all(r[k] < min(r[i], r[jj]) for k in range(i + 1, jj))
            if linked:
                degree[i] += 1
                degree[jj] += 1
    counts = Counter(degree)
    h = -sum((c / n) * math.log(c / n) for c in counts.values())
    return h / ENTROPY_DIVISOR


def section_a_entropy_divisor():
    print("\n--- A: the entropy divisor, derived from P(k) = (1/3)(2/3)^(k-2), k >= 2 ---")
    print(f"  ln(3) + 2*ln(1.5) = {ENTROPY_DIVISOR!r}")
    print(f"  issue's own four-digit figure: 1.9095 (matches to the stated precision)")
    # Confirm P(k) sums to 1 and its entropy equals the divisor, both numerically, over a large
    # truncation of the geometric series (the issue's "must confirm it").
    ks = np.arange(2, 400)
    p = (1.0 / 3.0) * (2.0 / 3.0) ** (ks - 2)
    total = p.sum()
    h_inf = -(p * np.log(p)).sum()
    print(f"  sum_{{k=2}}^401 P(k) = {total!r} (expect ~1.0)")
    print(f"  entropy of that truncated law = {h_inf!r} (expect ~{ENTROPY_DIVISOR!r})")


def section_b_gate_a_oracle_and_fixtures():
    print("\n--- B: Gate A, independent double-loop oracles ---")
    close = walk(250, seed=5)
    y_all = np.log(close.to_numpy())
    out = visgr_100(close)
    for t in range(WINDOW_LEN - 1, 250, 37):
        window = y_all[t - WINDOW_LEN + 1:t + 1]
        exp_nvg = _oracle_nvg_newest_degree(window) / N_RET
        exp_hvg = _oracle_hvg_entropy_scaled(window)
        got_nvg, got_hvg = out[NVG].iloc[t], out[HVG].iloc[t]
        print(f"  bar {t}: module NVG={got_nvg!r} oracle={exp_nvg!r} | "
              f"module HVG={got_hvg!r} oracle={exp_hvg!r}")

    print("  hand fixture 1: 99 identical closes then one large jump")
    close_fix = pd.Series([100.0] * (WINDOW_LEN - 1) + [1.0e6])
    row = visgr_100(close_fix).iloc[-1]
    print(f"    {NVG}={row[NVG]!r} (expect 1.0)")

    print("  hand fixture 2: strictly decreasing returns (chain graph)")
    r_vals = np.arange(N_RET - 1, -1, -1) * 1.0e-4
    x = np.concatenate([[0.0], np.cumsum(r_vals)])
    close_fix2 = pd.Series(100.0 * np.exp(x))
    row2 = visgr_100(close_fix2).iloc[-1]
    n = N_RET
    p1, p2 = 2.0 / n, 97.0 / n
    expected_h = -(p1 * math.log(p1) + p2 * math.log(p2))
    print(f"    hand-derived H/divisor = {expected_h / ENTROPY_DIVISOR!r}")
    print(f"    module {HVG} = {row2[HVG]!r}")


def section_c_causality_and_reach():
    print("\n--- C: causality (future-perturbation sweep) ---")
    for label, s in (("walk", walk(600)), ("tick_rounded", tick_rounded(600)),
                      ("ar1_phi_0.5", ar1_log_returns(600, 0.5))):
        base = visgr_100(s)
        worst = 0
        for cut in range(150, len(s) - 20, 25):
            pert = s.copy()
            pert.iloc[cut:] = pert.iloc[cut:] * 1.37
            moved = visgr_100(pert)
            for col in base.columns:
                head_b, head_m = base[col].iloc[:cut], moved[col].iloc[:cut]
                diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
                if diff.any():
                    worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
        print(f"  {label}: worst leak = {worst} bars")

    print("  mutant (one bar ahead) is caught:")
    src = inspect.getsource(sys.modules["pandas_ta.statistics.visgr_100"])
    marker = '    df.name = "VISGR_100"'
    assert src.count(marker) == 1, "mutant marker not found; module changed"
    mutated = src.replace(marker, "    df = df.shift(-1)\n" + marker)
    ns = {"__name__": "visgr_100_mutant"}
    exec(compile(mutated, "visgr_100_mutant", "exec"), ns)
    mutant = ns["visgr_100"]
    s = walk(600)
    base, mut = visgr_100(s), mutant(s)
    for col in base.columns:
        diff = ~((base[col] == mut[col]) | (base[col].isna() & mut[col].isna()))
        print(f"    {col}: mutant disagrees on {diff.sum()} of {len(s)} bars (expect > 0)")


def section_d_scale_free():
    print("\n--- D: scale-free (x8/x64 bit-identical?, x10/x3.7 tolerance) ---")
    for label, s in (("walk", walk(1500)), ("tick_rounded", tick_rounded(1500))):
        base = visgr_100(s)
        for f in (8.0, 64.0):
            out = visgr_100(s * f)
            for col in base.columns:
                bit_equal = base[col].dropna().equals(out[col].dropna())
                nan_match = base[col].isna().equals(out[col].isna())
                maxdiff = 0.0 if bit_equal else (out[col].dropna() - base[col].dropna()).abs().max()
                print(f"  {label} x{f} {col}: nan_mask_match={nan_match} bit_equal={bit_equal} max|diff|={maxdiff!r}")
        for f in (10.0, 3.7):
            out = visgr_100(s * f)
            for col in base.columns:
                nan_match = base[col].isna().equals(out[col].isna())
                maxdiff = (out[col].dropna() - base[col].dropna()).abs().max()
                print(f"  {label} x{f} {col}: nan_mask_match={nan_match} max|diff|={maxdiff!r}")


def section_e_reachability_and_nan_rules():
    print("\n--- E: reachability on synthetic frames (fires / n, distinct) ---")
    for label, s in (("walk", walk(1500)), ("tick_rounded", tick_rounded(1500)),
                      ("ar1_phi_0.8", ar1_log_returns(1500, 0.8)),
                      ("ar1_phi_-0.8", ar1_log_returns(1500, -0.8))):
        out = visgr_100(s)
        for col in out.columns:
            o = out[col]
            fires = o.notna().sum()
            print(f"  {label} {col}: fires={fires} of {len(s)}, distinct={o.nunique()}, "
                  f"min={o.min():.6f}, median={o.median():.6f}, max={o.max():.6f}")

    first_fired = visgr_100(walk(300))[NVG].notna().idxmax()
    print(f"  first fired bar: {first_fired}")

    bad = walk(300, seed=9)
    out_clean = visgr_100(bad)
    bad.iloc[150] = -5.0
    out_bad = visgr_100(bad)
    print(f"  one negative close at bar 150: fires={out_bad[NVG].notna().sum()} "
          f"(clean would be {out_clean[NVG].notna().sum()}, loss should be exactly {WINDOW_LEN})")


def section_f_rho_against_named_comparators():
    print("\n--- F: Spearman rho against the issue's named comparators (NOT Gate E) ---")
    s = walk(3000)
    out = visgr_100(s)
    comps = {"TS_PERMENT_20_3": ts_perment_20(s), "RD_QUADFIT_RESID_20": rd_quadfit_resid_20(s)}
    for comp_name, comp in comps.items():
        for col in out.columns:
            df = pd.concat([out[col], comp], axis=1).dropna()
            rho = df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman")
            print(f"  rho({col}, {comp_name}) = {rho!r} (n={len(df)})")


def section_g_cost():
    print("\n--- G: cost ---")
    for n in (5_000, 50_000):
        s = walk(n)
        tracemalloc.start()
        t0 = time.perf_counter()
        out = visgr_100(s)
        dt = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        print(f"  n={n}: {dt * 1000:.1f} ms, peak {peak / 1e6:.1f} MB, fires={out[NVG].notna().sum()}")


if __name__ == "__main__":
    section_a_entropy_divisor()
    section_b_gate_a_oracle_and_fixtures()
    section_c_causality_and_reach()
    section_d_scale_free()
    section_e_reachability_and_nan_rules()
    section_f_rho_against_named_comparators()
    section_g_cost()
