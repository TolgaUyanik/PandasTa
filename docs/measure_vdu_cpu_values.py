# -*- coding: utf-8 -*-
"""Same numbers as `measure_vdu.py`, but with numpy's AVX512F/AVX512_SKX/
AVX2/FMA3 kernels disabled (CLAUDE.md, "Tests must pass on CI's CPUs too").
The env var must be set before numpy is imported.
"""
import os

os.environ["NPY_DISABLE_CPU_FEATURES"] = "AVX512F AVX512_SKX AVX2 FMA3"

import numpy as np  # noqa: E402
from pandas import Series  # noqa: E402

from pandas_ta.volume.vdu import vdu  # noqa: E402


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
    for k in (10.0, 3.7):
        scaled = vdu(v * k)
        mm = out.notna()
        rel = ((scaled[mm] - out[mm]).abs() / out[mm].abs()).max()
        print(k, "max rel diff", rel)
    for k in (8.0, 64.0):
        scaled = vdu(v * k)
        mm = out.notna()
        print(k, "bit identical", bool((out[mm] == scaled[mm]).all()))


if __name__ == "__main__":
    main()
