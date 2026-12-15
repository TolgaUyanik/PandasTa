# -*- coding: utf-8 -*-
"""BOCPD-455: run `tests/test_bocpd.py` with numpy's `AVX512F`, `AVX512_SKX`, `AVX2` and `FMA3`
dispatch disabled -- the list issue-solver re-runs port test modules under, standing in for a
GitHub runner without AVX-512.

⚠ That is those four features, not "non-AVX kernels": the run prints the dispatchable features
that are STILL enabled, so the claim cannot drift from what was actually turned off.

    python docs/measure_bocpd_cpu.py

`NPY_DISABLE_CPU_FEATURES` is read by numpy during its CPU-dispatch init, so it has to be in the
environment BEFORE numpy is imported -- hence this file rather than a flag. It sets the
variable, imports numpy (asserting that the dispatch actually took), and runs the module's tests
in process.

Why it matters here: every per-bar step is a short numpy reduction (logsumexp's max/exp/sum, the
Lanczos log-gamma's elementwise ops) over an array of up to 253 run lengths, and a different SIMD
width changes their last bits. The test module's own tolerances are already tolerance-based
(1e-9 against the independent scalar loop, 1e-12 for the closed-form check, 1e-9 at Gate D's
x10/x3.7), except the x8/x64 rescale (bit-identical, a power-of-two price scale is an exact float
multiply feeding the SAME kernels) and the exactly-reproduced NaN masks, so this script is what
turns "the tolerances are wide enough" into a run rather than a claim.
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
    print(f"NPY_DISABLE_CPU_FEATURES = {os.environ['NPY_DISABLE_CPU_FEATURES']!r}")
    print(f"dispatchable features still enabled: {enabled}")
    for feature in ("AVX512F", "AVX512_SKX", "AVX2", "FMA3"):
        if feature in enabled:
            raise SystemExit(f"{feature} is still enabled -- the environment edit did not take, "
                              f"so this run proves nothing")
    sys.exit(pytest.main(["tests/test_bocpd.py", "-q", "--no-header"]))
