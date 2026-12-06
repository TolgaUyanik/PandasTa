# -*- coding: utf-8 -*-
"""HILL-250: run `tests/test_hill_250.py` with numpy's `AVX512F`, `AVX512_SKX`, `AVX2` and `FMA3`
dispatch disabled -- the list issue-solver re-runs port test modules under, standing in for a
GitHub runner without AVX-512.

⚠ That is those four features, not "non-AVX kernels": the run prints the dispatchable features
that are STILL enabled, so the claim cannot drift from what was actually turned off.

    python docs/measure_hill_250_cpu.py

`NPY_DISABLE_CPU_FEATURES` is read by numpy during its CPU-dispatch init, so it has to be in the
environment BEFORE numpy is imported -- hence this file rather than a flag. It sets the variable,
imports numpy (asserting that the dispatch actually took), and runs the module's tests in process.

Why it matters here: this module's own docstring documents a measured ~1 ULP (4.44e-16) floating
difference between calls on bit-identical input, traced to which SIMD path numpy's vectorised
mean-of-logs reduction takes for a given call's memory layout (docs/Hill250Measured.md, Gate B).
Every numeric comparison in `tests/test_hill_250.py` already uses a 1e-9 tolerance for exactly
this reason, so this run turns "the tolerance is wide enough under a different SIMD dispatch"
from a claim into an actual measurement.
"""
import os
import sys

os.environ["NPY_DISABLE_CPU_FEATURES"] = "AVX512F AVX512_SKX AVX2 FMA3"

import numpy as np  # noqa: E402  (must follow the environment edit)
import pytest  # noqa: E402

if __name__ == "__main__":
    dispatchable = np.core._multiarray_umath.__cpu_dispatch__ if hasattr(
        np.core._multiarray_umath, "__cpu_dispatch__") else []
    enabled = [f for f in dispatchable
               if np.core._multiarray_umath.__cpu_features__.get(f)]
    print(f"numpy {np.__version__}")
    print(f"NPY_DISABLE_CPU_FEATURES = "
          f"{os.environ['NPY_DISABLE_CPU_FEATURES']!r}")
    print(f"dispatchable features still enabled: {enabled}")
    for feature in ("AVX512F", "AVX512_SKX", "AVX2", "FMA3"):
        if feature in enabled:
            raise SystemExit(f"{feature} is still enabled -- the environment "
                             f"edit did not take, so this run proves nothing")
    sys.exit(pytest.main(["tests/test_hill_250.py", "-q", "--no-header"]))
