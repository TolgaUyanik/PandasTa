# -*- coding: utf-8 -*-
"""ENVK-22 CPU-variant check. Sets NPY_DISABLE_CPU_FEATURES to the subset of
AVX512F AVX512_SKX AVX2 FMA3 this machine actually has (numpy refuses to
disable a feature the CPU lacks), BEFORE numpy is imported, then runs this
port's test module plus the wiring/ledger guards under that restriction --
reproducing a GitHub Actions runner without AVX-512, per CLAUDE.md.
"""
import os
import subprocess
import sys

CANDIDATES = ["AVX512F", "AVX512_SKX", "AVX2", "FMA3"]


def _supported():
    import numpy as np
    feats = np.core._multiarray_umath.__cpu_features__
    return [f for f in CANDIDATES if feats.get(f)]


def main():
    have = _supported()
    print(f"CPU has (of the candidates): {have}")
    env = dict(os.environ)
    env["NPY_DISABLE_CPU_FEATURES"] = " ".join(have)
    cmd = [sys.executable, "-m", "pytest", "-q",
           "tests/test_elder_envelope.py",
           "tests/test_readme_counts.py",
           "tests/test_altport2_ports.py",
           "tests/test_wiring_accessors.py",
           "tests/test_ml_companions.py",
           "tests/test_gate_e_ledger.py",
           "tests/test_pine_coverage_csv.py",
           "tests/test_prose_counts_match_the_csvs.py"]
    print(f"NPY_DISABLE_CPU_FEATURES={env['NPY_DISABLE_CPU_FEATURES']!r}")
    result = subprocess.run(cmd, env=env)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
