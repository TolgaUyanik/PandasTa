# -*- coding: utf-8 -*-
"""One-off measurement: how close to bit-identical is `svdent_60` under a price rescale.

Not a test -- a receipt-building script (docs/Svdent60Measured.md, Gate D). Run:
    python docs/measure_svdent_60_scale.py
"""
import numpy as np
import pandas as pd

from pandas_ta.statistics.svdent_60 import svdent_60


def returns_form_check(f=8.0):
    """The module computes `r = np.log(c[1:] / c[:-1])`, a single RATIO under one `np.log` call,
    not a difference of two separate `np.log` calls (`np.log(c)[1:] - np.log(c)[:-1]`, kept here
    only for contrast). Measures whether each form is bit-identical under a power-of-two rescale,
    on the returns themselves (not the column) -- the claim the Gate D writeup in
    `docs/Svdent60Measured.md` and `svdent_60.__doc__` rests on."""
    rng = np.random.default_rng(0)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 600)))
    diff_form_bit_eq = bool((np.log(f * c)[1:] - np.log(f * c)[:-1]
                              == np.log(c)[1:] - np.log(c)[:-1]).all())
    ratio_form_bit_eq = bool((np.log((f * c)[1:] / (f * c)[:-1])
                               == np.log(c[1:] / c[:-1])).all())
    print(f"returns form check at x{f}: ratio-of-closes bit_equal={ratio_form_bit_eq} "
          f"(what the module computes) difference-of-logs bit_equal={diff_form_bit_eq} "
          f"(NOT what the module computes, kept for contrast)")


def main():
    returns_form_check(8.0)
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
