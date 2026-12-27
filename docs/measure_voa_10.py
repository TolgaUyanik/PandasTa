# -*- coding: utf-8 -*-
"""Reproduce the numbers in docs/Voa10Measured.md.

    python docs/measure_voa_10.py            # everything
    python docs/measure_voa_10.py overlap    # one section

Run from the repo root. Uses tests/test_voa_10.py's synthetic generator;
no real-data cache is available here, so Gate C is synthetic-only -- the
launcher's Gate E run adds the real-data figures.
"""
import inspect
import os
import signal
import sys
import warnings
from multiprocessing import Pool

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import pandas_ta as ta  # noqa: E402
import tests.test_voa_10 as T  # noqa: E402

voa_10 = T.voa_10


def gate_a():
    print("== Gate A: per-bar Python loop (math.log, math.fsum) vs module ==")
    for seed, tick in ((0, 0.05), (1, 0.01), (2, 0.5)):
        close = T._close(seed=seed, tick=tick)
        got, exp = voa_10(close), T._loop(close.tolist())
        both = got.notna() & exp.notna()
        ties = int((close.diff() == 0).sum())
        print(f"  seed {seed} tick {tick}: ties {ties}; NaN-mask mismatches "
              f"{int((got.isna() != exp.isna()).sum())}; compared {int(both.sum())}; "
              f"max|diff| {(got[both] - exp[both]).abs().max():.2e}; first bar {got.first_valid_index()}")


def reachability():
    print("== Gate C: reachability, 1,500-bar frames, tick 0.05 ==")
    for seed in range(4):
        out = voa_10(T._close(seed=seed)).dropna()
        print(f"  seed {seed}: fires {len(out)} of {T.N}; >0 {int((out > 0).sum())}; "
              f"min {out.min():.5f} median {out.median():.5f} max {out.max():.5f}")


def scale_tolerance():
    print("== Gate D: price-scale invariance ==")
    close = T._close()
    base = voa_10(close)
    m = base.notna()
    for k in (8.0, 64.0, 10.0, 3.7):
        s = voa_10(close * k)
        exact = int((base[m].to_numpy() == s[m].to_numpy()).sum())
        print(f"  x{k}: NaN masks equal {bool((base.isna() == s.isna()).all())}; "
              f"identical {exact} of {int(m.sum())}; max|diff| {(base[m] - s[m]).abs().max():.3e}")

    def log_diff(c):
        return np.log(c).diff().diff().abs().rolling(10).mean()
    for k in (8.0, 64.0):
        same = int((log_diff(close)[m] == log_diff(close * k)[m]).sum())
        print(f"  difference-of-logs spelling x{k}: identical {same} of {int(m.sum())}")


def causality_sweep():
    print("== Gate B: future-perturbation sweep (close x1.37 from a cut onward) ==")
    print(f"  real module leaks {T._reach(voa_10)} bars; mutant leaks {T._reach(T._mutant())} bars")


def bad_close():
    print("== NaN rule: a bad close at bar 40 of 80 ==")
    close = T._close(80, seed=3)
    base = voa_10(close)
    for bad in (np.nan, 0.0, -3.0, np.inf):
        b = close.copy()
        b.iloc[40] = bad
        out = voa_10(b)
        nan_bars = np.flatnonzero(out.isna().to_numpy())
        nan_bars = nan_bars[nan_bars >= 12]
        head_b, head_o = base.iloc[:40], out.iloc[:40]
        moved = int((~((head_b == head_o) | (head_b.isna() & head_o.isna()))).sum())
        print(f"  {bad}: NaN bars after warm-up {nan_bars.min()}..{nan_bars.max()} ({len(nan_bars)}); "
              f"earlier bars moved {moved}")


BARS, FRAMES = 1500, 14
LENGTH_10 = ["natr", "atr", "stdev", "mad", "yang_zhang", "garman_klass", "rogers_satchell",
             "roll_spread", "corwin_schultz", "edge", "tf_median_absdiff_20", "ts_cid_ce_20",
             "hjorthmob_60"]
CAP = 150  # seconds per indicator


def _frame(seed):
    """GARCH(1,1) log returns, 24 Student-t(5) intrabar steps a bar, tick-rounded OHLCV."""
    g = np.random.default_rng(seed)
    phi = [0, .1, -.1, .2, -.2, 0, .05][seed % 7]
    tick = [.01, .05, .1][seed % 3]
    p = np.log([8, 20, 60, 150][seed % 4])
    o, h, l, c, s = (np.empty(BARS) for _ in range(5))
    var = w = .022 ** 2
    r = 0.
    for i in range(BARS):
        sd = s[i] = np.sqrt(var)
        gap = g.normal(0, .25 * sd)
        steps = g.standard_t(5, 24) * np.sqrt(3 / 5) * sd / np.sqrt(24) + phi * r / 24
        path = p + gap + np.r_[0, np.cumsum(steps)]
        o[i], h[i], l[i], c[i] = path[0], path.max(), path.min(), path[-1]
        r, p = path[-1] - p, path[-1]
        var = .05 * w + .10 * min(r * r, 25 * w) + .85 * var

    def rnd(x):
        return np.maximum(np.round(np.exp(x) / tick) * tick, tick)
    vol = np.round(1e6 * np.exp(g.normal(0, .4, BARS)) * (s / .022))
    return pd.DataFrame(dict(open=rnd(o), high=rnd(h), low=rnd(l), close=rnd(c), volume=vol),
                        index=pd.bdate_range("2015-01-01", periods=BARS))


def _timeout(*_):
    raise TimeoutError(f"over {CAP}s")


def _overlap_job(job):
    """(name, kwargs) -> (label, error, [(column, rho, n) per frame])."""
    name, kw = job
    warnings.filterwarnings("ignore")
    label, rows, err = name + (f" {kw}" if kw else ""), [], None
    signal.signal(signal.SIGALRM, _timeout)
    signal.alarm(CAP)
    try:
        fn = getattr(ta, name)
        takes = [k for k in inspect.signature(fn).parameters
                 if k.rstrip("_") in ("open", "high", "low", "close", "volume")]
        for seed in range(FRAMES):
            d = _frame(seed)
            v = voa_10(d.close)
            res = fn(**{k: d[k.rstrip("_")] for k in takes}, **kw)
            res = res[0] if isinstance(res, tuple) else res
            for col, x in (res.to_frame(res.name) if isinstance(res, pd.Series) else res).items():
                x = pd.to_numeric(x, errors="coerce").replace([np.inf, -np.inf], np.nan)
                ok = x.notna() & v.notna()
                if ok.sum() > 100 and x[ok].nunique() > 1:
                    rows.append((col, v[ok].corr(x[ok], method="spearman"), int(ok.sum())))
    except Exception as e:
        err = f"{type(e).__name__}: {str(e)[:60]}"
    finally:
        signal.alarm(0)
    return label, err, rows


def overlap():
    print(f"== Overlap (NOT Gate E): per-frame Spearman, {FRAMES} GARCH-t frames x {BARS} bars ==")
    ties = [100 * (_frame(s).close.diff() == 0).mean() for s in range(FRAMES)]
    print(f"  tied closes {min(ties):.2f}%..{max(ties):.2f}%")
    names = sorted({n for v in ta.Category.values() for n in v} - {"voa_10"})
    for title, jobs in (("registered indicators, default parameters", [(n, {}) for n in names]),
                        ("volatility-type indicators, length=10", [(n, {"length": 10}) for n in LENGTH_10])):
        with Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:
            done = pool.map(_overlap_job, jobs, chunksize=1)
        df = pd.DataFrame([(lab, *r) for lab, _, rows in done for r in rows],
                          columns=["ind", "col", "rho", "n"])
        g = df.groupby(["ind", "col"]).agg(med=("rho", "median"), lo=("rho", "min"),
                                           hi=("rho", "max"), frames=("rho", "size"), n=("n", "sum"))
        g = g.reindex(g.med.abs().sort_values(ascending=False).index)
        print(f"  {title}: {len(jobs)} tried, {df.ind.nunique()} compared, {len(g)} columns; top 5 and the two named")
        named = g.index.get_level_values("col").str.match(r"(TS_CID_CE|MEDABSDIFF)_")
        for (ind, col), x in pd.concat([g.head(5), g[named]]).drop_duplicates().iterrows():
            print(f"    {col:<20} median {x.med:+.4f}  range {x.lo:+.4f}..{x.hi:+.4f}  "
                  f"frames {int(x.frames)}  n {int(x.n):,}")
        for lab, err, rows in done:
            if err or not rows:
                print(f"    not compared: {lab} ({err or 'no non-constant column'})")


def environment():
    import platform
    print(f"Python {platform.python_version()}, pandas {pd.__version__}, numpy {np.__version__}")


if __name__ == "__main__":
    sections = {"env": environment, "A": gate_a, "B": causality_sweep, "C": reachability,
                "D": scale_tolerance, "nan": bad_close, "overlap": overlap}
    for name in sys.argv[1:] or sections:
        sections[name]()
