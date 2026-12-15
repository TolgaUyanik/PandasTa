# -*- coding: utf-8 -*-
"""Reproduce every number in docs/HjorthMob60Measured.md for `hjorthmob_60`
(PandasTa issue #459, HJORTHMOB-60).

Run from the repository root:

    python docs/measure_hjorthmob_60.py           # every section
    python docs/measure_hjorthmob_60.py design    # one section

Gates A-D and the synthetic reachability only. Gate E needs the private
Backtesting engine and the 89 frozen ALTPORT-1 BIST frames, which are not in
this worktree; the launcher runs it after this porting session.
"""
import importlib
import math
import time
import tracemalloc
import types

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.statistics.hjorthmob_60 import hjorthmob_60
from pandas_ta.statistics.lean_hurst_100 import lean_hurst_100

LENGTH = 60
REAL = importlib.import_module("pandas_ta.statistics.hjorthmob_60")


def head(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def walk(n=1500, seed=11, sigma=0.015):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def tick_rounded(n=1500, seed=55):
    return Series(np.round(walk(n, seed).to_numpy(), 2))


def ar1(n=1500, seed=7, sigma=0.01, phi=0.5):
    rng = np.random.default_rng(seed)
    eps = rng.normal(0.0, sigma, n)
    r = np.empty(n)
    r[0] = eps[0]
    for t in range(1, n):
        r[t] = phi * r[t - 1] + eps[t]
    return Series(100.0 * np.exp(np.cumsum(r)))


def white_noise(n=1500, seed=31, sigma=0.01):
    """Same law as `walk` (GBM) at a different seed/sigma, not a distinct
    regime: the column is invariant to a scaling of sigma, so this frame
    only contributes sampling noise, not a new process -- see
    docs/HjorthMob60Measured.md's disclosure table."""
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def ramp_plus_noise(n=1500, seed=41, slope=0.002, sigma=0.004):
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    logp = slope * t + np.cumsum(rng.normal(0.0, sigma, n))
    return Series(100.0 * np.exp(logp))


def source_windowed(close, length=LENGTH, guard="floor"):
    c = close.to_numpy(dtype=float)
    width = length + 1
    out = np.full(len(c), np.nan)
    if len(c) < width:
        return Series(out, index=close.index)
    windows = sliding_window_view(c, width)
    anchor = windows[:, :1]
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        ratio = windows / anchor
        w = np.log(ratio)
        var_v = w.var(axis=1, ddof=0)
        dw = np.diff(w, axis=1)
        var_dv = dw.var(axis=1, ddof=0)
        vals = np.sqrt(var_dv / var_v)
    if guard == "floor":
        vals = np.where(var_v > REAL.VAR_FLOOR, vals, np.nan)
    elif guard != "none":
        raise ValueError(guard)
    out[width - 1:] = vals
    return Series(out, index=close.index)


def compare(name, a, b):
    masks_agree = bool((a.isna() == b.isna()).all())
    m = a.notna() & b.notna()
    x, y = a[m], b[m]
    diff = (x - y).abs()
    bit = int((x == y).sum())
    rho = float(x.corr(y, method="spearman")) if len(x) > 2 else float("nan")
    print(f"  {name}: n={int(m.sum())} max|diff|={float(diff.max()):.6e} "
          f"bit-equal={bit}/{int(m.sum())} spearman={rho:.6f} "
          f"nan-masks-agree={masks_agree}")
    return float(diff.max()), bit, rho, masks_agree


# ----------------------------------------------------------------- Gate A


def gate_a():
    head("Gate A1. module vs per-window-anchored sliding_window_view oracle")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1()), ("white-noise", white_noise())):
        compare(name, hjorthmob_60(frame), source_windowed(frame))

    head("Gate A2. against a plain scalar loop (per-window anchor, math.fsum)")
    close = walk(340, seed=11)
    c = [float(v) for v in close.to_numpy()]
    out = []
    for t in range(LENGTH, len(c)):
        window = c[t - LENGTH:t + 1]
        anchor = window[0]
        w = [math.log(x / anchor) for x in window]
        m0 = math.fsum(w) / len(w)
        v0 = math.fsum((u - m0) ** 2 for u in w) / len(w)
        dw = [w[i] - w[i - 1] for i in range(1, len(w))]
        m1 = math.fsum(dw) / len(dw)
        v1 = math.fsum((u - m1) ** 2 for u in dw) / len(dw)
        out.append(math.sqrt(v1 / v0) if v0 > REAL.VAR_FLOOR else float("nan"))
    scalar = Series([float("nan")] * LENGTH + out, index=close.index)
    module = hjorthmob_60(close)
    m = scalar.notna()
    print(f"  n={int(m.sum())} max|module - scalar loop|="
          f"{float((module[m] - scalar[m]).abs().max()):.3e}")

    head("Gate A3. the issue's own trending-window identity: sd(spread) ~= |slope|*L/sqrt(12)")
    for slope in (0.001, 0.002, 0.004):
        sigma = 0.004
        close = ramp_plus_noise(slope=slope, sigma=sigma)
        col = hjorthmob_60(close).dropna()
        predicted = sigma / (slope * LENGTH / math.sqrt(12.0))
        print(f"  slope={slope} sigma={sigma}: median={float(col.median()):.4f} "
              f"predicted~={predicted:.4f} ratio={float(col.median()) / predicted:.3f}")


# ----------------------------------------------------------------- Gate B

WRITE_SHIFT_MUTANT = (
    "        mob = Series(np.sqrt((var_dv / var_v_f).to_numpy()), "
    "index=close.index)",
    "        mob = (Series(np.sqrt((var_dv / var_v_f).to_numpy()), "
    "index=close.index)).shift(-length)")
FORWARD_DIFF_MUTANT = (
    "    dv = v.diff()",
    "    dv = v.diff(-1)")
CENTERED_VARV_MUTANT = (
    "    var_v = v.rolling(length + 1, min_periods=length + 1).var(ddof=0)",
    "    var_v = v.rolling(length + 1, min_periods=length + 1, "
    "center=True).var(ddof=0)")
CENTERED_VARDV_MUTANT = (
    "    var_dv = dv.rolling(length, min_periods=length).var(ddof=0)",
    "    var_dv = dv.rolling(length, min_periods=length, "
    "center=True).var(ddof=0)")

MUTANTS = [WRITE_SHIFT_MUTANT, FORWARD_DIFF_MUTANT, CENTERED_VARV_MUTANT,
           CENTERED_VARDV_MUTANT]
MUTANT_IDS = ["write_shift", "forward_diff", "centered_var_v", "centered_var_dv"]
OFFSETS = range(100, 1500, 40)
FRAMES = {
    "walk": (walk(), walk(seed=97)),
    "tick-rounded": (tick_rounded(), tick_rounded(seed=56)),
    "ar1": (ar1(), ar1(seed=8)),
}


def load_mutant(old, new):
    src = open(REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_hjorthmob_60_mutant")
    mod.__file__ = REAL.__file__
    exec(compile(src.replace(old, new), REAL.__file__, "exec"), mod.__dict__)
    return mod


def quiet_offsets(fn, close, other):
    base = fn(close)
    quiet = []
    for j in OFFSETS:
        p = close.copy()
        p.iloc[j:] = other.iloc[j:].values
        out = fn(p)
        a, b = base.iloc[:j], out.iloc[:j]
        moved = not (a.isna() == b.isna()).all()
        if not moved:
            m = a.notna()
            moved = bool((a[m] != b[m]).any())
        if not moved:
            quiet.append(j)
    return quiet


def leaks(fn, close, other):
    return len(list(OFFSETS)) - len(quiet_offsets(fn, close, other))


def gate_b():
    head("Gate B. future-perturbation sweep, real module and four mutants")
    total = len(list(OFFSETS))
    print(f"  {total} offsets J = {OFFSETS.start}..{list(OFFSETS)[-1]} step {OFFSETS.step}")
    for frame in sorted(FRAMES):
        close, other = FRAMES[frame]
        print(f"  real module, {frame}: leaks={leaks(hjorthmob_60, close, other)}/{total}")
    for ident, mutant in zip(MUTANT_IDS, MUTANTS):
        mod = load_mutant(*mutant)
        for frame in sorted(FRAMES):
            close, other = FRAMES[frame]
            live = not mod.hjorthmob_60(close).equals(hjorthmob_60(close))
            print(f"  mutant {ident}, {frame}: live={live} "
                  f"caught={leaks(mod.hjorthmob_60, close, other)}/{total}")


# --------------------------------------------------------------- Gate C/D


def gate_c_d():
    head("Gate C. reachability on synthetic frames (real data: Gate E's run)")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1()), ("white-noise", white_noise())):
        col = hjorthmob_60(frame)
        fires = int(col.notna().sum())
        print(f"  {name}: fires={fires}/{len(frame)} distinct={int(col.nunique())} "
              f"min={float(col.min()):.6f} median={float(col.median()):.6f} "
              f"max={float(col.max()):.6f}")

    head("Gate D. x8 / x64 bit-identical")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1())):
        base = hjorthmob_60(frame)
        for k in (8.0, 64.0):
            scaled = hjorthmob_60(frame * k)
            m = base.notna()
            print(f"  {name} x{k:g}: masks-agree="
                  f"{bool((base.isna() == scaled.isna()).all())} "
                  f"bit-equal={int((base[m] == scaled[m]).sum())}/{int(m.sum())}")

    head("Gate D2. x10 / x3.7 within tolerance")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1())):
        base = hjorthmob_60(frame)
        for k in (10.0, 3.7):
            compare(f"{name} x{k:g}", base, hjorthmob_60(frame * k))

    head("Gate D3. plain log(close) would not be bit-identical -- why the anchor")
    frame = walk()
    c = frame.to_numpy(dtype=float)
    c8 = (frame * 8.0).to_numpy(dtype=float)
    anchored_v = Series(np.log(c / c[0])).rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    anchored_v8 = Series(np.log(c8 / c8[0])).rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    plain_v = Series(np.log(c)).rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    plain_v8 = Series(np.log(c8)).rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    m = anchored_v.notna()
    print(f"  anchored var_v bit-equal at x8: {int((anchored_v[m] == anchored_v8[m]).sum())}/{int(m.sum())}")
    print(f"  plain var_v bit-equal at x8: {int((plain_v[m] == plain_v8[m]).sum())}/{int(m.sum())}")


# ------------------------------------------- disclosure: rho vs LEAN_HURST_100_20


def disclosure():
    head("Disclosure. rho against this fork's own LEAN_HURST_100_20 (the issue's own ask)")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1()), ("white-noise", white_noise())):
        hj = hjorthmob_60(frame)
        hurst = lean_hurst_100(frame)
        m = hj.notna() & hurst.notna()
        rho = float(hj[m].corr(hurst[m], method="spearman"))
        print(f"  {name}: vs LEAN_HURST_100_20 rho={rho:.6f} (n={int(m.sum())})")


# ----------------------------------------------------------------- guards


def guards():
    head("Guard 1. the variance floor and MIN_LENGTH")
    print(f"  NOISE_ULPS={REAL.NOISE_ULPS} NOISE_FLOOR={REAL.NOISE_FLOOR:.6e} "
          f"VAR_FLOOR={REAL.VAR_FLOOR:.6e} MIN_LENGTH={REAL.MIN_LENGTH}")
    flat = Series(np.full(300, 50.0))
    ladder = Series(100.0 * np.exp(np.arange(300) * 0.01))
    print(f"  flat 50.0 x300: fires={int(hjorthmob_60(flat).notna().sum())}")
    ladder_col = hjorthmob_60(ladder).dropna()
    print(f"  1%-a-bar geometric ladder: fires={len(ladder_col)} "
          f"max|value|={float(ladder_col.abs().max()) if len(ladder_col) else float('nan'):.3e}")

    head("Guard 2. cost on clean frames (must be 0 extra NaN beyond warm-up)")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1())):
        col = hjorthmob_60(frame)
        assert int(col.iloc[:LENGTH].notna().sum()) == 0
        print(f"  {name}: fires={int(col.notna().sum())}/{len(frame) - LENGTH}")

    head("Guard 3. NaN rules on a bad close")
    frame = walk(400, seed=21)
    base = hjorthmob_60(frame)
    for bad in (np.nan, 0.0, -5.0, np.inf, 1e-310):
        holed = frame.copy()
        holed.iloc[200] = bad
        out = hjorthmob_60(holed)
        emptied = np.flatnonzero((base.notna() & out.isna()).to_numpy())
        moved = base.notna() & out.notna() & (base != out)
        print(f"  close={bad!r}: emptied={len(emptied)} bars "
              f"({int(emptied.min()) if len(emptied) else -1}.."
              f"{int(emptied.max()) if len(emptied) else -1}) "
              f"earlier-bars-moved={int(moved.iloc[:200].sum())}")

    head("Guard 4. a bad anchor-position close: its own windows go NaN, everything "
         "after is unaffected up to float rounding (a DIFFERENT anchor value is used, "
         "not a bit-identical shift)")
    frame = walk(400, seed=5)
    base = hjorthmob_60(frame)
    holed = frame.copy()
    holed.iloc[0] = np.nan
    out = hjorthmob_60(holed)
    emptied = np.flatnonzero((base.notna() & out.isna()).to_numpy())
    both = base.notna() & out.notna()
    diff_after = (base[both] - out[both]).abs()
    print(f"  bar 0 set to NaN: emptied={len(emptied)} bars "
          f"({int(emptied.min()) if len(emptied) else -1}.."
          f"{int(emptied.max()) if len(emptied) else -1}) "
          f"max|diff| on the rest={float(diff_after.max()):.3e} "
          f"bit-equal-on-the-rest={int((base[both] == out[both]).sum())}/{int(both.sum())}")

    head("Guard 5. MIN_LENGTH and parameters")
    for length in (None, 0, -5, 1, 0.5, 2, 50.9):
        out = hjorthmob_60(walk(400, seed=31), length=length)
        print(f"  length={length!r}: name={out.name} fires={int(out.notna().sum())} "
              f"distinct={int(out.nunique())}")
    print(f"  fillna=-9.0: filled="
          f"{int((hjorthmob_60(walk(200, seed=13), fillna=-9.0) == -9.0).sum())}")


# ------------------------------------------------------------------- cost


def timed(close, length):
    tracemalloc.start()
    t0 = time.perf_counter()
    hjorthmob_60(close, length=length)
    elapsed = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return elapsed, peak


def cost():
    head("Cost on 400,000 bars")
    close = walk(400_000, seed=5)
    for run in range(3):
        parts = []
        for length in (4, 20, 60, 250):
            elapsed, peak = timed(close, length)
            parts.append(f"length={length}: {elapsed * 1e3:.0f} ms / {peak / 1e6:.1f} MB")
        print(f"  run {run + 1}: " + "  ".join(parts))


def design():
    """Decide HOW to compute var(v) (v = log close LEVEL) so that x8/x64 is
    bit-identical, before writing the module. A plain `log(close)` series,
    rolling-var'd directly, is NOT bit-identical under a power-of-two price
    rescale -- unlike a log RETURN (`log(a/b)`), `log(close)` is not a ratio,
    so `log(8*close) != log(close) + log(8)` bit-for-bit. Anchoring each
    window to its OWN first close turns every element back into a ratio."""
    head("Design check 1: plain rolling var of log(close) under x8 -- expect NOT bit-identical")
    close = walk()
    v, v8 = np.log(close), np.log(close * 8.0)
    sv, sv8 = pd.Series(v), pd.Series(v8)
    var_v = sv.rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    var_v8 = sv8.rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    m = var_v.notna()
    print(f"  n={int(m.sum())} bit-equal={int((var_v[m] == var_v8[m]).sum())}/{int(m.sum())} "
          f"max|diff|={float((var_v[m] - var_v8[m]).abs().max()):.3e}")

    head("Design check 2: anchored log-ratio windows under x8 -- expect bit-identical")
    c = close.to_numpy(dtype=float)
    width = LENGTH + 1
    windows = sliding_window_view(c, width)
    anchor = windows[:, :1]
    ratio = windows / anchor
    w = np.log(ratio)
    var_v_anchored = w.var(axis=1, ddof=0)

    c8 = (close * 8.0).to_numpy(dtype=float)
    windows8 = sliding_window_view(c8, width)
    anchor8 = windows8[:, :1]
    ratio8 = windows8 / anchor8
    w8 = np.log(ratio8)
    var_v_anchored8 = w8.var(axis=1, ddof=0)

    print(f"  ratio arrays bit-equal: {bool(np.array_equal(ratio, ratio8))}")
    print(f"  log(ratio) arrays bit-equal: {bool(np.array_equal(w, w8))}")
    print(f"  var_v bit-equal: {int((var_v_anchored == var_v_anchored8).sum())}/{len(var_v_anchored)}")

    head("Design check 3: anchored var_v vs plain var(log close) -- agree to float tolerance")
    diff = np.abs(var_v_anchored - var_v.dropna().to_numpy())
    print(f"  max|anchored - plain|={float(diff.max()):.3e}")

    head("Design check 4: memory of a full sliding_window_view materialisation at scale")
    n, width_big = 400_000, 251
    c_big = walk(n, seed=5).to_numpy(dtype=float)
    tracemalloc.start()
    t0 = time.perf_counter()
    windows_big = sliding_window_view(c_big, width_big)
    anchor_big = windows_big[:, :1]
    ratio_big = windows_big / anchor_big   # materialises (n-width+1, width) floats
    elapsed = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(f"  n={n} width={width_big}: {elapsed * 1e3:.0f} ms, peak {peak / 1e6:.1f} MB, "
          f"shape={ratio_big.shape}")

    head("Design check 5: a SINGLE global anchor (close[0]), one O(n) ratio pass, "
         "then plain pandas rolling var -- expect bit-identical AND O(n) memory")
    close = walk()
    c = close.to_numpy(dtype=float)
    c8 = c * 8.0
    y = np.log(c / c[0])
    y8 = np.log(c8 / c8[0])
    print(f"  whole-series y bit-equal under x8: {bool(np.array_equal(y, y8))}")
    sy, sy8 = pd.Series(y), pd.Series(y8)
    var_v = sy.rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    var_v8 = sy8.rolling(LENGTH + 1, min_periods=LENGTH + 1).var(ddof=0)
    m = var_v.notna()
    print(f"  rolling var_v bit-equal: {int((var_v[m] == var_v8[m]).sum())}/{int(m.sum())}")
    diff = np.abs(var_v[m].to_numpy() - var_v_anchored)
    print(f"  global-anchor var_v vs per-window-anchor var_v: max|diff|={float(diff.max()):.3e}")

    head("Design check 6: cost of the global-anchor approach at 400,000 bars")
    n = 400_000
    c_big = walk(n, seed=5).to_numpy(dtype=float)
    tracemalloc.start()
    t0 = time.perf_counter()
    y_big = np.log(c_big / c_big[0])
    sy_big = pd.Series(y_big)
    dy_big = sy_big.diff()
    for length in (4, 20, 60, 250):
        var_v_big = sy_big.rolling(length + 1, min_periods=length + 1).var(ddof=0)
        var_dv_big = dy_big.rolling(length, min_periods=length).var(ddof=0)
    elapsed = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(f"  n={n}, 4 lengths: {elapsed * 1e3:.0f} ms, peak {peak / 1e6:.1f} MB")


if __name__ == "__main__":
    print("pandas_ta.statistics.hjorthmob_60 -- measurements for issue #459")
    print(f"NOISE_ULPS={REAL.NOISE_ULPS} NOISE_FLOOR={REAL.NOISE_FLOOR:.6e} "
          f"VAR_FLOOR={REAL.VAR_FLOOR:.6e} MIN_LENGTH={REAL.MIN_LENGTH}")
    import sys
    only = sys.argv[1] if len(sys.argv) > 1 else None
    sections = {"design": design, "a": gate_a, "b": gate_b, "cd": gate_c_d,
                "disclosure": disclosure, "guards": guards, "cost": cost}
    for key, fn in sections.items():
        if only in (None, key):
            fn()
