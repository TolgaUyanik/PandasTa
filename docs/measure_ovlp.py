# -*- coding: utf-8 -*-
"""Prints every number in docs/OvlpMeasured.md (issue #514).

Run from the repo root:  python docs/measure_ovlp.py
Uses the synthetic frames of tests/test_ovlp.py; real-data Gate C and Gate E
are owner-only.
"""
import os
import platform
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pandas_ta.candles.ovlp import ovlp  # noqa: E402
from pandas_ta.candles.cdl_inside import cdl_inside  # noqa: E402
from pandas_ta.candles.rd_outside_bar import rd_outside_bar  # noqa: E402
from tests.test_ovlp import (FRAMES, _hl, _loop, _mutant, _prior_mutant,  # noqa: E402
                             _reach, _same)


def section(title):
    print(f"\n## {title}")


def main():
    print(f"python {platform.python_version()}, pandas {pd.__version__}, "
          f"numpy {np.__version__}, {platform.machine()}")

    section("Gate A: hand-built bars (prior bar = (10, 8))")
    cases = [("inside", (9.5, 8.5)), ("gap up", (12.0, 11.0)), ("gap down", (7.0, 6.0)),
             ("engulfing", (13.0, 6.0)), ("partial", (11.0, 9.0)),
             ("touching", (12.0, 10.0)), ("flat", (9.0, 9.0))]
    for name, bar in cases:
        out = ovlp(*_hl([(10.0, 8.0), bar]))
        print(f"{name:10s} H/L {bar}: first bar {out.iloc[0]!r}, OVLP {out.iloc[1]!r}")

    section("Gate A: module vs independent per-bar loop")
    for name in sorted(FRAMES):
        high, low = FRAMES[name]()
        col, ref = ovlp(high, low).rename(None), _loop(high, low)
        print(f"{name:13s} bars {len(col)}, bit-equal incl. NaN mask: {_same(col, ref)}")

    section("Gate B: causality (bars before a cut moved when only bars >= cut change)")
    for name in sorted(FRAMES):
        high, low = FRAMES[name]()
        print(f"{name:13s} real module reach {_reach(ovlp, high, low)}, "
              f"result-shift mutant reach {_reach(_mutant(), high, low)}, "
              f"prior-bar mutant reach {_reach(_prior_mutant(), high, low)}")

    section("Gate D: scale-free")
    for name in sorted(FRAMES):
        high, low = FRAMES[name]()
        base = ovlp(high, low)
        parts = []
        for f in (8.0, 64.0):
            parts.append(f"x{f:g} bit-identical {_same(ovlp(high * f, low * f), base)}")
        for f in (10.0, 3.7):
            out = ovlp(high * f, low * f)
            m = base.notna()
            absd = float((out[m] - base[m]).abs().max())
            nz = m & (base != 0)
            reld = float(((out[nz] - base[nz]) / base[nz]).abs().max())
            parts.append(f"x{f:g} masks equal {out.isna().equals(base.isna())}, "
                         f"max |abs diff| {absd:.3e}, max |rel diff| {reld:.3e}")
        print(f"{name:13s} fires {int(base.notna().sum())} of {len(base)}; " + "; ".join(parts))

    section("Range and ties (Gate E's Spearman must handle these)")
    for name in sorted(FRAMES):
        out = ovlp(*FRAMES[name]())
        v = out.dropna()
        z, o = int((v == 0).sum()), int((v == 1).sum())
        print(f"{name:13s} NaN {int(out.isna().sum())}, valued {len(v)}, "
              f"min {v.min()!r}, max {v.max()!r}, "
              f"exact 0: {z} ({z / len(v):.2%}), exact 1: {o} ({o / len(v):.2%}), "
              f"distinct values {v.nunique()}")

    section("Nearest neighbours (synthetic frames, NOT Gate E)")
    for name in sorted(FRAMES):
        high, low = FRAMES[name]()
        o = ovlp(high, low)
        inside = cdl_inside(high, high, low, low, asbool=True).astype(float)
        outside = rd_outside_bar(high, low)
        x = pd.concat({"ovlp": o, "inside": inside, "outside": outside}, axis=1).dropna()
        rho = x.corr(method="spearman")
        one, ins = x["ovlp"] == 1.0, x["inside"] == 1.0
        # equal high or equal low with the prior bar (Pine isIB() counts these as inside)
        eq = ((high == high.shift(1)) | (low == low.shift(1))).reindex(x.index)
        print(f"{name:13s} bars {len(x)}, spearman rho vs CDL_INSIDE {rho.loc['ovlp', 'inside']:.4f}, "
              f"vs RD_OUTSIDE_BAR {rho.loc['ovlp', 'outside']:.4f}; "
              f"OVLP==1 {int(one.sum())}, strict inside {int(ins.sum())}, "
              f"OVLP==1 and not strict inside {int((one & ~ins).sum())}, "
              f"strict inside and OVLP!=1 {int((ins & ~one).sum())}; "
              f"OVLP==1 and not strict inside with equal high or low {int((one & ~ins & eq).sum())}")


if __name__ == "__main__":
    main()
