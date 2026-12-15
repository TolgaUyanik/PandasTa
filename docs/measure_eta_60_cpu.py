# -*- coding: utf-8 -*-
"""ETA-60: run `tests/test_eta_60.py` with numpy's `AVX512F`, `AVX512_SKX`,
`AVX2` and `FMA3` dispatch disabled -- the list issue-solver re-runs port
test modules under, standing in for a GitHub runner without AVX-512.

⚠ That is those four features, not "non-AVX kernels": the run prints the
dispatchable features that are STILL enabled, so the claim cannot drift from
what was actually turned off.

    python docs/measure_eta_60_cpu.py

`NPY_DISABLE_CPU_FEATURES` is read by numpy during its CPU-dispatch init, so
it has to be in the environment BEFORE numpy is imported -- hence this file
rather than a flag. It sets the variable, imports numpy (asserting that the
dispatch actually took), and runs the module's tests in process.

Why it matters here: `ln`, the rolling sample variance and the rolling mean
of squared differences are all numpy/pandas reductions whose last bits can
move with the SIMD width. The module's own Gate D test is already a
tolerance (`rtol=1e-9`) at EVERY scale factor including x8/x64 -- unlike
`ts_ac1_60`/`tf_autocorr_1e_60`, this column was never claimed bit-identical
at a power-of-two rescale (see the module docstring) -- so this script is
what turns "the tolerance is wide enough on this CPU too" into a run rather
than a claim.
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
    sys.exit(pytest.main(["tests/test_eta_60.py", "-q", "--no-header"]))
