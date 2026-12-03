# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/ClmxMeasured.md.

    python docs/measure_clmx.py

Run from the repo root. Uses tests/test_clmx.py's synthetic generators; no
real-data cache is available in this worktree, so Gate C here is
synthetic-only -- the receipt session adds the Gate E run's real-data
reachability count.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_clmx as T  # noqa: E402

clmx = T.clmx


def gate_a():
    print("== Gate A: independent literal scan of the trailing window, 400 bars ==")
    close, volume = T._frame(400, seed=7)
    ref_up, ref_dn, ref_vol = T._oracle(close, volume, 120)
    out = clmx(close, volume, length=120)
    for col, ref in zip(T.COLS, (ref_up, ref_dn, ref_vol)):
        nan_match = (np.isnan(ref) == out[col].isna().values).all()
        m = ~np.isnan(ref)
        max_diff = np.nanmax(np.abs(out[col].values[m] - ref[m]))
        print(f"  {col}: {int(m.sum())} compared bars; NaN masks match: {nan_match}; "
              f"max|diff| = {max_diff:.3e}")

    print("== Gate A: hand-derived fixture (length=4) ==")
    close2 = pd.Series([100.0, 110.0, 90.0, 100.0, 130.0, 120.0])
    volume2 = pd.Series([1000.0, 2000.0, 1500.0, 3000.0, 500.0, 2500.0])
    out2 = clmx(close2, volume2, length=4)
    print(f"  CLMX_UP_4[5]  = {out2['CLMX_UP_4'].iloc[5]!r} (expect -0.25641025641025639)")
    print(f"  CLMX_DN_4[5]  = {out2['CLMX_DN_4'].iloc[5]!r} (expect 0.42307692307692313)")
    print(f"  CLMX_VOL_4[5] = {out2['CLMX_VOL_4'].iloc[5]!r} (expect 0.8333333333333334)")


def reachability():
    print("== Gate C: reachability on a 1200-bar synthetic frame (seed 4) ==")
    close, volume = T._frame(1200, seed=4)
    out = clmx(close, volume, length=120)
    for col in T.COLS:
        fired = out[col].dropna()
        print(f"  {col}: fires {len(fired)} of {len(close)} (warm-up {len(close) - len(fired)}); "
              f"distinct values {fired.nunique()}; range [{fired.min():.6f}, {fired.max():.6f}]")

    print("== Gate C: reachability across 10 independent 1200-bar seeds ==")
    for seed in range(10):
        close, volume = T._frame(1200, seed=seed + 100)
        out = clmx(close, volume, length=120)
        for col in T.COLS:
            fired = out[col].dropna()
            print(f"  seed {seed + 100} {col}: {len(fired)} non-NaN, {fired.nunique()} distinct, "
                  f"range [{fired.min():.6f}, {fired.max():.6f}]")


def scale_tolerance():
    print("== Gate D: price-scale invariance (CLMX_UP/CLMX_DN), x8/x64/x10/x3.7 ==")
    close, volume = T._frame(seed=4)
    base = clmx(close, volume, length=120)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = clmx(close * k, volume, length=120)
        for col in ("CLMX_UP_120", "CLMX_DN_120"):
            m = base[col].notna()
            diff = (base[col][m] - scaled[col][m]).abs()
            print(f"  x{k} {col}: NaN masks equal "
                  f"{(base[col].isna() == scaled[col].isna()).all()}; "
                  f"exact mismatches {int((base[col][m].to_numpy() != scaled[col][m].to_numpy()).sum())} "
                  f"of {int(m.sum())}; max|diff| {diff.max():.3e}")

    print("== Gate D: volume-scale invariance (CLMX_VOL), x8/x64/x10/x3.7 ==")
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = clmx(close, volume * k, length=120)
        col = "CLMX_VOL_120"
        m = base[col].notna()
        diff = (base[col][m] - scaled[col][m]).abs()
        print(f"  x{k} {col}: NaN masks equal "
              f"{(base[col].isna() == scaled[col].isna()).all()}; "
              f"exact mismatches {int((base[col][m].to_numpy() != scaled[col][m].to_numpy()).sum())} "
              f"of {int(m.sum())}; max|diff| {diff.max():.3e}")

    print("== Gate D: 0 < fires < n and non-constant, both signs seen ==")
    for col in T.COLS:
        fired = base[col].dropna()
        print(f"  {col}: fires {len(fired)} of {len(close)}; distinct {fired.nunique()}; "
              f"min {fired.min():.6f}; max {fired.max():.6f}")


def causality_sweep():
    print("== Gate B: future-splice sweep ==")
    real_leaks = T._leaks(lambda c, v: clmx(c, v, length=120))
    mod = T._load_mutant()
    mutant_leaks = T._leaks(lambda c, v: mod.clmx(c, v, length=120))
    print(f"  real module leaked at {real_leaks} of {len(T.OFFSETS)}; "
          f"mutant leaked at {mutant_leaks} of {len(T.OFFSETS)}")


def _frame_with_volume(n=1200, seed=4, start=100.0, sigma=0.015):
    """Same generator as tests/test_clmx.py's `_frame` -- used only by the
    non-redundancy sanity check below, not by any pinned Gate A/B/C/D
    number above."""
    return T._frame(n, seed, start, sigma)


def non_redundancy_sanity_check():
    print("== Non-redundancy sanity check (NOT Gate E, synthetic only): "
          "Spearman rho vs MAXVOLADV_14_50, seed=4, n=1200 ==")
    from pandas_ta.volume.maxvol_adv import maxvol_adv
    close, volume = _frame_with_volume(1200, seed=4)
    a = clmx(close, volume, length=120)["CLMX_VOL_120"]
    b = maxvol_adv(volume)  # MAXVOLADV_14_50 at defaults
    both = pd.concat([a, b], axis=1).dropna()
    rho = both.iloc[:, 0].corr(both.iloc[:, 1], method="spearman")
    print(f"  n={len(both)} co-defined bars, Spearman rho = {rho!r}")
    print("  NOTE: synthetic data, not the private BIST engine -- this is a sanity figure, "
          "NOT Gate E and not a substitute for it; the real Gate E run decides SHIP/DISCLOSE/STRUCK.")


def module_sha1():
    import importlib.util
    spec = importlib.util.spec_from_file_location("gate_e_ledger", "docs/gate_e_ledger.py")
    gl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gl)
    path = gl.module_path("pandas_ta.statistics.clmx")
    print(f"== module_sha1 (LF-normalised, for docs/gate_e_ledger.csv) == {gl.lf_sha1(path)}")


if __name__ == "__main__":
    gate_a()
    reachability()
    scale_tolerance()
    causality_sweep()
    non_redundancy_sanity_check()
    module_sha1()
    print("python", sys.version.split()[0], "pandas", pd.__version__, "numpy", np.__version__)
