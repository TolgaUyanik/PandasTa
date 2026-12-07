# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.rqa_100_3` -- recurrence quantification determinism (RQADET)
of 100 delay-embedded log closes (issue #505). Numbers reproduced by `python
docs/measure_rqa_100_3.py`; the receipt is `docs/RqaMeasured.md`.

What these tests pin, in order of how much it would hurt to lose:

* GATE A, the formula itself, TWO independent artifacts per `docs/ImplementingAnIndicator.md`
  step 4 (a *Paper or book* source): an oracle AND a hand fixture, because two transcriptions of
  the same paragraph by the same author are not independent of each other.
  (1) `test_oracle_matches_the_module_over_several_bars`: a brute-force oracle sharing no code
  with `_rqa_det_lam` -- a plain double loop over the 98 embedded vectors, an explicit sort for
  the 456th-smallest radius, and an explicit RUN-LENGTH SCAN (not the module's lmin=2
  neighbour-shift shortcut) for both the diagonal (DET) and the vertical (LAM) line structure.
  (2) `test_hand_built_periodic_window_matches_closed_form`: a closed-form answer derived BY HAND
  from the definition (DET = 1.0, LAM = 0.0 exactly on a period-4 close window), pinning the
  rank-456 radius, the Theiler band, the full-symmetric denominator, the lmin = 2 cut and the
  diagonal/vertical axis orientation without going through any second transcription of the
  formula into code. NeuroKit2 and hctsa are read for their construction, not run.
* CAUSALITY by future-perturbation: rewriting bars `>= j` must never move a bar `< j`, over 29
  offsets. A look-ahead mutant (`inspect.getsource`, the final write shifted one bar forward with
  `exec`'d source, never a hand-written copy) is proved live, then caught at every offset.
* SCALE-FREE: bit-identical under x8 and x64 AND under x10 and x3.7 -- stronger than the usual
  "x8/x64 exact, x10/x3.7 within tolerance" bar, because RQADET_100_3 depends only on the RANK
  ORDER of pairwise distances (see the module's docstring), not their absolute scale.
* REACHABILITY floor: produces more than one distinct value on the 600-bar probe (`N`, below).
* NaN until 100 closes exist; NaN on a flat window (every admissible distance 0); NaN on any
  window holding a non-finite or non-positive close.
* The issue's own claim that counting over the full symmetric matrix gives the same ratio as
  counting the upper triangle alone (`test_oracle_matches_the_module_over_several_bars`'s oracle
  builds the full matrix and is checked against the module, which also counts the full matrix).
* Wiring: `Category`, the accessor, and the column name `RQADET_100_3`.

Why LAM does not ship is NOT re-derived here: `docs/measure_rqa_100_3.py` and
`docs/RqaMeasured.md` carry that measurement (mutual rho against DET across 11 synthetic frames).
The oracle test below checks the module's internal (unshipped) LAM computation too, since the
ship/no-ship decision rests on it being correct.
"""
import inspect
import math
import sys

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from pandas_ta.statistics.rqa_100_3 import _rqa_columns, rqa_100_3

N = 600


def _close(n=N, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.RangeIndex(n))


# ------------------------------------------------------------ basic shape


def test_it_returns_a_series():
    assert isinstance(rqa_100_3(_close()), pd.Series)


def test_nan_until_100_closes():
    out = rqa_100_3(_close())
    assert out.iloc[:99].isna().all()
    assert out.iloc[99:].notna().any()


def test_too_short_returns_none():
    assert rqa_100_3(_close(99)) is None  # needs 100 closes, has 99


def test_flat_window_is_nan():
    """Every admissible distance is 0 over a constant 100-close window: no usable radius."""
    close = Series([100.0] * 150)
    out = rqa_100_3(close)
    assert out.iloc[99:].isna().all()


def test_bad_close_poisons_the_window():
    """A non-positive close has no logarithm and poisons every window that holds it."""
    close = _close(150)
    close.iloc[120] = -1.0
    out = rqa_100_3(close)
    assert out.iloc[120:150].isna().all()         # every window covering bar 120 (t >= 120)
    assert out.iloc[99:120].notna().all()         # windows strictly before it are unaffected


# -------------------------------------------------------------------- Gate A


def _oracle_det_lam(window):
    """Independent brute-force reimplementation of the issue's formula: a double loop over the
    98 embedded vectors, an explicit sorted radius pick, and an explicit RUN-LENGTH SCAN (not the
    module's lmin=2 neighbour-shift shortcut) for both diagonal and vertical line structure.
    Shares no code with `_rqa_det_lam`: no `sliding_window_view`, no `np.triu_indices`, no
    neighbour-shift arrays."""
    w = [float(v) for v in window]
    n = len(w) - 2  # m = 3 -> 98 vectors for a 100-close window
    vecs = [w[i:i + 3] for i in range(n)]
    d = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            dist = math.sqrt(sum((vecs[i][k] - vecs[j][k]) ** 2 for k in range(3)))
            d[i][j] = d[j][i] = dist

    admissible = [(i, j) for i in range(n) for j in range(i + 1, n) if j - i >= 3]
    assert len(admissible) == 4560
    dists = sorted(d[i][j] for i, j in admissible)
    if dists[-1] <= 0.0:
        return float("nan"), float("nan")
    eps = dists[455]  # 456th smallest, 0-indexed

    r = [[False] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j and abs(i - j) >= 3 and d[i][j] <= eps:
                r[i][j] = True
    total = sum(1 for i in range(n) for j in range(n) if r[i][j])
    if total == 0:
        return float("nan"), float("nan")

    def run_points(seq):
        pts, run = 0, 0
        for val in seq + [False]:
            if val:
                run += 1
            else:
                if run >= 2:
                    pts += run
                run = 0
        return pts

    det_points = 0
    for off in range(-(n - 1), n):
        if abs(off) < 3:
            continue
        seq = [r[i][i + off] for i in range(n) if 0 <= i + off < n]
        det_points += run_points(seq)

    lam_points = 0
    for j in range(n):
        lam_points += run_points([r[i][j] for i in range(n)])

    return det_points / total, lam_points / total


def test_oracle_matches_the_module_over_several_bars():
    """The brute-force run-length oracle above against the module's (unshipped-LAM-included)
    internals, bar by bar, on real-shaped (non-degenerate) log closes."""
    close = _close(350, seed=7)
    y = np.log(close.to_numpy())
    both = _rqa_columns(close)
    checked = 0
    for t in range(99, 350, 11):  # every 11th eligible bar, 23 bars
        window = y[t - 99:t + 1]
        exp_det, exp_lam = _oracle_det_lam(window)
        got_det = float(both["RQADET_100_3"].iloc[t])
        got_lam = float(both["RQALAM_100_3"].iloc[t])
        if np.isnan(exp_det):
            assert np.isnan(got_det) and np.isnan(got_lam)
        else:
            assert got_det == pytest.approx(exp_det, abs=1e-12)
            assert got_lam == pytest.approx(exp_lam, abs=1e-12)
        checked += 1
    assert checked == 23


def test_hand_built_periodic_window_matches_closed_form():
    """Gate A's second, independent artifact (`docs/ImplementingAnIndicator.md` step 4): a
    closed-form answer derived BY HAND from the definition, not from a second code
    transcription of it (the oracle above is the latter). close = [100.0, 101.0, 102.5, 99.0]
    tiled 25x = 100 bars, period 4. y_t = ln(close_t) inherits the period-4 periodicity, so
    X_j = (y_j, y_(j+1), y_(j+2)) depends only on j mod 4: D_jk = 0 EXACTLY iff k - j is a
    multiple of 4 (0 itself excluded by the Theiler band), which gives
    sum_{m=1}^{24} (98 - 4m) = 1,152 admissible zero-distance pairs -- comfortably above the
    rank-456 cut, so eps = 0.0 exactly and R_jk = 1 iff |j - k| >= 3 and |j - k| === 0 (mod 4).
    Every such diagonal runs its full length 98 - |offset| >= 2, so every recurrent point sits
    on a diagonal line of length >= 2: DET = 1.0 exactly. Within any column the recurrent rows
    are 4 apart, never consecutive, so no vertical run reaches length 2: LAM = 0.0 exactly. This
    pins the rank-456 radius, the Theiler band, the full-symmetric denominator, the lmin = 2 cut
    and the diagonal/vertical axis orientation independently of `_oracle_det_lam` above."""
    close = pd.Series([100.0, 101.0, 102.5, 99.0] * 25)
    assert len(close) == 100
    both = _rqa_columns(close)
    det = float(both["RQADET_100_3"].iloc[99])
    lam = float(both["RQALAM_100_3"].iloc[99])
    assert det == 1.0
    assert lam == 0.0


# -------------------------------------------------------------- causality

_REAL = sys.modules["pandas_ta.statistics.rqa_100_3"]


def _load_mutant():
    """The module with its result read one bar AHEAD of where it is written -- a real non-causal
    implementation, not a hand-written copy."""
    src = inspect.getsource(_REAL)
    line = '    result.name = "RQADET_100_3"'
    assert src.count(line) == 1, "update the mutant: the module's final write moved"
    src = src.replace(line, "    result = result.shift(-1)\n" + line)
    ns = {"__name__": "_rqa_100_3_mutant"}
    exec(compile(src, _REAL.__file__, "exec"), ns)
    return ns["rqa_100_3"]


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
    assert _leaks(rqa_100_3) == 0


def test_mutant_is_caught():
    """A one-bar-ahead shift only changes a SINGLE compared bar per offset (t = j - 1; every
    earlier bar is untouched by the perturbation in both runs), and RQADET_100_3 is coarsely
    quantized (98 distinct values over 1,401 bars, `docs/RqaMeasured.md`), so a single-bar
    equality check occasionally ties by coincidence even on a genuinely different window --
    measured 24 of 29 offsets caught here. CPU-variant float noise can shift exactly which
    offsets tie, so the bound below is loose (far above chance, well below 29) rather than the
    exact measured count, per CLAUDE.md's "do not pin ... moved bars" rule."""
    mutant = _load_mutant()
    close = _close()
    assert not mutant(close).equals(rqa_100_3(close))         # live
    assert _leaks(mutant) >= len(OFFSETS) // 2                # >= 14 of 29, clearly leaking


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0, 10.0, 3.7])
def test_scale_is_bit_identical(k):
    """RQADET_100_3 depends only on the RANK ORDER of pairwise distances (the module's docstring),
    so even the x10/x3.7 rescales -- normally only within-tolerance for this fork's other
    log-based columns -- measured bit-identical here."""
    close = _close()
    base, scaled = rqa_100_3(close), rqa_100_3(close * k)
    assert (base.isna() == scaled.isna()).all()
    m = base.notna()
    assert (base[m] == scaled[m]).all()


def test_column_is_not_constant():
    out = rqa_100_3(_close()).dropna()
    assert len(out) > 0 and out.nunique() > 1


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    import pandas_ta as ta
    close = _close(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "rqa_100_3" in ta.Category["statistics"]
    out = df.ta.rqa_100_3()
    assert out.name == "RQADET_100_3"
    pd.testing.assert_series_equal(out, rqa_100_3(close))
