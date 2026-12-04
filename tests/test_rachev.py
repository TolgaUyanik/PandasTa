# -*- coding: utf-8 -*-
"""`rachev` -- the Rachev ratio (issue #472, RACHEV-252): the mean of the best `alpha`-fraction
of a rolling window's simple returns divided by the size (absolute value) of the mean of the
worst `beta`-fraction, at `length=252`, `alpha=beta=0.05` (12 observations per tail; `n_a =
n_b = max(1, floor(0.05 * 252)) = 12`). Source: Stoyanov, Rachev and Fabozzi (2005), as cited
by Quantpedia (not looked up independently -- see the module docstring). Measurements are in
`docs/RachevMeasured.md`; this run's numbers come from `docs/measure_rachev.py`.

No Pine or TA-Lib source exists for this one -- it is a published math formula, not a chart
script -- so CORRECTNESS is checked against an independent `sorted(...)[:n]`/`[-n:]` loop and
two hand-built windows, the same pattern used for `ie_asym` (`docs/IeAsymMeasured.md`) and
`pfe` (`docs/PfeMeasured.md`), not a line citation.

What these tests pin, in order of how much it would hurt to lose them:

* CAUSALITY by future-perturbation (`_reach`) and a mutant (`_mutant`, an `importlib`-read,
  `exec`'d-in-memory copy with its final write shifted one bar ahead): the real module reaches
  0 bars back on any cut, the mutant at least 1.
* SCALE-FREE: bit-identical under x8/x64 (both legs of the return ratio are rescaled by the
  same power of two, so the quotient of means is unchanged bit for bit), within 1e-9 under
  x10/x3.7 with matching NaN masks, and `0 < fires < n` with more than one distinct value.
* CORRECTNESS: a hand-built window with a known best/worst split, an independent
  `np.sort`-based loop over a random walk, and the NaN rules (short window, a bad close in the
  window, a non-losing lower tail).
* Wiring: `Category`, the accessor (including `alpha`/`beta` forwarded under their own names),
  and the column name `RACHEV_252_0.05_0.05`.
"""
import inspect
import sys

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.statistics.rachev import rachev

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _reach(fn, n=N):
    """Largest number of bars before a cut whose output moves when only bars >= cut change."""
    close = _close(n)
    base = fn(close)
    worst = 0
    for cut in range(260, n - 20, 25):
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
    src = inspect.getsource(sys.modules["pandas_ta.statistics.rachev"])
    line = "    rr.name = "
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    rr = rr.shift(-1)\n" + line)
    ns = {"__name__": "rachev_mutant"}
    exec(compile(src, "rachev_mutant", "exec"), ns)
    return ns["rachev"]


def _reference(close, length=252, alpha=0.05, beta=0.05):
    """Independent loop: plain Python/numpy, no pandas `.rolling`, mirroring the formula."""
    c = close.to_numpy(dtype=float)
    n_a = max(1, int(np.floor(alpha * length)))
    n_b = max(1, int(np.floor(beta * length)))
    out = np.full(len(c), np.nan)
    for t in range(length, len(c)):
        window_closes = c[t - length:t + 1]
        if np.any(~np.isfinite(window_closes)) or np.any(window_closes <= 0):
            continue
        r = window_closes[1:] / window_closes[:-1] - 1.0
        if not np.all(np.isfinite(r)):
            continue
        s = np.sort(r)
        lower_mean = s[:n_b].mean()
        upper_mean = s[-n_a:].mean()
        if lower_mean >= 0:
            continue
        out[t] = upper_mean / abs(lower_mean)
    return pd.Series(out, index=close.index)


# ------------------------------------------------------------ correctness


def test_it_returns_a_series():
    assert isinstance(rachev(_close()), pd.Series)


def test_matches_an_independent_sort_based_loop():
    close = _close(n=400)
    out = rachev(close, length=252, alpha=0.05, beta=0.05)
    ref = _reference(close, length=252, alpha=0.05, beta=0.05)
    assert out.isna().equals(ref.isna())
    np.testing.assert_allclose(out.dropna(), ref.dropna(), rtol=1e-12, atol=0)


def test_hand_built_window():
    # 251 returns of exactly 0.0, then one +50% return at the very end: the
    # upper tail (12 largest) is 11 zeros + the +0.5 bar, mean = 0.5 / 12;
    # the lower tail (12 smallest) is 12 zeros, mean = 0.0 -- a non-losing
    # lower tail, so the ratio is undefined and the bar is NaN.
    closes = [100.0] * 252 + [150.0]
    close = Series(closes)
    out = rachev(close, length=252, alpha=0.05, beta=0.05)
    assert np.isnan(out.iloc[-1])


def test_hand_built_window_with_a_real_loss():
    # 251 zero returns, then one -50% return: the lower tail's 12 smallest
    # include that -0.5 and 11 zeros -> mean = -0.5/12 < 0, so the ratio IS
    # defined; the upper tail's 12 largest are all 0.0 -> mean = 0.0.
    closes = [100.0] * 252 + [50.0]
    close = Series(closes)
    out = rachev(close, length=252, alpha=0.05, beta=0.05)
    assert out.iloc[-1] == pytest.approx(0.0, abs=1e-12)


def test_needs_length_plus_one_closes():
    close = _close(n=400)
    out = rachev(close, length=252)
    assert out.iloc[:252].isna().all()
    assert out.iloc[252:].notna().any()


def test_a_bad_close_in_the_window_is_nan():
    close = _close(n=600).copy()
    close.iloc[300] = -5.0  # negative close: destroys both r[300] and r[301]
    out = rachev(close, length=252)
    # every window holding r[300] or r[301] is NaN: bars 300..300+252
    assert out.iloc[300:300 + 253].isna().all()
    assert not pd.isna(out.iloc[300 + 253])


# ------------------------------------------------------------ causality


def test_no_look_ahead_and_the_mutant_is_caught():
    assert _reach(rachev) == 0
    assert _reach(_mutant()) >= 1


# ------------------------------------------------------------ scale-free


def test_scale_free():
    close = _close()
    base = rachev(close)
    for f in (8.0, 64.0):           # powers of two: bit-identical
        assert _same(rachev(close * f), base), f
    for f in (10.0, 3.7):           # tolerance, NaN masks matching
        out = rachev(close * f)
        assert out.isna().equals(base.isna()), f
        np.testing.assert_allclose(out.dropna(), base.dropna(), rtol=1e-9, atol=0)


def test_produces_values_and_is_not_constant():
    """A floor, not Gate C: some bars produce a value, and not all the same value."""
    out = rachev(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1


# ------------------------------------------------------------ parameters


def test_alpha_beta_change_the_tail_size():
    close = _close(n=400)
    narrow = rachev(close, length=252, alpha=0.01, beta=0.01)   # n_a = n_b = 2
    wide = rachev(close, length=252, alpha=0.05, beta=0.05)     # n_a = n_b = 12
    both = narrow.notna() & wide.notna()
    assert both.any()
    assert not np.allclose(narrow[both], wide[both])


# ------------------------------------------------------------ wiring


def test_registered_in_category():
    assert "rachev" in ta.Category["statistics"]


def test_column_name():
    close = _close(n=400)
    out = rachev(close, length=252, alpha=0.05, beta=0.05)
    assert out.name == "RACHEV_252_0.05_0.05"


def test_accessor_forwards_alpha_and_beta():
    df = pd.DataFrame({"close": _close(n=400)})
    narrow = df.ta.rachev(alpha=0.01, beta=0.01)
    wide = df.ta.rachev(alpha=0.05, beta=0.05)
    both = narrow.notna() & wide.notna()
    assert both.any()
    assert not np.allclose(narrow[both], wide[both])
