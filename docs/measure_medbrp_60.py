# -*- coding: utf-8 -*-
"""Measurement script for `pandas_ta.statistics.medbrp_60` (issue #500, MEDBRP-60). Every number
in `docs/MedBrp60Measured.md` is produced by a section here; run
`python docs/measure_medbrp_60.py`.
"""
import math

import numpy as np
import pandas as pd

from pandas_ta.statistics.medbrp_60 import F, N, medbrp_60


def walk(n=600, seed=11, sigma=0.02, tick=None):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return pd.Series(c)


def student_t_walk(n=600, seed=5, df=3, scale=0.02):
    rng = np.random.default_rng(seed)
    steps = rng.standard_t(df, n) * scale
    return pd.Series(100.0 * np.exp(np.cumsum(steps)))


def independent_loop(close, n=N, f=F):
    """A plain-Python, per-bar, per-window reference loop straight from the issue's own
    formula -- no numpy median/max/min, no vectorised comparisons, no module code."""
    c = close.to_numpy(dtype=float)
    out = np.full(len(c), np.nan)
    for end in range(n - 1, len(c)):
        window = c[end - n + 1:end + 1]
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        xs = [math.log(v) for v in window]
        xs_sorted = sorted(xs)
        mid = n // 2
        m = xs_sorted[mid] if n % 2 else (xs_sorted[mid - 1] + xs_sorted[mid]) / 2.0
        h = f * (max(xs) - min(xs))
        if h <= 0.0:
            continue
        cnt = sum(1 for v in xs if abs(v - m) < h)
        out[end] = cnt / n
    return pd.Series(out, index=close.index)


def section_a_parameters():
    print("== Section A: parameters ==")
    print(f"N = {N}, F = {F}")


def section_b_gate_a():
    print("\n== Section B: Gate A, independent loop vs module ==")
    for label, close in (("walk", walk(500)), ("tick-rounded", walk(500, tick=0.05)),
                          ("student-t", student_t_walk(500))):
        out = medbrp_60(close)
        ref = independent_loop(close)
        same_mask = out.isna().equals(ref.isna())
        m = out.notna()
        maxdiff = float((out[m] - ref[m]).abs().max()) if m.any() else float("nan")
        print(f"{label:14s} NaN masks equal={same_mask} max|diff|={maxdiff:.3e} n={int(m.sum())}")


OFFSETS = range(150, 600, 35)


def _leaks(fn, tol=1e-9, close=None):
    if close is None:
        close = walk(600)
    base = fn(close)
    hits = 0
    worst = 0.0
    for j in OFFSETS:
        pert = close.copy()
        pert.iloc[j] = close.iloc[j] * 5.0
        out = fn(pert)
        a, b = base.iloc[:j], out.iloc[:j]
        leaked_here = not (a.isna() == b.isna()).all()
        m = a.notna()
        d = float((a[m] - b[m]).abs().max()) if m.any() else 0.0
        d = d if not np.isnan(d) else 0.0
        worst = max(worst, d)
        if m.any() and d > tol:
            leaked_here = True
        if leaked_here:
            hits += 1
    return hits, worst


def _mutant():
    """The module with the write index moved one bar earlier -- a real non-causal
    implementation (window ending at close index T lands on close index T - 1 instead of T)."""
    import importlib
    import types
    real = importlib.import_module("pandas_ta.statistics.medbrp_60")
    src = open(real.__file__, encoding="utf-8").read()
    old = "        full[N - 1:] = np.where(valid, count / N, np.nan)\n"
    new = "        full[N - 2:-1] = np.where(valid, count / N, np.nan)\n"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_medbrp_60_mutant_measure")
    mod.__file__ = real.__file__
    exec(compile(src.replace(old, new), real.__file__, "exec"), mod.__dict__)
    return mod.medbrp_60


def section_c_causality(tol=1e-9):
    print("\n== Section C: causality (future-perturbation) ==")
    close = walk(600)
    hits, worst = _leaks(medbrp_60, tol=tol, close=close)
    print(f"real module: offsets checked={len(list(OFFSETS))} leaked(tol={tol})={hits} "
          f"worst|diff| below j={worst:.3e}")

    mutant = _mutant()
    base, mut_out = medbrp_60(close), mutant(close)
    live = not base.equals(mut_out)
    mutant_hits, mutant_worst = _leaks(mutant, tol=tol, close=close)
    print(f"mutant (write shifted 1 bar early): live={live}, "
          f"leaked at {mutant_hits} of {len(list(OFFSETS))} offsets, worst|diff|={mutant_worst:.3e}")


def section_d_scale_free():
    print("\n== Section D: scale-free ==")
    close = walk(600, tick=0.05)
    base = medbrp_60(close)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = medbrp_60(close * k)
        a, b = base, scaled
        same_mask = a.isna().equals(b.isna())
        m = a.notna()
        identical = bool((a[m] == b[m]).all()) if m.any() else True
        maxdiff = float((a[m] - b[m]).abs().max()) if m.any() else float("nan")
        print(f"x{k:<6} NaN masks equal={same_mask} bit-identical={identical} max|diff|={maxdiff:.3e}")


def section_e_reachability():
    print("\n== Section E: reachability (fire counts, synthetic) ==")
    for label, close in (("walk", walk(600)), ("tick-rounded", walk(600, tick=0.05)),
                          ("student-t", student_t_walk(600))):
        out = medbrp_60(close)
        fires = out.notna().sum()
        print(f"{label:14s} non-NaN={fires}/{len(out)}")


def section_f_rho_against_comparators():
    print("\n== Section F: rho against the three named comparators (synthetic proxy) ==")
    from pandas_ta.volatility.nm_price_density_10 import nm_price_density_10
    from pandas_ta.statistics.c22_mode_10 import c22_mode_10
    from pandas_ta.volatility.ttr_snr_20 import ttr_snr_20
    close = walk(2000)
    # synthetic proxy only -- real Gate E is the launcher's; a non-degenerate band keeps
    # NM_PRICE_DENSITY_10's range numerator away from zero (a flat high=low=close band makes it
    # identically 0, and Spearman against a constant is undefined).
    high = close * 1.002
    low = close * 0.998
    out = medbrp_60(close)
    density = nm_price_density_10(high, low)
    mode10 = c22_mode_10(close)
    snr = ttr_snr_20(high, low, close)
    for name, comp in (("NM_PRICE_DENSITY_10", density), ("C22MODE10_100", mode10),
                        ("TTR_SNR_20", snr)):
        idx = out.notna() & comp.notna()
        if idx.sum() < 3:
            print(f"MEDBRP_60 vs {name:20s} n={int(idx.sum())} too few to correlate")
            continue
        rho = out[idx].rank().corr(comp[idx].rank())
        print(f"MEDBRP_60 vs {name:20s} rho={rho:.4f} n={int(idx.sum())}")


def section_g_edge_cases():
    print("\n== Section G: hand-built edge cases ==")
    # Straight-line ladder: x = 0..59 exactly -> median 29.5, h = 5.9, integers strictly within
    # 5.9 of 29.5 are 24..35 -> 12 of 60 -> exactly 0.2.
    close = pd.Series(np.exp(np.arange(float(N))))
    out = medbrp_60(close)
    print("straight-line ladder, last row (expect 0.2 exactly):", out.iloc[-1])

    # Flat window: every close identical -> h = 0 -> NaN everywhere.
    flat = pd.Series([100.0] * 120)
    out2 = medbrp_60(flat)
    print("flat window: all NaN:", bool(out2.isna().all()))


def section_h_bad_close():
    print("\n== Section H: a bad close blanks exactly which windows? ==")
    close = walk(400, seed=1)
    p = 150
    for bad in (np.nan, 0.0, -1.0):
        c2 = close.copy()
        c2.iloc[p] = bad
        out = medbrp_60(c2)
        base = medbrp_60(close)
        affected = out.isna() & base.notna()
        idx = affected[affected].index.tolist()
        print(f"bad={bad!r}: affected close indices "
              f"[{min(idx) if idx else None}, {max(idx) if idx else None}], count={len(idx)}, "
              f"expected count={N}")


if __name__ == "__main__":
    section_a_parameters()
    section_b_gate_a()
    section_c_causality()
    section_d_scale_free()
    section_e_reachability()
    section_f_rho_against_comparators()
    section_g_edge_cases()
    section_h_bad_close()
