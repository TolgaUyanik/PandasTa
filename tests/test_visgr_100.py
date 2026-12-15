# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.visgr_100` -- the newest-bar natural-visibility-graph degree
and the horizontal-visibility-graph degree entropy of a 100-bar window (issue #507). Source kind
"math" (Lacasa et al. 2008 PNAS; Luque et al. 2009 PRE; hctsa's `NW_VisibilityGraph` description
read only, no hctsa code, no library installed in this worktree).

What these tests pin, in order of how much it would hurt to lose:

* GATE A, the formula itself, TWO independent artifacts per `docs/ImplementingAnIndicator.md`
  step 4 (a *Paper or book* source):
  (1) `test_oracle_matches_the_module_over_several_windows`: brute-force oracles sharing no code
  with the module -- `_oracle_nvg_newest_degree` implements the issue's LITERAL line-inequality
  (`y_k < y_j + (y_i-y_j)(j-k)/(j-i)`), not the module's equivalent slope-record scan;
  `_oracle_hvg_entropy_scaled` implements the horizontal `r_k < min(r_i, r_j)` adjacency with a
  plain double loop over node pairs, not the module's masked-cummax matrix.
  (2) Two closed-form fixtures derived BY HAND from the definition, not from a second
  transcription of the formula into code: `test_hand_built_flat_jump_gives_full_nvg_degree`
  (constant closes then one jump makes every earlier bar's slope a strict record, by the
  reasoning in its docstring -- NVG = 1.0 exactly) and
  `test_hand_built_strictly_decreasing_returns_give_a_chain_graph` (a strictly decreasing
  sequence of log returns makes every interior point exceed the later endpoint's return, so only
  adjacent bars link -- a chain graph with the two endpoints at degree 1 and every interior bar
  at degree 2, entropy derived by hand from that exact degree multiset).
* CAUSALITY by future-perturbation and a write-index mutant (the module's result shifted one bar
  early), checked on both columns.
* GATE D (scale-free): bit-identical at x8/x64 (the anchor-ratio log cancels an exact
  power-of-two rescale), within tolerance at x10/x3.7, both columns.
* The issue's own NaN rule: warm-up, and a bad close poisoning exactly W=100 windows. A FLAT
  window is deliberately NOT NaN (see the chain-graph fixture above): equal-height obstacles
  block visibility, they do not make the formula undefined.
* Reachability floor: each column produces more than one distinct value over a 600-bar walk.
* Wiring: `Category`, the accessor, and the two column names.
"""
import inspect
import math
import sys
from collections import Counter

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.statistics.visgr_100 import visgr_100, WINDOW_LEN, N_RET, ENTROPY_DIVISOR

NVG, HVG = "VISGR_100_NVG", "VISGR_100_HVG"


def _close(n, seed=0):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


# ------------------------------------------------------------------ Gate A


def _oracle_nvg_newest_degree(y):
    """Independent brute-force reimplementation of the issue's own LITERAL inequality (not the
    module's slope-record scan): `y_k < y_j + (y_i - y_j)(j - k)/(j - i)` for every k strictly
    between i and the newest node j. `y`: 1-d array of WINDOW_LEN log closes."""
    j = len(y) - 1
    degree = 0
    for i in range(j):
        ok = True
        for k in range(i + 1, j):
            line_val = y[j] + (y[i] - y[j]) * (j - k) / (j - i)
            if not (y[k] < line_val):
                ok = False
                break
        if ok:
            degree += 1
    return degree


def _oracle_hvg_entropy_scaled(y):
    """Independent brute-force reimplementation of the horizontal adjacency rule -- a plain
    double loop over every node pair, no monotonic stack, no masked-cummax matrix. `y`: 1-d array
    of WINDOW_LEN log closes."""
    r = [y[t] - y[t - 1] for t in range(1, len(y))]
    n = len(r)
    degree = [0] * n
    for i in range(n):
        for jj in range(i + 1, n):
            if jj == i + 1:
                linked = True
            else:
                linked = all(r[k] < min(r[i], r[jj]) for k in range(i + 1, jj))
            if linked:
                degree[i] += 1
                degree[jj] += 1
    counts = Counter(degree)
    h = -sum((c / n) * math.log(c / n) for c in counts.values())
    return h / ENTROPY_DIVISOR


def test_oracle_matches_the_module_over_several_windows():
    close = _close(250, seed=5)
    y_all = np.log(close.to_numpy())
    out = visgr_100(close)
    checked = 0
    for t in range(WINDOW_LEN - 1, 250, 37):  # a handful of eligible bars, well spread out
        window = y_all[t - WINDOW_LEN + 1:t + 1]
        exp_nvg = _oracle_nvg_newest_degree(window) / N_RET
        exp_hvg = _oracle_hvg_entropy_scaled(window)
        assert out[NVG].iloc[t] == pytest.approx(exp_nvg, abs=1e-9)
        assert out[HVG].iloc[t] == pytest.approx(exp_hvg, abs=1e-9)
        checked += 1
    assert checked == 5


def test_hand_built_flat_jump_gives_full_nvg_degree():
    """99 identical closes then one large jump on the newest bar. y_i = 0 for i < j, y_j = L > 0.
    Walking closest-first (i = j-1 downto 0): s_i = (0 - L)/(j-i) = -L/(j-i), strictly INCREASING
    (less negative) as (j-i) grows, i.e. as i moves farther from j -- so every successive s_i is
    a new record against the running max, and every one of the 99 earlier bars is linked: NVG =
    1.0 exactly, the formula's own upper bound."""
    close = Series([100.0] * (WINDOW_LEN - 1) + [1.0e6])
    assert len(close) == WINDOW_LEN
    out = visgr_100(close)
    row = out.iloc[-1]
    assert row[NVG] == pytest.approx(1.0)


def test_hand_built_strictly_decreasing_returns_give_a_chain_graph():
    """A STRICTLY DECREASING sequence of returns r_1 > r_2 > ... > r_99: for any i < j,
    min(r_i, r_j) = r_j (decreasing, so the later index is smaller), and every interior r_k
    (i < k < j) sits at an EARLIER index than j, hence r_k > r_j = min(r_i, r_j) -- the strict
    inequality `r_k < min(r_i, r_j)` fails for every interior point, so only adjacent bars (no
    interior) ever link. The 99 return-nodes form a chain: the two endpoints have degree 1, the
    other 97 have degree 2. p(1) = 2/99, p(2) = 97/99, H computed by hand from that exact
    multiset -- not from running the module or the oracle above.

    Built from a strictly decreasing INTEGER sequence (margin 1e-4 between consecutive returns,
    ~1e11 times the ~1e-15 relative error a log/exp round-trip can introduce) rather than a
    constant return, because a TRUE constant return is not reproducible bit-for-bit through
    `exp` then `log`: tie-breaking in the strict inequalities above is maximally sensitive to
    exactly that kind of noise, and a naive constant-return construction was measured to land on
    a different, non-chain graph entirely once floating noise broke the exact ties."""
    r_vals = np.arange(N_RET - 1, -1, -1) * 1.0e-4   # 98, 97, ..., 0, scaled: strictly decreasing
    x = np.concatenate([[0.0], np.cumsum(r_vals)])
    assert len(x) == WINDOW_LEN
    close = Series(100.0 * np.exp(x))
    out = visgr_100(close)
    row = out.iloc[-1]

    n = N_RET
    p1, p2 = 2.0 / n, 97.0 / n
    expected_h = -(p1 * math.log(p1) + p2 * math.log(p2))
    assert row[HVG] == pytest.approx(expected_h / ENTROPY_DIVISOR, abs=1e-9)


# ------------------------------------------------------------- causality


def _reach(close, fn=visgr_100, n=None):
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
    src = inspect.getsource(sys.modules["pandas_ta.statistics.visgr_100"])
    marker = '    df.name = "VISGR_100"'
    assert src.count(marker) == 1, "update the mutant: the module's final write moved"
    src = src.replace(marker, "    df = df.shift(-1)\n" + marker)
    ns = {"__name__": "visgr_100_mutant"}
    exec(compile(src, "visgr_100_mutant", "exec"), ns)
    return ns["visgr_100"]


def test_no_look_ahead_and_the_mutant_is_caught():
    close = _close(600)
    assert _reach(close) == 0
    assert _reach(close, fn=_mutant()) >= 1


# ------------------------------------------------------------------ Gate D


@pytest.mark.parametrize("f", [8.0, 64.0])
def test_scale_free_bit_identical_at_powers_of_two(f):
    close = _close(600)
    base, scaled = visgr_100(close), visgr_100(close * f)
    for col in base.columns:
        assert scaled[col].isna().equals(base[col].isna()), (col, f)
        assert scaled[col].dropna().equals(base[col].dropna()), (col, f)


@pytest.mark.parametrize("f", [10.0, 3.7])
def test_scale_free_within_tolerance_otherwise(f):
    close = _close(600)
    base, scaled = visgr_100(close), visgr_100(close * f)
    for col in base.columns:
        assert scaled[col].isna().equals(base[col].isna()), (col, f)
        m = base[col].notna()
        np.testing.assert_allclose(scaled[col][m].to_numpy(), base[col][m].to_numpy(),
                                    rtol=1e-9, atol=1e-9)


# ------------------------------------------------------------- edge cases


def test_nan_until_window_closes():
    out = visgr_100(_close(150))
    assert out.iloc[:WINDOW_LEN - 1].isna().all().all()
    assert out.iloc[WINDOW_LEN - 1:].notna().all().all()


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_poisons_exactly_w_windows(bad):
    close = _close(300, seed=9)
    close.iloc[150] = bad
    out = visgr_100(close)
    assert out.iloc[150:150 + WINDOW_LEN].isna().all().all()
    assert out.iloc[WINDOW_LEN - 1:150].notna().all().all()
    assert out.iloc[150 + WINDOW_LEN:].notna().all().all()


def test_too_few_closes_returns_none():
    assert visgr_100(Series([100.0, 101.0])) is None


def test_nvg_is_in_the_formulas_own_bound():
    """NVG = (linked earlier nodes) / 99, and the newest-minus-one node is always linked, so
    NVG is in (0, 1]."""
    out = visgr_100(_close(600, seed=12))[NVG].dropna()
    assert len(out) > 0
    assert (out > 0.0).all() and (out <= 1.0 + 1e-12).all()


def test_reachability_floor_both_columns_vary():
    out = visgr_100(_close(600, seed=3)).dropna()
    assert len(out) > 0
    assert out[NVG].nunique() > 1
    assert out[HVG].nunique() > 1


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _close(200, seed=11)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "visgr_100" in ta.Category["statistics"]
    out = df.ta.visgr_100()
    assert list(out.columns) == [NVG, HVG]
    pd.testing.assert_frame_equal(out, visgr_100(close))
