# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/HvbalMeasured.md.

    python docs/measure_hvbal.py

Run from the repo root. Uses tests/test_hvbal.py's synthetic generators; no
real-data cache is available in this worktree, so Gate C here is
synthetic-only -- the launcher's Gate E run supplies the real-data
reachability count for the receipt session.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_hvbal as T  # noqa: E402

from pandas_ta.volume.vsumd import vsumd  # noqa: E402
from pandas_ta.volume.g191_040 import g191_040  # noqa: E402
from pandas_ta.volume.rd_obv_dev5 import rd_obv_dev5  # noqa: E402

hvbal = T.hvbal


def gate_a():
    print("== Gate A: independent per-bar loop, 700-bar synthetic walk ==")
    close, volume = T._close(700).values, T._volume(700).values
    length, adv = 25, 50
    n = len(close)
    contrib = np.full(n, np.nan)
    for t in range(n):
        if t < 1 or t - adv < 0:
            continue
        window = volume[t - adv:t]
        if np.isnan(window).any() or np.isnan(volume[t]) or np.isnan(close[t]) or np.isnan(close[t - 1]):
            continue
        avg = window.mean()
        heavy = volume[t] > avg
        d = close[t] - close[t - 1]
        contrib[t] = 1.0 if (heavy and d > 0) else (-1.0 if (heavy and d < 0) else 0.0)
    ref = np.full(n, np.nan)
    for t in range(length - 1, n):
        w = contrib[t - length + 1:t + 1]
        if np.isnan(w).any():
            continue
        ref[t] = w.sum() / length

    out = hvbal(T._close(700), T._volume(700))
    nan_match = (np.isnan(ref) == out.isna().values).all()
    m = ~np.isnan(ref)
    max_diff = np.nanmax(np.abs(out.values[m] - ref[m]))
    print(f"  {int(m.sum())} compared bars; NaN masks match: {nan_match}; max|diff| = {max_diff:.3e}")


def reachability():
    print("== Gate C: reachability on a 900-bar synthetic frame (seed 0/1) ==")
    close, volume = T._close(900), T._volume(900)
    out = hvbal(close, volume)
    fired = out.dropna()
    print(f"  fires {len(fired)} of {len(close)} (warm-up {len(close) - len(fired)}); "
          f"distinct values {fired.nunique()}; range [{fired.min():.6f}, {fired.max():.6f}]")
    print(f"  first non-NaN bar index: {out.notna().idxmax()}")

    print("== Gate C: reachability across 10 independent 900-bar seeds ==")
    for seed in range(10):
        close = T._close(900, seed=seed + 100)
        volume = T._volume(900, seed=seed + 200)
        out = hvbal(close, volume)
        fired = out.dropna()
        print(f"  seed {seed + 100}/{seed + 200}: {len(fired)} non-NaN of {len(close)}, "
              f"{fired.nunique()} distinct values")


def scale_tolerance():
    print("== Gate D: price-only rescale of close (x8/x64/x10/x3.7) ==")
    close, volume = T._close(900), T._volume(900)
    base = hvbal(close, volume)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = hvbal(close * k, volume)
        m = base.notna()
        max_diff = (base[m] - scaled[m]).abs().max()
        print(f"  x{k}: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
              f"max|diff| on {int(m.sum())} co-finite cells: {max_diff:.3e}")

    print("== Gate D: volume-only rescale (x8/x64/x10/x3.7) ==")
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = hvbal(close, volume * k)
        m = base.notna()
        max_diff = (base[m] - scaled[m]).abs().max()
        print(f"  x{k}: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
              f"max|diff| on {int(m.sum())} co-finite cells: {max_diff:.3e}")


def near_tie_probe():
    print("== Gate D (probe, not pinned): near-tie volume vs a non-power-of-two rescale ==")
    flat = 1234.0
    window = np.full(50, flat)
    vt = np.nextafter(flat, np.inf)
    mean = window.mean()
    print(f"  base: volume_t - mean = {vt - mean!r}, heavy = {bool(vt > mean)}")
    for k in (3.7, 10.0, 1.3, 7.1, 2.5, 9.9, 1.1, 1000.3, 0.37, 5.5):
        sm = (window * k).mean()
        svt = vt * k
        print(f"  k={k}: heavy = {bool(svt > sm)}, scaled diff = {svt - sm!r}")


def named_comparator_rho():
    print("== Spearman rho vs the issue's three named comparators, synthetic (seed 0/1, n=900) ==")
    print("  NOTE: VSUMD_20, G191_040_26 and RD_OBV_DEV5_5_20 are fork columns, not in the "
          "687-column compute_all / ml_features set the launcher's Gate E harness ran against, "
          "so the launcher could not report them. This is a synthetic sanity figure only, not "
          "a substitute for a real-data Gate E run.")
    close, volume = T._close(900), T._volume(900)
    hv = hvbal(close, volume)
    comparators = {
        "VSUMD_20": vsumd(volume)["VSUMD_20"],
        "G191_040_26": g191_040(close, volume),
        "RD_OBV_DEV5_5_20": rd_obv_dev5(close, volume),
    }
    for name, series in comparators.items():
        both = pd.concat([hv, series], axis=1).dropna()
        rho = both.iloc[:, 0].corr(both.iloc[:, 1], method="spearman")
        print(f"  {name}: n={len(both)} co-defined bars, Spearman rho = {rho!r}")


def causality_sweep():
    print("== Gate B: future-perturbation sweep ==")
    real_leaks = T._leaks(hvbal)
    mutant_leaks = T._leaks(T._mutant())
    cuts = len(range(100, T.N - 20, 35))
    print(f"  real module leaked at {real_leaks} of {cuts} cuts; "
          f"mutant leaked at {mutant_leaks} of {cuts} cuts")


def module_sha1():
    import importlib.util
    spec = importlib.util.spec_from_file_location("gate_e_ledger", "docs/gate_e_ledger.py")
    gl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gl)
    path = gl.module_path("pandas_ta.volume.hvbal")
    print(f"== module_sha1 (LF-normalised, for docs/gate_e_ledger.csv) == {gl.lf_sha1(path)}")


if __name__ == "__main__":
    gate_a()
    reachability()
    scale_tolerance()
    near_tie_probe()
    named_comparator_rho()
    causality_sweep()
    module_sha1()
    print("python", sys.version.split()[0], "pandas", pd.__version__, "numpy", np.__version__)
