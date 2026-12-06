# -*- coding: utf-8 -*-
"""Print the Gate C / Gate D / mutant-depth / correlation numbers for
`incren_100_2_2` that `docs/Incren10022Measured.md` quotes.

    python docs/measure_incren_100_2_2.py

Synthetic frames only -- Gate E (the private engine's production column set)
is run by the launcher, not here.
"""
import importlib
import inspect
import math
import sys
import time
import types
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta  # noqa: E402

_REAL = importlib.import_module("pandas_ta.statistics.incren_100_2_2")


def walk(n=1500, sigma=0.02, seed=1, tick=None):
    c = 100.0 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return pd.Series(c)


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


def report_gate_c(name, close):
    out = ta.incren_100_2_2(close)
    finite = out.dropna()
    print(f"\n[{name}] n={len(close)}")
    print(f"  non-NaN: {len(finite)} / {len(out)}")
    if len(finite):
        print(f"  distinct values: {finite.nunique()}")
        print(f"  min={finite.min():.6f} max={finite.max():.6f} "
              f"mean={finite.mean():.6f} median={finite.median():.6f}")
    return out


def _load_mutant(shift):
    src = inspect.getsource(_REAL)
    line = '    result.name = "INCREN_100_2_2"'
    assert src.count(line) == 1
    src = src.replace(line, f"    result = result.shift({shift})\n" + line)
    mod = types.ModuleType("_incren_mutant_probe")
    mod.__file__ = _REAL.__file__
    exec(compile(src, _REAL.__file__, "exec"), mod.__dict__)
    return mod.incren_100_2_2


_OFFSETS = range(150, 580, 15)


def _leaks(fn, close, other):
    base = fn(close)
    hits = 0
    for j in _OFFSETS:
        pert = close.copy()
        pert.iloc[j:] = other.iloc[j:].values
        out = fn(pert)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def main():
    print(f"pandas {pd.__version__}, numpy {np.__version__}, python {sys.version.split()[0]}")
    t0 = time.perf_counter()
    noise = walk(1500, sigma=0.02, seed=1)
    noise_out = report_gate_c("GBM walk (noise)", noise)

    tick = walk(1500, sigma=0.02, seed=1, tick=0.05)
    report_gate_c("tick-rounded walk", tick)

    # Scale-free check, numeric (test module pins the formal version)
    base = noise_out
    for k in (8.0, 64.0):
        scaled = ta.incren_100_2_2(noise * k)
        m = base.notna()
        bit_eq = (base[m] == scaled[m]).all()
        print(f"\n  x{k}: bit-identical = {bit_eq}")
    for k in (10.0, 3.7):
        scaled = ta.incren_100_2_2(noise * k)
        m = base.notna()
        max_diff = (base[m] - scaled[m]).abs().max()
        print(f"  x{k}: max |diff| = {max_diff:.3e}")

    # Mutant depth: how many bars ahead a future-perturbation shift must read
    # before the leak check (OFFSETS, 29 of them) catches it at every offset.
    print("\n[Mutant depth probe]")
    close600 = pd.Series(100 * np.exp(np.cumsum(
        np.random.default_rng(0).normal(0, 0.02, 600))), index=pd.RangeIndex(600))
    other600 = pd.Series(100 * np.exp(np.cumsum(
        np.random.default_rng(99).normal(0, 0.02, 600))), index=pd.RangeIndex(600))
    for shift in (-1, -2, -3, -4):
        caught = _leaks(_load_mutant(shift), close600, other600)
        print(f"  shift {shift} bar(s) ahead: caught {caught} / {len(list(_OFFSETS))} offsets")
    real_leaks = _leaks(ta.incren_100_2_2, close600, other600)
    print(f"  real module: {real_leaks} / {len(list(_OFFSETS))} offsets leak (expect 0)")

    # Correlation (NOT Gate E): the issue's own ask, rho against TS_BINENT_20_5,
    # C22ENTROPYPAIRS_100 and TS_PERMENT_20_3 on the same GBM walk.
    print("\n[Correlation on the GBM walk, n = %d -- the issue's own ask, not Gate E]" % len(noise))
    binent = ta.ts_binent_20(noise)
    c22ep = ta.c22_entropy_pairs(noise)
    perment = ta.ts_perment_20(noise)
    print(f"  rho vs TS_BINENT_20_5       = {rho(noise_out, binent)}")
    print(f"  rho vs C22ENTROPYPAIRS_100  = {rho(noise_out, c22ep)}")
    print(f"  rho vs TS_PERMENT_20_3      = {rho(noise_out, perment)}")

    # Rho against DISPEN_100_2_6, the sibling the issue asks to compare
    # against ("keep one of DISPEN and INCREN if Gate E shows they track
    # each other") -- not Gate E, a direct report.
    dispen = ta.dispen_100_2_6(noise)
    print(f"  rho vs DISPEN_100_2_6 (sibling)  = {rho(noise_out, dispen)}")

    # Hand-built two-value alternating fixture: closed form, exactly ln(2).
    print("\n[Hand-built two-value alternating fixture]")
    low, high = -0.01, 0.01
    toy_increments = np.array([low if i % 2 == 0 else high for i in range(99)])
    toy_close = pd.Series(100.0 * np.exp(np.concatenate([[0.0], np.cumsum(toy_increments)])))
    toy_out = ta.incren_100_2_2(toy_close)
    print(f"  value at the first fired bar: {toy_out.dropna().iloc[0]!r} (expect ln(2) = {math.log(2)!r})")

    # Hand-built constant-return fixture: s_j = 0 everywhere -> entropy = 0,
    # not NaN -- the issue's own rule, in contrast to dispen_100_2_6.
    const_close = pd.Series(100.0 * (2.0 ** np.arange(105)))
    const_out = ta.incren_100_2_2(const_close)
    print(f"  constant-return window: all exactly zero = {const_out.iloc[99:].eq(0.0).all()}")

    dt = time.perf_counter() - t0
    print(f"\nTotal wall time: {dt:.2f}s for 2 x 1,500-bar frames + 4 scale checks + "
          f"mutant-depth probe + 4 correlations + 2 fixtures")


if __name__ == "__main__":
    main()
