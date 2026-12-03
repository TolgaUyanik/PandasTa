# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/BasedepthMeasured.md.

    python docs/measure_basedepth.py

Run from the repo root. Uses tests/test_basedepth.py's synthetic generators;
no real-data cache is available in this worktree, so Gate C here is
synthetic-only -- the receipt session adds the Gate E run's real-data
reachability count.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_basedepth as T  # noqa: E402

basedepth = T.basedepth


def gate_a():
    print("== Gate A: independent double loop (max over i<=j of 1-low_j/high_i), 150 bars ==")
    high, low = T._walk(150, seed=7)
    ref = T._oracle(high, low, 35)
    out = basedepth(high, low, length=35)
    nan_match = (np.isnan(ref) == out.isna().values).all()
    m = ~np.isnan(ref)
    max_diff = np.nanmax(np.abs(out.values[m] - ref[m]))
    print(f"  {int(m.sum())} compared bars; NaN masks match: {nan_match}; max|diff| = {max_diff:.3e}")

    print("== Gate A: hand-derived fixture (length=4) ==")
    high2 = pd.Series([10.0, 20.0, 12.0, 11.0])
    low2 = pd.Series([9.0, 19.0, 6.0, 11.0])
    out2 = basedepth(high2, low2, length=4)
    print(f"  bar3 = {out2.iloc[3]:.6f} (expect 0.700000)")

    print("== Gate A: peak and low on the same bar ==")
    high3 = pd.Series([10.0, 10.0, 20.0, 10.0])
    low3 = pd.Series([9.0, 9.0, 2.0, 9.0])
    out3 = basedepth(high3, low3, length=4)
    print(f"  bar3 = {out3.iloc[3]:.6f} (expect 0.900000)")


def reachability():
    print("== Gate C: reachability on a 600-bar synthetic frame (seed 4) ==")
    high, low = T._walk(600, seed=4)
    out = basedepth(high, low, length=35)
    fired = out.dropna()
    print(f"  fires {len(fired)} of {len(high)} (warm-up {len(high) - len(fired)}); "
          f"distinct values {fired.nunique()}; range [{fired.min():.6f}, {fired.max():.6f}]")

    print("== Gate C: reachability across 10 independent 600-bar seeds ==")
    for seed in range(10):
        high, low = T._walk(600, seed=seed + 100)
        out = basedepth(high, low, length=35)
        fired = out.dropna()
        print(f"  seed {seed + 100}: {len(fired)} non-NaN of {len(high)}, "
              f"{fired.nunique()} distinct values, range [{fired.min():.6f}, {fired.max():.6f}]")


def scale_tolerance():
    print("== Gate D: price-scale invariance of high/low together (x8/x64/x10/x3.7) ==")
    high, low = T._walk(600, seed=4)
    base = basedepth(high, low, length=35)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = basedepth(high * k, low * k, length=35)
        m = base.notna()
        diff = (base[m] - scaled[m]).abs()
        rel = (diff / base[m].abs().replace(0, np.nan))
        print(f"  x{k}: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
              f"exact mismatches {int((base[m].to_numpy() != scaled[m].to_numpy()).sum())} of {int(m.sum())}; "
              f"max|diff| {diff.max():.3e}; max relative diff {rel.max():.3e}")

    print("== Gate D: 0 < fires < n and non-constant ==")
    fired = base.dropna()
    print(f"  fires {len(fired)} of {len(high)}; distinct values {fired.nunique()}; "
          f"min {fired.min():.6f}; max {fired.max():.6f}")


def causality_sweep():
    print("== Gate B: future-splice sweep (extreme single-bar perturbation) ==")
    high, low = T._walk(600, seed=1)
    real_leaks = T._leaks(lambda h, l: basedepth(h, l, length=35), high, low)
    mod = T._load_mutant()
    mut = lambda h, l: mod.basedepth(h, l, length=35)  # noqa: E731
    mutant_leaks = T._leaks(mut, high, low)
    print(f"  real module leaked at {real_leaks} of {len(T.OFFSETS)}; "
          f"mutant leaked at {mutant_leaks} of {len(T.OFFSETS)}")


def _walk_with_close(n=1200, seed=4, start=100.0, sigma=0.015):
    """Same generator as tests/test_basedepth.py's `_walk`, but also returns
    the underlying `close` (needed for RD_DIP_DEPTH_10_25, which reads
    close) -- used only by the non-redundancy sanity check below, not by
    any pinned Gate A/B/C/D number above."""
    rng = np.random.default_rng(seed)
    close = start * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    spread = close * np.abs(rng.normal(0.0, 0.008, n))
    high = close + spread * rng.uniform(0.2, 1.0, n)
    low = close - spread * rng.uniform(0.2, 1.0, n)
    return pd.Series(high), pd.Series(low), pd.Series(close)


def non_redundancy_sanity_check():
    print("== Non-redundancy sanity check (NOT Gate E, synthetic only): "
          "Spearman rho vs RD_DIP_DEPTH_10_25_10_25, seed=4, n=1200 ==")
    from pandas_ta.momentum.rd_dip_depth_10_25 import rd_dip_depth_10_25
    high, low, close = _walk_with_close(1200, seed=4)
    a = basedepth(high, low, length=35)
    b = rd_dip_depth_10_25(high, low, close)
    both = pd.concat([a, b], axis=1).dropna()
    rho = both.iloc[:, 0].corr(both.iloc[:, 1], method="spearman")
    print(f"  n={len(both)} co-defined bars, Spearman rho = {rho!r}")
    print("  NOTE: synthetic data, not the private BIST engine -- this is a sanity figure, "
          "NOT Gate E and not a substitute for it; the real Gate E run above is what decides "
          "SHIP/DISCLOSE/STRUCK.")


def module_sha1():
    import importlib.util
    spec = importlib.util.spec_from_file_location("gate_e_ledger", "docs/gate_e_ledger.py")
    gl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gl)
    path = gl.module_path("pandas_ta.performance.basedepth")
    print(f"== module_sha1 (LF-normalised, for docs/gate_e_ledger.csv) == {gl.lf_sha1(path)}")


if __name__ == "__main__":
    gate_a()
    reachability()
    scale_tolerance()
    causality_sweep()
    non_redundancy_sanity_check()
    module_sha1()
    print("python", sys.version.split()[0], "pandas", pd.__version__, "numpy", np.__version__)
