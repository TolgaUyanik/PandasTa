# -*- coding: utf-8 -*-
"""`svdent_60` -- SVD entropy of the lag-embedded log returns (issue #447), in order of how much it
would hurt to lose, with the measured numbers in docs/Svdent60Measured.md.

* Gate A (weakest kind: a hand fixture, antropy not installed here) -- on 4 real windows of a
  600-bar walk (the first fired bar, two interior, the last bar) the module's singular values,
  read through the full entropy formula, agree with an INDEPENDENT numerical path (eigenvalues of
  `Y.T @ Y` via `numpy.linalg.eigh`, not `numpy.linalg.svd`) to 1e-9, plus a NaN assertion one bar
  short of a full window (`test_gate_a_independent_svd_path_agrees`). A degenerate rank-one window
  (every embedding row identical) reads SVDENT = 0.0 exactly (`test_gate_a_hand_fixture_rank_one_is_zero`).
  `test_gate_a_hand_fixture_equal_singular_values_is_one` is FORMULA ARITHMETIC ONLY -- it never
  calls `svdent_60` -- and checks that an orthonormal 58x3 matrix (three equal singular values)
  gives SVDENT = 1.0 exactly; `test_module_reads_near_one_on_near_isotropic_returns` is what
  actually exercises the module's own code near that ceiling, on near-isotropic (iid) returns,
  with both a floor and a ceiling assertion.
* Gate B -- the mutant (module read one bar ahead) is caught; the module itself reaches 0.
* Gate D -- BIT-IDENTICAL at x8/x64 (the module computes `r = np.log(c[1:] / c[:-1])`, a single
  RATIO under one `np.log` call, exact under any constant rescale); x10/x3.7 also measured as a
  tolerance (`rtol=1e-9, atol=1e-12`, max |difference| 3.331e-16, NaN masks equal), matching the
  scaffold's two-tier shape.
* Floor -- produces more than one distinct value on a 600-bar walk, and is NaN before `length + 1`
  closes exist and on an all-zero-return (flat price) window.
"""
import inspect
import sys

import numpy as np
import pandas as pd

from pandas_ta.statistics.svdent_60 import svdent_60, ORDER, DELAY, MIN_LENGTH

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _reach(fn, n=N):
    """Largest number of bars before a cut whose output moves when only bars >= cut change."""
    close = _close(n)
    base = fn(close)
    worst = 0
    for cut in range(100, n - 20, 25):
        pert = close.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * 1.37
        moved = fn(pert)
        head_b, head_m = base.iloc[:cut], moved.iloc[:cut]
        diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
        if diff.any():
            worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The module with its result read one bar AHEAD: a real non-causal implementation."""
    src = inspect.getsource(sys.modules["pandas_ta.statistics.svdent_60"])
    line = "    svdent.name = "
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    svdent = svdent.shift(-1)\n" + line)
    ns = {"__name__": "svdent_60_mutant"}
    exec(compile(src, "svdent_60_mutant", "exec"), ns)
    return ns["svdent_60"]


def _svd_entropy_via_eigh(window, order=ORDER, delay=DELAY):
    """Reference path: singular values of Y as sqrt(eigenvalues of Y.T @ Y), via `eigh` rather
    than `svd`. Independent of the module's own `numpy.linalg.svd` call."""
    rows = len(window) - (order - 1) * delay
    y = np.stack([window[i:i + order * delay:delay] for i in range(rows)])
    eigvals = np.linalg.eigh(y.T @ y)[0]
    s = np.sqrt(np.clip(eigvals[::-1], 0, None))
    sum_s = s.sum()
    if sum_s <= 0:
        return np.nan
    sbar = s / sum_s
    terms = np.where(sbar > 0, sbar * np.log2(np.where(sbar > 0, sbar, 1.0)), 0.0)
    return -terms.sum() / np.log2(order)


def test_it_returns_a_series():
    assert isinstance(svdent_60(_close()), pd.Series)


def test_gate_a_independent_svd_path_agrees():
    """The module's `numpy.linalg.svd` singular values, read through the full entropy formula,
    agree with an eigenvalue-based path on real (non-degenerate) windows of a walk."""
    close = _close()
    out = svdent_60(close)
    c = close.to_numpy(dtype=float)
    r = np.diff(np.log(c))  # r[i] = log(c[i+1] / c[i]), one shorter than close
    length = 60
    checked = 0
    for t in (60, 120, 300, 599):  # bars with a full window ( >= length + 1 closes)
        # The window the module reads at close index t is log(c[t-length+1..t]/prev), which in
        # this diff-indexed r is r[t-length : t].
        window = r[t - length:t]
        expected = _svd_entropy_via_eigh(window)
        got = out.iloc[t]
        assert abs(got - expected) < 1e-9, (t, got, expected)
        checked += 1
    assert checked >= 3
    assert np.isnan(out.iloc[59])  # one bar short of `length + 1` closes


def test_gate_a_hand_fixture_rank_one_is_zero():
    """A window whose embedding matrix is RANK ONE (every row IDENTICAL) has exactly one nonzero
    singular value, so sbar = [1, 0, 0] and SVDENT = -1*log2(1) = 0.0 exactly."""
    # 61 closes growing at a CONSTANT log return r_val every bar: every row of the embedding
    # window, [w_i, w_i+1, w_i+2] = [r_val, r_val, r_val], is the SAME vector, hence rank 1.
    r_val = 1e-3
    close = pd.Series(100.0 * np.exp(r_val * np.arange(61, dtype=float)))
    out = svdent_60(close, length=60)
    assert abs(out.iloc[60]) < 1e-9  # exactly 0 analytically; SVD's own rounding noise allowed


def test_gate_a_hand_fixture_equal_singular_values_is_one():
    """FORMULA ARITHMETIC ONLY -- does not call `svdent_60` or exercise its code. An arbitrary
    orthonormal 58x3 matrix is not a valid lag embedding of any 60-return window (a sliding
    embedding is Hankel-structured: only 60 numbers are free, not 174), so this is an independent
    hand check that the sbar/log2/log2(order) ARITHMETIC in the formula is right: 3 orthogonal
    columns of equal norm have three EQUAL singular values, so sbar = [1/3, 1/3, 1/3] and
    SVDENT = log2(3)/log2(3) = 1.0 exactly. `test_module_reads_near_one_on_near_isotropic_returns`
    below is what actually exercises the module's own code near this ceiling."""
    rng = np.random.default_rng(0)
    y = np.array(np.linalg.qr(rng.normal(size=(58, 3)))[0])  # 58x3, orthonormal columns
    s = np.linalg.svd(y, compute_uv=False)
    assert np.allclose(s, s[0])  # orthonormal columns -> all singular values equal (= 1)
    sbar = s / s.sum()
    h = -(sbar * np.log2(sbar)).sum() / np.log2(3)
    assert abs(h - 1.0) < 1e-12


def test_module_reads_near_one_on_near_isotropic_returns():
    """Exercises the module's OWN sbar / log2_sbar / log2(ORDER) lines near the ceiling: iid
    (uncorrelated) log returns have no lag structure, so the embedding is close to isotropic and
    the real `svdent_60` call should read close to 1.0, not merely the hand-derived formula."""
    out = svdent_60(_close()).dropna()
    assert (out > 0.95).mean() > 0.95
    assert out.max() <= 1.0 + 1e-9  # a dropped `/ log2(ORDER)` would sail past this


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(svdent_60) == 0
    assert _reach(_mutant()) >= 1


def _same(a, b):
    """Equal values and equal NaN masks (docs/new_indicator.py's own scaffold helper)."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def test_scale_free():
    """BIT-IDENTICAL at x8/x64: the module computes `r = np.log(c[1:] / c[:-1])`, a single RATIO
    under one `np.log` call, so `(f*a) / (f*b) == a / b` exactly in float64 -- `r`, `Y` and the
    SVD's input bytes are unchanged by any constant rescale, power-of-two or not. x10/x3.7 are
    measured as a tolerance anyway (not because the ratio form needs it here, but to match the
    scaffold's two-tier shape): max |difference| 3.331e-16, NaN masks identical in every case
    (docs/Svdent60Measured.md, Gate D)."""
    close = _close()
    base = svdent_60(close)
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(svdent_60(close * f), base), f
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = svdent_60(close * f)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=1e-12)


def test_produces_values_and_is_not_constant():
    """A floor, not Gate C: some bars produce a value, and not all the same value."""
    out = svdent_60(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1


def test_nan_before_length_plus_one_closes():
    close = _close(n=80)
    out = svdent_60(close, length=60)
    assert out.iloc[:60].isna().all()
    assert out.iloc[60:].notna().any()


def test_flat_price_is_nan_everywhere():
    """All-zero returns -> sum(s) = 0 -> NaN, not a 0/0 value."""
    close = pd.Series(np.full(80, 100.0))
    out = svdent_60(close, length=60)
    assert out.isna().all()


def test_short_length_falls_back_to_default():
    out = svdent_60(_close(), length=MIN_LENGTH - 1)
    assert out.name == "SVDENT_60"
