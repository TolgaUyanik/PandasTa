# -*- coding: utf-8 -*-
"""One-off measurement: how close to bit-identical is `svdent_60` under a price rescale.

Not a test -- a receipt-building script (docs/Svdent60Measured.md, Gate D). Run:
    python docs/measure_svdent_60_scale.py
"""
import numpy as np
import pandas as pd

from pandas_ta.statistics.svdent_60 import svdent_60


def main():
    rng = np.random.default_rng(0)
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 600))))
    base = svdent_60(close)
    for f in (8.0, 64.0, 10.0, 3.7):
        out = svdent_60(close * f)
        aligned = out.dropna()
        b = base.loc[aligned.index]
        diff = (aligned - b).abs()
        bit_eq = int((aligned.to_numpy() == b.to_numpy()).sum())
        print(f"x{f}: n={len(aligned)} bit_equal={bit_eq} max_abs_diff={diff.max():.3e} "
              f"nan_masks_match={out.isna().equals(base.isna())}")


if __name__ == "__main__":
    main()
