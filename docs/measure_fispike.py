"""Measurements for docs/FispikeMeasured.md. Run: python docs/measure_fispike.py"""
import importlib
import math
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
from pandas import Series

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pandas_ta.volume.fispike import fispike

print(f"== Environment: python {sys.version.split()[0]}, pandas {pd.__version__}, numpy {np.__version__} ==")


def _close(n, seed=11, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _volume(n, seed=12):
    rng = np.random.default_rng(seed)
    return Series(rng.integers(1_000, 1_000_000, n).astype(float))


def _ref_fispike(close, volume, ema_length=2, window=44):
    c = close.to_numpy(dtype=float)
    v = volume.to_numpy(dtype=float)
    n = len(c)
    fi = [math.nan] * n
    for t in range(1, n):
        fi[t] = (c[t] - c[t - 1]) * v[t]
    valid = [t for t in range(n) if not math.isnan(fi[t])]
    f2 = [math.nan] * n
    if len(valid) >= ema_length:
        seed_idx = valid[ema_length - 1]
        f2[seed_idx] = sum(fi[i] for i in valid[:ema_length]) / ema_length
        alpha = 2.0 / (ema_length + 1)
        prev = f2[seed_idx]
        for t in range(seed_idx + 1, n):
            prev = math.nan if (math.isnan(prev) or math.isnan(fi[t])) \
                else alpha * fi[t] + (1.0 - alpha) * prev
            f2[t] = prev
    out = [math.nan] * n
    for t in range(window - 1, n):
        seg = f2[t - window + 1: t + 1]
        if any(math.isnan(x) for x in seg):
            continue
        ft = f2[t]
        if ft > 0:
            same = [x for x in seg if x > 0]
            out[t] = ft / (sum(same) / len(same))
        elif ft < 0:
            same = [-x for x in seg if x < 0]
            out[t] = ft / (sum(same) / len(same))
        else:
            out[t] = 0.0
    return out


print("== Gate A: hand fixture ==")
close = Series([100.0, 102.0, 101.0, 103.0, 104.0, 102.0, 105.0])
volume = Series([1000.0] * 7)
out = fispike(close, volume, ema_length=2, window=3)
expected = {4: 21 / 19, 5: -1.0, 6: 13 / 11}
for idx, exp in expected.items():
    print(f"  bar {idx}: module={out.iloc[idx]!r} hand={exp!r} diff={abs(out.iloc[idx] - exp):.3e}")

print("== Gate A: independent loop, 592 bars, defaults ==")
c592, v592 = _close(592), _volume(592)
ref = _ref_fispike(c592, v592)
mod = fispike(c592, v592).to_numpy()
ref_nan = np.isnan(np.array(ref, dtype=float))
mod_nan = np.isnan(mod)
print(f"  NaN masks equal: {(ref_nan == mod_nan).all()}")
m = ~ref_nan
print(f"  co-finite bars: {m.sum()}  max|diff|: {np.nanmax(np.abs(mod[m] - np.array(ref)[m])):.3e}")

print("== Gate C: reachability, 1200-bar seed-4 frame, defaults ==")
c1200, v1200 = _close(1200, seed=4), _volume(1200, seed=5)
r = fispike(c1200, v1200)
finite = r.dropna()
print(f"  n={len(r)} finite={len(finite)} leading_nan={r.isna().sum()}")
print(f"  distinct={finite.nunique()} min={finite.min():.6f} max={finite.max():.6f}")
print(f"  positive={int((finite > 0).sum())} negative={int((finite < 0).sum())} zero={int((finite == 0).sum())}")

print("== Gate D: scale-free ==")
base = fispike(c1200, v1200)
for label, k in [("close x8", 8.0), ("close x64", 64.0)]:
    other = fispike(c1200 * k, v1200)
    bm = base.notna()
    eq = (base[bm] == other[bm]).all() and (base.isna() == other.isna()).all()
    print(f"  {label}: bit-identical={eq}")
for label, k in [("volume x8", 8.0), ("volume x64", 64.0)]:
    other = fispike(c1200, v1200 * k)
    bm = base.notna()
    eq = (base[bm] == other[bm]).all() and (base.isna() == other.isna()).all()
    print(f"  {label}: bit-identical={eq}")
for label, scaled, k in [("close x10", "close", 10.0), ("close x3.7", "close", 3.7),
                          ("volume x10", "volume", 10.0), ("volume x3.7", "volume", 3.7)]:
    other = fispike(c1200 * k, v1200) if scaled == "close" else fispike(c1200, v1200 * k)
    bm = base.notna()
    nan_eq = (base.isna() == other.isna()).all()
    maxdiff = (base[bm] - other[bm]).abs().max()
    print(f"  {label}: nan_masks_equal={nan_eq} max|diff|={maxdiff:.3e}")

print("== Gate B: causality sweep ==")
CUTS = list(range(60, 1200 - 20, 25))


def _leaks(fn, close, volume, cuts):
    base = fn(close, volume)
    other_c, other_v = _close(len(close), seed=99), _volume(len(close), seed=98)
    hits = 0
    for cut in cuts:
        pc, pv = close.copy(), volume.copy()
        pc.iloc[cut:] = other_c.iloc[cut:].values
        pv.iloc[cut:] = other_v.iloc[cut:].values
        out = fn(pc, pv)
        a, b = base.iloc[:cut], out.iloc[:cut]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        mm = a.notna()
        if (a[mm] != b[mm]).any():
            hits += 1
    return hits


_REAL = importlib.import_module("pandas_ta.volume.fispike")
src = open(_REAL.__file__, encoding="utf-8").read()
old = "            x = fi[t]\n"
new = "            x = fi[t + 1] if t + 1 < n else np.nan\n"
assert src.count(old) == 1
mod_ns = types.ModuleType("_fispike_mutant")
mod_ns.__file__ = _REAL.__file__
exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod_ns.__dict__)

real_leaks = _leaks(fispike, c1200, v1200, CUTS)
mutant_leaks = _leaks(mod_ns.fispike, c1200, v1200, CUTS)
print(f"  {len(CUTS)} cuts swept: real leaked at {real_leaks}, mutant leaked at {mutant_leaks}")
