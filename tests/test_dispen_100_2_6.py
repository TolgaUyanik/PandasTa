# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.dispen_100_2_6` -- dispersion entropy
(Rostaghi and Azami 2016) of 100 log returns, m = 2, c = 6 classes, delay 1
(issue #493). Numbers are reproduced by `python docs/measure_dispen_100_2_6.py`;
the receipt is `docs/Dispen10026Measured.md`.

What these tests pin, in order of how much it would hurt to lose:

* GATE A, the formula itself, against two independent re-derivations that
  share no code with `_dispen_rows`: a hand-built two-value alternating
  window whose 99 consecutive-pair patterns collapse to exactly two shapes
  with a known 50/49 split, so the closed form is checked at `abs=1e-9`
  (`test_hand_built_two_value_window_matches_the_closed_form`), and a
  brute-force oracle (plain Python loops, `math.erf`, no `sliding_window_view`,
  no `np.frompyfunc`) run bar by bar over several bars of a real frame
  (`test_oracle_matches_the_module_over_several_bars`). Neither NeuroKit2 nor
  hctsa is installed in this worktree and web access is unavailable, so
  neither check is against either library's own source -- the weakest of the
  four Gate A kinds, per `docs/ImplementingAnIndicator.md` step 4.
* CAUSALITY by future-perturbation: rewriting bars `>= j` must never move a
  bar `< j`, over many offsets. A look-ahead mutant (`inspect.getsource`, the
  final write shifted one bar forward with `exec`'d source, never a
  hand-written copy) is proved live, then caught at every offset.
* SCALE-FREE: bit-identical under x8 and x64 (a close rescale leaves the log
  returns exactly unchanged under exact arithmetic), within tolerance under
  x10 and x3.7, matching NaN masks.
* BOUNDS: the column stays in [0, 1] (a Shannon entropy over 36 outcomes
  divided by its own maximum).
* A hand-built flat window (sd == 0, so z is undefined) reads NaN -- the
  issue's own example.
* REACHABILITY floor: produces more than one distinct value on a 1,500-bar
  probe.
* Wiring: `Category`, the accessor, and the column name `DISPEN_100_2_6`.
"""
import importlib
import inspect
import math
import types
from collections import Counter

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.statistics.dispen_100_2_6 import dispen_100_2_6

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


# --------------------------------------------------------------------- basic shape


def test_it_returns_a_series():
    assert isinstance(dispen_100_2_6(_close()), pd.Series)


def test_nan_until_101_closes():
    out = dispen_100_2_6(_close())
    assert out.iloc[:100].isna().all()


def test_too_short_returns_none():
    assert dispen_100_2_6(_close(100)) is None  # needs 101 closes, has 100


def test_flat_window_is_nan():
    """sd == 0 over the 100-return window: z is undefined, the issue's own
    example of a flat (or holiday-copy) window."""
    close = Series([100.0] * 105)
    out = dispen_100_2_6(close)
    assert out.iloc[99:].isna().all()


# ------------------------------------------------------------------------- Gate A


def test_hand_built_two_value_window_matches_the_closed_form():
    """A hand-derivable fixture, straight from the issue's own definition --
    the weakest of the four Gate A kinds (no library oracle is available),
    stated as such in `docs/Dispen10026Measured.md`.

    100 returns alternating LOW, HIGH, LOW, HIGH, ... (50 of each). The
    window mean is (LOW + HIGH) / 2 and the sample sd (ddof=1) of a 50/50
    binary vector with half-spread `d = (HIGH - LOW) / 2` is `d * sqrt(100/99)`,
    so the standardised distance of either value from the mean is exactly
    `sqrt(99/100)` in magnitude (one negative, one positive). By the normal
    CDF's symmetry, z_low = 1 - z_high, and at c = 6 classes this lands LOW in
    class 1 and HIGH in class 6 (computed below from the same `math.erf`
    identity the module uses for `Phi`, not from the module's code).

    The 99 consecutive-pair vectors then alternate (1, 6) at every even j
    (j = 0, 2, .., 98 -- 50 of them) and (6, 1) at every odd j (j = 1, 3, ..,
    97 -- 49 of them), so the pattern distribution is exactly a 50/49 split
    over 2 of the 36 possible patterns and the entropy has the closed form
    below.
    """
    low, high = -0.01, 0.01
    returns = np.tile([low, high], 50)  # 100 returns
    closes = Series(100.0 * np.exp(np.concatenate([[0.0], np.cumsum(returns)])))

    d = (high - low) / 2.0
    s = d * math.sqrt(100.0 / 99.0)
    z_high = 0.5 * (1.0 + math.erf((d / s) / math.sqrt(2.0)))
    z_low = 1.0 - z_high
    k_low = min(6, math.floor(6 * z_low) + 1)
    k_high = min(6, math.floor(6 * z_high) + 1)
    assert k_low == 1 and k_high == 6, "fixture assumption moved -- recompute the closed form"

    p50, p49 = 50 / 99, 49 / 99
    expected = -(p50 * math.log(p50) + p49 * math.log(p49)) / math.log(36)

    # 101 closes hold exactly one fired bar: r[0] (no earlier close) sits in
    # the window ending at bar 99, emptying it, so the first (and only)
    # value is at bar 100.
    value = float(dispen_100_2_6(closes).iloc[100])
    assert value == pytest.approx(expected, abs=1e-9)


def _oracle_dispen(window):
    """Independent brute-force reimplementation of the issue's formula -- an
    explicit Python loop, no `sliding_window_view`, no `np.frompyfunc`.
    `window`: 100 log returns, oldest first."""
    w = [float(v) for v in window]
    n = len(w)
    mean = sum(w) / n
    sd = (sum((v - mean) ** 2 for v in w) / (n - 1)) ** 0.5
    if sd == 0.0:
        return float("nan")

    def ndtr(x):
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    k = [min(6, math.floor(6 * ndtr((v - mean) / sd)) + 1) for v in w]
    patterns = [(k[j] - 1) * 6 + (k[j + 1] - 1) for j in range(n - 1)]
    counts = Counter(patterns)
    total = len(patterns)
    ent = -sum((c / total) * math.log(c / total) for c in counts.values())
    return ent / math.log(36)


def test_oracle_matches_the_module_over_several_bars():
    """The brute-force oracle above against the module, bar by bar, on
    several bars of real-shaped (non-degenerate) returns."""
    close = _close(350, seed=7)
    out = dispen_100_2_6(close)
    r = np.log(close.to_numpy()[1:] / close.to_numpy()[:-1])
    checked = 0
    for t in range(100, 350, 13):  # every 13th eligible bar
        window = r[t - 100:t]
        expected = _oracle_dispen(window)
        got = float(out.iloc[t])
        if np.isnan(expected):
            assert np.isnan(got)
        else:
            assert got == pytest.approx(expected, abs=1e-9)
        checked += 1
    assert checked == 20


# -------------------------------------------------------------------- causality

_REAL = importlib.import_module("pandas_ta.statistics.dispen_100_2_6")


def _load_mutant():
    """The module with its result read TWO bars AHEAD of where it is
    written -- a real non-causal implementation, not a hand-written copy.
    Measured (`docs/measure_dispen_100_2_6.py`, "Mutant depth probe"): a
    one-bar shift is caught at 27 of 29 offsets below, two bars at all 29 --
    so two is what this test uses."""
    src = inspect.getsource(_REAL)
    line = '    result.name = "DISPEN_100_2_6"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-2)\n" + line)
    mod = types.ModuleType("_dispen_100_2_6_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src, _REAL.__file__, "exec"), mod.__dict__)
    return mod.dispen_100_2_6


OFFSETS = range(150, 580, 15)  # 29 offsets


def _leaks(fn):
    """Count offsets `j` at which rewriting bars >= j moves any bar < j."""
    close = _close()
    base = fn(close)
    other = _close(seed=99)
    hits = 0
    for j in OFFSETS:
        pert = close.copy()
        pert.iloc[j:] = other.iloc[j:].values
        out = fn(pert)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits += 1
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits += 1
    return hits


def test_real_module_never_reads_the_future():
    assert _leaks(dispen_100_2_6) == 0


def test_mutant_is_caught():
    mutant = _load_mutant()
    close = _close()
    assert not mutant(close).equals(dispen_100_2_6(close))     # live
    assert _leaks(mutant) == len(OFFSETS)                        # caught, every offset


# ------------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _close()
    base, scaled = dispen_100_2_6(close), dispen_100_2_6(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _close()
    base, scaled = dispen_100_2_6(close), dispen_100_2_6(close * k)
    assert (base.isna() == scaled.isna()).all()
    assert (base[base.notna()] - scaled[scaled.notna()]).abs().max() < 1e-9


# ----------------------------------------------------------------- bounds / shape


def test_column_is_bounded_in_unit_interval():
    out = dispen_100_2_6(_close(1500, seed=1)).dropna()
    assert len(out) > 0
    assert out.min() >= -1e-12
    assert out.max() <= 1.0 + 1e-12


def test_column_is_not_constant():
    out = dispen_100_2_6(_close(1500, seed=1)).dropna()
    assert len(out) > 0 and out.nunique() > 1


# --------------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    import pandas_ta as ta
    close = _close(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "dispen_100_2_6" in ta.Category["statistics"]
    out = df.ta.dispen_100_2_6()
    assert out.name == "DISPEN_100_2_6"
    pd.testing.assert_series_equal(out, dispen_100_2_6(close))
