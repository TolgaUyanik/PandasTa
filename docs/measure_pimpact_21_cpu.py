# -*- coding: utf-8 -*-
"""Run `pimpact_21`'s test module with the CPU features a GitHub Actions
runner lacks (no AVX-512) disabled, per CLAUDE.md's CPU-variant rule. Sets
NPY_DISABLE_CPU_FEATURES before numpy is imported (an env-prefixed shell
command is not an allowed one in this session), then prints
numpy.core._multiarray_umath.__cpu_features__ before and the pytest exit code
after, so the run is self-verifying.
"""
import os

TARGET = ["AVX512F", "AVX512_SKX", "AVX2", "FMA3"]

if __name__ == "__main__":
    import numpy as np

    have = np.core._multiarray_umath.__cpu_features__
    present = [f for f in TARGET if have.get(f)]
    os.environ["NPY_DISABLE_CPU_FEATURES"] = " ".join(present)
    print("this CPU has:", {f: have.get(f) for f in TARGET})
    print("disabling:", present)

    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_pimpact_21.py"],
        env=os.environ,
    )
    print("pytest exit code:", result.returncode)
