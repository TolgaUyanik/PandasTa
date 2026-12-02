# -*- coding: utf-8 -*-
"""Reproduce every number in docs/HjorthComplexity60Measured.md for
`hjorthcx_60` (PandasTa issue #454, HJORTHCX-60).

Run from the repository root:

    python docs/measure_hjorthcx_60.py           # every section
    python docs/measure_hjorthcx_60.py a          # one section

Gates A-D and the synthetic reachability only. Gate E needs the private
Backtesting engine and the 89 frozen ALTPORT-1 BIST frames, which are not in
this worktree; the launcher runs it after this porting session.
"""
import importlib
import time
import tracemalloc
import types
from fractions import Fraction

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.statistics.hjorthcx_60 import hjorthcx_60
from pandas_ta.statistics.ts_ac1_60 import ts_ac1_60
from pandas_ta.statistics.ts_aggac_60 import ts_aggac_60

LENGTH = 60
REAL = importlib.import_module("pandas_ta.statistics.hjorthcx_60")


def head(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


# --------------------------------------------------------------- the frames


def walk(n=1500, seed=11, sigma=0.015):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def tick_rounded(n=1500, seed=55):
    return Series(np.round(walk(n, seed).to_numpy(), 2))


def ar1(n=1500, seed=7, sigma=0.01, phi=0.5):
    """A path whose LOG returns are an AR(1), `rlog[t] = phi*rlog[t-1] + eps`."""
    rng = np.random.default_rng(seed)
    eps = rng.normal(0.0, sigma, n)
    r = np.empty(n)
    r[0] = eps[0]
    for t in range(1, n):
        r[t] = phi * r[t - 1] + eps[t]
    return Series(100.0 * np.exp(np.cumsum(r)))


def white_noise(n=1500, seed=31, sigma=0.01):
    """iid log returns -- the issue's own "about 1.22 for white noise"."""
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def pure_sine(n=1500, period=37, amp=0.01):
    """A deterministic sinusoid in LOG price -- the issue's "1 for a pure
    sine". The period is not a divisor of the window length, so the window
    always holds a generic phase of the cycle."""
    t = np.arange(n)
    logp = amp * np.sin(2.0 * np.pi * t / period)
    return Series(100.0 * np.exp(logp))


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


# ------------------------------------------------- the source, window by window


def source_windowed(close, length=LENGTH, guard="floor", log_returns=True):
    """The issue's own formula, `mobility(dw)/mobility(w)`, applied window by
    window with `sliding_window_view` and NO shared machinery with the
    module: two explicit `numpy.diff` calls and two explicit square roots,
    rather than the module's single `sqrt(v2*v0)/v1`."""
    px = close.astype(float)
    if log_returns:
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.log(px / px.shift(1)).to_numpy()
    else:
        with np.errstate(over="ignore"):
            r = (px / px.shift(1) - 1.0).to_numpy()
    out = np.full(len(r), np.nan)
    if len(r) < length + 1:
        return Series(out, index=close.index)
    W = sliding_window_view(r[1:], length)
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        v0 = W.var(axis=1, ddof=0)
        dw = np.diff(W, axis=1)
        v1 = dw.var(axis=1, ddof=0)
        ddw = np.diff(dw, axis=1)
        v2 = ddw.var(axis=1, ddof=0)
        mobility_w = np.sqrt(v1 / v0)
        mobility_dw = np.sqrt(v2 / v1)
        vals = mobility_dw / mobility_w
    if guard == "floor":
        vals = np.where((v0 > REAL.VAR_FLOOR) & (v1 > REAL.VAR_FLOOR),
                        vals, np.nan)
    elif guard != "none":
        raise ValueError(guard)
    out[length:] = vals
    return Series(out, index=close.index)


def exact_loop(close, length=LENGTH, bars=40):
    """The EXACT value in `fractions.Fraction`: every close is a rational, so
    every log return would not be (logs are irrational), so this oracle takes
    SIMPLE returns instead and is used only to sanity-check the module's
    overall shape against a from-scratch, rational re-derivation of the
    same three-variance formula -- not as a Gate A oracle for the log-return
    column itself (see `scalar_loop` for that one, in floats)."""
    c = [Fraction(float(v)) for v in close.to_numpy()]
    out = [float("nan")] * len(c)
    first = max(length, len(c) - bars)
    for t in range(first, len(c)):
        x = [c[i] / c[i - 1] - 1 for i in range(t - length + 1, t + 1)]
        v0 = _pvar(x)
        dw = [x[i] - x[i - 1] for i in range(1, len(x))]
        v1 = _pvar(dw)
        ddw = [dw[i] - dw[i - 1] for i in range(1, len(dw))]
        v2 = _pvar(ddw)
        if v0 != 0 and v1 != 0:
            import math
            out[t] = math.sqrt(float(v2 * v0)) / float(v1)
    return Series(out, index=close.index)


def _pvar(x):
    m = sum(x) / len(x)
    return sum((u - m) ** 2 for u in x) / len(x)


def scalar_loop(close, length=LENGTH):
    """Plain-Python scalars, `math.fsum` for every sum, log returns: no
    numpy, no pandas rolling."""
    import math
    c = [float(v) for v in close.to_numpy()]
    out = [float("nan")] * len(c)
    for t in range(length, len(c)):
        r = [math.log(c[i] / c[i - 1]) for i in range(t - length + 1, t + 1)]
        m0 = math.fsum(r) / length
        v0 = math.fsum((u - m0) ** 2 for u in r) / length
        dw = [r[i] - r[i - 1] for i in range(1, length)]
        m1 = math.fsum(dw) / len(dw)
        v1 = math.fsum((u - m1) ** 2 for u in dw) / len(dw)
        ddw = [dw[i] - dw[i - 1] for i in range(1, len(dw))]
        m2 = math.fsum(ddw) / len(ddw)
        v2 = math.fsum((u - m2) ** 2 for u in ddw) / len(ddw)
        if v0 > REAL.VAR_FLOOR and v1 > REAL.VAR_FLOOR:
            out[t] = math.sqrt(v2 * v0) / v1
    return Series(out, index=close.index)


# ----------------------------------------------------------------- Gate A


def gate_a():
    head("Gate A1. the issue's own worked examples")
    noise = hjorthcx_60(white_noise()).dropna()
    print(f"  white noise (1,500 bars, sigma=0.01): n={len(noise)} "
          f"median={float(noise.median()):.6f} mean={float(noise.mean()):.6f} "
          f"(issue: 'about 1.22')")
    for period in (20, 37, 60, 90):
        sine = hjorthcx_60(pure_sine(period=period)).dropna()
        print(f"  pure sine period={period}: n={len(sine)} "
              f"median={float(sine.median()):.8f} "
              f"max|value-1|={float((sine - 1.0).abs().max()):.3e} "
              f"(issue: '1 for a pure sine')")

    head("Gate A2. the module against the issue's formula, window by window")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1()), ("white-noise", white_noise())):
        compare(name, hjorthcx_60(frame), source_windowed(frame))

    head("Gate A3. against a plain scalar loop (log returns, math.fsum)")
    close = walk(340, seed=11)
    scalar = scalar_loop(close)
    m = scalar.notna()
    module = hjorthcx_60(close)
    print(f"  n={int(m.sum())} max|module - scalar loop|="
          f"{float((module[m] - scalar[m]).abs().max()):.3e}")

    head("Gate A4. simple-return sanity check against the rational re-derivation")
    close = walk(340, seed=11)
    exact = exact_loop(close)
    m = exact.notna()
    simple_module_v0 = (close / close.shift(1) - 1.0)
    print(f"  (this section checks the three-variance ALGEBRA, not the log-"
          f"return column: n={int(m.sum())})")
    scalar_simple = []
    for t in range(len(close)):
        scalar_simple.append(float("nan"))
    # Build a simple-return variant of the module's own three rolling
    # variances to isolate the formula from the log-vs-simple choice.
    r = close / close.shift(1) - 1.0
    d = r.diff()
    e = d.diff()
    v0 = r.rolling(LENGTH, min_periods=LENGTH).var(ddof=0)
    v1 = d.rolling(LENGTH - 1, min_periods=LENGTH - 1).var(ddof=0)
    v2 = e.rolling(LENGTH - 2, min_periods=LENGTH - 2).var(ddof=0)
    with np.errstate(invalid="ignore"):
        simple_col = Series(np.sqrt((v2 * v0).to_numpy()),
                            index=close.index) / v1
    print(f"  n={int(m.sum())} max|simple-return formula - exact rational|="
          f"{float((simple_col[m] - exact[m]).abs().max()):.3e}")

    head("Gate A5. the mobility decomposition the issue states")
    close = walk()
    r = np.log(close / close.shift(1))
    d, e = r.diff(), r.diff().diff()
    v0 = r.rolling(LENGTH, min_periods=LENGTH).var(ddof=0)
    v1 = d.rolling(LENGTH - 1, min_periods=LENGTH - 1).var(ddof=0)
    v2 = e.rolling(LENGTH - 2, min_periods=LENGTH - 2).var(ddof=0)
    with np.errstate(invalid="ignore"):
        mobility_w = np.sqrt(v1 / v0)
        mobility_dw = np.sqrt(v2 / v1)
        two_sqrt = mobility_dw / mobility_w
    base = hjorthcx_60(close)
    m = base.notna() & two_sqrt.notna()
    print(f"  mobility(dw)/mobility(w), two nested sqrt, vs the module's "
          f"single sqrt(v2*v0)/v1: n={int(m.sum())} "
          f"max|diff|={float((base[m] - two_sqrt[m]).abs().max()):.3e}")


# ----------------------------------------------------------------- Gate B

WRITE_SHIFT_MUTANT = (
    "        hjcx = Series(np.sqrt((v2 * v0f).to_numpy()), "
    "index=close.index) / v1f",
    "        hjcx = (Series(np.sqrt((v2 * v0f).to_numpy()), "
    "index=close.index) / v1f).shift(-length)")
FORWARD_RETURN_MUTANT = (
    "        ratio = px / px.shift(1)",
    "        ratio = px.shift(-1) / px")
FORWARD_DIFF_MUTANT = (
    "    d = r.diff()",
    "    d = r.diff(-1)")
CENTERED_V0_MUTANT = (
    "    v0 = r.rolling(length, min_periods=length).var(ddof=0)",
    "    v0 = r.rolling(length, min_periods=length, center=True).var(ddof=0)")
CENTERED_V1_MUTANT = (
    "    v1 = d.rolling(length - 1, min_periods=length - 1).var(ddof=0)",
    "    v1 = d.rolling(length - 1, min_periods=length - 1, "
    "center=True).var(ddof=0)")

MUTANTS = [WRITE_SHIFT_MUTANT, FORWARD_RETURN_MUTANT, FORWARD_DIFF_MUTANT,
           CENTERED_V0_MUTANT, CENTERED_V1_MUTANT]
MUTANT_IDS = ["write_shift", "forward_return", "forward_diff", "centered_v0",
              "centered_v1"]
OFFSETS = range(100, 1500, 40)
FRAMES = {
    "walk": (walk(), walk(seed=97)),
    "tick-rounded": (tick_rounded(), tick_rounded(seed=56)),
    "ar1": (ar1(), ar1(seed=8)),
}


def load_mutant(old, new):
    src = open(REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_hjorthcx_60_mutant")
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
    head("Gate B. future-perturbation sweep, real module and five mutants")
    total = len(list(OFFSETS))
    print(f"  {total} offsets J = {OFFSETS.start}..{OFFSETS.stop - 1} "
          f"step {OFFSETS.step}")
    for frame in sorted(FRAMES):
        close, other = FRAMES[frame]
        print(f"  real module, {frame}: leaks="
              f"{leaks(hjorthcx_60, close, other)}/{total}")
    for ident, mutant in zip(MUTANT_IDS, MUTANTS):
        mod = load_mutant(*mutant)
        for frame in sorted(FRAMES):
            close, other = FRAMES[frame]
            live = not mod.hjorthcx_60(close).equals(hjorthcx_60(close))
            print(f"  mutant {ident}, {frame}: live={live} "
                  f"caught={leaks(mod.hjorthcx_60, close, other)}/{total}")

    head("Gate B2. offset is the caller's own look-ahead")
    close = walk(400, seed=3)
    base = hjorthcx_60(close)
    for off in (2, -2):
        got = hjorthcx_60(close, offset=off)
        print(f"  offset={off}: equals base.shift({off})="
              f"{bool(got.equals(base.shift(off).rename(got.name)))}")


# --------------------------------------------------------------- Gate C/D


def gate_c_d():
    head("Gate C. reachability on synthetic frames (real data: Gate E's run)")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1()), ("white-noise", white_noise())):
        col = hjorthcx_60(frame)
        fires = int(col.notna().sum())
        print(f"  {name}: fires={fires}/{len(frame)} "
              f"distinct={int(col.nunique())} "
              f"non-zero={int((col.dropna() != 0).sum())} "
              f"min={float(col.min()):.6f} median={float(col.median()):.6f} "
              f"max={float(col.max()):.6f}")

    head("Gate D. x8 / x64 bit-identical")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1())):
        base = hjorthcx_60(frame)
        for k in (8.0, 64.0):
            scaled = hjorthcx_60(frame * k)
            m = base.notna()
            print(f"  {name} x{k:g}: masks-agree="
                  f"{bool((base.isna() == scaled.isna()).all())} "
                  f"bit-equal={int((base[m] == scaled[m]).sum())}/"
                  f"{int(m.sum())}")

    head("Gate D2. x10 / x3.7 within tolerance")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1())):
        base = hjorthcx_60(frame)
        for k in (10.0, 3.7):
            compare(f"{name} x{k:g}", base, hjorthcx_60(frame * k))

    head("Gate D3. why the return is log(ratio) and not a difference of logs")
    frame = walk()
    ratio = np.log((frame / frame.shift(1)).to_numpy())
    ratio8 = np.log(((frame * 8.0) / (frame * 8.0).shift(1)).to_numpy())
    ld, ld8 = np.log(frame), np.log(frame * 8.0)
    plain = (ld - ld.shift(1)).to_numpy()
    plain8 = (ld8 - ld8.shift(1)).to_numpy()
    m = ~np.isnan(ratio)
    print(f"  returns bit-equal at x8: log(ratio)="
          f"{int((ratio[m] == ratio8[m]).sum())}/{int(m.sum())} "
          f"difference-of-logs="
          f"{int((plain[m] == plain8[m]).sum())}/{int(m.sum())}")


# ---------------------------------------- disclosure: rho vs TS_AC1/TS_AGGAC


def disclosure():
    head("Disclosure. rho against this fork's own TS_AC1_60 and TS_AGGAC_60_10")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1()), ("white-noise", white_noise())):
        hj = hjorthcx_60(frame)
        ac1 = ts_ac1_60(frame)
        aggac = ts_aggac_60(frame)
        m1 = hj.notna() & ac1.notna()
        m2 = hj.notna() & aggac.notna()
        rho1 = float(hj[m1].corr(ac1[m1], method="spearman"))
        rho2 = float(hj[m2].corr(aggac[m2], method="spearman"))
        print(f"  {name}: vs TS_AC1_60 rho={rho1:.6f} (n={int(m1.sum())}) "
              f"vs TS_AGGAC_60_10 rho={rho2:.6f} (n={int(m2.sum())})")


# ----------------------------------------------------------------- guards


def guards():
    head("Guard 1. the variance floor")
    print(f"  NOISE_ULPS={REAL.NOISE_ULPS} NOISE_FLOOR={REAL.NOISE_FLOOR:.6e} "
          f"VAR_FLOOR={REAL.VAR_FLOOR:.6e} MIN_LENGTH={REAL.MIN_LENGTH}")
    flat = Series(np.full(300, 50.0))
    ladder = Series(100.0 * np.exp(np.arange(300) * 0.01))
    for name, frame in (("flat 50.0 x300", flat),
                        ("1%-a-bar geometric ladder", ladder)):
        guarded = hjorthcx_60(frame)
        unguarded = source_windowed(frame, guard="none")
        print(f"  {name}: module fires={int(guarded.notna().sum())} "
              f"unguarded fires={int(unguarded.notna().sum())}")

    head("Guard 2. cost on clean frames (must be 0 extra NaN beyond warm-up)")
    for name, frame in (("walk", walk()), ("tick-rounded", tick_rounded()),
                        ("ar1", ar1())):
        col = hjorthcx_60(frame)
        assert int(col.iloc[:LENGTH].notna().sum()) == 0
        print(f"  {name}: fires={int(col.notna().sum())}/{len(frame) - LENGTH}")

    head("Guard 3. NaN rules on a bad close")
    frame = walk(400, seed=21)
    base = hjorthcx_60(frame)
    for bad in (np.nan, 0.0, -5.0, np.inf, 1e-310):
        holed = frame.copy()
        holed.iloc[200] = bad
        out = hjorthcx_60(holed)
        emptied = np.flatnonzero((base.notna() & out.isna()).to_numpy())
        moved = base.notna() & out.notna() & (base != out)
        print(f"  close={bad!r}: emptied={len(emptied)} bars "
              f"({int(emptied.min()) if len(emptied) else -1}.."
              f"{int(emptied.max()) if len(emptied) else -1}) "
              f"earlier-bars-moved={int(moved.iloc[:200].sum())}")

    head("Guard 4. MIN_LENGTH and parameters")
    for length in (None, 0, -5, 1, 2, 3, 0.5, 2.9, 4, 50.9):
        out = hjorthcx_60(walk(400, seed=31), length=length)
        print(f"  length={length!r}: name={out.name} "
              f"fires={int(out.notna().sum())} distinct={int(out.nunique())}")
    print(f"  fillna=-9.0: filled="
          f"{int((hjorthcx_60(walk(200, seed=13), fillna=-9.0) == -9.0).sum())}")


# ------------------------------------------------------------------- cost


def timed(close, length):
    tracemalloc.start()
    t0 = time.perf_counter()
    hjorthcx_60(close, length=length)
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
            parts.append(f"length={length}: {elapsed * 1e3:.0f} ms / "
                         f"{peak / 1e6:.1f} MB")
        print(f"  run {run + 1}: " + "  ".join(parts))


if __name__ == "__main__":
    print("pandas_ta.statistics.hjorthcx_60 -- measurements for issue #454")
    print(f"NOISE_ULPS={REAL.NOISE_ULPS} NOISE_FLOOR={REAL.NOISE_FLOOR:.6e} "
          f"VAR_FLOOR={REAL.VAR_FLOOR:.6e} MIN_LENGTH={REAL.MIN_LENGTH}")
    import sys
    only = sys.argv[1] if len(sys.argv) > 1 else None
    sections = {"a": gate_a, "b": gate_b, "cd": gate_c_d,
                "disclosure": disclosure, "guards": guards, "cost": cost}
    for key, fn in sections.items():
        if only in (None, key):
            fn()
