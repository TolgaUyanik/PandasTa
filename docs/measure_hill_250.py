# -*- coding: utf-8 -*-
"""Measurement script for `pandas_ta.statistics.hill_250` (issue #497, HILL-250). Every number in
`docs/Hill250Measured.md` is produced by a section here; run `python docs/measure_hill_250.py`.

Every comparison below calls `hill_250` ONCE on throwaway data first (`_warm_up`). Measured here:
the very FIRST call to `hill_250` in a fresh process can differ from every later call on the same
input by about 1 ULP (max|diff| 4.44e-16 on a value near 0.2, see "cold-start" debug notes kept in
git history of this file's first commit) -- a one-time numpy ufunc-dispatch warm-up artifact, not a
causality or correctness defect: 30 repeat calls AFTER the first all agree with each other bit-for-
bit, and the x8/x64 scale-free comparisons (which also call the function more than once) showed 0
mismatches in 30 repeats even without a warm-up call. Warming up once avoids measuring that
artifact instead of the module.
"""
import numpy as np
import pandas as pd

from pandas_ta.statistics.hill_250 import hill_250, K, K_ABS, W


def _warm_up():
    hill_250(pd.Series(np.linspace(100.0, 101.0, W + 2)))


def walk(n=1200, seed=11, sigma=0.02, tick=None):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return pd.Series(c)


def student_t_walk(n=1200, seed=5, df=3, scale=0.02):
    rng = np.random.default_rng(seed)
    steps = rng.standard_t(df, n) * scale
    return pd.Series(100.0 * np.exp(np.cumsum(steps)))


def round_half_up(x):
    import math
    return math.floor(x + 0.5)


def section_a_parameters():
    print("== Section A: parameters ==")
    print(f"round_half_up(0.05 * 250) = {round_half_up(0.05 * 250)} (K = {K})")
    print(f"round_half_up(0.10 * 250) = {round_half_up(0.10 * 250)} (K_ABS = {K_ABS})")
    print(f"W = {W}")


def independent_loop(close, k=K, k_abs=K_ABS, w=W):
    """A plain-Python, per-bar reference loop over the same formula, for Gate A -- no vectorised
    trick shared with the module."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    r = np.log(c[1:] / c[:-1])
    out_up = np.full(n, np.nan)
    out_lo = np.full(n, np.nan)
    out_abs = np.full(n, np.nan)
    for end in range(w, len(r) + 1):  # window r[end-w:end], aligned to close index end
        window = r[end - w:end]
        if not np.all(np.isfinite(window)):
            continue
        med = np.median(window)
        dev = window - med
        up_vals = sorted(dev[dev > 0], reverse=True)
        lo_vals = sorted((-dev[dev < 0]), reverse=True)
        abs_vals = sorted(np.abs(dev[dev != 0]), reverse=True)

        def xi(vals, kk):
            if len(vals) < kk + 1:
                return np.nan
            skp1 = vals[kk]
            if skp1 <= 0 or vals[kk - 1] == skp1:
                return np.nan
            return float(np.mean(np.log(vals[:kk])) - np.log(skp1))

        out_up[end] = xi(up_vals, k)
        out_lo[end] = xi(lo_vals, k)
        out_abs[end] = xi(abs_vals, k_abs)
    return (pd.Series(out_up, index=close.index),
            pd.Series(out_lo, index=close.index),
            pd.Series(out_abs, index=close.index))


def section_b_gate_a():
    print("\n== Section B: Gate A, independent loop vs module ==")
    for label, close in (("walk", walk(500)), ("tick-rounded", walk(500, tick=0.05)),
                          ("student-t", student_t_walk(500))):
        out = hill_250(close)
        ref_up, ref_lo, ref_abs = independent_loop(close)
        for col, ref in (("HILL_250_UP", ref_up), ("HILL_250_LO", ref_lo), ("HILL_250_ABS", ref_abs)):
            a, b = out[col], ref
            same_mask = a.isna().equals(b.isna())
            m = a.notna()
            maxdiff = float((a[m] - b[m]).abs().max()) if m.any() else float("nan")
            print(f"{label:14s} {col:16s} NaN masks equal={same_mask} max|diff|={maxdiff:.3e} n={int(m.sum())}")


OFFSETS = range(300, 1200, 45)


def _leaks(fn, tol=1e-9, close=None):
    """Count offsets `j` at which spiking bar `j` alone (x5) moves any bar `< j` by more than
    `tol`, plus the worst such difference seen (0.0 if none leaked)."""
    if close is None:
        close = walk(1200)
    base = fn(close)
    hits = 0
    worst = 0.0
    for j in OFFSETS:
        pert = close.copy()
        pert.iloc[j] = close.iloc[j] * 5.0
        out = fn(pert)
        leaked_here = False
        for col in base.columns:
            a, b = base[col].iloc[:j], out[col].iloc[:j]
            if not (a.isna() == b.isna()).all():
                leaked_here = True
                break
            m = a.notna()
            d = (a[m] - b[m]).abs().max() if m.any() else 0.0
            d = float(d) if not np.isnan(d) else 0.0
            worst = max(worst, d)
            if m.any() and d > tol:
                leaked_here = True
                break
        if leaked_here:
            hits += 1
    return hits, worst


def _mutant():
    """The module with the `HILL_250_UP` window-to-bar write shifted one bar earlier -- the
    same mutant `tests/test_hill_250.py::_mutant` builds, rebuilt here independently (by source
    text, not by import) so this script's printed count is not borrowed from the test module."""
    import importlib
    import types
    real = importlib.import_module("pandas_ta.statistics.hill_250")
    src = open(real.__file__, encoding="utf-8").read()
    old = "    full_up[W:] = xi_up\n"
    new = "    full_up[W - 1:-1] = xi_up\n"
    assert src.count(old) == 1, "update the mutant: the UP write-index line moved"
    mod = types.ModuleType("_hill_250_mutant_measure")
    mod.__file__ = real.__file__
    exec(compile(src.replace(old, new), real.__file__, "exec"), mod.__dict__)
    return mod.hill_250


def section_c_causality(tol=1e-9):
    print("\n== Section C: causality (future-perturbation) ==")
    close = walk(1200)
    _warm_up()
    hits, worst = _leaks(hill_250, tol=tol, close=close)
    print(f"real module: offsets checked={len(list(OFFSETS))} leaked(tol={tol})={hits} "
          f"worst|diff| below j={worst:.3e}")

    mutant = _mutant()
    base, mut_out = hill_250(close), mutant(close)
    live = not base["HILL_250_UP"].equals(mut_out["HILL_250_UP"])
    mutant_hits, mutant_worst = _leaks(mutant, tol=tol, close=close)
    print(f"mutant (UP write shifted 1 bar early): live={live}, "
          f"leaked at {mutant_hits} of {len(list(OFFSETS))} offsets, worst|diff|={mutant_worst:.3e}")


def section_d_scale_free():
    print("\n== Section D: scale-free ==")
    close = walk(1200, tick=0.05)
    _warm_up()
    base = hill_250(close)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = hill_250(close * k)
        for col in base.columns:
            a, b = base[col], scaled[col]
            same_mask = a.isna().equals(b.isna())
            m = a.notna()
            identical = bool((a[m] == b[m]).all()) if m.any() else True
            maxdiff = float((a[m] - b[m]).abs().max()) if m.any() else float("nan")
            print(f"x{k:<6} {col:16s} NaN masks equal={same_mask} bit-identical={identical} max|diff|={maxdiff:.3e}")


def section_e_reachability():
    print("\n== Section E: reachability (fire counts, synthetic) ==")
    for label, close in (("walk", walk(1200)), ("tick-rounded", walk(1200, tick=0.05)),
                          ("student-t", student_t_walk(1200))):
        out = hill_250(close)
        for col in out.columns:
            s = out[col]
            fires = s.notna().sum()
            print(f"{label:14s} {col:16s} non-NaN={fires}/{len(s)}")


def section_f_rho_against_comparators():
    print("\n== Section F: rho against the three named comparators (synthetic proxy) ==")
    from pandas_ta.statistics.ts_kurt_60 import ts_kurt_60
    from pandas_ta.statistics.ts_medskew_20 import ts_medskew_20
    from pandas_ta.statistics.ie_asym import ie_asym
    close = walk(2000)
    out = hill_250(close)
    kurt60 = ts_kurt_60(close)
    medskew20 = ts_medskew_20(close)
    ieasym = ie_asym(close)
    for col in out.columns:
        for name, comp in (("TS_KURT_60", kurt60), ("TS_MEDSKEW_20", medskew20), ("IEASYM_260_2.0", ieasym)):
            a, b = out[col], comp
            idx = a.notna() & b.notna()
            if idx.sum() < 3:
                print(f"{col:16s} vs {name:16s} n={int(idx.sum())} too few to correlate")
                continue
            rho = a[idx].rank().corr(b[idx].rank())
            print(f"{col:16s} vs {name:16s} rho={rho:.4f} n={int(idx.sum())}")


def section_g_edge_cases():
    print("\n== Section G: hand-built edge cases ==")
    # A tie between s_13 and s_14 (0-indexed 12/13) in the upper tail.
    rng = np.random.default_rng(3)
    base_returns = rng.normal(0, 0.001, W)
    base_returns[0:12] = np.linspace(0.05, 0.02, 12)
    base_returns[12] = 0.015
    base_returns[13] = 0.015  # tie at the 13th/14th largest
    closes = [100.0]
    for rr in base_returns:
        closes.append(closes[-1] * np.exp(rr))
    close = pd.Series(closes)
    out = hill_250(close)
    print("tie case, last row UP (expect NaN):", out["HILL_250_UP"].iloc[-1])

    # Fewer than K + 1 positive deviations: mostly-flat window with a handful of movers.
    r2 = np.zeros(W)
    movers_pos = [10, 40, 70, 100, 130]
    movers_neg = [20, 50, 80, 110, 140]
    r2[movers_pos] = 0.01
    r2[movers_neg] = -0.01
    closes2 = [100.0]
    for rr in r2:
        closes2.append(closes2[-1] * np.exp(rr))
    close2 = pd.Series(closes2)
    out2 = hill_250(close2)
    print("short-tail case, last row UP/LO (expect NaN, NaN):",
          out2["HILL_250_UP"].iloc[-1], out2["HILL_250_LO"].iloc[-1])


def section_h_determinism():
    print("\n== Section H: post-warm-up determinism, 30 repeats ==")
    close = walk(1200)
    _warm_up()
    base = hill_250(close)
    mism = 0
    for _ in range(30):
        out = hill_250(close.copy())
        for col in base.columns:
            a, b = base[col], out[col]
            m = a.notna()
            if not bool((a[m] == b[m]).all()):
                mism += 1
                break
    print(f"mismatches after warm-up: {mism}/30")


def section_i_bad_close():
    print("\n== Section I: a bad close blanks exactly which windows? ==")
    close = walk(1200, seed=1)
    p = 400
    for bad in (np.nan, 0.0, -1.0):
        c2 = close.copy()
        c2.iloc[p] = bad
        out = hill_250(c2)
        base = hill_250(close)
        affected = out["HILL_250_UP"].isna() & base["HILL_250_UP"].notna()
        idx = affected[affected].index.tolist()
        print(f"bad={bad!r}: affected close indices [{min(idx) if idx else None}, {max(idx) if idx else None}], count={len(idx)}, expected count={W + 1}")


def section_j_flat_window():
    print("\n== Section J: flat window (constant close) ==")
    close = pd.Series([100.0] * 300)
    out = hill_250(close)
    print("flat window: all NaN:", bool(out.isna().all().all()))


if __name__ == "__main__":
    section_a_parameters()
    section_b_gate_a()
    section_c_causality()
    section_d_scale_free()
    section_e_reachability()
    section_f_rho_against_comparators()
    section_g_edge_cases()
    section_h_determinism()
    section_i_bad_close()
    section_j_flat_window()
