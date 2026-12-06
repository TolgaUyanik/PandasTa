# -*- coding: utf-8 -*-
"""Print the hand-fixture (Gate A), Gate C synthetic, NaN-propagation, scale-free
tolerance and proxy-overlap numbers quoted in docs/TrmvMeasured.md.

    python docs/measure_trmv.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pandas_ta.volume.trmv import trmv  # noqa: E402
from pandas_ta.volatility.ttr_snr_20 import ttr_snr_20  # noqa: E402


def _env():
    print(f"pandas {pd.__version__}, numpy {np.__version__}, Python {sys.version.split()[0]}")


def walk(n=1200, seed=7, sigma=0.02, tick=0.01):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    spread = np.abs(rng.normal(0.0, 0.3, n))
    high, low = close + spread, close - spread
    if tick:
        close = np.round(close / tick) * tick
        high = np.round(high / tick) * tick
        low = np.round(low / tick) * tick
    volume = rng.integers(1e5, 1e6, n).astype(float)
    return pd.Series(high), pd.Series(low), pd.Series(close), pd.Series(volume)


def main():
    _env()

    print("== Gate A -- hand fixture (n=1, p=2, m=2, no wicks)")
    close = pd.Series([100.0, 103.0, 101.0, 108.0])
    volume = pd.Series([1000.0, 2000.0, 1500.0, 3000.0])
    out = trmv(close, close, close, volume, n=1, p=2, m=2)
    print("close ", close.tolist())
    print("volume", volume.tolist())
    print("TRMV  ", out.tolist())

    print("== Gate C -- synthetic, 1200 bars, seed 7, defaults n=10 p=20 m=60")
    high, low, close, volume = walk()
    out = trmv(high, low, close, volume)
    finite = out.dropna()
    print("finite", len(finite), "of", len(out))
    print("nunique", finite.nunique())
    print("min", finite.min(), "max", finite.max())
    print("positive", int((finite > 0).sum()), "negative", int((finite < 0).sum()),
          "zero", int((finite == 0).sum()))

    print("== NaN propagation -- one volume bar blanked at index 500")
    bad = volume.copy()
    bad.iloc[500] = np.nan
    out2 = trmv(high, low, close, bad)
    print("baseline NaN count", int(out.isna().sum()))
    print("blanked NaN count", int(out2.isna().sum()))
    print("extra NaNs", int(out2.isna().sum() - out.isna().sum()))

    print("== scale-free tolerance, x10 / x3.7, price axis and volume axis")
    base = trmv(high, low, close, volume)
    for k in (10.0, 3.7):
        price_scaled = trmv(high * k, low * k, close * k, volume)
        vol_scaled = trmv(high, low, close, volume * k)
        d_price = (base - price_scaled).abs().max()
        d_vol = (base - vol_scaled).abs().max()
        print(f"k={k}: price-axis max|diff|={d_price:.3e}, volume-axis max|diff|={d_vol:.3e}")

    print("== power-of-two scale, x8 / x64, price axis and volume axis (expect 0.0)")
    for k in (8.0, 64.0):
        price_scaled = trmv(high * k, low * k, close * k, volume)
        vol_scaled = trmv(high, low, close, volume * k)
        d_price = (base - price_scaled).abs().max()
        d_vol = (base - vol_scaled).abs().max()
        print(f"k={k}: price-axis max|diff|={d_price}, volume-axis max|diff|={d_vol}")

    print("== proxy overlap (NOT Gate E) -- one synthetic GBM walk, n=1200, seed 7")
    snr = ttr_snr_20(high, low, close)
    both = out.notna() & snr.notna()
    n_overlap = int(both.sum())
    rho = out[both].rank().corr(snr[both].rank())
    print(f"TRMV_10_20_60 vs {snr.name}: pooled n={n_overlap}, Spearman rho={rho:.4f}")


if __name__ == "__main__":
    main()
