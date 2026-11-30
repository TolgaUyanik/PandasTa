# -*- coding: utf-8 -*-
"""Print the hand-fixture (Gate A), causality, scale-free and Gate C
synthetic numbers quoted in docs/Vcnt20Measured.md.

    python docs/measure_vcnt_20.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta  # noqa: E402
from pandas_ta.volume.vcnt_20 import vcnt_20  # noqa: E402


def _env():
    print(f"pandas {pd.__version__}, numpy {np.__version__}, Python {sys.version.split()[0]}")


def walk(n=1200, seed=11, sigma=0.3):
    """A volume-like series: positive, noisy, integer-rounded."""
    rng = np.random.default_rng(seed)
    v = 1_000_000.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    return pd.Series(np.round(v))


def main():
    _env()
    print("== Gate A -- hand fixture")
    v = pd.Series([10, 10, 15, 15, 5, 20, 20, 20, np.nan, 30, 25], dtype=float)
    out = vcnt_20(v, length=3)
    print(v.tolist())
    print(out.tolist())

    print("== Gate C -- synthetic, 1200 bars, seed 11")
    vol = walk()
    out = vcnt_20(vol)
    finite = out.dropna()
    print("finite", len(finite), "min", finite.min(), "max", finite.max())
    print("nunique", finite.nunique())
    print("count at -1.0 (all down)", int((finite == -1.0).sum()))
    print("count at 1.0 (all up)", int((finite == 1.0).sum()))

    print("== NaN volume propagation, 1200 bars, seed 11, bar 500 blanked")
    vol2 = vol.copy()
    vol2.iloc[500] = np.nan
    out2 = vcnt_20(vol2)
    s = vol2.diff()
    print("s NaN at 500, 501:", s.iloc[500:502].isna().tolist())
    print("VCNT NaN count overall (no-blank)", int(out.isna().sum()),
          "(blanked)", int(out2.isna().sum()),
          "extra NaNs from one blanked volume bar", int(out2.isna().sum() - out.isna().sum()))

    print("== scale invariance, k=1e6 (far beyond x8/x64)")
    big = vcnt_20(vol * 1_000_000.0)
    print("bit-identical:", (big.dropna() == out.dropna()).all() and big.isna().equals(out.isna()))


if __name__ == "__main__":
    main()
