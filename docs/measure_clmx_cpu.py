# -*- coding: utf-8 -*-
"""How much of `clmx` is CPU-kernel dependent, and does
`tests/test_clmx.py` survive both configurations?

    python docs/measure_clmx_cpu.py native            # this machine
    python docs/measure_clmx_cpu.py disable            # CI's kernels
    python docs/measure_clmx_cpu.py disable pytest     # + the module
    python docs/measure_clmx_cpu.py features            # what this CPU has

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
import tests.test_clmx as T  # noqa: E402

clmx = T.clmx

print("NPY_DISABLE_CPU_FEATURES =",
      repr(os.environ.get("NPY_DISABLE_CPU_FEATURES", "")))

close, volume = T._frame(seed=4)
base = clmx(close, volume, length=120)
for col in T.COLS:
    fired = base[col].dropna()
    print(f"Gate C {col}: fires {len(fired)} of {len(close)}; distinct {fired.nunique()}; "
          f"range [{fired.min():.6f}, {fired.max():.6f}]")

for k in (8.0, 64.0):
    scaled_price = clmx(close * k, volume, length=120)
    scaled_vol = clmx(close, volume * k, length=120)
    for col in ("CLMX_UP_120", "CLMX_DN_120"):
        m = base[col].notna()
        exact = int((base[col][m].to_numpy() == scaled_price[col][m].to_numpy()).sum())
        print(f"Gate D x{k} {col} (price): bit-identical {exact} of {int(m.sum())}")
    m = base["CLMX_VOL_120"].notna()
    exact = int((base["CLMX_VOL_120"][m].to_numpy() == scaled_vol["CLMX_VOL_120"][m].to_numpy()).sum())
    print(f"Gate D x{k} CLMX_VOL_120 (volume): bit-identical {exact} of {int(m.sum())}")

for k in (10.0, 3.7):
    scaled_price = clmx(close * k, volume, length=120)
    scaled_vol = clmx(close, volume * k, length=120)
    for col in ("CLMX_UP_120", "CLMX_DN_120"):
        m = base[col].notna()
        diff = (base[col][m] - scaled_price[col][m]).abs()
        print(f"Gate D x{k} {col} (price): max|diff| {diff.max():.3e}")
    m = base["CLMX_VOL_120"].notna()
    diff = (base["CLMX_VOL_120"][m] - scaled_vol["CLMX_VOL_120"][m]).abs()
    print(f"Gate D x{k} CLMX_VOL_120 (volume): max|diff| {diff.max():.3e}")

if len(sys.argv) > 2 and sys.argv[2] == "pytest":
    import pytest  # noqa: E402
    raise SystemExit(pytest.main(["-q", "tests/test_clmx.py"]))
