# -*- coding: utf-8 -*-
"""Run `tests/test_hjorthmob_60.py` with this CPU's AVX-512/AVX2/FMA3 kernels
disabled, so the suite is also checked under the numpy kernel set a
GitHub Actions runner has (no AVX-512). `NPY_DISABLE_CPU_FEATURES` must be
set before numpy is imported, hence the subprocess re-exec (CLAUDE.md,
"Tests must pass on CI's CPUs too")."""
import os
import subprocess
import sys

CANDIDATES = ["AVX512F", "AVX512_SKX", "AVX2", "FMA3"]


def main():
    import numpy as np
    present = [f for f in CANDIDATES if np.core._multiarray_umath.__cpu_features__.get(f)]
    print(f"this CPU has: {present}")
    env = dict(os.environ, NPY_DISABLE_CPU_FEATURES=" ".join(present))
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_hjorthmob_60.py"], env=env)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
