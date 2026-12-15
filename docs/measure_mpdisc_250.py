# -*- coding: utf-8 -*-
"""Measurement script for `pandas_ta.statistics.mpdisc_250` (issue #501, MPDISC-250). Every number
in `docs/MpDisc250Measured.md` is produced by a section here; run
`python docs/measure_mpdisc_250.py`.
"""
import math

import numpy as np
import pandas as pd

from pandas_ta.statistics.mpdisc_250 import FLAT_EPS, M, N_CAND, W, mpdisc_250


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


def independent_loop(close, w=W, m=M, eps=FLAT_EPS):
    """A plain-Python, per-bar, per-candidate reference loop straight from the issue's own
    formula -- no `sliding_window_view`, no `einsum`, no module code."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    n_cand = w - 2 * m + 1
    out = np.full(n, np.nan)
    for t in range(w - 1, n):
        window = c[t - w + 1:t + 1]
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        xw = [math.log(v) for v in window]
        mean_w = sum(xw) / w
        sd_w = math.sqrt(sum((v - mean_w) ** 2 for v in xw) / w)
        thresh = eps * sd_w

        q = xw[w - m:]
        q_mean = sum(q) / m
        q_sd = math.sqrt(sum((v - q_mean) ** 2 for v in q) / m)
        if not (q_sd > 0.0 and q_sd >= thresh):
            continue
        zq = [(v - q_mean) / q_sd for v in q]

        best = None
        for j in range(n_cand):
            s = xw[j:j + m]
            s_mean = sum(s) / m
            s_sd = math.sqrt(sum((v - s_mean) ** 2 for v in s) / m)
            if not (s_sd > 0.0 and s_sd >= thresh):
                continue
            zs = [(v - s_mean) / s_sd for v in s]
            r = sum(a * b for a, b in zip(zq, zs)) / m
            if best is None or r > best:
                best = r
        if best is not None:
            out[t] = best
    return pd.Series(out, index=close.index)


def section_a_parameters():
    print("== Section A: parameters ==")
    print(f"W = {W}, M = {M}, N_CAND = {N_CAND} (= W - 2*M + 1), FLAT_EPS = {FLAT_EPS}")


def section_b_gate_a():
    print("\n== Section B: Gate A, independent loop vs module ==")
    for label, close in (("walk", walk(500)), ("tick-rounded", walk(500, tick=0.05)),
                          ("student-t", student_t_walk(500))):
        out = mpdisc_250(close)
        ref = independent_loop(close)
        same_mask = out.isna().equals(ref.isna())
        m = out.notna()
        maxdiff = float((out[m] - ref[m]).abs().max()) if m.any() else float("nan")
        print(f"{label:14s} NaN masks equal={same_mask} max|diff|={maxdiff:.3e} n={int(m.sum())}")


OFFSETS = range(260, 700, 40)


def _leaks(fn, tol=1e-9, close=None):
    if close is None:
        close = walk(700)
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
    real = importlib.import_module("pandas_ta.statistics.mpdisc_250")
    src = open(real.__file__, encoding="utf-8").read()
    old = "        full[W - 1:] = np.where(valid_q & has_candidate, best, np.nan)\n"
    new = "        full[W - 2:-1] = np.where(valid_q & has_candidate, best, np.nan)\n"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_mpdisc_250_mutant_measure")
    mod.__file__ = real.__file__
    exec(compile(src.replace(old, new), real.__file__, "exec"), mod.__dict__)
    return mod.mpdisc_250


def section_c_causality(tol=1e-9):
    print("\n== Section C: causality (future-perturbation) ==")
    close = walk(700)
    hits, worst = _leaks(mpdisc_250, tol=tol, close=close)
    print(f"real module: offsets checked={len(list(OFFSETS))} leaked(tol={tol})={hits} "
          f"worst|diff| below j={worst:.3e}")

    mutant = _mutant()
    base, mut_out = mpdisc_250(close), mutant(close)
    live = not base.equals(mut_out)
    mutant_hits, mutant_worst = _leaks(mutant, tol=tol, close=close)
    print(f"mutant (write shifted 1 bar early): live={live}, "
          f"leaked at {mutant_hits} of {len(list(OFFSETS))} offsets, worst|diff|={mutant_worst:.3e}")


def section_d_scale_free():
    print("\n== Section D: scale-free ==")
    close = walk(600, tick=0.05)
    base = mpdisc_250(close)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = mpdisc_250(close * k)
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
        out = mpdisc_250(close)
        fires = out.notna().sum()
        print(f"{label:14s} non-NaN={fires}/{len(out)} "
              f"min={out.min():.4f} max={out.max():.4f} nunique={out.nunique()}")


def section_f_rho_against_rd_quadfit_resid_20():
    print("\n== Section F: rho against RD_QUADFIT_RESID_20 (synthetic proxy) ==")
    from pandas_ta.statistics.rd_quadfit_resid_20 import rd_quadfit_resid_20
    close = walk(2000)
    out = mpdisc_250(close)
    comp = rd_quadfit_resid_20(close)
    idx = out.notna() & comp.notna()
    rho = out[idx].rank().corr(comp[idx].rank())
    print(f"MPDISC_250_10 vs RD_QUADFIT_RESID_20 rho={rho:.4f} n={int(idx.sum())}")


def section_g_edge_cases():
    print("\n== Section G: hand-built edge cases ==")
    # Exact motif: an affine-transformed copy of the query pattern planted as the first
    # candidate -- z-normalisation cancels the affine transform exactly, so the best match
    # should come back correlation 1.0, not just "close to it".
    rng = np.random.default_rng(3)
    pattern = rng.normal(0.0, 1.0, M)
    body = rng.normal(0.0, 1.0, W - 2 * M)
    x = np.concatenate([2.0 * pattern + 1.0, body, 5.0 * pattern - 3.0])
    close = pd.Series(np.exp(x))
    out = mpdisc_250(close)
    print("exact-motif window, last row (expect 1.0 exactly):", out.iloc[-1])

    # Flat window: every close identical -> NaN everywhere. Also confirms, by recomputing the
    # module's own ratio-anchored arithmetic directly, that a fully flat window's STDEV comes
    # back EXACTLY 0 under `LN(close / the window's own first close)` -- no separate flatness
    # override is needed (see the module docstring).
    flat = pd.Series([100.0] * 300)
    out2 = mpdisc_250(flat)
    print("flat window: all NaN:", bool(out2.isna().all()))
    from numpy.lib.stride_tricks import sliding_window_view as _swv
    _raw = _swv(flat.to_numpy(dtype=float), W)
    _rel = np.log(_raw / _raw[:, :1])
    print(f"flat window: rel all exactly 0.0: {bool((_rel == 0.0).all())}, "
          f"STDEV via plain .std() (no ptp override): {_rel.std(axis=1).max():.3e}")

    # Flat query only: the window has real shape but the last M bars are flat -> NaN.
    body2 = rng.normal(0.0, 1.0, W - M)
    x2 = np.concatenate([body2, np.zeros(M)])
    close2 = pd.Series(np.exp(x2))
    out3 = mpdisc_250(close2)
    print("flat query only, last row (expect NaN):", out3.iloc[-1])


def section_h_bad_close():
    print("\n== Section H: a bad close blanks exactly which windows? ==")
    close = walk(700, seed=1)
    p = 300  # > W - 1, so the affected range does not overlap the warm-up NaN floor
    for bad in (np.nan, 0.0, -1.0):
        c2 = close.copy()
        c2.iloc[p] = bad
        out = mpdisc_250(c2)
        base = mpdisc_250(close)
        affected = out.isna() & base.notna()
        idx = affected[affected].index.tolist()
        print(f"bad={bad!r}: affected close indices "
              f"[{min(idx) if idx else None}, {max(idx) if idx else None}], count={len(idx)}, "
              f"expected count={W}")


if __name__ == "__main__":
    section_a_parameters()
    section_b_gate_a()
    section_c_causality()
    section_d_scale_free()
    section_e_reachability()
    section_f_rho_against_rd_quadfit_resid_20()
    section_g_edge_cases()
    section_h_bad_close()
