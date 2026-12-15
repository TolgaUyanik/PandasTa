# -*- coding: utf-8 -*-
"""How much of `basedepth` is CPU-kernel dependent, and does
`tests/test_basedepth.py` survive both configurations?

    python docs/measure_basedepth_cpu.py native            # this machine
    python docs/measure_basedepth_cpu.py disable            # CI's kernels
    python docs/measure_basedepth_cpu.py disable pytest     # + the module
    python docs/measure_basedepth_cpu.py features            # what this CPU has

`disable` sets `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` --
numpy's kernels on a GitHub runner without AVX-512. The variable has to be
set BEFORE numpy is imported, which is why this is a script rather than a
test; `pytest` as a second argument then runs the port's test module in the
same process, under those kernels. numpy refuses to disable a feature the
CPU does not have, so `features` prints this machine's own
`__cpu_features__` for the four names first.
"""
import os
import sys

if len(sys.argv) > 1 and sys.argv[1] == "disable":
    os.environ["NPY_DISABLE_CPU_FEATURES"] = "AVX512F AVX512_SKX AVX2 FMA3"

import numpy as np  # noqa: E402

if len(sys.argv) > 1 and sys.argv[1] == "features":
    feats = np.core._multiarray_umath.__cpu_features__
    for name in ("AVX512F", "AVX512_SKX", "AVX2", "FMA3"):
        print(f"{name}: {feats.get(name)}")
    raise SystemExit(0)

sys.path.insert(0, os.getcwd())
import tests.test_basedepth as T  # noqa: E402

basedepth = T.basedepth

print("NPY_DISABLE_CPU_FEATURES =",
      repr(os.environ.get("NPY_DISABLE_CPU_FEATURES", "")))

high, low = T._walk(seed=4)
base = basedepth(high, low, length=35)
fired = base.dropna()
print(f"Gate C: fires {len(fired)} of {len(high)}; distinct {fired.nunique()}; "
      f"range [{fired.min():.6f}, {fired.max():.6f}]")

for k in (8.0, 64.0):
    scaled = basedepth(high * k, low * k, length=35)
    m = base.notna()
    exact = int((base[m].to_numpy() == scaled[m].to_numpy()).sum())
    print(f"Gate D x{k}: NaN masks equal {(base.isna() == scaled.isna()).all()}; "
          f"bit-identical {exact} of {int(m.sum())}")

for k in (10.0, 3.7):
    scaled = basedepth(high * k, low * k, length=35)
    m = base.notna()
    diff = (base[m] - scaled[m]).abs()
    print(f"Gate D x{k}: max|diff| {diff.max():.3e}")

if len(sys.argv) > 2 and sys.argv[2] == "pytest":
    import pytest  # noqa: E402
    raise SystemExit(pytest.main(["-q", "tests/test_basedepth.py"]))
