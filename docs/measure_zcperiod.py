# -*- coding: utf-8 -*-
"""Print every number docs/ZcperiodMeasured.md and tests/test_zcperiod.py quote:
the independent-reference check (Gate A), sine anchors, warm-up / fire /
clip counts (Gate C), mutant catch counts (Gate B, run from the test module's own
mutants), scale tolerances (Gate D), and a SYNTHETIC-frame overlap
(NOT Gate E, which needs the parent repo's production column set and is owed).

    python docs/measure_zcperiod.py            # everything but the sweep
    python docs/measure_zcperiod.py --sweep    # + Spearman against every column
                                               #   of every `Category` accessor
                                               #   at defaults (several minutes)
"""
import contextlib
import io
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas_ta as ta
from tests import test_zcperiod as tz

warnings.filterwarnings("ignore")
N, NFRAMES, DROP = 1500, 14, 100


def frame(seed, n=N):
    """Tick-rounded OHLCV, ticks 0.01 / 0.05 / 0.1, Student-t(4) returns with
    volatility regimes, so ties (unchanged closes) are present."""
    r = np.random.default_rng(seed)
    tick = [0.01, 0.05, 0.1][seed % 3]
    vol = 0.015 * np.exp(0.5 * np.sin(np.arange(n) / r.uniform(40, 120)) + 0.2 * r.standard_normal(n))
    c = 40 * np.exp(np.cumsum(r.standard_t(4, n) / np.sqrt(2) * vol))
    o = np.r_[40, c[:-1]] * np.exp(0.004 * r.standard_normal(n))
    h = np.maximum(o, c) * np.exp(np.abs(r.normal(0, 0.5, n)) * vol)
    l = np.minimum(o, c) * np.exp(-np.abs(r.normal(0, 0.5, n)) * vol)

    def f(z):
        return np.maximum(np.round(np.round(z / tick) * tick, 2), tick)

    o, h, l, c = map(f, (o, h, l, c))
    v = np.round(1e6 * np.exp(0.4 * r.standard_normal(n) + 15 * vol))
    return pd.DataFrame(dict(open=o, high=h, low=l, close=c, volume=v),
                        index=pd.bdate_range("2015-01-01", periods=n))


def reference(close, alpha=0.07, warmup=50, lo=2.0, hi=100.0, highpass=True):
    """The issue's definition as an EVENT LIST, not the module's one-pass
    state machine: build c and q, list every handled crossing (bar, signal,
    interpolated time), derive the periods from the list, forward-fill.
    `highpass=False` uses the input itself as the in-phase signal."""
    x = np.asarray(close, dtype=float)
    n = len(x)
    c = [0.0] * n
    for t in range(2, n):
        c[t] = ((1 - alpha / 2) ** 2 * (x[t] - 2 * x[t - 1] + x[t - 2])
                + 2 * (1 - alpha) * c[t - 1] - (1 - alpha) ** 2 * c[t - 2])
    if not highpass:
        c = x.tolist()
    q = [0.0] + [c[t] - c[t - 1] for t in range(1, n)]

    def sign(arr, t):
        if t == warmup - 1:
            return int(arr[t] > 0) - int(arr[t] < 0)
        return 1 if arr[t] >= 0 else -1

    events = []  # (bar, signal 0=I 1=Q, crossing time)
    for t in range(warmup, n):
        for who, arr in ((0, c), (1, q)):
            a, b = sign(arr, t - 1), sign(arr, t)
            if a != 0 and a != b:
                events.append((t, who, (t - 1) + arr[t - 1] / (arr[t - 1] - arr[t])))
                break  # first that applies: I (up or down), then Q

    half, qtr = pd.Series(np.nan, index=range(n)), pd.Series(np.nan, index=range(n))
    last = {0: None, 1: None}
    last_any = None
    for bar, who, ts in events:
        if last[who] is not None:
            half[bar] = 2 * (ts - last[who])
        last[who] = ts
        if last_any is not None:
            qtr[bar] = 4 * (ts - last_any)
        last_any = ts
    out = []
    for s in (half, qtr):
        s = s.ffill()
        s.iloc[:warmup] = np.nan
        out.append(s.clip(lo, hi).to_numpy())
    return out[0], out[1], len(events)


def levels(v):
    """The distinct values (4 decimals) and how many bars hold each."""
    return ", ".join("%.4f x %d" % kv for kv in pd.Series(v).round(4).value_counts().sort_index().items())


def spearman(a, b):
    m = a.notna() & b.notna()
    return a[m].corr(b[m], method="spearman") if m.sum() >= 300 and a[m].nunique() > 1 else np.nan


def main():
    print("== Gate A: independent event-list reference (14 frames, %d bars each)" % N)
    worst, nev, nboth = 0.0, 0, 0
    for s in range(NFRAMES):
        close = frame(s).close
        out = ta.zcperiod(close)
        rh, rq, ev = reference(close)
        nev += ev
        for col, ref in zip(out.columns, (rh, rq)):
            a = out[col].to_numpy()
            assert (np.isnan(a) == np.isnan(ref)).all(), (s, col)
            worst = max(worst, float(np.nanmax(np.abs(a - ref))))
    print("  NaN masks equal on all 28 columns; max|diff| = %.3g; handled crossings %d" % (worst, nev))

    print("== sine anchors: close = 100 + sin(2*pi*t/p), 1000 bars, bars 500..999: value x bars")
    for p in (10, 20, 40):
        wave = np.sin(2 * np.pi * np.arange(1000) / p)
        o = ta.zcperiod(pd.Series(100 + wave)).iloc[500:]
        print("  p=%2d  HALF %s | QTR %s" % (p, levels(o.iloc[:, 0]), levels(o.iloc[:, 1])))
        print("        QTR with NO highpass (I = the sine itself): %s" % levels(reference(wave, highpass=False)[1][500:]))

    print("== Gate B: future perturbation, offsets caught of %d" % len(tz.OFFSETS))
    print("  real module:", tz._leaks(ta.zcperiod))
    for tag, edit in tz.LOOKAHEAD_MUTANTS.items():
        print("  %s: %d" % (tag, tz._leaks(tz._load_mutant(*edit, tag).zcperiod)))

    print("== Gate C: reachability, 14 frames")
    tot = dict(rows=0, nan=0, ties=0)
    cols = {}
    for s in range(NFRAMES):
        df = frame(s)
        o = ta.zcperiod(df.close)
        tot["ties"] += int((df.close.diff() == 0).sum())
        for col in o:
            v = o[col]
            d = cols.setdefault(col, dict(first=[], valid=0, n=0, lo=0, hi=0, nun=[], mn=np.inf, mx=-np.inf))
            d["first"].append(int(np.argmax(v.notna().to_numpy())))
            d["valid"] += int(v.notna().sum())
            d["n"] += len(v)
            d["lo"] += int((v == 2).sum())
            d["hi"] += int((v == 100).sum())
            d["nun"].append(v.nunique())
            d["mn"], d["mx"] = min(d["mn"], v.min()), max(d["mx"], v.max())
    print("  zero-change closes over the frames:", tot["ties"])
    for col, d in cols.items():
        print("  %-18s first valid bar %d..%d, valid %d of %d, nunique/frame %d..%d, "
              "range [%.3f, %.3f], at 2: %d, at 100: %d"
              % (col, min(d["first"]), max(d["first"]), d["valid"], d["n"], min(d["nun"]), max(d["nun"]),
                 d["mn"], d["mx"], d["lo"], d["hi"]))

    outs = [ta.zcperiod(frame(s).close) for s in range(NFRAMES)]
    pooled = pd.concat(outs)
    print("  pooled median: HALF %.3f, QTR %.3f" % tuple(pooled.median()))
    r = pd.Series([spearman(o.iloc[DROP:, 0], o.iloc[DROP:, 1]) for o in outs])
    print("  HALF vs QTR per-frame Spearman (first %d bars dropped): median %.4f, min %.4f, max %.4f"
          % (DROP, r.median(), r.min(), r.max()))

    print("== Gate D: scale (frame 3)")
    close = frame(3).close
    base = ta.zcperiod(close)
    for k in (8.0, 64.0, 10.0, 3.7):
        sc = ta.zcperiod(close * k)
        same = bool((base.isna() == sc.isna()).all().all())
        diff = float((base - sc).abs().max().max())
        print("  x%-5g NaN masks equal %s, max|diff| %.3g, bit-identical %s"
              % (k, same, diff, bool(base.fillna(-1).equals(sc.fillna(-1)))))

    if "--sweep" in sys.argv:
        sweep()


def sweep():
    print("== SYNTHETIC-frame overlap (NOT Gate E): per-frame Spearman, first %d bars dropped" % DROP)
    names = sorted({i for v in ta.Category.values() for i in v} - {"zcperiod"})
    rows, failed, returned = [], set(), set()
    for s in range(NFRAMES):
        df = frame(s)
        t = ta.zcperiod(df.close)
        t.iloc[:DROP] = np.nan
        for name in names:
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    r = getattr(df.copy().ta, name)()
            except Exception as e:  # a port that cannot run on this frame is reported, not hidden
                failed.add(name)
                continue
            for it in (r if isinstance(r, tuple) else (r,)):
                if it is None:
                    continue
                it = it.to_frame() if isinstance(it, pd.Series) else it
                for j, col in enumerate(it.columns):
                    returned.add((name, str(col)))
                    v = pd.to_numeric(it.iloc[:, j], errors="coerce").replace([np.inf, -np.inf], np.nan)
                    if len(v) != len(df):
                        continue
                    v = pd.Series(v.to_numpy(float), df.index)
                    v.iloc[:DROP] = np.nan
                    for tc in t:
                        rows.append((s, tc, name, str(col), spearman(v, t[tc]), int((v.notna() & t[tc].notna()).sum())))
    d = pd.DataFrame(rows, columns=["seed", "target", "name", "col", "rho", "n"]).dropna()
    d["a"] = d.rho.abs()
    g = d.groupby(["target", "name", "col"]).agg(med=("rho", "median"), medabs=("a", "median"),
                                                  frames=("rho", "count"), n=("n", "sum")).reset_index()
    g = g[g.frames >= 8]
    print("  indicators that ran on every frame:", len(names) - len(failed), "of", len(names),
          "; columns compared:", g[["name", "col"]].drop_duplicates().shape[0])
    kept = set(zip(g.name, g.col))
    print("  columns returned: %d; dropped (under 300 shared rows, constant, or under 8 frames): %d"
          % (len(returned), len(returned - kept)))
    print("  indicators with no compared column:", sorted(set(names) - {n for n, _ in kept}))
    if failed:
        print("  did not run (error on a synthetic frame):", sorted(failed))
    for tc in sorted(g.target.unique()):
        print(g[g.target == tc].sort_values("medabs", ascending=False).head(8).to_string(index=False))
    pick = g[g.name.isin(["ht_dcperiod", "tf_zero_cross_20", "lean_momersion_20", "firstzero_ac"])]
    print(pick.to_string(index=False))


if __name__ == "__main__":
    main()
