# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/ShockvrMeasured.md.

    python docs/measure_shockvr.py

Run from the repo root. Uses tests/test_shockvr.py's synthetic walk
generator; the real-data reachability count and the Gate E attribution
number come from the launcher's Gate E run, not from this script.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_shockvr as T  # noqa: E402

from pandas_ta.volatility.rd_range_contraction import rd_range_contraction  # noqa: E402

shockvr = T.shockvr


def gate_a():
    print("== Gate A: hand-derived fixture (length=2, lag=1) ==")
    high = pd.Series([11.0] * 5 + [21.0] * 3)
    low = pd.Series([9.0] * 5 + [9.0] * 3)
    close = pd.Series([10.0] * 5 + [20.0] * 3)
    out = shockvr(high, low, close, length=2, lag=1)
    print(f"  bar6 = {out.iloc[6]!r} (expected 12.0/7.0 = {12.0 / 7.0!r})")

    print("== Gate A: independent-loop cross-check (n=300, seed=7, length=20, lag=10) ==")
    h, l, c = T._walk(n=300, seed=7)
    out = shockvr(h, l, c, length=20, lag=10)
    ref = T._oracle(h, l, c, 20, 10)
    m = ~np.isnan(ref)
    diffs = np.abs(out.values[m] - ref[m])
    print(f"  {int(m.sum())} defined bars, NaN masks equal "
          f"{(np.isnan(ref) == out.isna().values).all()}, max |diff| {diffs.max():.3e}")


def reachability():
    print("== Gate C: reachability on a 1,200-bar synthetic walk (seed 4) ==")
    h, l, c = T._walk(seed=4)
    out = shockvr(h, l, c)
    fired = out.dropna()
    print(f"  fires {len(fired)} of {len(out)} (warm-up {len(out) - len(fired)}); "
          f"min {fired.min():.6f}, max {fired.max():.6f}, "
          f"distinct values {fired.nunique()}")

    print("== Gate C: reachability across 10 independent 1,200-bar seeds ==")
    for seed in range(10):
        h, l, c = T._walk(n=1200, seed=seed + 100)
        out = shockvr(h, l, c)
        fired = out.dropna()
        print(f"  seed {seed + 100}: fires {len(fired)}, "
              f"min {fired.min():.6f}, max {fired.max():.6f}, "
              f"distinct {fired.nunique()}")


def scale_tolerance():
    print("== Gate D: price-scale invariance (x8/x64 bit-identical, x10/x3.7 tolerance) ==")
    h, l, c = T._walk(seed=4)
    base = shockvr(h, l, c)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = shockvr(h * k, l * k, c * k)
        m = base.notna()
        exact_mismatches = int((base[m] != scaled[m]).sum())
        diff = (base[m] - scaled[m]).abs()
        rel = diff / base[m].abs().clip(lower=1e-12)
        print(f"  x{k}: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
              f"exact mismatches on {int(m.sum())} co-finite cells: {exact_mismatches}; "
              f"max abs diff {diff.max():.3e}, max rel diff {rel.max():.3e}")


def causality_sweep():
    print("== Gate B: future-splice sweep, 1,200-bar walks (seeds 1 vs 2) ==")
    mod = T._load_mutant()
    ah, al, ac = T._walk(1200, seed=1)
    bh, bl, bc = T._walk(1200, seed=2)
    real_leaks = T._leaks(shockvr, ah, al, ac, bh, bl, bc)
    mutant_leaks = T._leaks(mod.shockvr, ah, al, ac, bh, bl, bc)
    print(f"  swept {len(T.OFFSETS)} J values: real module leaked at {real_leaks}, "
          f"mutant leaked at {mutant_leaks}")


def correlation_vs_rd_range_contraction():
    print("== Spearman rho vs RD_RANGE_CONTRACTION_5_10_50, synthetic (seed=4, n=1200) ==")
    h, l, c = T._walk(seed=4)
    shock = shockvr(h, l, c)
    rdrc = rd_range_contraction(h, l)
    both = pd.concat([shock, rdrc], axis=1).dropna()
    rho = both.iloc[:, 0].corr(both.iloc[:, 1], method="spearman")
    print(f"  n={len(both)} co-defined bars, Spearman rho = {rho!r}")
    print("  NOTE: synthetic data, not the private BIST engine -- a real-data Gate E "
          "attribution number is owed to the launcher's run; see docs/ShockvrMeasured.md.")


def module_sha1():
    import importlib.util
    spec = importlib.util.spec_from_file_location("gate_e_ledger", "docs/gate_e_ledger.py")
    gl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gl)
    path = gl.module_path("pandas_ta.volatility.shockvr")
    print(f"== module_sha1 (LF-normalised, for docs/gate_e_ledger.csv) == {gl.lf_sha1(path)}")


if __name__ == "__main__":
    gate_a()
    reachability()
    scale_tolerance()
    causality_sweep()
    correlation_vs_rd_range_contraction()
    module_sha1()
    print("python", sys.version.split()[0], "pandas", pd.__version__, "numpy", np.__version__)
