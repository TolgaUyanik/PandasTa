# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/VshkMeasured.md.

    python docs/measure_vshk.py

Run from the repo root. Uses tests/test_vshk.py's synthetic generator; no
real-data cache is available here, so Gate C is synthetic-only and Gate E is
owed (not run). The `overlap` section runs every other `Category` indicator on
14 frames and takes minutes; name sections to run fewer:
`python docs/measure_vshk.py A B C D`.
"""
import os
import platform
import sys
import warnings
from multiprocessing import Pool

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import pandas_ta as ta  # noqa: E402
import tests.test_vshk as T  # noqa: E402

vshk = T.vshk
FRAMES, BARS, DROP = 14, 1500, 100


def environment():
    print(f"Python {platform.python_version()}, pandas {pd.__version__}, numpy {np.__version__}")


def gate_a():
    print("== Gate A: plain double loop over the issue's formula, 150 bars ==")
    worst = 0.0
    for seed in range(5):
        close = T._close(150, seed=seed)
        got, exp = vshk(close), T._literal(close)
        masks = bool(got.isna().equals(exp.isna()))
        d = float(np.abs((got - exp).dropna()).max())
        worst = max(worst, d)
        print(f"  seed {seed}: defined {int(got.notna().sum())}, NaN masks equal {masks}, max|diff| {d:.3e}")
    print(f"  max|diff| over 5 seeds: {worst:.3e}")
    print(f"  first defined bar index: {vshk(T._close(150, seed=0)).first_valid_index()}")
    flat = T._close(300, seed=2)
    flat.iloc[:60] = flat.iloc[0]
    growth = pd.Series(100 * 1.001 ** np.arange(400))
    print(f"  closes 0..59 flat: first defined bar index {vshk(flat).first_valid_index()} "
          f"(without the floor: {T._no_floor()(flat).first_valid_index()})")
    print(f"  constant growth, 400 bars: {int(vshk(growth).notna().sum())} defined "
          f"(without the floor: {int(T._no_floor()(growth).notna().sum())})")


def causality_sweep():
    print("== Gate B: future-perturbation sweep ==")
    print(f"  real module leaks {T._reach(vshk)} bars; mutant leaks {T._reach(T._mutant())} bars")


def reachability():
    print("== Gate C: reachability, 600-bar synthetic closes ==")
    for seed in range(6):
        out = vshk(T._close(seed=seed)).dropna()
        print(f"  seed {seed}: {len(out)} defined of {T.N}; > +1/3 {int((out > 1/3).sum())}; "
              f"< -1/3 {int((out < -1/3).sum())}; min {out.min():.4f}; max {out.max():.4f}")


def scale_tolerance():
    print("== Gate D: price-scale invariance ==")
    close = T._close()
    base = vshk(close)
    m = base.notna()
    for k in (8.0, 64.0, 10.0, 3.7):
        s = vshk(close * k)
        print(f"  x{k}: NaN masks equal {bool((base.isna() == s.isna()).all())}; "
              f"identical {int((base[m].to_numpy() == s[m].to_numpy()).sum())} of {int(m.sum())}; "
              f"max|diff| {float((base[m] - s[m]).abs().max()):.3e}")


def _frame(seed):
    """Tick-rounded OHLCV: odd seeds GARCH(1,1), even seeds 50-bar volatility regimes."""
    g = np.random.default_rng(seed)
    z = g.standard_t(4, BARS) / np.sqrt(2)
    if seed % 2:
        r, v = np.empty(BARS), 4e-4
        for i in range(BARS):
            r[i] = np.sqrt(v) * z[i]
            v = 4e-4 * .05 + .10 * r[i] ** 2 + .85 * v
    else:
        r = np.repeat(g.choice([.008, .015, .03], BARS // 50 + 1), 50)[:BARS] * z
    r = np.clip(r, -.2, .2)
    tick = [.01, .05, .1][seed % 3]
    c = 50 * np.exp(np.cumsum(r))
    o = np.r_[50, c[:-1]] * np.exp(g.normal(0, .003, BARS))
    w = np.abs(r).mean() * .6
    h = np.maximum(o, c) * np.exp(np.abs(g.normal(0, w, BARS)))
    l = np.minimum(o, c) * np.exp(-np.abs(g.normal(0, w, BARS)))
    volume = np.round(1e6 * np.exp(g.normal(0, .5, BARS) + 8 * np.abs(r)))

    def q(x):
        return np.maximum(np.round(np.round(x / tick) * tick, 4), tick)
    return pd.DataFrame({"open": q(o), "high": q(h), "low": q(l), "close": q(c), "volume": volume},
                        index=pd.bdate_range("2015-01-01", periods=BARS))


def _unshipped(df):
    r = np.log(df["close"]).diff()
    out = {}
    for n in (30, 20):
        sd = r.rolling(n).std()
        out[f"std(logret,{n})/mean63"] = sd / sd.rolling(63).mean()
    return pd.DataFrame(out)


def _rhos(task):
    """(indicator, column, rho, rows) for each column of one indicator on one frame."""
    warnings.filterwarnings("ignore")
    seed, name = task
    df = _frame(seed)
    cand = vshk(df["close"])
    out = _unshipped(df) if name == "(unshipped)" else df.ta(kind=name)
    if isinstance(out, tuple):
        out = pd.concat([x for x in out if isinstance(x, (pd.Series, pd.DataFrame)) and len(x) == BARS], axis=1)
    if isinstance(out, pd.Series):
        out = out.to_frame()
    rows = []
    for i, col in enumerate(out.columns):
        y = pd.Series(pd.to_numeric(out.iloc[:, i], errors="coerce").to_numpy(), index=df.index)
        d = pd.DataFrame({"x": cand, "y": y}).replace([np.inf, -np.inf], np.nan).dropna().iloc[DROP:]
        usable = len(d) >= 150 and d["y"].nunique() > 1
        rows.append((name, str(col), d["x"].corr(d["y"], method="spearman") if usable else np.nan, len(d)))
    return rows


def overlap():
    print("== Overlap screen, synthetic, NOT Gate E: per-frame Spearman rho, median over frames ==")
    closes = [_frame(s)["close"] for s in range(FRAMES)]
    names = sorted({n for v in ta.Category.values() for n in v} - {"vshk"})
    tasks = [(s, n) for n in names + ["(unshipped)"] for s in range(FRAMES)]
    with Pool(max(1, min(8, (os.cpu_count() or 2) // 2))) as pool:
        rows = [r for part in pool.imap_unordered(_rhos, tasks) for r in part]
    g = pd.DataFrame(rows, columns=["ind", "col", "rho", "n"]).groupby(["ind", "col"]).agg(
        med=("rho", "median"), lo=("rho", "min"), hi=("rho", "max"), frames=("rho", "count"), rows=("n", "median"))
    g = g.reindex(g["med"].abs().sort_values(ascending=False, kind="stable").index)
    ind = g.index.get_level_values("ind")
    shipped = g[ind != "(unshipped)"]
    print(f"  {FRAMES} frames x {BARS} bars, zero-change closes {sum(int((c.diff() == 0).sum()) for c in closes)}; "
          f"{shipped.index.get_level_values('ind').nunique()} of {len(names)} indicators returned columns, "
          f"{len(shipped)} columns; {int((shipped['frames'] < FRAMES).sum())} lack a usable rho on some frame")
    for title, part in (("highest |median|, shipped", shipped.head(5)),
                        ("asked for by issue #671", g[ind.isin(["shockvr", "volvol"])]),
                        ("not shipped", g[ind == "(unshipped)"])):
        print(f"  {title}:")
        for (name, col), r in part.iterrows():
            print(f"    {name} {col}: median {r['med']:.4f}, min {r['lo']:.4f}, max {r['hi']:.4f}, "
                  f"rows/frame {r['rows']:.0f}")


if __name__ == "__main__":
    sections = {"env": environment, "A": gate_a, "B": causality_sweep, "C": reachability,
                "D": scale_tolerance, "overlap": overlap}
    for name in sys.argv[1:] or sections:
        sections[name]()
