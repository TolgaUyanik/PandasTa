# -*- coding: utf-8 -*-
"""Run `dempivot`'s tests with the numpy CPU kernels CI's GitHub runner lacks
disabled (AVX512F, AVX512_SKX, AVX2, FMA3 -- the set this machine has), per
CLAUDE.md's "Tests must pass on CI's CPUs too". `NPY_DISABLE_CPU_FEATURES` is
read by numpy at import time, so disabling it only works in a fresh process:
this script reads which of the four this CPU actually has (numpy refuses to
disable one it lacks), then runs the suite in a subprocess with only that
subset named.

    python docs/measure_dempivot_cpu.py
"""
import os
import subprocess
import sys

TARGET = ("AVX512F", "AVX512_SKX", "AVX2", "FMA3")


def _available():
    import numpy as np
    feats = np.core._multiarray_umath.__cpu_features__
    return [name for name in TARGET if feats.get(name)]


def main():
    disable = _available()
    print(f"this CPU has: {' '.join(disable) if disable else '(none of the four)'}")
    print(f"disabling via NPY_DISABLE_CPU_FEATURES={' '.join(disable)!r}")
    env = dict(os.environ)
    env["NPY_DISABLE_CPU_FEATURES"] = " ".join(disable)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q",
         "tests/test_dempivot.py",
         "tests/test_wiring_accessors.py",
         "tests/test_gate_e_ledger.py"],
        env=env,
    )
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
