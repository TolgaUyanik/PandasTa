# -*- coding: utf-8 -*-
"""Measurements for ETA_60 (issue #495). Run: `python docs/measure_eta_60.py`.

Prints every number quoted in docs/Eta60Measured.md, in order, each labelled with the section it
feeds. No assertions: this is a measurement script, not a test.
"""
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pandas_ta.statistics.eta_60 import eta_60
from pandas_ta.statistics.ts_ac1_60 import ts_ac1_60
from pandas_ta.statistics.tf_autocorr_1e_60 import tf_autocorr_1e_60
from pandas_ta.statistics.lean_hurst_100 import lean_hurst_100
from pandas_ta.statistics.hjorthmob_60 import hjorthmob_60
from pandas_ta.volatility.ttr_snr_20 import ttr_snr_20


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


def section_a_bitwise_log_identity():
    print("\n--- A: is log(close) additively exact under a power-of-two rescale? ---")
    c = walk(600).to_numpy()
    x = np.log(c)
    for f in (8.0, 64.0):
        xf = np.log(c * f)
        d = xf - x
        print(f"  f={f}: delta range [{d.min():.17g}, {d.max():.17g}], "
              f"log(f)={np.log(f):.17g}, distinct deltas={len(set(d))}")
        v = np.var(x[:60], ddof=1)
        vf = np.var(xf[:60], ddof=1)
        print(f"    var(x[:60])={v!r} var(xf[:60])={vf!r} bit_equal={v == vf}")
        dx = np.diff(x[:60])
        dxf = np.diff(xf[:60])
        print(f"    diffs bit_equal={np.array_equal(dx, dxf)}")


def section_b_ratio_spelling_identity():
    print("\n--- B: is log(close_i/close_{i-1}) bit-identical under a power-of-two rescale? ---")
    c = walk(600).to_numpy()
    for f in (8.0, 64.0):
        g = np.log(c[1:] / c[:-1])
        gf = np.log((c[1:] * f) / (c[:-1] * f))
        print(f"  f={f}: bit_equal_on_all={np.array_equal(g, gf)}, "
              f"mismatches={np.sum(g != gf)} of {g.size}")


def section_c_gate_a_fixture():
    print("\n--- C: hand fixture (Gate A) ---")
    c = pd.Series([100.0, 101.0, 99.0, 103.0, 98.0])
    x = np.log(c.to_numpy())
    diffs = np.diff(x)
    numerator = np.sum(diffs ** 2) / (len(c) - 1)
    denominator = np.var(x, ddof=1)
    print(f"  x={x.tolist()}")
    print(f"  numerator (sum sq diffs / (N-1)) = {numerator!r}")
    print(f"  denominator (sample var, ddof=1) = {denominator!r}")
    print(f"  eta = {numerator / denominator!r}")
    got = eta_60(c, length=5)
    print(f"  module output (length=5): {got.iloc[-1]!r}")


def section_d_causality_and_reach():
    print("\n--- D: causality (future-perturbation sweep) ---")
    for label, s in (("walk", walk(600)), ("tick_rounded", tick_rounded(600)),
                      ("ar1_phi_0.5", ar1_log_returns(600, 0.5))):
        base = eta_60(s)
        worst = 0
        for cut in range(100, len(s) - 20, 25):
            pert = s.copy()
            pert.iloc[cut:] = pert.iloc[cut:] * 1.37
            moved = eta_60(pert)
            head_b, head_m = base.iloc[:cut], moved.iloc[:cut]
            diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
        print(f"  {label}: worst leak = {worst} bars")


def section_e_scale_free():
    print("\n--- E: scale-free (x8/x64 bit-identical?, x10/x3.7 tolerance) ---")
    for label, s in (("walk", walk(1500)), ("tick_rounded", tick_rounded(1500))):
        base = eta_60(s)
        for f in (8.0, 64.0):
            out = eta_60(s * f)
            bit_equal = base.dropna().equals(out.dropna())
            nan_match = base.isna().equals(out.isna())
            maxdiff = (out.dropna() - base.dropna()).abs().max() if not bit_equal else 0.0
            print(f"  {label} x{f}: nan_mask_match={nan_match} bit_equal={bit_equal} "
                  f"max|diff|={maxdiff!r}")
        for f in (10.0, 3.7):
            out = eta_60(s * f)
            nan_match = base.isna().equals(out.isna())
            maxdiff = (out.dropna() - base.dropna()).abs().max()
            print(f"  {label} x{f}: nan_mask_match={nan_match} max|diff|={maxdiff!r}")


def section_f_reachability_real_shape():
    print("\n--- F: reachability on synthetic frames (fires / n, not-all-equal) ---")
    for label, s in (("walk", walk(1500)), ("tick_rounded", tick_rounded(1500)),
                      ("ar1_phi_0.8", ar1_log_returns(1500, 0.8)),
                      ("ar1_phi_-0.8", ar1_log_returns(1500, -0.8))):
        out = eta_60(s)
        fires = out.notna().sum()
        print(f"  {label}: fires={fires} of {len(s)}, distinct={out.nunique()}, "
              f"min={out.min():.6f}, median={out.median():.6f}, max={out.max():.6f}")

    first_fired = eta_60(walk(600)).notna().idxmax()
    print(f"  first fired bar: {first_fired}")

    flat = pd.Series([100.0] * 120)
    out_flat = eta_60(flat)
    print(f"  flat window: fires={out_flat.notna().sum()} of {len(flat)} (expect 0)")

    bad = walk(600)
    out_clean = eta_60(bad)
    bad.iloc[300] = -5.0
    out_bad = eta_60(bad)
    print(f"  one negative close at bar 300: fires={out_bad.notna().sum()} "
          f"(clean would be {out_clean.notna().sum()})")


def section_g_mutant():
    print("\n--- G: mutant (one bar ahead) is caught ---")
    import inspect
    src = inspect.getsource(sys.modules["pandas_ta.statistics.eta_60"])
    marker = 'eta.name = f"ETA_{length}"'
    assert src.count(marker) == 1, "mutant marker not found; module changed"
    mutated = src.replace(marker, "eta = eta.shift(-1)\n    " + marker)
    ns = {"__name__": "eta_60_mutant"}
    exec(compile(mutated, "eta_60_mutant", "exec"), ns)
    mutant = ns["eta_60"]
    s = walk(600)
    base = eta_60(s)
    mut = mutant(s)
    diff = ~((base == mut) | (base.isna() & mut.isna()))
    print(f"  mutant disagrees on {diff.sum()} of {len(s)} bars (expect > 0)")


def section_h_rho_against_named_columns():
    print("\n--- H: Spearman rho against TTR_SNR_20, LEAN_HURST_100_20, TFAUTOCORR1E_60, TS_AC1_60,"
          " HJORTHMOB_60 ---")
    s = walk(3000)
    eta = eta_60(s)
    high = s * 1.002
    low = s * 0.998
    comparators = {
        "TTR_SNR_20": ttr_snr_20(high, low, s),
        "LEAN_HURST_100_20": lean_hurst_100(s),
        "TFAUTOCORR1E_60": tf_autocorr_1e_60(s),
        "TS_AC1_60": ts_ac1_60(s),
        "HJORTHMOB_60": hjorthmob_60(s),
    }
    for name, col in comparators.items():
        df = pd.concat([eta, col], axis=1).dropna()
        rho = df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman")
        print(f"  rho(ETA_60, {name}) = {rho!r} (n={len(df)})")


def section_i_cost():
    print("\n--- I: cost ---")
    n = 400_000
    s = walk(n)
    tracemalloc.start()
    t0 = time.perf_counter()
    out = eta_60(s)
    dt = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"  n={n}: {dt * 1000:.1f} ms, peak {peak / 1e6:.1f} MB, fires={out.notna().sum()}")


if __name__ == "__main__":
    section_a_bitwise_log_identity()
    section_b_ratio_spelling_identity()
    section_c_gate_a_fixture()
    section_d_causality_and_reach()
    section_e_scale_free()
    section_f_reachability_real_shape()
    section_g_mutant()
    section_h_rho_against_named_columns()
    section_i_cost()
