# -*- coding: utf-8 -*-
"""LYAPR-100: run `tests/test_lyapr_100.py` with numpy's `AVX512F`,
`AVX512_SKX`, `AVX2` and `FMA3` dispatch disabled -- the list issue-solver
re-runs port test modules under, standing in for a GitHub runner without
AVX-512.

⚠ That is those four features, not "non-AVX kernels": the run prints the
dispatchable features that are STILL enabled, so the claim cannot drift from
what was actually turned off.

    python docs/measure_lyapr_100_cpu.py

`NPY_DISABLE_CPU_FEATURES` is read by numpy during its CPU-dispatch init, so
it has to be in the environment BEFORE numpy is imported -- hence this file
rather than a flag. It sets the variable, imports numpy (asserting that the
dispatch actually took), and runs the module's tests in process.

Why the exposure is bounded. The module's own arithmetic is `np.log`,
`np.sqrt`, a squared difference and a sum -- all candidates for a dispatched
kernel on the frames' generated closes (`np.exp`/`np.cumsum`), so last-bit
differences between CPU kernels can reach the distance matrix and the OLS
slope. Gate A's tolerance (`1e-9`) and Gate D's non-power-of-two tolerance
(`rtol=1e-6`) are written as bands for exactly this reason, not as an exact
count; the bit-identical x8/x64 assertions rest on the return's own
`(k*a)/(k*b) == a/b` cancellation, which is independent of which kernel
computes the surrounding `log`/`sqrt`.
"""
import os
import sys

os.environ["NPY_DISABLE_CPU_FEATURES"] = "AVX512F AVX512_SKX AVX2 FMA3"

import numpy as np  # noqa: E402  (must follow the environment edit)
import pytest  # noqa: E402

if __name__ == "__main__":
    dispatch = np.core._multiarray_umath.__cpu_dispatch__ if hasattr(
        np.core._multiarray_umath, "__cpu_dispatch__") else []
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
    sys.exit(pytest.main(["tests/test_lyapr_100.py", "-q", "--no-header"]))
