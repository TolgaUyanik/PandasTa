# -*- coding: utf-8 -*-
"""Run `vdu`'s test module with numpy's AVX512F/AVX512_SKX/AVX2/FMA3 kernels
disabled, to match a GitHub runner's CPUs (CLAUDE.md, "Tests must pass on
CI's CPUs too"). The env var must be set before numpy is imported.
"""
import os
import sys

os.environ["NPY_DISABLE_CPU_FEATURES"] = "AVX512F AVX512_SKX AVX2 FMA3"

import pytest  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(pytest.main(["-q", "tests/test_vdu.py"]))
