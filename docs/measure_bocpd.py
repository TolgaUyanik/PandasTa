# -*- coding: utf-8 -*-
"""Reproduce every number in docs/BocpdMeasured.md for `bocpd` (PandasTa issue #455, BOCPD).

Run from the repository root:

    python docs/measure_bocpd.py

Gates A-D and the synthetic reachability only. Gate E needs the private Backtesting engine and
the 89 frozen ALTPORT-1 BIST frames, which are not in this worktree; the launcher runs it after
this porting session.
"""
import inspect
import math
import sys

import numpy as np
import pandas as pd
from pandas import Series

from pandas_ta.statistics.bocpd import (
    HAZARD, LOG_HAZARD, LOG_SURVIVAL, MAX_RUN, MIN_OBS, RECENT_WINDOW,
    ALPHA0, BETA0, KAPPA0, MU0,
    _bocpd_step, _initial_state, bocpd,
)

_REAL = sys.modules["pandas_ta.statistics.bocpd"]


def head(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def walk(n=1500, seed=11, sigma=0.015, drift=0.0):
    rng = np.random.default_rng(seed)
    return Series(100.0 * np.exp(np.cumsum(rng.normal(drift, sigma, n))))


def compare(name, a, b, tol=1e-9):
    masks_agree = bool((a.isna() == b.isna()).all())
    m = a.notna() & b.notna()
    x, y = a[m], b[m]
    diff = (x - y).abs()
    within = bool((diff <= tol).all()) if len(diff) else True
    print(f"  {name}: n={int(m.sum())} max|diff|={diff.max() if len(diff) else float('nan'):.6e} "
          f"within_tol={within} nan-masks-agree={masks_agree}")
    return diff.max() if len(diff) else float("nan"), within, masks_agree


# ----------------------------------------------------------------- Gate A


def scalar_bocpd(close, hazard=HAZARD, max_run=MAX_RUN, recent=RECENT_WINDOW, min_obs=MIN_OBS):
    """Independent re-implementation in plain Python scalars and lists: no numpy, no module
    helpers (its own math.lgamma-based Student-t logpdf and its own logsumexp), the full
    Adams-MacKay recursion written out bar by bar."""
    logh, logs = math.log(hazard), math.log1p(-hazard)

    def initial():
        return [0.0], [MU0], [KAPPA0], [ALPHA0], [BETA0]

    c = [float(v) for v in close.to_numpy()]
    n = len(c)
    p5 = [float("nan")] * n
    rl = [float("nan")] * n
    logw, m, k, a, b = initial()
    warm = 0
    prev = None
    for t in range(n):
        cur = c[t]
        x = None
        valid = (prev is not None and math.isfinite(prev) and prev > 0.0
                 and math.isfinite(cur) and cur > 0.0)
        if valid:
            r = math.log(cur / prev)
            if math.isfinite(r):
                x = r
            else:
                valid = False
        prev = cur
        if not valid:
            logw, m, k, a, b = initial()
            warm = 0
            continue

        K = len(logw)
        pw = [0.0] * K
        for l in range(K):
            nu = 2.0 * a[l]
            s2 = b[l] * (k[l] + 1.0) / (a[l] * k[l])
            z2 = (x - m[l]) ** 2 / (nu * s2)
            logpdf = (math.lgamma((nu + 1.0) / 2.0) - math.lgamma(nu / 2.0)
                      - 0.5 * (math.log(nu) + math.log(math.pi) + math.log(s2))
                      - 0.5 * (nu + 1.0) * math.log1p(z2))
            pw[l] = logw[l] + logpdf if math.isfinite(logpdf) else float("-inf")

        terms = [v + logh for v in pw]
        tmax = max(terms)
        new_w0 = (tmax + math.log(sum(math.exp(v - tmax) for v in terms))
                  if math.isfinite(tmax) else float("-inf"))
        grown_w = [v + logs for v in pw]
        k_next = [k[l] + 1.0 for l in range(K)]
        m_next = [(k[l] * m[l] + x) / k_next[l] for l in range(K)]
        a_next = [a[l] + 0.5 for l in range(K)]
        b_next = [b[l] + (k[l] / k_next[l]) * (x - m[l]) ** 2 / 2.0 for l in range(K)]

        new_logw = ([new_w0] + grown_w)[:max_run + 1]
        new_m = ([MU0] + m_next)[:max_run + 1]
        new_k = ([KAPPA0] + k_next)[:max_run + 1]
        new_a = ([ALPHA0] + a_next)[:max_run + 1]
        new_b = ([BETA0] + b_next)[:max_run + 1]

        tmax2 = max(new_logw)
        total = (tmax2 + math.log(sum(math.exp(v - tmax2) for v in new_logw))
                 if math.isfinite(tmax2) else float("-inf"))
        if not math.isfinite(total):
            logw, m, k, a, b = initial()
            warm = 0
            continue

        logw = [v - total for v in new_logw]
        m, k, a, b = new_m, new_k, new_a, new_b
        warm += 1
        if warm >= min_obs:
            p5[t] = min(1.0, max(0.0, sum(math.exp(v) for v in logw[:recent + 1])))
            best_idx = max(range(len(logw)), key=lambda i: logw[i])
            rl[t] = best_idx / max_run
    return Series(p5, index=close.index), Series(rl, index=close.index)


def gate_a():
    head("GATE A -- the issue's own formula (source kind: math)")
    print("""x_t = ln(close_t/close_(t-1)); w_l the log posterior over run length l; f_l the
Student-t predictive; w_0' = logsumexp_l(w_l + log f_l(x) + logH); w_(l+1)' = w_l + log f_l(x)
+ logS; BOCPD_P5 = clip(SUM_{l=0..5} exp(w_l), 0, 1); BOCPD_RL = argmax_l(w_l) / 252.""")

    print("\nA1. Exact closed form after the FIRST valid observation.")
    print("""  Before any return, there is exactly ONE run (l=0, logw=0.0 exactly). After the
  first update the array has exactly two entries: new run 0 (weight pw_0 + logH) and grown run 1
  (weight pw_0 + logS), where pw_0 = 0.0 + logpdf_0(x) = logpdf_0(x) for ANY finite x -- the
  normalising logsumexp factors as pw_0 + logsumexp([logH, logS]), and logH + logS's natural
  exponentials sum to EXACTLY h + (1-h) = 1, so pw_0 cancels out of the normalised weights
  regardless of what x is. The normalised posterior after the first observation is therefore
  [logH, logS] to within floating round-off, independent of x.""")
    for x in (0.0, 0.0137, -0.025, 5.0, -5.0):
        logw, _, _, _, _ = _bocpd_step(x, *_initial_state())
        print(f"  x={x!r:>8}: logw={logw.tolist()} "
              f"diff_to_[logH,logS]=[{logw[0] - LOG_HAZARD:.3e}, {logw[1] - LOG_SURVIVAL:.3e}]")

    print("\nA2. Against an independent implementation in plain Python scalars/lists (its own")
    print("  math.lgamma logpdf and its own logsumexp), 1500-bar walk.")
    close = walk(1500, seed=11)
    out = bocpd(close)
    p5_loop, rl_loop = scalar_bocpd(close)
    compare("BOCPD_P5 vs scalar loop", out["BOCPD_P5"], p5_loop)
    compare("BOCPD_RL vs scalar loop", out["BOCPD_RL"], rl_loop)


# ----------------------------------------------------------------- Gate B


def mutant_backdated():
    """The DataFrame shifted one bar EARLIER before return: a real non-causal implementation."""
    src = inspect.getsource(_REAL)
    line = "    df = DataFrame({p5.name: p5, rl.name: rl})"
    assert src.count(line) == 1, "update the mutant: the module's frame construction moved"
    src = src.replace(line, line + "\n    df = df.shift(-1)")
    ns = {"__name__": "bocpd_mutant_backdated"}
    exec(compile(src, "bocpd_mutant_backdated", "exec"), ns)
    return ns["bocpd"]


def mutant_prevclose_direction():
    """prev_c reads TOMORROW's close instead of yesterday's: a future-looking return."""
    src = inspect.getsource(_REAL)
    block = ("    prev_c = np.empty(n, dtype=float)\n"
              "    prev_c[0] = np.nan\n"
              "    prev_c[1:] = c[:-1]\n")
    assert src.count(block) == 1, "update the mutant: the prev_c block moved"
    mutated = ("    prev_c = np.empty(n, dtype=float)\n"
               "    prev_c[-1] = np.nan\n"
               "    prev_c[:-1] = c[1:]\n")
    src = src.replace(block, mutated)
    ns = {"__name__": "bocpd_mutant_prevclose_direction"}
    exec(compile(src, "bocpd_mutant_prevclose_direction", "exec"), ns)
    return ns["bocpd"]


def mutant_write_index():
    """The per-bar output written to t - 1 instead of t: a loop-specific back-dating bug, the
    shape this fork has shipped before on rolling windows (bos/choch), here on a plain loop."""
    src = inspect.getsource(_REAL)
    block = ("            p5[t] = min(1.0, max(0.0, float(np.exp(logw[:RECENT_WINDOW + 1]).sum())))\n"
              "            rl[t] = float(np.argmax(logw)) / MAX_RUN\n")
    assert src.count(block) == 1, "update the mutant: the output-write lines moved"
    mutated = ("            p5[t - 1] = min(1.0, max(0.0, float(np.exp(logw[:RECENT_WINDOW + 1]).sum())))\n"
               "            rl[t - 1] = float(np.argmax(logw)) / MAX_RUN\n")
    src = src.replace(block, mutated)
    ns = {"__name__": "bocpd_mutant_write_index"}
    exec(compile(src, "bocpd_mutant_write_index", "exec"), ns)
    return ns["bocpd"]


def future_perturbation_sweep(fn, n=1500, seed=11, js=range(100, 1400, 50)):
    close = walk(n, seed)
    base = fn(close)
    leaks = 0
    for j in js:
        pert = close.copy()
        rng = np.random.default_rng(j)
        pert.iloc[j:] = pert.iloc[j:] * np.exp(rng.normal(0, 0.05, n - j))
        moved = fn(pert)
        for col in range(base.shape[1]):
            a, b = base.iloc[:j, col], moved.iloc[:j, col]
            same = (a == b) | (a.isna() & b.isna())
            if not same.all():
                leaks += 1
                break
    return leaks, len(list(js))


def gate_b():
    head("GATE B -- causality, by mutant, future-perturbation sweep")
    for name, fn in (("real module", bocpd),
                      ("mutant: df.shift(-1) before return", mutant_backdated()),
                      ("mutant: prev_c reads tomorrow's close", mutant_prevclose_direction()),
                      ("mutant: output written to t - 1", mutant_write_index())):
        leaks, total = future_perturbation_sweep(fn)
        print(f"  {name}: leaks at {leaks}/{total} J values")


# ----------------------------------------------------------------- Gate C/D


def gate_c_and_d():
    head("GATE C -- reachability (synthetic; real-data counts come from the launcher's Gate E)")
    close = walk(1500, seed=11)
    out = bocpd(close)
    p5, rl = out["BOCPD_P5"], out["BOCPD_RL"]
    print(f"  columns: {list(out.columns)}")
    print(f"  first valid index: P5={p5.first_valid_index()} RL={rl.first_valid_index()} "
          f"(should be bar {MIN_OBS}, the 21st close)")
    print(f"  fired bars: P5={int(p5.notna().sum())}/{len(p5)} distinct={p5.dropna().nunique()} "
          f"RL={int(rl.notna().sum())}/{len(rl)} distinct={rl.dropna().nunique()}")
    print(f"  P5 range: [{p5.min():.6f}, {p5.max():.6f}]  RL range: [{rl.min():.6f}, {rl.max():.6f}]")

    head("GATE D -- scale-free")
    for f in (8.0, 64.0, 10.0, 3.7):
        out_f = bocpd(close * f)
        for col in ("BOCPD_P5", "BOCPD_RL"):
            compare(f"x{f} {col}", out[col], out_f[col])

    head("WARM-UP / reset: one bad close deep in the series (bar 500 of 1000, no spontaneous resets)")
    base = bocpd(walk(1000, seed=11))
    for bad, label in ((np.nan, "NaN"), (0.0, "zero"), (-5.0, "negative"),
                       (np.inf, "infinite"), (1e-310, "subnormal")):
        c2 = walk(1000, seed=11).copy()
        c2.iloc[500] = bad
        out2 = bocpd(c2)
        p5_2 = out2["BOCPD_P5"]
        moved_before = int((~((base["BOCPD_P5"].iloc[:500] == p5_2.iloc[:500]) |
                               (base["BOCPD_P5"].iloc[:500].isna() & p5_2.iloc[:500].isna()))).sum())
        newly_nan_bars = [i for i in range(500, 525) if p5_2.iloc[i] != p5_2.iloc[i]]
        # Search AFTER the NaN run, not from bar 500: the subnormal case leaves bar 500 itself
        # non-NaN (docstring item 3), so starting the scan at 500 would just re-find that bar
        # instead of where output resumes once the run ends.
        scan_from = (max(newly_nan_bars) + 1) if newly_nan_bars else 500
        first_resumed = next((i for i in range(scan_from, 540) if p5_2.iloc[i] == p5_2.iloc[i]), None)
        print(f"  {label} close at bar 500: moved-before={moved_before} "
              f"newly-NaN-run={len(newly_nan_bars)} first_resumed_bar={first_resumed}")


def rho(a, b):
    return round(a.corr(b, method="spearman"), 4)


def comparator_rho():
    head("RHO AGAINST THE ISSUE'S THREE NAMED COMPARATORS (NOT Gate E, synthetic)")
    import pandas_ta as ta
    for seed in (1, 2, 3):
        close = walk(1500, seed=seed)
        out = bocpd(close)
        comparators = {
            "CUSUM_100": ta.cusum(close),
            "LEVELSHIFTIDX_100": ta.level_shift_idx(close),
            "KPSS_100": ta.kpss(close),
        }
        for col in ("BOCPD_P5", "BOCPD_RL"):
            a = out[col]
            for name, x in comparators.items():
                both = a.notna() & x.notna()
                print(f"  seed={seed} {col} vs {name}: rho={rho(a[both], x[both])}, "
                      f"n={int(both.sum())}")


def wiring():
    head("WIRING -- counts re-read from the package, not retyped by hand")
    import pandas_ta as ta
    total = sum(map(len, ta.Category.values()))
    stats = len(ta.Category["statistics"])
    print(f"  Category total: {total}  statistics: {stats}")
    print(f"  'bocpd' in Category['statistics']: {'bocpd' in ta.Category['statistics']}")
    print(f"  df.ta.bocpd accessor exists: {hasattr(ta.AnalysisIndicators, 'bocpd')}")


def debug_subnormal_pattern():
    head("DEBUG -- exact per-bar NaN pattern around a subnormal close at bar 500")
    close = walk(1000, seed=11).copy()
    close.iloc[500] = 1e-310
    out = bocpd(close)
    p5 = out["BOCPD_P5"]
    for i in range(495, 525):
        print(f"  {i}: {p5.iloc[i]!r}")


if __name__ == "__main__":
    gate_a()
    gate_b()
    gate_c_and_d()
    comparator_rho()
    wiring()
    debug_subnormal_pattern()
