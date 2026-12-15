# -*- coding: utf-8 -*-
"""Scratch measurement run for docs/TsvMeasured.md -- the numbers quoted
there (reach, scale tolerance, distinct values) come from this script on
the module's own synthetic fixture (issue #460)."""
import numpy as np
import pandas as pd
from pandas_ta.volume.tsv import tsv


def _close(n=600, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))))


def _volume(n=600, seed=1):
    rng = np.random.default_rng(seed)
    return pd.Series(np.round(rng.lognormal(10.0, 0.6, n)))


def main():
    close, volume = _close(), _volume()
    out = tsv(close, volume)
    for col in out.columns:
        m = out[col].notna()
        print(col, "nonnull:", int(m.sum()), "nunique:", out[col][m].nunique(),
              "min:", out[col][m].min(), "max:", out[col][m].max())

    for k in (10.0, 3.7):
        scaled = tsv(close * k, volume * k)
        for col in out.columns:
            m = out[col].notna()
            rel = ((scaled[col][m] - out[col][m]).abs() / out[col][m].abs().clip(lower=1e-12)).max()
            print("k=", k, col, "max rel diff:", rel)

    for k in (8.0, 64.0):
        scaled = tsv(close * k, volume * k)
        for col in out.columns:
            m = out[col].notna()
            eq = (scaled[col][m] == out[col][m]).all()
            print("k=", k, col, "bit identical:", eq)

    print("isna sum TSVB:", int(out["TSVB_18"].isna().sum()))


if __name__ == "__main__":
    main()
