# -*- coding: utf-8 -*-
"""RSICHG (PandasTa issue #462, RSICHG-50): the numbers in
`docs/RsichgMeasured.md`, except the ones its receipt names as exceptions
(pytest's own counts, the CPU-feature line `docs/measure_rsichg_cpu.py`
prints, and the pending Gate E line).

    python docs/measure_rsichg.py            # every section, in order
    python docs/measure_rsichg.py A1 B1       # named sections only

One section per gate limb, printed and never derived: no figure may enter
the receipt, the module docstring or `tests/test_rsichg.py` except from a
section here.

    d_t      = RSI(close, 14)_t - RSI(close, 14)_(t-1)
    RSICHG_t = d_t / (2 * STDEV(d, 50, ddof=1)_t)        NaN when stdev is 0

Gate A is a math source (the speaker's own screener, not a published
indicator), the weakest of the four kinds `docs/ImplementingAnIndicator.md`
lists: §A1's oracle is an independent from-scratch loop over the formula's
definition (its own Wilder/`ewm(adjust=True)` recurrence, never calling the
module or its `rsi`), not a hand-ticked fixture -- Wilder smoothing at
length 14 has no small closed form to tick by hand.
"""
import importlib
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from pandas import Series

import pandas_ta  # noqa: E402
from pandas_ta.momentum.rsi import rsi
from pandas_ta.momentum.rsichg import rsichg

RSI_LENGTH = 14
STDEV_LENGTH = 50
N = 1200


# ------------------------------------------------------------------ frames


def _walk(seed=7, n=N, level=100.0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(level * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _trend(seed=11, n=N, level=100.0):
    rng = np.random.default_rng(seed)
    return Series(level * np.exp(np.cumsum(rng.normal(0.003, 0.01, n))))


def _grid(seed=17, n=N, level=100.0, tick=0.01):
    c = _walk(seed, n, level)
    return Series(np.round(c / tick) * tick)


def _flat(n=N, level=100.0):
    return Series(np.full(n, level))


def _rising(n=N, level=100.0, step=0.01):
    return Series(level + step * np.arange(n, dtype=float))


FRAMES = {"walk": _walk, "trend": _trend, "grid": _grid}
VARYING = ["walk", "trend", "grid"]


def _close(name):
    return FRAMES[name]() if name in FRAMES else {"flat": _flat, "rising": _rising}[name]()


# ----------------------------------------------------------------- oracle


def _rma_oracle(values, length):
    """pandas' `ewm(alpha=1/length, min_periods=length, adjust=True).mean()`,
    rebuilt from its documented recurrence (weighted sum / weight sum, both
    decayed by `1 - alpha` every bar, NaNs skipped but still aging the
    decay) -- never importing `pandas_ta.overlap.rma` or calling `.ewm`."""
    alpha = 1.0 / length
    decay = 1.0 - alpha
    w_sum = wt_sum = 0.0
    count = 0
    out = [float("nan")] * len(values)
    for i, x in enumerate(values):
        if x == x:  # not NaN
            count += 1
            w_sum = w_sum * decay + x
            wt_sum = wt_sum * decay + 1.0
        if count >= length:
            out[i] = w_sum / wt_sum
    return out


def _oracle(close, rsi_length=RSI_LENGTH, stdev_length=STDEV_LENGTH):
    """The issue's formula, bar by bar, sharing no code with the module."""
    import statistics

    c = [float(x) for x in close.to_numpy(dtype=float)]
    n = len(c)
    nan = float("nan")

    diff = [nan] + [c[i] - c[i - 1] for i in range(1, n)]
    pos = [nan if d != d else (d if d > 0 else 0.0) for d in diff]
    neg = [nan if d != d else (d if d < 0 else 0.0) for d in diff]
    pos_avg = _rma_oracle(pos, rsi_length)
    neg_avg = _rma_oracle(neg, rsi_length)

    rsi_o = [nan] * n
    for i in range(n):
        p, q = pos_avg[i], neg_avg[i]
        if p == p and q == q:
            rsi_o[i] = 100.0 * p / (p + abs(q))

    d = [nan] + [
        nan if (rsi_o[i] != rsi_o[i] or rsi_o[i - 1] != rsi_o[i - 1])
        else rsi_o[i] - rsi_o[i - 1]
        for i in range(1, n)
    ]

    out = [nan] * n
    for i in range(stdev_length - 1, n):
        window = d[i - stdev_length + 1:i + 1]
        if any(x != x for x in window):
            continue
        sd = statistics.stdev(window)  # sample stdev, ddof=1, matching the issue
        if sd == 0.0:
            continue
        out[i] = d[i] / (2.0 * sd)
    return Series(out, index=close.index)


# --------------------------------------------------------------- helpers


def _bit_equal(a, b):
    if not bool((a.isna() == b.isna()).all()):
        return False
    m = a.notna() & b.notna()
    return bool((a[m].to_numpy() == b[m].to_numpy()).all())


def _abs(a, b):
    m = a.notna() & b.notna()
    return float((a[m] - b[m]).abs().max()) if int(m.sum()) else float("nan")


def _rel(a, b):
    m = a.notna() & b.notna()
    if not int(m.sum()):
        return float("nan")
    d = (a[m] - b[m]).abs()
    scale = b[m].abs().where(b[m].abs() > 0.0, np.nan)
    rel = (d / scale).max()
    return 0.0 if np.isnan(rel) else float(rel)


def _caught_at(fn, close, j, factor=1.37):
    f = Series(np.where(np.arange(close.size) >= j, factor, 1.0), index=close.index)
    a = fn(close).iloc[:j]
    b = fn(close * f).iloc[:j]
    if not bool((a.isna() == b.isna()).all()):
        return True
    m = a.notna() & b.notna()
    return not bool((a[m].to_numpy() == b[m].to_numpy()).all())


OFFSETS = list(range(N - 300, N, 20))


def _sweep(fn, close):
    return sum(_caught_at(fn, close, j) for j in OFFSETS)


SOURCE = Path(importlib.import_module("pandas_ta.momentum.rsichg").__file__)


def _mutant(old, new):
    src = SOURCE.read_text(encoding="utf-8")
    assert src.count(old) == 1, f"{old!r} occurs {src.count(old)} times"
    ns = {}
    exec(compile(src.replace(old, new), str(SOURCE), "exec"), ns)
    return ns["rsichg"]


LOOKAHEAD_MUTANTS = [
    ("d-lead", "    d = rsi(close, length=rsi_length).diff(1)",
     "    d = rsi(close, length=rsi_length).diff(1).shift(-1)"),
    ("stdev-lead", "    stdev = d.rolling(stdev_length).std(ddof=1)",
     "    stdev = d.rolling(stdev_length).std(ddof=1).shift(-1)"),
    ("output-lead", "    result = d / (2 * stdev)",
     "    result = (d / (2 * stdev)).shift(-1)"),
]


# ---------------------------------------------------------------- printing


def _rule(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def section_env():
    _rule("ENV -- what produced every number below")
    print(f"python {platform.python_version()} on {platform.platform()}")
    print(f"numpy {np.__version__} / pandas {pd.__version__}")
    dispatch = getattr(np.core._multiarray_umath, "__cpu_dispatch__", [])
    enabled = [f for f in dispatch if np.core._multiarray_umath.__cpu_features__.get(f)]
    print(f"dispatchable numpy features enabled: {enabled}")
    print(f"RSI_LENGTH={RSI_LENGTH} STDEV_LENGTH={STDEV_LENGTH} N={N}")


def section_A1():
    _rule("A1 -- Gate A: the module vs an independent bar-by-bar oracle")
    print(f"{'frame':<8}{'fired':>7}{'masks':>7}{'bit-eq':>8}"
          f"{'max|abs|':>12}{'max rel':>12}")
    for name in VARYING:
        close = _close(name)
        got, want = rsichg(close), _oracle(close)
        print(f"{name:<8}{int(got.notna().sum()):>7}"
              f"{str(bool((got.isna() == want.isna()).all())):>7}"
              f"{str(_bit_equal(got, want)):>8}"
              f"{_abs(got, want):>12.3e}{_rel(got, want):>12.3e}")


def section_B1():
    _rule("B1 -- Gate B: the suffix sweep and three look-ahead mutants")
    print(f"the module, over {len(OFFSETS)} offsets {OFFSETS[0]}..{OFFSETS[-1]}")
    for name in VARYING:
        print(f"  {name:<8}caught {_sweep(rsichg, _close(name)):>3} of {len(OFFSETS)}")
    print(f"\nmutants, on 'walk'")
    close = _close("walk")
    for label, old, new in LOOKAHEAD_MUTANTS:
        fn = _mutant(old, new)
        live = not _bit_equal(fn(close), rsichg(close))
        print(f"  {label:<14}live={live}  caught {_sweep(fn, close):>3} of {len(OFFSETS)}")


def section_C1():
    _rule("C1 -- Gate C floor: reachability on three varying synthetic frames")
    print(f"{'frame':<8}{'fired':>7}{'of':>6}{'distinct':>10}{'min':>10}{'max':>10}")
    pooled = []
    for name in VARYING:
        col = rsichg(_close(name))
        v = col.dropna()
        pooled.append(v)
        print(f"{name:<8}{v.size:>7}{N:>6}{v.nunique():>10}{v.min():>10.4f}{v.max():>10.4f}")
    all_v = pd.concat(pooled)
    print(f"{'POOLED':<8}{all_v.size:>7}{N * len(VARYING):>6}{all_v.nunique():>10}"
          f"{all_v.min():>10.4f}{all_v.max():>10.4f}")
    print("\nreal-data reachability is OWED: it comes from the launcher's Gate E run.")


def section_D1():
    _rule("D1 -- Gate D: x8 and x64 are bit-identical")
    print(f"{'frame':<8}{'fired':>7}{'x8 bit-eq':>11}{'x64 bit-eq':>12}")
    for name in VARYING:
        close = _close(name)
        base = rsichg(close)
        print(f"{name:<8}{int(base.notna().sum()):>7}"
              f"{str(_bit_equal(base, rsichg(close * 8.0))):>11}"
              f"{str(_bit_equal(base, rsichg(close * 64.0))):>12}")


def section_D2():
    _rule("D2 -- Gate D: x10 and x3.7 within tolerance, masks matching")
    print(f"{'frame':<8}{'factor':>8}{'masks eq':>10}{'max|abs|':>12}{'max rel':>12}")
    worst_abs = worst_rel = 0.0
    for name in VARYING:
        close = _close(name)
        base = rsichg(close)
        for factor in (10.0, 3.7):
            other = rsichg(close * factor)
            masks = bool((base.isna() == other.isna()).all())
            a, r = _abs(base, other), _rel(base, other)
            worst_abs, worst_rel = max(worst_abs, a), max(worst_rel, r)
            print(f"{name:<8}{factor:>8}{str(masks):>10}{a:>12.3e}{r:>12.3e}")
    print(f"\nworst of the 6 cells: max|abs| {worst_abs:.3e}, max rel {worst_rel:.3e}")


def section_D3():
    _rule("D3 -- Gate D: 0 < fires < n, more than one distinct value")
    for name in VARYING:
        col = rsichg(_close(name))
        fired, distinct = int(col.notna().sum()), int(col.dropna().nunique())
        print(f"  {name:<8}fired {fired:>5} of {N}  0<fires<n={0 < fired < N}  "
              f"distinct {distinct:>5}  >1={distinct > 1}")


def _stretch_frame(n_walk=120, n_flat=260, seed=31):
    """A walk, then a stretch held EXACTLY constant: `d`'s positive and
    negative RMA legs both decay by the same factor each flat bar, so
    their RATIO (= RSI) settles onto a bit-identical plateau, and `d`
    becomes exactly 0.0 for STDEV_LENGTH consecutive bars once it does."""
    walk = _walk(seed, n_walk).to_numpy()
    flat = np.full(n_flat, walk[-1])
    return Series(np.concatenate([walk, flat]))


def section_G1():
    _rule("G1 -- degenerate frames: flat-from-bar-0, and a walk-then-flat "
          "stretch (RSI nearly plateaus but does not hit an exact 0 "
          "variance on floating data -- see tests/test_rsichg.py for the "
          "dependency-injected unit test that does force stdev == 0)")
    flat = _flat()
    col = rsichg(flat)
    print(f"flat-from-bar-0: fired {int(col.notna().sum())} of {N} "
          f"(RSI is 0/0 = NaN on every bar once past the first diff)")

    close = _stretch_frame()
    r = rsi(close, length=RSI_LENGTH)
    d = r.diff(1)
    stdev = d.rolling(STDEV_LENGTH).std(ddof=1)
    zero_d = int(((d == 0.0) & d.notna()).sum())
    zero_stdev = int((stdev == 0.0).sum())
    col = rsichg(close)
    print(f"walk-then-flat ({len(close)} bars, flat from bar 120): "
          f"fired {int(col.notna().sum())} of {len(close)}, "
          f"bars with d == 0.0 exactly: {zero_d} of {len(close) - 120}, "
          f"bars with stdev == 0.0: {zero_stdev} "
          f"(the two independent RMA legs drift apart by ~3e-08 as they "
          f"decay, so the ratio is not bit-identical bar to bar even "
          f"though the underlying close is: last 10 stdev values "
          f"{[round(float(x), 8) for x in stdev.iloc[-10:]]})")

    ramp = _rising()
    r2 = rsi(ramp, length=RSI_LENGTH)
    print(f"\nrising (one-way ramp, never flat): RSI saturates to exactly "
          f"{float(r2.dropna().iloc[-1])}, fired "
          f"{int(rsichg(ramp).notna().sum())} of {N}")


def section_E():
    _rule("E -- Gate E")
    print("PENDING: run by issue-solver after this session, per the task "
          "rules. Nothing in this worktree reads ../Backtesting.")


SECTIONS = {
    "ENV": section_env, "A1": section_A1, "B1": section_B1, "C1": section_C1,
    "D1": section_D1, "D2": section_D2, "D3": section_D3, "G1": section_G1,
    "E": section_E,
}


if __name__ == "__main__":
    want = [a.upper() for a in sys.argv[1:]] or list(SECTIONS)
    for key in want:
        if key not in SECTIONS:
            raise SystemExit(f"unknown section {key!r}; pick from {list(SECTIONS)}")
        SECTIONS[key]()
