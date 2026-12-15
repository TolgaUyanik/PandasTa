# -*- coding: utf-8 -*-
"""ENVK-22 receipt numbers. Every number in docs/ElderEnvelopeMeasured.md's
"Gates" and "Synthetic reachability" sections is printed by this script, run
as `python docs/measure_elder_envelope.py`. Same synthetic frame construction
as tests/test_elder_envelope.py's `_frame`.

Only `ENVK_22_100` is measured here: `ENVPOS_22_100` was removed after Gate E
measured it STRUCK (see docs/ElderEnvelopeMeasured.md).
"""
import numpy as np
import pandas as pd

from pandas_ta.overlap.elder_envelope import elder_envelope

N = 700
LENGTH, WINDOW = 22, 100
FIRST_VALID = LENGTH + WINDOW - 2


def frame(n=N, seed=0):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.015, n)))
    high = close * (1.0 + rng.uniform(0.0, 0.01, n))
    low = close * (1.0 - rng.uniform(0.0, 0.01, n))
    idx = pd.RangeIndex(n)
    return pd.DataFrame({"high": high, "low": low, "close": close}, index=idx)


def main():
    import sys
    print(f"pandas {pd.__version__}, numpy {np.__version__}, Python {sys.version.split()[0]}")
    f = frame()
    k = elder_envelope(f["high"], f["low"], f["close"])

    print(f"n bars: {N}, first valid (0-based): {k.first_valid_index()} "
          f"(expected {FIRST_VALID})")
    print(f"ENVK:   non-NaN {k.notna().sum()}, distinct {k.nunique()}, "
          f"min {k.min():.6f}, max {k.max():.6f}, zero {int((k == 0).sum())}")

    # Gate D: scale-free, measured max abs diff
    for factor in (8.0, 64.0):
        o = elder_envelope(f["high"] * factor, f["low"] * factor, f["close"] * factor)
        d = (o.dropna().to_numpy() - k.dropna().to_numpy())
        print(f"scale x{factor} ENVK_{LENGTH}_{WINDOW}: max abs diff {np.abs(d).max() if len(d) else 0.0}")
    for factor in (10.0, 3.7):
        o = elder_envelope(f["high"] * factor, f["low"] * factor, f["close"] * factor)
        d = (o.dropna().to_numpy() - k.dropna().to_numpy())
        print(f"scale x{factor} ENVK_{LENGTH}_{WINDOW}: max abs diff {np.abs(d).max() if len(d) else 0.0}")

    # Gate B: future-perturbation, cuts tried
    cuts = list(range(FIRST_VALID + 30, N - 20, 25))
    print(f"Gate B cuts tried: {len(cuts)} ({cuts[0]}..{cuts[-1]})")

    # Flat-price ENVK == 0
    flatn = 200
    flat = pd.Series([100.0] * flatn)
    fk = elder_envelope(flat, flat, flat)
    print(f"flat price ({flatn} bars): ENVK==0 bars {int((fk == 0).sum())} of {fk.notna().sum()} settled")


if __name__ == "__main__":
    main()
