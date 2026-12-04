# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/OvsupMeasured.md.

    python docs/measure_ovsup.py

Run from the repo root. Uses tests/test_ovsup.py's synthetic frame and
mutants; the real-data reachability count comes from the Gate E run
recorded in docs/gate_e_ledger.csv (owed at port time), not from this script.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_ovsup as T  # noqa: E402

ovsup = T.ovsup


def gate_a():
    print("== Gate A: hand-derived window "
          "(close=[10,12,8,11,9], volume=[100,200,150,300,250], length=3) ==")
    close = T.Series([10.0, 12.0, 8.0, 11.0, 9.0])
    volume = T.Series([100.0, 200.0, 150.0, 300.0, 250.0])
    out = ovsup(close, volume, length=3)
    print(f"  bar3={float(out.iloc[3])!r} (expected 4/9={4.0 / 9.0!r})")
    print(f"  bar4={float(out.iloc[4])!r} (expected 10/13={10.0 / 13.0!r})")

    print("== Gate A: independent scalar-loop cross-check (400 bars, length=50) ==")
    close, volume = T.CLOSE.iloc[:400], T.VOLUME.iloc[:400]
    port = ovsup(close, volume, length=50)
    m = port.notna()
    print(f"  {int(m.sum())} defined bars of {len(port)}")


def min_length():
    print("== length=1: informative {0.0, 1.0}, not a forced single constant ==")
    out = ovsup(T.CLOSE.iloc[:400], T.VOLUME.iloc[:400], length=1)
    vals = set(np.round(out.dropna().to_numpy(), 9))
    print(f"  distinct values {sorted(vals)}, zeros {int((out == 0.0).sum())}, "
          f"ones {int((out == 1.0).sum())}")


def reachability():
    print("== Gate C: reachability on a 1,500-bar synthetic frame (length=504) ==")
    s = T.base()
    fired = s.dropna()
    print(f"  fires {len(fired)} of {len(s)} (warm-up {len(s) - len(fired)}); "
          f"min {fired.min():.6f}, max {fired.max():.6f}, distinct values {fired.nunique()}")


def scale_tolerance():
    print("== Gate D: price/volume-scale invariance (x8/x64 bit-identical, x10/x3.7 tolerance) ==")
    base = T.base()
    for axis, scale in (
            ("price", lambda k: ovsup(T.CLOSE * k, T.VOLUME)),
            ("volume", lambda k: ovsup(T.CLOSE, T.VOLUME * k)),
            ("combined", lambda k: ovsup(T.CLOSE * k, T.VOLUME * k)),
    ):
        for k in (8.0, 64.0, 10.0, 3.7):
            scaled = scale(k)
            m = base.notna()
            exact_mismatches = int((base[m] != scaled[m]).sum())
            diff = (base[m] - scaled[m]).abs()
            print(f"  {axis} x{k}: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
                  f"exact mismatches on {int(m.sum())} co-finite cells: {exact_mismatches}; "
                  f"max abs diff {diff.max():.3e}")


def causality_sweep():
    print("== Gate B: future-splice sweep + mutants, 1,500-bar frame ==")
    real_leaks = T._leak_offsets(ovsup, T.CLOSE, T.VOLUME)
    print(f"  swept {len(T.OFFSETS)} offsets, real module leaked at {len(real_leaks)}")
    for name in sorted(T.MUTANTS):
        mod = T._load_mutant(*T.MUTANTS[name])
        hits = T._leak_offsets(mod.ovsup, T.CLOSE, T.VOLUME)
        print(f"    mutant {name}: leaked at {len(hits)} of {len(T.OFFSETS)}")


def module_sha1():
    import importlib.util
    spec = importlib.util.spec_from_file_location("gate_e_ledger", "docs/gate_e_ledger.py")
    gl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gl)
    path = gl.module_path("pandas_ta.volume.ovsup")
    print(f"== module_sha1 (LF-normalised, for docs/gate_e_ledger.csv) == {gl.lf_sha1(path)}")


if __name__ == "__main__":
    gate_a()
    min_length()
    reachability()
    scale_tolerance()
    causality_sweep()
    module_sha1()
    print("python", sys.version.split()[0], "pandas", pd.__version__, "numpy", np.__version__)
