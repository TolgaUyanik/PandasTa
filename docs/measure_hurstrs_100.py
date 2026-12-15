# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/HurstRs100Measured.md.

    python docs/measure_hurstrs_100.py

Run from the repo root. Synthetic only: real-data Gate C/E numbers come from
the launcher's Gate E run (owner-only harness), not this script.
"""
import os
import sys
import time
import tracemalloc

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, os.getcwd())
from pandas_ta.statistics.hurstrs_100 import hurstrs_100
from pandas_ta.statistics.lean_hurst_100 import lean_hurst_100
from pandas_ta.statistics.ts_kurt_60 import ts_kurt_60
from pandas_ta.statistics.ts_perment_20 import ts_perment_20


def _gbm(n, seed, sigma=0.02, drift=0.0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(drift, sigma, n))))


def _ar1_returns(n, seed, phi=0.0, sigma=0.02):
    """AR(1) returns: r_t = phi * r_(t-1) + eps_t. phi=0 is iid."""
    rng = np.random.default_rng(seed)
    eps = rng.normal(0, sigma, n)
    r = np.empty(n)
    r[0] = eps[0]
    for i in range(1, n):
        r[i] = phi * r[i - 1] + eps[i]
    return pd.Series(100 * np.exp(np.cumsum(r)))


def gate_c():
    print("== Gate C: synthetic reachability ==")
    close = _gbm(1200, 11)
    out = hurstrs_100(close)
    fin = out[np.isfinite(out)]
    print(f"n=1200: {len(fin)} finite of {1200 - 100} possible bars (first valid bar "
          f"{out.index[np.isfinite(out)][0] if len(fin) else None}), "
          f"{fin.nunique()} distinct, range [{fin.min():.4f}, {fin.max():.4f}]")


def gate_d():
    print("\n== Gate D: scale-free ==")
    close = _gbm(600, 0)
    base = hurstrs_100(close)
    for f in (8.0, 64.0):
        out = hurstrs_100(close * f)
        eq = (out.dropna().to_numpy() == base.dropna().to_numpy()).all()
        print(f"x{f}: bit-identical = {eq}")
    for f in (10.0, 3.7):
        out = hurstrs_100(close * f)
        d = np.abs(out.dropna().to_numpy() - base.dropna().to_numpy())
        rel = d / np.abs(base.dropna().to_numpy())
        print(f"x{f}: max abs diff {d.max():.3e}, max rel diff {rel.max():.3e}")


def white_noise_level():
    print("\n== Semantics: white-noise level check (iid normal returns) ==")
    vals = []
    for seed in range(200):
        close = _gbm(250, 1000 + seed)
        out = hurstrs_100(close).dropna()
        vals.extend(out.to_list())
    vals = np.array(vals)
    print(f"{len(vals)} values over 200 iid paths of 250 bars each "
          f"(150 fired per path): median {np.median(vals):.4f}, mean {vals.mean():.4f}, "
          f"sd {vals.std():.4f}, p10 {np.percentile(vals, 10):.4f}, "
          f"p90 {np.percentile(vals, 90):.4f}, share > 0.5 {np.mean(vals > 0.5):.4f}")


def ordering_ar1():
    print("\n== Semantics: ordering across AR(1) return persistence ==")
    for phi in (0.8, 0.4, 0.0, -0.4, -0.8):
        vals = []
        for seed in range(30):
            close = _ar1_returns(1500, 3000 + seed, phi=phi)
            out = hurstrs_100(close).dropna()
            vals.extend(out.to_list())
        vals = np.array(vals)
        print(f"phi={phi:+.1f}: {len(vals)} values over 30 paths, "
              f"median {np.median(vals):.4f}, mean {vals.mean():.4f}")


def rho_vs_companions():
    print("\n== rho against LEAN_HURST_100_20, TS_KURT_60 and TS_PERMENT_20_3 "
          "(synthetic, NOT Gate E; the issue's own companion ask) ==")
    for label, maker in (("iid normal", lambda n, s: _gbm(n, s)),
                         ("AR(1) phi=+0.4 returns", lambda n, s: _ar1_returns(n, s, phi=0.4)),
                         ("AR(1) phi=-0.4 returns", lambda n, s: _ar1_returns(n, s, phi=-0.4))):
        close = maker(1500, 42)
        hrs = hurstrs_100(close)
        lh = lean_hurst_100(close)
        kurt = ts_kurt_60(close)
        perm = ts_perment_20(close)
        df = pd.DataFrame({"hrs": hrs, "lh": lh, "kurt": kurt, "perm": perm}).dropna()
        rl = spearmanr(df["hrs"], df["lh"]).statistic
        rk = spearmanr(df["hrs"], df["kurt"]).statistic
        rp = spearmanr(df["hrs"], df["perm"]).statistic
        print(f"{label}: n={len(df)}, rho vs LEAN_HURST_100_20 = {rl:.4f}, "
              f"rho vs TS_KURT_60 = {rk:.4f}, rho vs TS_PERMENT_20_3 = {rp:.4f}")


def cost():
    print("\n== Cost ==")
    for n in (5_000, 20_000, 100_000):
        close = _gbm(n, 3)
        tracemalloc.start()
        t0 = time.perf_counter()
        hurstrs_100(close)
        dt = time.perf_counter() - t0
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        print(f"n={n}: {dt:.3f}s, peak {peak / 1e6:.1f} MB")


if __name__ == "__main__":
    gate_c()
    gate_d()
    white_noise_level()
    ordering_ar1()
    rho_vs_companions()
    cost()
