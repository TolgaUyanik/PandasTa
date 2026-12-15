# -*- coding: utf-8 -*-
"""Run `tests/test_stetsonj_pv_20.py` with numpy's `AVX512F`, `AVX512_SKX`,
`AVX2` and `FMA3` dispatch disabled -- the list issue-solver re-runs port
test modules under, standing in for a GitHub runner without AVX-512.

    python docs/measure_stetsonj_pv_20_cpu.py

`NPY_DISABLE_CPU_FEATURES` is read by numpy during its CPU-dispatch init,
so it has to be in the environment BEFORE numpy is imported -- hence this
file rather than an env-prefixed command.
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
    print(f"NPY_DISABLE_CPU_FEATURES = {os.environ['NPY_DISABLE_CPU_FEATURES']!r}")
    print(f"dispatchable features still enabled: {enabled}")
    for feature in ("AVX512F", "AVX512_SKX", "AVX2", "FMA3"):
        if feature in enabled:
            raise SystemExit(f"{feature} is still enabled -- the environment "
                             f"edit did not take, so this run proves nothing")
    raise SystemExit(pytest.main(["tests/test_stetsonj_pv_20.py", "-q", "--no-header"]))
