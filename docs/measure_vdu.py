# -*- coding: utf-8 -*-
"""Scratch measurement for `vdu` -- prints the numbers the test module and
VduMeasured.md pin, so they are copied from a run rather than guessed.
"""
import numpy as np
from pandas import Series
from scipy.stats import spearmanr

from pandas_ta.volume.maxvol_adv import maxvol_adv
from pandas_ta.volume.vdu import vdu


def _walk(n=1200, seed=11):
    rng = np.random.default_rng(seed)
    return Series(np.round(rng.lognormal(10.0, 0.6, n)))


def main():
    v = _walk()
    out = vdu(v)
    m = out.notna()
    print("nan count", int(out.isna().sum()))
    print("non-nan", int(m.sum()), "nunique", out[m].nunique())
    print("min", out.min(), "max", out.max())

    base = out
    for k in (10.0, 3.7):
        scaled = vdu(v * k)
        mm = base.notna()
        rel = ((scaled[mm] - base[mm]).abs() / base[mm].abs()).max()
        print(k, "max rel diff", rel)
    for k in (8.0, 64.0):
        scaled = vdu(v * k)
        mm = base.notna()
        print(k, "bit identical", bool((base[mm] == scaled[mm]).all()))

    adv = maxvol_adv(v)
    both = out.notna() & adv.notna()
    rho, _ = spearmanr(out[both], adv[both])
    print("vs maxvol_adv: n", int(both.sum()), "spearman rho", rho)


if __name__ == "__main__":
    main()
