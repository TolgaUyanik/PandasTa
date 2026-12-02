# -*- coding: utf-8 -*-
"""Measurement script for `hlz_100` (issue #453, HLZ-100). Produces the
numbers recorded in `docs/Hlz100Measured.md`.

Run: `python docs/measure_hlz_100.py`
"""
import numpy as np
import pandas as pd

from pandas_ta.statistics.hlz_100 import hlz_100, _lookback, WH, LMIN


def _close(n, seed=0, drift=0.0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(drift, sigma, n))))


def _oracle_at(arr, t):
    """Independent re-derivation of the whole formula at bar `t`, by plain
    numpy array slicing -- no pandas `.rolling`, no module code."""
    if t < WH - 1:
        return np.nan
    w = arr[t - WH + 1: t + 1]
    y_prev, dy = w[:-1], np.diff(w)
    var = np.var(y_prev, ddof=1)
    if var == 0:
        return np.nan
    lam = np.cov(y_prev, dy, ddof=1)[0, 1] / var
    if lam >= 0:
        return np.nan
    hl = -np.log(2.0) / lam
    lb = min(max(int(np.floor(hl + 0.5)), LMIN), WH)
    tail = arr[t - lb + 1: t + 1]
    std = tail.std(ddof=1)
    if std == 0:
        return np.nan
    return (arr[t] - tail.mean()) / std


def report_nan_share(label, close):
    out = hlz_100(close)
    eligible = out.iloc[WH - 1:]
    nan_share = eligible.isna().mean()
    print(f"{label}: eligible={len(eligible)} NaN_share={nan_share:.4f}")
    return nan_share


def report_scale(close):
    base = hlz_100(close)
    for k in (8.0, 64.0):
        scaled = hlz_100(close * k)
        masks_match = bool((base.isna() == scaled.isna()).all())
        bit_eq = bool((base[base.notna()] == scaled[scaled.notna()]).all())
        print(f"  x{k}: NaN_masks_match={masks_match} bit_identical={bit_eq}")
    for k in (10.0, 3.7):
        scaled = hlz_100(close * k)
        masks_match = bool((base.isna() == scaled.isna()).all())
        diff = float((base[base.notna()] - scaled[scaled.notna()]).abs().max())
        print(f"  x{k}: NaN_masks_match={masks_match} max_abs_diff={diff:.3e}")


def report_oracle(close, step=23):
    arr = close.to_numpy()
    out = hlz_100(close)
    diffs = []
    checked = 0
    for t in range(WH - 1, len(close), step):
        exp = _oracle_at(arr, t)
        got = float(out.iloc[t])
        if np.isnan(exp):
            assert np.isnan(got)
        else:
            diffs.append(abs(exp - got))
        checked += 1
    if diffs:
        print(f"  oracle: checked={checked} compared={len(diffs)} max_abs_diff={max(diffs):.3e}")
    else:
        print(f"  oracle: checked={checked}, all NaN")


def report_lookback_distribution(close):
    lb = _lookback(close).dropna()
    print(f"  Lb: n={len(lb)} min={lb.min():.0f} max={lb.max():.0f} distinct={lb.nunique()}")


def report_hostile_collapse(drops, n1=1200, n2=1200):
    """A mid-series price collapse by `drops`-fold (an adversarial input
    `halflife` measured first), checked bar by bar against the plain-numpy
    oracle, split by whether that bar's own SMA/STD window straddles the
    collapse point or sits entirely on one side of it. `n1`/`n2` must each be
    several multiples of the largest block size (`4 * (Wh - 1)` = 396 for
    `_lookback`, `4 * Wh` = 400 for `_window_stats` at `length = Wh`), or the
    blocking loops (`range(0, n, block)`) degenerate to a single unblocked
    pass and this measures the pre-fix failure mode instead of the fix."""
    for drop in drops:
        rng = np.random.default_rng(11)
        leg1 = 100_000.0 * np.exp(np.cumsum(rng.normal(0, 0.01, n1)))
        leg2 = leg1[-1] / drop * np.exp(np.cumsum(rng.normal(0, 0.01, n2)))
        close = pd.Series(np.concatenate([leg1, leg2]))
        arr = close.to_numpy()
        out = hlz_100(close)
        lb = _lookback(close)
        straddle_diffs, near_diffs, far_diffs = [], [], []
        for t in range(n1 - 500, min(n1 + n2 - 50, n1 + 1200), 11):
            if np.isnan(out.iloc[t]):
                continue
            length = int(lb.iloc[t])
            straddles = (t - length + 1) < n1 <= t
            exp = _oracle_at(arr, t)
            if np.isnan(exp):
                continue
            diff = abs(float(out.iloc[t]) - exp) / abs(exp)
            if straddles:
                straddle_diffs.append(diff)
            elif t < n1 + 500:   # clear of the jump, but inside a block that may still span it
                near_diffs.append(diff)
            else:                # several block-widths past the jump
                far_diffs.append(diff)
        fmt = lambda xs: f"{max(xs):.3e} (n={len(xs)})" if xs else "n/a"
        print(f"  x{drop:g} collapse (n1={n1}, n2={n2}): straddling-window max rel diff="
              f"{fmt(straddle_diffs)}, clear-but-near (t < n1+500) max rel diff={fmt(near_diffs)}, "
              f"clear-and-far (t >= n1+500) max rel diff={fmt(far_diffs)}")


if __name__ == "__main__":
    print("=== random-walk-like frame (n=600, seed=0, no drift) ===")
    close0 = _close(600, seed=0)
    report_nan_share("  NaN share", close0)
    report_lookback_distribution(close0)
    print("  scale invariance:")
    report_scale(close0)
    print("  Gate A oracle check:")
    report_oracle(close0)

    for drift in (0.003, 0.01, 0.02):
        print(f"=== trending frame (n=600, seed=1, drift={drift}/bar) ===")
        close1 = _close(600, seed=1, drift=drift)
        report_nan_share("  NaN share", close1)
        report_lookback_distribution(close1)

    print("=== hostile input: mid-series price collapse ===")
    report_hostile_collapse([10.0, 100.0, 1000.0, 1e5])
