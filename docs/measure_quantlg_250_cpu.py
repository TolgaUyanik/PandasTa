# -*- coding: utf-8 -*-
"""Re-run quantlg_250's test subset with the AVX-512/AVX2/FMA3 kernels this CPU has disabled, the
way a GitHub Actions runner (no AVX-512) would see it. Sets NPY_DISABLE_CPU_FEATURES before numpy
is ever imported (an env-prefixed shell command cannot do that here), then only disables features
this CPU actually has -- numpy refuses to disable one it lacks.

    python docs/measure_quantlg_250_cpu.py
"""
import os
import subprocess
import sys

WANTED = ["AVX512F", "AVX512_SKX", "AVX2", "FMA3"]


def main():
    import numpy as np
    have = np.core._multiarray_umath.__cpu_features__
    disable = [f for f in WANTED if have.get(f)]
    print(f"this CPU has: {sorted(f for f in WANTED if have.get(f))}")
    print(f"disabling: {disable}")

    env = dict(os.environ)
    env["NPY_DISABLE_CPU_FEATURES"] = " ".join(disable)
    args = [sys.executable, "-m", "pytest", "-q",
            "tests/test_quantlg_250.py",
            "tests/test_readme_counts.py",
            "tests/test_altport2_ports.py",
            "tests/test_wiring_accessors.py",
            "tests/test_ml_companions.py",
            "tests/test_gate_e_ledger.py",
            "tests/test_pine_coverage_csv.py",
            "tests/test_prose_counts_match_the_csvs.py"]
    proc = subprocess.run(args, env=env, cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
