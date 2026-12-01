# -*- coding: utf-8 -*-
"""Measurement script for `svdent_60` (issue #447): Gate C reachability (synthetic; real-data
counts are owner-only), Gate D scale tolerance, and the issue's requested Spearman rho against
`TS_AC1_60` and `TS_PERMENT_20_3`. Numbers land in docs/Svdent60Measured.md. Run:

    python docs/measure_svdent_60.py
"""
import numpy as np
import pandas as pd

from pandas_ta.statistics.svdent_60 import svdent_60
from pandas_ta.statistics.ts_ac1_60 import ts_ac1_60
from pandas_ta.statistics.ts_perment_20 import ts_perment_20


def _walk(n, seed, sigma=0.02):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))), index=pd.RangeIndex(n))


def _ar1(n, seed, phi, sigma=0.02):
    """Log returns following an AR(1) with coefficient `phi`: a smoothly trending / mean-reverting
    path whose lag-1 structure should pull the embedding toward fewer effective directions."""
    rng = np.random.default_rng(seed)
    r = np.zeros(n)
    for i in range(1, n):
        r[i] = phi * r[i - 1] + rng.normal(0, sigma)
    return pd.Series(100 * np.exp(np.cumsum(r)), index=pd.RangeIndex(n))


def regime_report(n=3000, seed=11):
    for label, close in (
        ("iid walk", _walk(n, seed)),
        ("AR(1) phi=0.9 (trending)", _ar1(n, seed, 0.9)),
        ("AR(1) phi=-0.9 (alternating)", _ar1(n, seed, -0.9)),
    ):
        out = svdent_60(close).dropna()
        print(f"regime {label}: n={len(out)} min={out.min():.6f} median={out.median():.6f} "
              f"max={out.max():.6f}")


def gate_c(n=3000, seed=11):
    close = _walk(n, seed)
    out = svdent_60(close)
    finite = out.dropna()
    print(f"Gate C (synthetic walk, n={n}, seed={seed}): "
          f"fired={len(finite)}/{n}, distinct={finite.nunique()}, "
          f"min={finite.min():.6f}, max={finite.max():.6f}, "
          f"median={finite.median():.6f}")


def gate_d_tolerance(n=600, seed=0):
    close = _walk(n, seed)
    base = svdent_60(close)
    for f in (8.0, 64.0, 10.0, 3.7):
        out = svdent_60(close * f)
        aligned = out.dropna()
        b = base.loc[aligned.index]
        diff = (aligned - b).abs()
        bit_eq = int((aligned.to_numpy() == b.to_numpy()).sum())
        print(f"Gate D x{f}: n={len(aligned)} bit_equal={bit_eq} "
              f"max_abs_diff={diff.max():.3e} nan_masks_match={out.isna().equals(base.isna())}")


def rho_report(n=3000, seed=11):
    close = _walk(n, seed)
    svd = svdent_60(close)
    ac1 = ts_ac1_60(close)
    perment = ts_perment_20(close)
    for name, other in (("TS_AC1_60", ac1), ("TS_PERMENT_20_3", perment)):
        df = pd.concat([svd, other], axis=1).dropna()
        rho = df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman")
        print(f"rho(SVDENT_60, {name}) = {rho:.4f}  (n={len(df)})")


if __name__ == "__main__":
    gate_c()
    gate_d_tolerance()
    rho_report()
    regime_report()
