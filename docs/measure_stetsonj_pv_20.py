# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/StetsonjPv20Measured.md for
`pandas_ta.volume.stetsonj_pv_20`.

    python docs/measure_stetsonj_pv_20.py

Synthetic frames only (Gate E, the real-data overlap measurement, is run by
the launcher after this session). Reuses tests/test_stetsonj_pv_20.py's own
`_walk`/`_vol` generators and mutants so the numbers below match what the
test module actually exercises.
"""
import importlib.util
import os
import re
import sys
from collections import Counter

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import tests.test_stetsonj_pv_20 as T  # noqa: E402

stetsonj_pv_20 = T.stetsonj_pv_20


def gate_a():
    print("== Gate A: hand-computed proportional window (length=3, b=2*a) ==")
    a = [-0.01, 0.0, 0.01]
    b = [2 * x for x in a]
    close = T.Series([100.0] + list(100.0 * np.exp(np.cumsum(a))))
    volume = T.Series([1000.0] + list(1000.0 * np.exp(np.cumsum(b))))
    out = stetsonj_pv_20(close, volume, length=3)
    expected = 2 * np.sqrt(1.5) / 3
    print(f"  bar3={float(out.iloc[3])!r} (expected {expected!r})")


def reachability():
    print("== Gate C: reachability on a 1,200-bar synthetic walk (length=20) ==")
    close, volume = T._walk(), T._vol()
    out = stetsonj_pv_20(close, volume)
    fired = out.dropna()
    print(f"  fires {len(fired)} of {len(out)} (warm-up {len(out) - len(fired)}); "
          f"min {fired.min():.6f}, max {fired.max():.6f}, distinct values {fired.nunique()}")
    print(f"  positive {int((fired > 0).sum())}, negative {int((fired < 0).sum())}, "
          f"exact zero {int((fired == 0).sum())}")
    print(f"  bound check: max|J| = {fired.abs().max():.9f} (<= 1 + 1e-9)")


def scale_tolerance():
    print("== Gate D: price/volume-scale invariance (x8/x64 bit-identical, x10/x3.7 tolerance) ==")
    close, volume = T._walk(), T._vol()
    base = stetsonj_pv_20(close, volume)
    for axis, scale in (
            ("price", lambda k: stetsonj_pv_20(close * k, volume)),
            ("volume", lambda k: stetsonj_pv_20(close, volume * k)),
            ("combined", lambda k: stetsonj_pv_20(close * k, volume * k)),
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
    print("== Gate B: future-splice sweep + mutants ==")
    hits = T._leaks(stetsonj_pv_20)
    print(f"  swept {len(T.OFFSETS)} offsets, real module leaked at {hits}")
    for name in sorted(T.MUTANTS):
        mod = T._load_mutant(*T.MUTANTS[name], name)
        mhits = T._leaks(mod.stetsonj_pv_20)
        print(f"    mutant {name}: leaked at {mhits} of {len(T.OFFSETS)}")


def nan_rules():
    print("== NaN rules: a middle bad close/volume bar poisons the window ==")
    close, volume = T._walk(35), T._vol(35)
    close.iloc[10] = 0.0
    out = stetsonj_pv_20(close, volume, length=20)
    poisoned = [t for t in range(35) if pd.isna(out.iloc[t])]
    print(f"  bad close at bar 10: NaN at bars {poisoned[0]}..{poisoned[-1]} "
          f"({len(poisoned)} bars)")


def module_sha1():
    spec = importlib.util.spec_from_file_location("gate_e_ledger", "docs/gate_e_ledger.py")
    gl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gl)
    path = gl.module_path("pandas_ta.volume.stetsonj_pv_20")
    print(f"== module_sha1 (LF-normalised, for docs/gate_e_ledger.csv) == {gl.lf_sha1(path)}")


def ml_form_tag_counts():
    print("== dictionary tag counts (for docs/MLCompanionContract.md) ==")
    doc = open("docs/IndicatorDictionary.md", encoding="utf8").read()
    body = doc[doc.index("## candles"):]
    tags = Counter(re.findall(r"`[^`]+`\s+(PX2|PX|SF|BIN|ORD|CONST|\?\?)(?!\w)", body))
    print(f"  dictionary now has {sum(tags.values())} tagged columns: "
          f"{dict(sorted(tags.items()))}")


if __name__ == "__main__":
    gate_a()
    reachability()
    scale_tolerance()
    causality_sweep()
    nan_rules()
    module_sha1()
    ml_form_tag_counts()
    print("python", sys.version.split()[0], "pandas", pd.__version__, "numpy", np.__version__)
