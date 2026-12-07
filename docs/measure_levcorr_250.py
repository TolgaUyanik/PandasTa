# -*- coding: utf-8 -*-
"""Measurement script for `pandas_ta.statistics.levcorr_250` (issue #499, LEVCORR-250). Every
number in `docs/Levcorr250Measured.md` is produced by a section here; run
`python docs/measure_levcorr_250.py`.
"""
import numpy as np
import pandas as pd

from pandas_ta.statistics.levcorr_250 import levcorr_250, TAUS, W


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


def independent_loop(close, w=W, taus=TAUS):
    """A plain-Python, per-bar, per-lag reference loop straight from the issue's own formula --
    no cumulative sums, no module code."""
    c = close.to_numpy(dtype=float)
    r = np.log(c[1:] / c[:-1])
    nr = len(r)
    out = np.full(len(c), np.nan)
    for end in range(w, nr + 1):  # window r[end-w:end], aligned to close index end
        window = r[end - w:end]
        if not np.all(np.isfinite(window)):
            continue
        ls = []
        for tau in taus:
            x = window[:w - tau]
            y = window[tau:] ** 2
            if x.std() == 0.0 or y.std() == 0.0:
                ls.append(np.nan)
            else:
                ls.append(float(np.corrcoef(x, y)[0, 1]))
        ls = np.array(ls)
        out[end] = ls.mean() if not np.isnan(ls).any() else np.nan
    return pd.Series(out, index=close.index)


def section_a_parameters():
    print("== Section A: parameters ==")
    print(f"W = {W}, TAUS = {TAUS}")


def section_b_gate_a():
    print("\n== Section B: Gate A, independent loop vs module ==")
    for label, close in (("walk", walk(500)), ("tick-rounded", walk(500, tick=0.05)),
                          ("student-t", student_t_walk(500))):
        out = levcorr_250(close)
        ref = independent_loop(close)
        same_mask = out.isna().equals(ref.isna())
        m = out.notna()
        maxdiff = float((out[m] - ref[m]).abs().max()) if m.any() else float("nan")
        print(f"{label:14s} NaN masks equal={same_mask} max|diff|={maxdiff:.3e} n={int(m.sum())}")


OFFSETS = range(300, 1200, 45)


def _leaks(fn, tol=1e-9, close=None):
    if close is None:
        close = walk(1200)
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
    """The module with the write index moved one bar earlier -- a real non-causal implementation
    (window j's result lands on close index j + W - 1 instead of j + W)."""
    import importlib
    import types
    real = importlib.import_module("pandas_ta.statistics.levcorr_250")
    src = open(real.__file__, encoding="utf-8").read()
    old = "        full[W:] = l_taus.mean(axis=0)\n"
    new = "        full[W - 1:-1] = l_taus.mean(axis=0)\n"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_levcorr_250_mutant_measure")
    mod.__file__ = real.__file__
    exec(compile(src.replace(old, new), real.__file__, "exec"), mod.__dict__)
    return mod.levcorr_250


def section_c_causality(tol=1e-9):
    print("\n== Section C: causality (future-perturbation) ==")
    close = walk(1200)
    hits, worst = _leaks(levcorr_250, tol=tol, close=close)
    print(f"real module: offsets checked={len(list(OFFSETS))} leaked(tol={tol})={hits} "
          f"worst|diff| below j={worst:.3e}")

    mutant = _mutant()
    base, mut_out = levcorr_250(close), mutant(close)
    live = not base.equals(mut_out)
    mutant_hits, mutant_worst = _leaks(mutant, tol=tol, close=close)
    print(f"mutant (write shifted 1 bar early): live={live}, "
          f"leaked at {mutant_hits} of {len(list(OFFSETS))} offsets, worst|diff|={mutant_worst:.3e}")


def section_d_scale_free():
    print("\n== Section D: scale-free ==")
    close = walk(1200, tick=0.05)
    base = levcorr_250(close)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = levcorr_250(close * k)
        a, b = base, scaled
        same_mask = a.isna().equals(b.isna())
        m = a.notna()
        identical = bool((a[m] == b[m]).all()) if m.any() else True
        maxdiff = float((a[m] - b[m]).abs().max()) if m.any() else float("nan")
        print(f"x{k:<6} NaN masks equal={same_mask} bit-identical={identical} max|diff|={maxdiff:.3e}")


def section_e_reachability():
    print("\n== Section E: reachability (fire counts, synthetic) ==")
    for label, close in (("walk", walk(1200)), ("tick-rounded", walk(1200, tick=0.05)),
                          ("student-t", student_t_walk(1200))):
        out = levcorr_250(close)
        fires = out.notna().sum()
        print(f"{label:14s} non-NaN={fires}/{len(out)}")


def section_f_rho_against_comparators():
    print("\n== Section F: rho against the three named comparators (synthetic proxy) ==")
    from pandas_ta.statistics.osap_retskew_21 import osap_retskew_21
    from pandas_ta.statistics.ie_asym import ie_asym
    from pandas_ta.statistics.ts_medskew_20 import ts_medskew_20
    close = walk(2000)
    out = levcorr_250(close)
    retskew = osap_retskew_21(close)
    ieasym = ie_asym(close)
    medskew = ts_medskew_20(close)
    for name, comp in (("OSAP_RETSKEW_21", retskew), ("IEASYM_260_2.0", ieasym),
                        ("TS_MEDSKEW_20", medskew)):
        idx = out.notna() & comp.notna()
        if idx.sum() < 3:
            print(f"LEVCORR_250 vs {name:16s} n={int(idx.sum())} too few to correlate")
            continue
        rho = out[idx].rank().corr(comp[idx].rank())
        print(f"LEVCORR_250 vs {name:16s} rho={rho:.4f} n={int(idx.sum())}")


def section_g_edge_cases():
    print("\n== Section G: hand-built edge cases ==")
    # Every return in the window is identical -> sd(r_t) == 0 for every tau -> whole bar NaN.
    close = pd.Series(100.0 * (1.02 ** np.arange(W + 1)))
    out = levcorr_250(close)
    print("constant-return window, last row (expect NaN):", out.iloc[-1])

    # One lag (tau) has zero sd on the squared side only, others don't: whole bar still NaN.
    rng = np.random.default_rng(7)
    r = rng.normal(0, 0.01, W)
    r[1::2] = 0.0  # r[t+1]^2 constant at 0 for every even t -> tau=1 lower side sd may be 0 somewhere
    closes = [100.0]
    for rr in r:
        closes.append(closes[-1] * np.exp(rr))
    close2 = pd.Series(closes)
    out2 = levcorr_250(close2)
    print("alternating-zero-return window, last row:", out2.iloc[-1])


def section_h_bad_close():
    print("\n== Section H: a bad close blanks exactly which windows? ==")
    close = walk(1200, seed=1)
    p = 400
    for bad in (np.nan, 0.0, -1.0):
        c2 = close.copy()
        c2.iloc[p] = bad
        out = levcorr_250(c2)
        base = levcorr_250(close)
        affected = out.isna() & base.notna()
        idx = affected[affected].index.tolist()
        print(f"bad={bad!r}: affected close indices "
              f"[{min(idx) if idx else None}, {max(idx) if idx else None}], count={len(idx)}, "
              f"expected count={W + 1}")


def section_i_flat_window():
    print("\n== Section I: flat window (constant close) ==")
    close = pd.Series([100.0] * 300)
    out = levcorr_250(close)
    print("flat window: all NaN:", bool(out.isna().all()))


if __name__ == "__main__":
    section_a_parameters()
    section_b_gate_a()
    section_c_causality()
    section_d_scale_free()
    section_e_reachability()
    section_f_rho_against_comparators()
    section_g_edge_cases()
    section_h_bad_close()
    section_i_flat_window()
