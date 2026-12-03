# -*- coding: utf-8 -*-
"""RSICHG: run `tests/test_rsichg.py` with numpy's `AVX512F`, `AVX512_SKX`,
`AVX2` and `FMA3` dispatch disabled -- the list issue-solver re-runs port
test modules under, standing in for a GitHub runner without AVX-512.

    python docs/measure_rsichg_cpu.py

`NPY_DISABLE_CPU_FEATURES` is read by numpy during its CPU-dispatch init,
so it has to be in the environment BEFORE numpy is imported -- hence this
file rather than a flag.

Why it matters here: the frames are built with `np.exp`/`np.cumsum`, so a
reduced kernel can move a price in its last bits, and both the module's
`rma`-based RSI and its rolling `std` carry that through. The module's own
tests already treat x10/x3.7 rescales and the Gate A oracle as
tolerance-bound (1e-9 / 1e-7), never bit-equal, so a CPU-dispatch change is
expected to move the same last bits those tolerances already cover.
"""
import os

os.environ["NPY_DISABLE_CPU_FEATURES"] = "AVX512F AVX512_SKX AVX2 FMA3"

import numpy as np  # noqa: E402  (must follow the environment edit)
import pytest  # noqa: E402

if __name__ == "__main__":
    dispatch = getattr(np.core._multiarray_umath, "__cpu_dispatch__", [])
    enabled = [f for f in dispatch
               if np.core._multiarray_umath.__cpu_features__.get(f)]
    print(f"numpy {np.__version__}")
    print(f"NPY_DISABLE_CPU_FEATURES = "
          f"{os.environ['NPY_DISABLE_CPU_FEATURES']!r}")
    print(f"dispatchable features still enabled: {enabled}")
    for feature in ("AVX512F", "AVX512_SKX", "AVX2", "FMA3"):
        if feature in enabled:
            raise SystemExit(f"{feature} is still enabled -- the environment "
                             f"edit did not take, so this run proves nothing")
    raise SystemExit(pytest.main(["tests/test_rsichg.py", "-q", "--no-header"]))
