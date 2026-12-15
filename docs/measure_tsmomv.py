# -*- coding: utf-8 -*-
"""Prints the exact numbers quoted in docs/TsmomvMeasured.md for
`pandas_ta.momentum.tsmomv`. Synthetic frame only (Gate E, the
real-data measurement, is run by the launcher after this session)."""
import numpy as np
from pandas import Series

from pandas_ta.momentum.tsmomv import tsmomv


def _walk(n=900, seed=17, sigma=0.015):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n)))
    return Series(close)


def main():
    close = _walk()
    out = tsmomv(close)
    n = len(out)
    fires = int(out.notna().sum())
    nunique = int(out.dropna().nunique())
    print(f"n={n} fires={fires} ({100 * fires / n:.2f}%) nunique={nunique}")
    print(f"first_valid_index={out.first_valid_index()}")
    print(f"min={out.min():.6f} max={out.max():.6f} median={out.median():.6f}")
    vals = sorted(out.dropna().unique().tolist())
    print(f"distinct values: {vals}")

    # Gate A: hand-derived example, length1=1, length2=2, length3=3.
    hand = Series([100.0, 105.0, 95.0, 100.0, 100.0, 120.0, 80.0, 100.0, 110.0, 90.0])
    hand_out = tsmomv(hand, length1=1, length2=2, length3=3)
    print("hand-derived (1, 2, 3):", hand_out.tolist())

    # Gate A: independent per-bar loop at the shipped defaults.
    c = close.values
    for t in (300, 500, 700, 899):
        s1 = np.sign(c[t] - c[t - 63])
        s2 = np.sign(c[t] - c[t - 126])
        s3 = np.sign(c[t] - c[t - 252])
        expected = (s1 + s2 + s3) / 3
        print(f"t={t} module={out.iloc[t]:.9f} loop={expected:.9f}")

    # Gate D: scale invariance.
    m = out.notna()
    for k in (8.0, 64.0, 10.0, 3.7):
        scaled = tsmomv(close * k)
        mask_match = bool((out.isna() == scaled.isna()).all())
        bit_identical = bool((out[m] == scaled[m]).all())
        max_diff = float((out[m] - scaled[m]).abs().max())
        print(f"x{k} close bit-identical={bit_identical} max|diff|={max_diff} "
              f"nan-mask-match={mask_match}")

    # Gate B: future-perturbation leak count, real module vs. a mutant that
    # reads all three horizons ahead instead of behind -- see
    # tests/test_tsmomv.py for the exec'd mutant.
    def mutant(c_):
        s1 = np.sign(c_ - c_.shift(-63))
        s2 = np.sign(c_ - c_.shift(-126))
        s3 = np.sign(c_ - c_.shift(-252))
        return (s1 + s2 + s3) / 3

    base_close = _walk(1600)
    other_close = _walk(1600, seed=99)
    offsets = range(400, 1225, 25)

    def leaks(fn):
        base = fn(base_close)
        hits = 0
        for j in offsets:
            pc = base_close.copy()
            pc.iloc[j:] = other_close.iloc[j:].values
            o = fn(pc)
            a, b = base.iloc[:j], o.iloc[:j]
            if not (a.isna() == b.isna()).all():
                hits += 1
                continue
            mm = a.notna()
            if (a[mm] != b[mm]).any():
                hits += 1
        return hits

    print(f"real-module leaks: {leaks(tsmomv)} of {len(offsets)}")
    print(f"mutant leaks: {leaks(mutant)} of {len(offsets)}")


if __name__ == "__main__":
    main()
