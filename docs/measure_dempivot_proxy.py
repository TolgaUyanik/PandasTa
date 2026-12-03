# -*- coding: utf-8 -*-
"""Print the Gate B/C/D numbers quoted in docs/DempivotMeasured.md.

    python docs/measure_dempivot_proxy.py

Synthetic OHLC walk only -- Gate C on real data and Gate E need the parent
repo and are run by the launcher.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta
from tests.test_dempivot import MUTANTS, OFFSETS, _leaks, _load_mutant, _ohlc


def main():
    o, h, l, c = _ohlc()
    out = ta.dempivot(o, h, l, c)

    print("== warm-up / fires (600-bar synthetic walk, seed 0)")
    print("rows:", len(out), "NaN rows:", int(out.isna().any(axis=1).sum()))
    for col in out.columns:
        s = out[col].dropna()
        print(f"  {col}: finite {len(s)} nonzero {int((s != 0).sum())} "
              f"nunique {s.nunique()} min {s.min():.6f} max {s.max():.6f}")

    print("== causality: future-perturbation over", len(list(OFFSETS)), "offsets")
    real_leaks = _leaks(ta.dempivot, (o, h, l, c))
    print("  real module leaks at", real_leaks, "of", len(list(OFFSETS)))
    for tag in sorted(MUTANTS):
        mod = _load_mutant(*MUTANTS[tag], tag)
        caught = _leaks(mod.dempivot, (o, h, l, c))
        print(f"  mutant {tag}: caught at {caught} of {len(list(OFFSETS))}")

    print("== scale-free tolerance (x10, x3.7)")
    for k in (10.0, 3.7):
        scaled = ta.dempivot(o * k, h * k, l * k, c * k)
        for col in out.columns:
            d = (out[col] - scaled[col]).abs().max()
            print(f"  x{k} {col}: max|diff| {d:.3e}")

    print("== scale-free bit-identical (x8, x64)")
    for k in (8.0, 64.0):
        scaled = ta.dempivot(o * k, h * k, l * k, c * k)
        for col in out.columns:
            d = (out[col] - scaled[col]).abs().max()
            print(f"  x{k} {col}: max|diff| {d}")


if __name__ == "__main__":
    main()
