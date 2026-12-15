# -*- coding: utf-8 -*-
"""Print the Gate C / Gate D / correlation numbers for `sampen_60` that
`docs/Sampen60Measured.md` quotes.

    python docs/measure_sampen_60.py

Synthetic frames only -- Gate E (the private engine's production column set) is run by the
launcher, not here.
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta  # noqa: E402


def walk(n=1500, sigma=0.02, seed=1, tick=None):
    c = 100.0 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0, sigma, n)))
    if tick:
        c = np.round(c / tick) * tick
    return pd.Series(c)


def structured(n=1500, seed=1, period=15.0, amp=0.01, sigma=0.0002):
    """Returns = a clean sine plus small noise -- highly regular, so SAMPEN_60 should read
    materially lower than pure gaussian noise (low = regular, high = irregular)."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    returns = amp * np.sin(2 * np.pi * t / period) + rng.normal(0.0, sigma, n)
    log_c = np.cumsum(returns)
    return pd.Series(100.0 * np.exp(log_c))


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


def report_gate_c(name, close):
    out = ta.sampen_60(close)
    finite = out.dropna()
    print(f"\n[{name}] n={len(close)}")
    print(f"  non-NaN: {len(finite)} / {len(out)}")
    if len(finite):
        print(f"  distinct values: {finite.nunique()}")
        print(f"  min={finite.min():.4f} max={finite.max():.4f} "
              f"mean={finite.mean():.4f} median={finite.median():.4f}")
    return out


def main():
    print(f"pandas {pd.__version__}, numpy {np.__version__}, python {sys.version.split()[0]}")
    t0 = time.perf_counter()
    noise = walk(1500, sigma=0.02, seed=1)
    noise_out = report_gate_c("GBM walk (noise)", noise)

    struct = structured(1500, seed=1)
    report_gate_c("clean sine + small noise (structured)", struct)

    tick = walk(1500, sigma=0.02, seed=1, tick=0.05)
    report_gate_c("tick-rounded walk", tick)

    # Scale-free check, numeric (test module pins the formal version)
    base = noise_out
    for k in (8.0, 64.0):
        scaled = ta.sampen_60(noise * k)
        m = base.notna()
        bit_eq = (base[m] == scaled[m]).all()
        print(f"\n  x{k}: bit-identical = {bit_eq}")
    for k in (10.0, 3.7):
        scaled = ta.sampen_60(noise * k)
        m = base.notna()
        max_diff = (base[m] - scaled[m]).abs().max()
        print(f"  x{k}: max |diff| = {max_diff:.3e}")

    # Correlation (NOT Gate E): the issue's own ask, rho against ENTLZ_20,
    # TS_PERMENT_20_3 and TS_KURT_60 on the same GBM walk.
    print("\n[Correlation on the GBM walk, n = %d -- the issue's own ask, not Gate E]" % len(noise))
    entlz = ta.entlz(noise)
    perment = ta.ts_perment_20(noise)
    kurt60 = ta.ts_kurt_60(noise)
    print(f"  rho vs ENTLZ_20        = {rho(noise_out, entlz)}")
    print(f"  rho vs TS_PERMENT_20_3 = {rho(noise_out, perment)}")
    print(f"  rho vs TS_KURT_60      = {rho(noise_out, kurt60)}")

    # Hand-built periodic (alternating 0 / 0.01 return) toy fixture: templates of
    # each length collapse to exactly two shapes, so A == B and SAMPEN_60 == 0.
    print("\n[Hand-built periodic fixture]")
    toy_returns = np.tile([0.0, 0.01], 30)  # 60 returns, alternating
    toy_close = pd.Series(100.0 * np.exp(np.concatenate([[0.0], np.cumsum(toy_returns)])))
    toy_out = ta.sampen_60(toy_close)
    print(f"  value at the first fired bar: {toy_out.dropna().iloc[0]!r}")

    # Hand-built flat fixture: sd == 0 -> tol == 0 -> no pair matches -> NaN.
    flat_close = pd.Series([100.0] * 65)
    flat_out = ta.sampen_60(flat_close)
    print(f"  flat window: all NaN = {flat_out.iloc[59:].isna().all()}")

    dt = time.perf_counter() - t0
    print(f"\nTotal wall time: {dt:.2f}s for 3 x 1,500-bar frames + 4 scale checks + 2 fixtures")


if __name__ == "__main__":
    main()
