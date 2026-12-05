# -*- coding: utf-8 -*-
"""Exploration/measurement script for `pimpact_21` (issue #438, PIMPACT-21).
Not a test: run by hand (`python docs/measure_pimpact_21_scratch.py`) to
produce the numbers quoted in docs/Pimpact21Measured.md and
tests/test_pimpact_21.py. Synthetic data only -- Gate E and the real-data
part of Gate C are owner/launcher-run (private repo).
"""
import math
import time

import numpy as np
import pandas as pd

from pandas_ta.volume.amihud import amihud
from pandas_ta.volume.pimpact_21 import pimpact_21

LEN = 21
COLS = [f"KYLET_TICK_{LEN}", f"KYLET_BAR_{LEN}", f"HASBT_TICK_{LEN}", f"HASBT_BAR_{LEN}"]


def ohlcv(n=1200, seed=3):
    rng = np.random.default_rng(seed)
    close = np.round(100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.015, n))), 2)
    spread = np.abs(rng.normal(0.0, 0.3, n))
    open_ = close - np.sign(rng.normal(0.0, 1.0, n)) * spread
    volume = rng.integers(1000, 10000, n).astype(float)
    idx = pd.RangeIndex(n)
    return pd.Series(close, index=idx), pd.Series(open_, index=idx), pd.Series(volume, index=idx)


def naive_tick_signs(c):
    out = [0.0] * len(c)
    last = 0.0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        s = math.copysign(1.0, d) if d != 0 else 0.0
        if s == 0.0:
            s = last
        out[i] = s
        last = s if s != 0.0 else last
    return out


def naive_t_stat(xs, ys, length):
    """AFML 19.4.1/19.4.3's formula written literally: a per-window Python
    loop, no rolling sums, no algebraic shortcut -- a different code path
    from `pandas_ta.volume.pimpact_21._rolling_t_stat`."""
    sxy = sum(x * y for x, y in zip(xs, ys))
    sx2 = sum(x * x for x in xs)
    if sx2 == 0:
        return float("nan")
    lam = sxy / sx2
    rss = sum((y - lam * x) ** 2 for x, y in zip(xs, ys))
    if rss <= 0:
        return float("nan")
    se2 = (rss / (length - 1)) / sx2
    return lam / math.sqrt(se2)


def naive_pimpact(close, open_, volume, t, length):
    c, o, v = close.values, open_.values, volume.values
    tick = naive_tick_signs(c[: t + 1])
    dp = [c[i] - c[i - 1] if i > 0 else float("nan") for i in range(len(c))]
    r = [math.log(c[i] / c[i - 1]) if i > 0 else float("nan") for i in range(len(c))]
    window = range(t - length + 1, t + 1)
    b_tick = [tick[i] for i in window]
    b_bar = [math.copysign(1.0, c[i] - o[i]) if c[i] != o[i] else 0.0 for i in window]
    dp_w, r_w, v_w = [dp[i] for i in window], [r[i] for i in window], [v[i] for i in window]
    rootcv_w = [math.sqrt(c[i] * v[i]) for i in window]
    return {
        "KYLET_TICK": naive_t_stat([bt * vv for bt, vv in zip(b_tick, v_w)], dp_w, length),
        "KYLET_BAR": naive_t_stat([bb * vv for bb, vv in zip(b_bar, v_w)], dp_w, length),
        "HASBT_TICK": naive_t_stat([bt * rc for bt, rc in zip(b_tick, rootcv_w)], r_w, length),
        "HASBT_BAR": naive_t_stat([bb * rc for bb, rc in zip(b_bar, rootcv_w)], r_w, length),
    }


def section(title):
    print(f"\n=== {title} ===")


if __name__ == "__main__":
    import sys

    section("Environment")
    print("python:", sys.version.split()[0], "pandas:", pd.__version__, "numpy:", np.__version__)

    close, open_, volume = ohlcv(1200)

    section("Gate A: brute-force reference vs vectorized module, 3 bars, length=21")
    out = pimpact_21(close, open_, volume, length=LEN)
    max_abs_diff = 0.0
    for t in (50, 150, 1100):
        ref = naive_pimpact(close, open_, volume, t, LEN)
        for col, key in zip(COLS, ["KYLET_TICK", "KYLET_BAR", "HASBT_TICK", "HASBT_BAR"]):
            got = out[col].iloc[t]
            d = abs(ref[key] - got)
            max_abs_diff = max(max_abs_diff, d)
            print(f"t={t} {col}: ref={ref[key]:.10f} mod={got:.10f} abs_diff={d:.3e}")
    print("max abs diff over all:", max_abs_diff)

    section("Flat window (close == open, zero volume change): all-NaN")
    flat_close = pd.Series([100.0] * 50)
    flat_open = pd.Series([100.0] * 50)
    flat_volume = pd.Series([1000.0] * 50)
    flat_out = pimpact_21(flat_close, flat_open, flat_volume, length=10)
    print("all-NaN:", bool(flat_out.isna().all().all()))

    section("Mechanical sign: KYLET_TICK / HASBT_TICK on a 2000-bar walk")
    c2, o2, v2 = ohlcv(2000, seed=11)
    out2 = pimpact_21(c2, o2, v2)
    for col in (f"KYLET_TICK_{LEN}", f"HASBT_TICK_{LEN}"):
        s = out2[col].dropna()
        print(f"{col}: min={s.min():.6f} (expect >= 0), n={len(s)}")
    for col in (f"KYLET_BAR_{LEN}", f"HASBT_BAR_{LEN}"):
        s = out2[col].dropna()
        print(f"{col}: min={s.min():.6f}, max={s.max():.6f} (expect both signs), n={len(s)}")

    section("Scale invariance: price axis (close, open scaled together), volume axis")
    base = pimpact_21(close, open_, volume)
    for axis, scale_fn in (
        ("price", lambda k: pimpact_21(close * k, open_ * k, volume)),
        ("volume", lambda k: pimpact_21(close, open_, volume * k)),
    ):
        for f in (8.0, 64.0):
            scaled = scale_fn(f)
            for col in COLS:
                d = (base[col] - scaled[col]).abs().max()
                print(f"{axis} axis, factor {f}, {col}: max abs diff={d:.3e}")
        for f in (10.0, 3.7):
            scaled = scale_fn(f)
            for col in COLS:
                d = (base[col] - scaled[col]).abs().max()
                print(f"{axis} axis, factor {f}, {col}: max abs diff={d:.3e}")

    section("Reachability / non-constancy on synthetic walk, n=1200, length=21")
    for col in COLS:
        s = out[col]
        print(f"{col}: non-NaN={int(s.notna().sum())} of {len(s)}, distinct={s.dropna().nunique()}, "
              f"range=[{s.min():.4f}, {s.max():.4f}]")

    section("rho against AMIHUD_21 (issue's own flagged comparison; synthetic, NOT Gate E)")
    am = amihud(close, volume, length=21)
    for col in COLS:
        m = out[col].notna() & am.notna()
        if m.sum() > 2:
            rho = out[col][m].corr(am[m], method="spearman")
            print(f"{col} vs AMIHUD_21: n={int(m.sum())} rho={rho:.4f}")

    section("Timing: 1200-bar frame, default length=21")
    t0 = time.perf_counter()
    pimpact_21(close, open_, volume)
    t1 = time.perf_counter()
    print(f"1200 bars: {t1 - t0:.4f}s")
