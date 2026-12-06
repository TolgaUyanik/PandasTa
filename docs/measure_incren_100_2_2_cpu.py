# -*- coding: utf-8 -*-
"""Run `tests/test_incren_100_2_2.py` with the CPU-variant features CI's
runner lacks disabled, so a numpy-kernel difference surfaces here rather
than only on CI.

    python docs/measure_incren_100_2_2_cpu.py

`NPY_DISABLE_CPU_FEATURES` must be set BEFORE numpy's first import, so this
script never imports numpy itself: it spawns one subprocess to read
`numpy.core._multiarray_umath.__cpu_features__` (which features this machine
actually has -- numpy refuses to disable a feature the CPU lacks), then a
second subprocess with the environment variable set, running pytest.
"""
import subprocess
import sys

TARGET_FEATURES = ["AVX512F", "AVX512_SKX", "AVX2", "FMA3"]


def _features_present():
    code = (
        "import numpy as np\n"
        "have = np.core._multiarray_umath.__cpu_features__\n"
        "print(','.join(f for f in %r if have.get(f)))\n" % TARGET_FEATURES
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    present = [f for f in out.stdout.strip().split(",") if f]
    return present


def main():
    present = _features_present()
    print(f"CPU has, of the target set: {present}")
    if not present:
        print("Nothing to disable on this CPU; the target set is not present here.")
        disable = ""
    else:
        disable = " ".join(present)
    print(f"NPY_DISABLE_CPU_FEATURES={disable!r}")

    import os
    env = dict(os.environ, NPY_DISABLE_CPU_FEATURES=disable)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_incren_100_2_2.py"],
        env=env,
    )
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
