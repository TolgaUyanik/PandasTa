# -*- coding: utf-8 -*-
"""`smt` -- issue #436. What is pinned, in order of how much it would hurt to lose:

1. Gate A: at `min_length == length` there is exactly ONE start point, so the
   module's max-over-t0 degenerates to one window -- independently recomputed
   with `numpy.linalg.lstsq` (not this module's rolling-moments device) from
   the book's own formula and asserted bit-close
   (`test_against_a_hand_fixture_single_window`). A second fixture,
   `test_against_a_hand_fixture_multi_window`, restores the two things that
   fixture collapses -- the sup over 11 start points and the per-window
   `(t - t0)^phi` normaliser -- by looping the same `lstsq` oracle over every
   window length at several end bars and taking the max itself.
2. Gate B: the module reads only bars <= t. `_reach` (perturb only the tail)
   measures 0 bars of look-ahead for the real module and >= 1 for a mutant
   whose output is shifted one bar into the future.
3. Gate D: bit-identical under close * 8 / * 64 (Poly1 scales its coefficient
   and SE together; the log specs ratio against an anchor that scales the
   same way, so log's shift lands only on the intercept both specs ignore),
   within `rtol=1e-9` under close * 10 / * 3.7.
4. Floor (not Gate C -- that is BIST-only, owner's machine): on the 600-bar
   synthetic frame every column produces values from bar 99 on and is not
   constant.
5. Review-round regression: `test_n_equal_k_is_skipped_not_a_spurious_zero`
   pins the `n <= k` structural skip in `_stat_for_n` -- without it, a
   float-rounding slip at the exact-interpolation boundary (`min_length`
   down to 3, k=3 for Poly1/Poly2) can surface a spurious `0.0` instead of
   the NaN a degenerate start point requires.
6. `test_accessor_forwards_non_default_parameters_under_the_right_name`
   pins that `df.ta.smt()` forwards `length`/`min_length`/`phi`/`offset`
   under their own names, not swapped -- the `supertrend` failure mode
   CLAUDE.md names, invisible to an all-default accessor check.

Measured on this synthetic 600-bar frame (`docs/SmtMeasured.md` has the
numbers from the real run).
"""
import inspect
import sys

import numpy as np
import pandas as pd

from pandas_ta.statistics.smt import smt

N = 600
COLUMNS = ("SMT_POLY1_100_20", "SMT_POLY2_100_20", "SMT_EXP_100_20", "SMT_POW_100_20")


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _same(a, b):
    """Equal values and equal NaN masks, column by column."""
    return all(
        a[c].isna().equals(b[c].isna()) and a[c][a[c].notna()].equals(b[c][b[c].notna()])
        for c in a.columns
    )


def _reach(fn, n=N):
    """Largest number of bars before a cut whose output moves when only bars
    >= cut change, across every column `fn` returns."""
    close = _close(n)
    base = fn(close)
    worst = 0
    for cut in range(100, n - 20, 25):
        pert = close.copy()
        pert.iloc[cut:] = pert.iloc[cut:] * 1.37
        moved = fn(pert)
        for c in base.columns:
            head_b, head_m = base[c].iloc[:cut], moved[c].iloc[:cut]
            diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant():
    """The module with its output shifted one bar INTO THE FUTURE: a real
    non-causal implementation that reports tomorrow's stat today."""
    src = inspect.getsource(sys.modules["pandas_ta.statistics.smt"])
    line = '    df.category = "statistics"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    df = df.shift(-1)\n" + line)
    ns = {"__name__": "smt_mutant"}
    exec(compile(src, "smt_mutant", "exec"), ns)
    return ns["smt"]


def test_it_returns_a_dataframe_with_the_four_named_columns():
    out = smt(_close())
    assert isinstance(out, pd.DataFrame)
    assert list(out.columns) == list(COLUMNS)


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(smt) == 0
    assert _reach(_mutant()) >= 1


def test_scale_free():
    close = _close()
    base = smt(close)
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(smt(close * f), base), f
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = smt(close * f)
        for c in COLUMNS:
            assert out[c].isna().equals(base[c].isna()), (f, c)
            np.testing.assert_allclose(out[c].dropna(), base[c].dropna(), rtol=1e-9, atol=0)


def test_nan_until_length_closes_exist():
    out = smt(_close())
    for c in COLUMNS:
        assert out[c].iloc[:99].isna().all(), f"{c} produced a value before bar 100"


def test_produces_values_and_is_not_constant():
    """A floor, not Gate C: some bars produce a value, and not all the same value."""
    out = smt(_close())
    for c in COLUMNS:
        col = out[c].dropna()
        assert len(col) > 0 and col.nunique() > 1, c


def test_values_are_non_negative():
    """The issue states the output is non-negative (it is |b_hat| over a
    positive scale, divided by a positive (t - t0)^phi)."""
    out = smt(_close())
    for c in COLUMNS:
        col = out[c].dropna()
        assert (col >= 0).all(), c


def test_against_a_hand_fixture_single_window():
    """Gate A: at min_length == length there is exactly one start point (t0
    fixed), so the whole max-over-t0 degenerates to the book's formula on
    ONE window -- recomputed here with `numpy.linalg.lstsq`, independently
    of this module's rolling-moments device, from the formulas in issue #436:

        stat(t0, t) = |b_hat| / (se(b_hat) * (t - t0)^phi)
        se(b_hat)^2 = (e'e / (n - k)) * [(X'X)^-1]_(b,b)
    """
    n = 30
    s = np.arange(1, n + 1, dtype=float)
    # A random-walk window, not a hand-built exact quadratic/exponential: a
    # window that exactly matches a spec's assumed shape drives its e'e to
    # (near) zero, and near machine epsilon there is no meaningful comparison
    # between two different roundings of approximately nothing.
    close = _close(n=n, seed=5)

    def stat(X, y):
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ beta
        sse = float(resid @ resid)
        k = X.shape[1]
        se = (sse / (n - k) * np.linalg.inv(X.T @ X)[-1, -1]) ** 0.5
        return abs(beta[-1]) / (se * (n - 1) ** 0.5)

    out = smt(close, length=n, min_length=n, phi=0.5)
    y_raw, y_log = close.to_numpy(), np.log(close.to_numpy())
    sc = s - (n + 1) / 2.0   # centring reparametrises a/g only; b and se(b) do not move
    X_poly = np.column_stack([np.ones(n), sc, sc * sc])
    X_exp = np.column_stack([np.ones(n), sc])
    X_pow = np.column_stack([np.ones(n), np.log(s)])

    expected = {
        f"SMT_POLY1_{n}_{n}": stat(X_poly, y_raw),
        f"SMT_POLY2_{n}_{n}": stat(X_poly, y_log),
        f"SMT_EXP_{n}_{n}": stat(X_exp, y_log),
        f"SMT_POW_{n}_{n}": stat(X_pow, y_log),
    }
    for col, exp in expected.items():
        np.testing.assert_allclose(out[col].iloc[-1], exp, rtol=1e-9, atol=0)
        assert out[col].iloc[:-1].isna().all(), f"{col}: more than one start point fired"


def test_against_a_hand_fixture_multi_window():
    """Gate A, multi-window: the single-window fixture above pins the
    formula at exactly one n, where both the sup over t0 and the per-window
    `(t - t0)^phi` normaliser are constant and so untested. Here
    `length=30, min_length=20` (11 start points) on a 60-bar walk, the oracle
    loops `numpy.linalg.lstsq` over every n in [20, 30] -- each with its own
    `(n - 1)**phi` -- and takes the max itself, independently of this
    module's rolling-moments device, at three different end bars."""
    length, min_length, phi = 30, 20, 0.5
    close = _close(n=60, seed=7)
    y_raw, y_log = close.to_numpy(), np.log(close.to_numpy())

    def design(n, kind):
        s = np.arange(1, n + 1, dtype=float)
        if kind == "pow":
            return np.column_stack([np.ones(n), np.log(s)])
        sc = s - (n + 1) / 2.0   # same centring as pandas_ta.statistics.smt._design
        if kind in ("poly1", "poly2"):
            return np.column_stack([np.ones(n), sc, sc * sc])
        return np.column_stack([np.ones(n), sc])

    def stat(X, y_window):
        beta, *_ = np.linalg.lstsq(X, y_window, rcond=None)
        resid = y_window - X @ beta
        sse = float(resid @ resid)
        k = X.shape[1]
        n = len(y_window)
        se = (sse / (n - k) * np.linalg.inv(X.T @ X)[-1, -1]) ** 0.5
        return abs(beta[-1]) / (se * (n - 1) ** phi)

    specs = (
        ("SMT_POLY1", y_raw, "poly1"),
        ("SMT_POLY2", y_log, "poly2"),
        ("SMT_EXP", y_log, "exp"),
        ("SMT_POW", y_log, "pow"),
    )
    out = smt(close, length=length, min_length=min_length, phi=phi)

    for end in (35, 45, 59):   # bar positions >= length - 1 = 29
        for tag, y_full, kind in specs:
            col = f"{tag}_{length}_{min_length}"
            best = max(
                stat(design(n, kind), y_full[end - n + 1:end + 1])
                for n in range(min_length, length + 1)
            )
            np.testing.assert_allclose(out[col].iloc[end], best, rtol=1e-9, atol=0)


def test_centering_s_does_not_move_the_top_degree_coefficient():
    """Half of `_design`'s claim, checked where it can be checked reliably:
    `lstsq` recovers the same top-degree coefficient from raw s = 1..n and
    from centred s on the same window -- `lstsq`'s SVD is stable for the
    FITTED COEFFICIENTS even on an ill-conditioned basis, which is why this
    checks `beta` and not `se(beta)`: se needs (X'X)^-1, and forming X'X
    from raw s squares the already-large condition number, which is the
    instability centring exists to avoid (see the Gate A fixture above,
    which caught a ~7-order-of-magnitude disagreement, 1.68e6 vs 1.30e13,
    before centring was added). The se side of the claim is the textbook OLS fact that an affine
    reparametrisation of a regressor changes only the lower-order
    coefficients' variances, not the top-degree one's -- not re-derived
    numerically here because the raw basis is precisely the computation
    that is too unstable to trust.
    """
    n = 30
    s = np.arange(1, n + 1, dtype=float)
    close = _close(n=n, seed=5).to_numpy()
    sc = s - (n + 1) / 2.0

    def top_coef(X, y):
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        return beta[-1]

    for y in (close, np.log(close)):
        for raw_cols, c_cols in (
            ([np.ones(n), s, s * s], [np.ones(n), sc, sc * sc]),
            ([np.ones(n), s], [np.ones(n), sc]),
        ):
            b_raw = top_coef(np.column_stack(raw_cols), y)
            b_c = top_coef(np.column_stack(c_cols), y)
            np.testing.assert_allclose(b_c, b_raw, rtol=1e-6)


def test_rejects_an_out_of_range_phi():
    import pytest
    with pytest.raises(ValueError):
        smt(_close(), phi=1.5)
    with pytest.raises(ValueError):
        smt(_close(), phi=-0.1)


def test_rejects_min_length_below_three_or_above_length():
    import pytest
    with pytest.raises(ValueError):
        smt(_close(), min_length=2)
    with pytest.raises(ValueError):
        smt(_close(), length=20, min_length=30)


def test_n_equal_k_is_skipped_not_a_spurious_zero():
    """At min_length == 3 == k (Poly1/Poly2, k=3), the n=3 start point is an
    exact interpolation: e'e is analytically 0. A float-rounding slip that
    makes `sse` land on a tiny POSITIVE value instead would divide by
    `n - k == 0` and, left unguarded, surface as a finite 0.0 rather than
    the NaN the issue requires ("A start point with e'e = 0 ... is
    skipped"). At length == min_length == 3 there is only this one start
    point, so the Poly1/Poly2 columns must be NaN throughout. Exp/Power
    (k=2) are NOT degenerate at n=3 (n - k == 1, a real one-residual fit),
    so they are checked for the opposite: a real, non-NaN value."""
    out = smt(_close(n=60), length=3, min_length=3, phi=0.5)
    for c in ("SMT_POLY1_3_3", "SMT_POLY2_3_3"):
        assert out[c].isna().all(), f"{c}: expected all-NaN at n == k, got a value"
    for c in ("SMT_EXP_3_3", "SMT_POW_3_3"):
        assert out[c].dropna().gt(0).any(), f"{c}: expected real values at n = k + 1"


def test_accessor_matches_the_direct_call():
    df = pd.DataFrame({"close": _close().to_numpy()})
    direct = smt(df["close"])
    via_accessor = df.ta.smt()
    pd.testing.assert_frame_equal(via_accessor, direct, check_names=False)


def test_accessor_forwards_non_default_parameters_under_the_right_name():
    """All-default args can't catch a keyword mislabelled in core.py's
    accessor (the `supertrend` failure mode CLAUDE.md warns about): a swap
    would still produce the same output at defaults. Non-default length,
    min_length, phi and offset together change the output, so a mislabelled
    forward here would show up as a mismatch against the direct call."""
    df = pd.DataFrame({"close": _close(n=200).to_numpy()})
    kwargs = dict(length=50, min_length=10, phi=0.8, offset=2)
    direct = smt(df["close"], **kwargs)
    via_accessor = df.ta.smt(**kwargs)
    pd.testing.assert_frame_equal(via_accessor, direct, check_names=False)
    # A keyword mislabelled in core.py (e.g. length <-> min_length swapped,
    # or phi dropped into **kwargs) would make this call raise, name its
    # columns differently, or diverge numerically from `direct` above --
    # any of which the assert_frame_equal already catches.
    assert list(direct.columns) == ["SMT_POLY1_50_10", "SMT_POLY2_50_10",
                                     "SMT_EXP_50_10", "SMT_POW_50_10"]
