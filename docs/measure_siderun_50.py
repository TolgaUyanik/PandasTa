# -*- coding: utf-8 -*-
"""Print the Gate C / Gate D numbers for `siderun_50` that `docs/Siderun50Measured.md` quotes.

    python docs/measure_siderun_50.py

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


def walk(n=1500, sigma=0.02, seed=1):
    c = 100.0 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0, sigma, n)))
    return pd.Series(c)


def trending(n=1500, seed=1, drift=0.001, sigma=0.01):
    c = 100.0 * np.exp(np.cumsum(np.random.default_rng(seed).normal(drift, sigma, n)))
    return pd.Series(c)


def report_gate_c(name, close):
    out = ta.siderun_50(close)
    finite = out.dropna()
    print(f"\n[{name}] n={len(close)}")
    print(f"  non-NaN: {len(finite)} / {len(out)}")
    if len(finite):
        pos, neg, zero = (finite > 0).sum(), (finite < 0).sum(), (finite == 0).sum()
        print(f"  positive: {pos}  negative: {neg}  zero (exact tie): {zero}")
        print(f"  distinct values: {finite.nunique()}")
        print(f"  min={finite.min():.4f} max={finite.max():.4f} "
              f"mean={finite.mean():.4f} median={finite.median():.4f}")
    return out


def main():
    print(f"pandas {pd.__version__}, numpy {np.__version__}, python {sys.version.split()[0]}")
    t0 = time.perf_counter()

    noise = walk(1500, sigma=0.02, seed=1)
    noise_out = report_gate_c("GBM walk (no drift)", noise)

    trend = trending(1500, seed=1)
    report_gate_c("trending walk (positive drift)", trend)

    # Exact-tie count (close == SMA exactly) on the GBM walk, informing the Gate D discussion
    sma = noise.rolling(50).mean()
    ties = int((noise - sma == 0.0).sum())
    print(f"\n  exact ties (close == SMA) on the GBM walk: {ties} / {len(noise)}")

    # Scale-free check, numeric (test module pins the formal version)
    base = noise_out
    for k in (8.0, 64.0):
        scaled = ta.siderun_50(noise * k)
        m = base.notna()
        bit_eq = (base[m] == scaled[m]).all()
        print(f"\n  x{k}: bit-identical = {bit_eq}")
    for k in (10.0, 3.7):
        scaled = ta.siderun_50(noise * k)
        m = base.notna()
        max_diff = (base[m] - scaled[m]).abs().max()
        print(f"  x{k}: max |diff| = {max_diff:.3e}")

    # Mid-stream NaN close: exactly 50 blanked bars, fresh restart at magnitude 1/45
    j = 300
    gapped = noise.copy()
    gapped.iloc[j] = np.nan
    gapped_out = ta.siderun_50(gapped)
    blanked = int(gapped_out.iloc[j:j + 50].isna().sum())
    print(f"\n[Mid-stream NaN close at bar {j}]")
    print(f"  blanked bars: {blanked} (expect 50)")
    print(f"  first valid bar after gap (index {j + 50}): {gapped_out.iloc[j + 50]!r} "
          f"(expect magnitude 1/45 = {1/45:.6f})")

    dt = time.perf_counter() - t0
    print(f"\nTotal wall time: {dt:.2f}s")


if __name__ == "__main__":
    main()
