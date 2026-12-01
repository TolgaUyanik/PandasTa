# -*- coding: utf-8 -*-
"""Run this port's tests (plus the required shared modules) with the CPU features a GitHub
runner lacks disabled, so a numpy kernel difference shows up here rather than only in CI.
`NPY_DISABLE_CPU_FEATURES` must be set BEFORE numpy is imported, so the subset this process
actually has is queried in a throwaway subprocess first, then disabled in the pytest subprocess.
Run: `python docs/measure_svdent_60_cpu.py`
"""
import os
import subprocess
import sys

TARGET = ("AVX512F", "AVX512_SKX", "AVX2", "FMA3")

TEST_MODULES = (
    "tests/test_svdent_60.py",
    "tests/test_readme_counts.py",
    "tests/test_altport2_ports.py",
    "tests/test_wiring_accessors.py",
    "tests/test_ml_companions.py",
    "tests/test_gate_e_ledger.py",
    "tests/test_pine_coverage_csv.py",
    "tests/test_prose_counts_match_the_csvs.py",
)


def present_features():
    code = (
        "import numpy; "
        "f = numpy.core._multiarray_umath.__cpu_features__; "
        "print(','.join(k for k in %r if f.get(k)))" % (TARGET,)
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    return out.stdout.strip()


def main():
    feats = present_features()
    print(f"CPU features present (of target set {TARGET}): {feats or '(none)'}")
    env = dict(os.environ)
    if feats:
        env["NPY_DISABLE_CPU_FEATURES"] = feats
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", *TEST_MODULES], env=env)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
