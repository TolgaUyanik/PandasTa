# -*- coding: utf-8 -*-
"""How much of `ddays` is CPU-kernel dependent, and does
`tests/test_ddays.py` survive both configurations?

    python docs/measure_ddays_cpu.py native            # this machine
    python docs/measure_ddays_cpu.py disable            # CI's kernels
    python docs/measure_ddays_cpu.py disable pytest     # + the module
    python docs/measure_ddays_cpu.py features            # what this CPU has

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
import tests.test_ddays as T  # noqa: E402

ddays = T.ddays

print("NPY_DISABLE_CPU_FEATURES =",
      repr(os.environ.get("NPY_DISABLE_CPU_FEATURES", "")))

close = T._walk(900)
volume = T._volume(900)
base = ddays(close, volume)
fired = base.dropna()
print(f"Gate C: fires {len(fired)} of {len(close)}; distinct {fired.nunique()}; "
      f"min {fired.min():.6f}; max {fired.max():.6f}")

m = base.notna()
for k in (8.0, 64.0, 10.0, 3.7):
    scaled_price = ddays(close * k, volume)
    scaled_vol = ddays(close, volume * k)
    diff_p = (base[m] - scaled_price[m]).abs()
    diff_v = (base[m] - scaled_vol[m]).abs()
    print(f"Gate D x{k} price: max|diff| {diff_p.max():.3e}; "
          f"volume: max|diff| {diff_v.max():.3e}")

if len(sys.argv) > 2 and sys.argv[2] == "pytest":
    import pytest  # noqa: E402
    raise SystemExit(pytest.main(["-q", "tests/test_ddays.py"]))
