# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/MfhurstDh100Measured.md.

    python docs/measure_mfhurst_dh_100.py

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
from pandas_ta.statistics.arch_lm import arch_lm
from pandas_ta.statistics.lean_hurst_100 import lean_hurst_100
from pandas_ta.statistics.mfhurst_dh_100 import mfhurst_dh_100
from pandas_ta.statistics.ts_kurt_60 import ts_kurt_60


def _gbm(n, seed, sigma=0.02, drift=0.0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(drift, sigma, n))))


def _student_t(n, seed, df=3, scale=0.02):
    rng = np.random.default_rng(seed)
    r = rng.standard_t(df, n) * scale
    return pd.Series(100 * np.exp(np.cumsum(r)))


def _ar1_vol(n, seed, phi=0.9, base=0.01, shock=0.08):
    """Regime-switching-ish volatility: an AR(1) latent variance driving the
    size of each return, so big and small moves genuinely scale differently
    with the horizon (a multifractal-flavoured path, not iid)."""
    rng = np.random.default_rng(seed)
    vol = np.empty(n)
    vol[0] = base
    for i in range(1, n):
        vol[i] = base + phi * (vol[i - 1] - base) + (shock if rng.random() < 0.02 else 0.0)
        vol[i] = max(vol[i], 1e-4)
    r = rng.normal(0, 1, n) * vol
    return pd.Series(100 * np.exp(np.cumsum(r)))


def gate_c():
    print("== Gate C: synthetic reachability ==")
    close = _gbm(1200, 11)
    out = mfhurst_dh_100(close)
    fin = out[np.isfinite(out)]
    print(f"n=1200: {len(fin)} finite of {1200 - 100} possible bars (first valid bar "
          f"{out.index[np.isfinite(out)][0] if len(fin) else None}), "
          f"{fin.nunique()} distinct, range [{fin.min():.4f}, {fin.max():.4f}]")


def gate_d():
    print("\n== Gate D: scale-free ==")
    close = _gbm(600, 0)
    base = mfhurst_dh_100(close)
    for f in (8.0, 64.0):
        out = mfhurst_dh_100(close * f)
        eq = (out.dropna().to_numpy() == base.dropna().to_numpy()).all()
        print(f"x{f}: bit-identical = {eq}")
    for f in (10.0, 3.7):
        out = mfhurst_dh_100(close * f)
        d = np.abs(out.dropna().to_numpy() - base.dropna().to_numpy())
        rel = d / np.abs(base.dropna().to_numpy())
        print(f"x{f}: max abs diff {d.max():.3e}, max rel diff {rel.max():.3e}")


def monofractal():
    print("\n== Semantics: monofractal check (iid normal returns) ==")
    vals = []
    for seed in range(200):
        close = _gbm(250, 1000 + seed)
        out = mfhurst_dh_100(close).dropna()
        vals.extend(out.to_list())
    vals = np.array(vals)
    print(f"{len(vals)} values over 200 iid paths of 250 bars each "
          f"(150 fired per path): median {np.median(vals):.4f}, mean {vals.mean():.4f}, "
          f"sd {vals.std():.4f}, p10 {np.percentile(vals, 10):.4f}, "
          f"p90 {np.percentile(vals, 90):.4f}, share > 0 {np.mean(vals > 0):.4f}")


def heavy_tail_and_vol_clustering():
    print("\n== Semantics: heavy-tailed and volatility-clustering paths ==")
    for label, maker in (("student-t(3) iid", _student_t), ("AR(1) latent-vol", _ar1_vol)):
        vals = []
        for seed in range(50):
            close = maker(250, 2000 + seed)
            out = mfhurst_dh_100(close).dropna()
            vals.extend(out.to_list())
        vals = np.array(vals)
        print(f"{label}: {len(vals)} values over 50 paths, median {np.median(vals):.4f}, "
              f"mean {vals.mean():.4f}, share > 0 {np.mean(vals > 0):.4f}")


def rho_vs_companions():
    print("\n== rho against TS_KURT_60, ARCHLM_100 and LEAN_HURST_100_20 "
          "(synthetic, NOT Gate E) ==")
    for label, maker in (("iid normal", _gbm), ("student-t(3)", _student_t), ("AR(1) latent-vol", _ar1_vol)):
        close = maker(1500, 42)
        mf = mfhurst_dh_100(close)
        kurt = ts_kurt_60(close)
        alm = arch_lm(close)
        lh = lean_hurst_100(close)
        df = pd.DataFrame({"mf": mf, "kurt": kurt, "alm": alm, "lh": lh}).dropna()
        rk = spearmanr(df["mf"], df["kurt"]).statistic
        ra = spearmanr(df["mf"], df["alm"]).statistic
        rl = spearmanr(df["mf"], df["lh"]).statistic
        print(f"{label}: n={len(df)}, rho vs TS_KURT_60 = {rk:.4f}, rho vs ARCHLM_100 = {ra:.4f}, "
              f"rho vs LEAN_HURST_100_20 = {rl:.4f}")


def cost():
    print("\n== Cost ==")
    for n in (5_000, 20_000, 100_000):
        close = _gbm(n, 3)
        tracemalloc.start()
        t0 = time.perf_counter()
        mfhurst_dh_100(close)
        dt = time.perf_counter() - t0
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        print(f"n={n}: {dt:.3f}s, peak {peak / 1e6:.1f} MB")


if __name__ == "__main__":
    gate_c()
    gate_d()
    monofractal()
    heavy_tail_and_vol_clustering()
    rho_vs_companions()
    cost()
