# -*- coding: utf-8 -*-
"""TSMOMV-3: run `tests/test_tsmomv.py` with numpy's `AVX512F`, `AVX512_SKX`,
`AVX2` and `FMA3` dispatch disabled -- the list issue-solver re-runs port test
modules under, standing in for a GitHub runner without AVX-512.

⚠ That is those four features, not "non-AVX kernels": the run prints the
dispatchable features that are STILL enabled, so the claim cannot drift from
what was actually turned off.

    python docs/measure_tsmomv_cpu.py

`NPY_DISABLE_CPU_FEATURES` is read by numpy during its CPU-dispatch init, so
it has to be in the environment BEFORE numpy is imported -- hence this file
rather than a flag. It sets the variable, imports numpy (asserting that the
dispatch actually took), and runs the module's tests in process.

Why it matters here: `tsmomv` is built entirely from `Series.shift`,
subtraction and `np.sign` -- no floating-point reduction whose last bit
depends on SIMD width. Its scale-free test asserts bit-identical equality at
the two power-of-two scales (x8/x64, exact float multiplies) and a 1e-9
tolerance at the other two (x10/x3.7, per CLAUDE.md's Gate D convention) --
see `test_power_of_two_price_scale_is_bit_identical` and
`test_other_scales_within_tolerance` in `tests/test_tsmomv.py`, and
`docs/TsmomvMeasured.md`'s Gate D row. So this run checks that both pass
identically under the disabled-dispatch environment too, not that every
scale is exact.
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
    sys.exit(pytest.main(["tests/test_tsmomv.py", "-q", "--no-header"]))
