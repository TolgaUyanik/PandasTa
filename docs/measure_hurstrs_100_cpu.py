# -*- coding: utf-8 -*-
"""Run tests/test_hurstrs_100.py with the CPU features a GitHub-runner-like
CPU lacks disabled (NPY_DISABLE_CPU_FEATURES must be set before numpy is
imported, so this wrapper sets it, then imports numpy to confirm which of
the requested features this CPU actually has, before handing off to pytest).
"""
import os
import subprocess
import sys

WANTED = ["AVX512F", "AVX512_SKX", "AVX2", "FMA3"]
os.environ["NPY_DISABLE_CPU_FEATURES"] = " ".join(WANTED)

import numpy as np

have = np.core._multiarray_umath.__cpu_features__
present = [f for f in WANTED if have.get(f)]
print("CPU has of the wanted set:", present, flush=True)
os.environ["NPY_DISABLE_CPU_FEATURES"] = " ".join(present)

result = subprocess.run(
    [sys.executable, "-m", "pytest", "-q", "tests/test_hurstrs_100.py"],
    env=os.environ,
)
sys.exit(result.returncode)
