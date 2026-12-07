# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.polvar_100` -- the Wessel et al. (2000) POLVAR share of
non-overlapping runs of 4 calm or 4 large absolute-log-return steps in the last 99 steps of a
100-close window (issue #503). Source kind "math" (Physical Review E 61(1): 733-739; hctsa's
`MD_PolVar` description read only, no hctsa code, no library installed in this worktree): Gate A
here is an independent, module-free Python loop written directly from the issue's own formula
(`_oracle` below), not a vectorised rewrite of the shipped code.

What these tests pin, in order of how much it would hurt to lose:

* CORRECTNESS against the independent loop oracle over a 300-bar walk, plus a hand-built fixture
  (8 steps of magnitude 5.0 then 91 steps of 0.0) whose threshold, code string and non-overlapping
  run counts are derived in the test itself, not merely hard-coded, and specifically exercises the
  greedy jump across a symbol boundary (two back-to-back runs of 4 "large" steps, then a long run
  of "calm" steps).
* CAUSALITY by future-perturbation and a write-index mutant (the module's result shifted one bar
  early).
* GATE D (scale-free): bit-identical at x8/x64 (the anchor-ratio log cancels an exact
  power-of-two rescale), within tolerance at x10/x3.7.
* The issue's own NaN rules: warm-up, a flat window (sd == 0), a bad close poisoning exactly W=100
  windows.
* Wiring: `Category`, the accessor, and the two column names.
"""
import math

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.statistics.polvar_100 import polvar_100, W, N, D, THRESH_D

LO, HI = "POLVAR_100_LO", "POLVAR_100_HI"


def _close(n, seed=0):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


# ------------------------------------------------------------------ Gate A


def _oracle(close):
    """Independent per-bar Python loop, straight from the issue's own formula: no module code, no
    `sliding_window_view`, no `_greedy_counts`."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    lo = np.full(n, np.nan)
    hi = np.full(n, np.nan)
    for t in range(W - 1, n):
        window = c[t - W + 1:t + 1]
        if not all(math.isfinite(v) and v > 0.0 for v in window):
            continue
        x = [math.log(v) for v in window]
        r = [x[i] - x[i - 1] for i in range(1, W)]
        mean_r = sum(r) / len(r)
        var = sum((v - mean_r) ** 2 for v in r) / (len(r) - 1)
        if var <= 0.0:
            continue
        sigma = math.sqrt(var)
        thresh = THRESH_D * sigma
        code = [1 if abs(v) >= thresh else 0 for v in r]

        def scan(sym):
            i, count = 0, 0
            while i <= len(code) - D:
                if all(code[i + k] == sym for k in range(D)):
                    count += 1
                    i += D
                else:
                    i += 1
            return count

        lo[t] = scan(0) / len(r)
        hi[t] = scan(1) / len(r)
    idx = close.index
    return Series(lo, index=idx), Series(hi, index=idx)


def test_matches_an_independent_loop_oracle():
    close = _close(300, seed=2)
    out = polvar_100(close)
    ref_lo, ref_hi = _oracle(close)
    for col, ref in ((LO, ref_lo), (HI, ref_hi)):
        mine = out[col]
        assert mine.isna().equals(ref.isna()), col
        m = mine.notna()
        np.testing.assert_allclose(mine[m].to_numpy(), ref[m].to_numpy(), rtol=1e-9, atol=1e-12)


def test_hand_built_run_boundary_fixture():
    """99 steps: 8 of magnitude 5.0 then 91 of magnitude 0.0. sigma (ddof=1) of this array is
    1.3696..., so the threshold (1.0 * sigma) sits strictly between 0.0 and 5.0 -- every one of
    the first 8 steps codes 1 ("large"), every one of the rest codes 0 ("calm"), with no
    ambiguous value on either side. The scan for symbol 1 finds exactly two back-to-back
    non-overlapping runs of 4 at the start (i=0..3, i=4..7) then nothing else (HI = 2/99); the
    scan for symbol 0 cannot start until i=8 (the first 4-zero run is rejected at i=0..7, since
    those positions are 1, not 0) and then packs 22 consecutive non-overlapping runs of 4 into
    the remaining 91-zero tail, i=8,12,...,92 (LO = 22/99) -- this boundary-crossing and the
    greedy jump landing exactly on i=92 (the last position with i <= N-D=95 that still starts a
    full run) is what the random-oracle test above does not reliably exercise."""
    r = np.array([5.0] * 8 + [0.0] * 91)
    sigma = r.std(ddof=1)
    thresh = THRESH_D * sigma
    assert 0.0 < thresh < 5.0  # a clean separation exists; code is unambiguous
    x = np.concatenate([[0.0], np.cumsum(r)])
    close = Series(100.0 * np.exp(x))
    assert len(close) == W

    out = polvar_100(close)
    row = out.iloc[-1]
    assert row[HI] == pytest.approx(2.0 / N)
    assert row[LO] == pytest.approx(22.0 / N)
    # independently derived from the same formula, by the module-free oracle
    ref_lo, ref_hi = _oracle(close)
    assert row[LO] == pytest.approx(ref_lo.iloc[-1])
    assert row[HI] == pytest.approx(ref_hi.iloc[-1])


def test_proportions_are_bounded_by_one_over_d():
    """At most floor(N/D) = 24 non-overlapping runs fit in 99 steps, so POLVAR_s <= 24/99, well
    under the issue's own stated range [0, 1/D] = [0, 0.25]."""
    out = polvar_100(_close(800, seed=7))
    for col in (LO, HI):
        vals = out[col].dropna()
        assert len(vals) > 0
        assert (vals >= 0.0).all() and (vals <= 24.0 / N + 1e-12).all()


# ------------------------------------------------------------- causality


def _reach(close, fn=polvar_100, n=None):
    n = n or len(close)
    base = fn(close)
    worst = 0
    for cut in range(150, n - 20, 25):
        pert = close.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * 1.37
        moved = fn(pert)
        for col in base.columns:
            head_b, head_m = base[col].iloc[:cut], moved[col].iloc[:cut]
            diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The module with its result shifted one bar AHEAD: a real non-causal implementation."""
    import inspect
    import sys
    src = inspect.getsource(sys.modules["pandas_ta.statistics.polvar_100"])
    marker = '    df.name = "POLVAR_100"'
    assert src.count(marker) == 1, "update the mutant: the module's final write moved"
    src = src.replace(marker, "    df = df.shift(-1)\n" + marker)
    ns = {"__name__": "polvar_100_mutant"}
    exec(compile(src, "polvar_100_mutant", "exec"), ns)
    return ns["polvar_100"]


def test_no_look_ahead_and_the_mutant_is_caught():
    close = _close(600)
    assert _reach(close) == 0
    assert _reach(close, fn=_mutant()) >= 1


# ------------------------------------------------------------------ Gate D


@pytest.mark.parametrize("f", [8.0, 64.0])
def test_scale_free_bit_identical_at_powers_of_two(f):
    close = _close(600)
    base, scaled = polvar_100(close), polvar_100(close * f)
    for col in base.columns:
        assert scaled[col].isna().equals(base[col].isna()), (col, f)
        assert scaled[col].dropna().equals(base[col].dropna()), (col, f)


@pytest.mark.parametrize("f", [10.0, 3.7])
def test_scale_free_within_tolerance_otherwise(f):
    close = _close(600)
    base, scaled = polvar_100(close), polvar_100(close * f)
    for col in base.columns:
        assert scaled[col].isna().equals(base[col].isna()), (col, f)
        m = base[col].notna()
        np.testing.assert_allclose(scaled[col][m].to_numpy(), base[col][m].to_numpy(),
                                    rtol=1e-9, atol=1e-9)


# ------------------------------------------------------------- edge cases


def test_nan_until_window_closes():
    out = polvar_100(_close(150))
    assert out.iloc[:W - 1].isna().all().all()
    assert out.iloc[W - 1:].notna().all().all()


def test_flat_window_is_nan():
    close = Series([100.0] * W + list(_close(50, seed=3).to_numpy()))
    out = polvar_100(close)
    assert out.iloc[W - 1].isna().all()  # window = W identical closes, sd == 0
    assert out.iloc[-1].notna().all()  # window has since moved past the flat run


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_poisons_exactly_w_windows(bad):
    close = _close(300, seed=9)
    close.iloc[150] = bad
    out = polvar_100(close)
    assert out.iloc[150:150 + W].isna().all().all()
    assert out.iloc[W - 1:150].notna().all().all()
    assert out.iloc[150 + W:].notna().all().all()


def test_too_few_closes_returns_none():
    assert polvar_100(Series([100.0, 101.0])) is None


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _close(200, seed=11)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "polvar_100" in ta.Category["statistics"]
    out = df.ta.polvar_100()
    assert list(out.columns) == [LO, HI]
    pd.testing.assert_frame_equal(out, polvar_100(close))
