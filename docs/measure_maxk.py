# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/MaxkMeasured.md.

    python docs/measure_maxk.py

Run from the repo root. Uses tests/test_maxk.py's synthetic generators; no
real-data cache is available in this worktree, so Gate C here is
synthetic-only -- the launcher's Gate E run supplies the real-data
reachability count for the receipt session.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_maxk as T  # noqa: E402

from pandas_ta.performance.maxk import maxk  # noqa: E402
from pandas_ta.performance.max_return import max_return  # noqa: E402
from pandas_ta.volatility.garman_klass import garman_klass  # noqa: E402
from pandas_ta.volatility.yang_zhang import yang_zhang  # noqa: E402
from pandas_ta.volatility.rogers_satchell import rogers_satchell  # noqa: E402


def gate_a():
    print("== Gate A: independent per-bar loop against the source definition, 400-bar walk ==")
    close = T._walk(400)
    for length, k in ((21, 5), (21, 1), (21, 21), (5, 3)):
        out = maxk(close, length=length, k=k)
        ref = T._reference(close, length, k)
        nan_match = (np.isnan(ref) == out.isna().values).all()
        m = ~np.isnan(ref)
        max_diff = np.nanmax(np.abs(out.values[m] - ref[m]))
        print(f"  length={length} k={k}: {int(m.sum())} compared bars; "
              f"NaN masks match: {nan_match}; max|diff| = {max_diff:.3e}")

    print("== Gate A: k=1 oracle against max_return, 1200-bar walk ==")
    close = T._walk()
    for length in (21, 5):
        a = maxk(close, length=length, k=1)
        b = max_return(close, length=length)
        print(f"  length={length}: MAXK_{length}_1 == MAXRET_{length} exactly: {a.equals(b)}")


def reachability():
    print("== Gate C: reachability on the 1200-bar synthetic walk (seed 11, default length=21 k=5) ==")
    close = T._walk()
    out = maxk(close)
    fired = out.dropna()
    print(f"  fires {len(fired)} of {len(close)} (warm-up {len(close) - len(fired)}); "
          f"distinct values {fired.nunique()}; range [{fired.min():.6f}, {fired.max():.6f}]")
    print(f"  first non-NaN bar index: {out.notna().idxmax()}")

    print("== Gate C: reachability across 10 independent 900-bar seeds ==")
    for seed in range(10):
        close = T._walk(900, seed=seed + 100)
        out = maxk(close)
        fired = out.dropna()
        print(f"  seed {seed + 100}: {len(fired)} non-NaN of {len(close)}, "
              f"{fired.nunique()} distinct values")


def scale_tolerance():
    print("== Gate D: price-only rescale of close (x8/x64/x10/x3.7) ==")
    close = T._walk()
    base = maxk(close)
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = maxk(close * k)
        m = base.notna()
        max_diff = (base[m] - scaled[m]).abs().max()
        print(f"  x{k}: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
              f"max|diff| on {int(m.sum())} co-finite cells: {max_diff:.3e}")


def named_comparator_rho():
    print("== Spearman rho vs the issue's four named comparators, synthetic (seed 11, n=1200) ==")
    close = T._walk()
    open_ = close.shift(1).fillna(close.iloc[0])
    hi_lo_base = pd.concat([open_, close], axis=1).max(axis=1)
    lo_base = pd.concat([open_, close], axis=1).min(axis=1)
    high = hi_lo_base * 1.004
    low = lo_base * 0.996
    mk = maxk(close)
    comparators = {
        "MAXRET_21": max_return(close),
        "GKVOL_20": garman_klass(open_, high, low, close),
        "YZVOL_20": yang_zhang(open_, high, low, close),
        "RSVOL_20": rogers_satchell(open_, high, low, close),
    }
    for name, series in comparators.items():
        both = pd.concat([mk, series], axis=1).dropna()
        rho = both.iloc[:, 0].corr(both.iloc[:, 1], method="spearman")
        print(f"  {name}: n={len(both)} co-defined bars, Spearman rho = {rho!r}")


def causality_sweep():
    print("== Gate B: future-perturbation sweep, 31 offsets, 2 futures each ==")
    real_leaks = T._leaks(maxk)
    print(f"  real module leaked at {real_leaks} of {len(T.OFFSETS)} offsets")
    for tag in sorted(T.MUTANTS):
        mod = T._load_mutant(*T.MUTANTS[tag], tag)
        leaks = T._leaks(mod.maxk)
        print(f"  mutant '{tag}' leaked at {leaks} of {len(T.OFFSETS)} offsets")


def module_sha1():
    import importlib.util
    spec = importlib.util.spec_from_file_location("gate_e_ledger", "docs/gate_e_ledger.py")
    gl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gl)
    path = gl.module_path("pandas_ta.performance.maxk")
    print(f"== module_sha1 (LF-normalised, for docs/gate_e_ledger.csv) == {gl.lf_sha1(path)}")


if __name__ == "__main__":
    gate_a()
    reachability()
    scale_tolerance()
    named_comparator_rho()
    causality_sweep()
    module_sha1()
    print("python", sys.version.split()[0], "pandas", pd.__version__, "numpy", np.__version__)
