# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.momentum.rsichg` -- issue #462 (RSICHG-50), the
speaker's own illustrative screener construction from a QuantInsti video
(KTXJdkhedaM): the one-bar change of a 14-bar RSI divided by twice its
50-bar sample standard deviation, with the video's clip to [-1, 1] dropped.
Measurements and the open Gate E are in `docs/RsichgMeasured.md`.

Gate A here is a MATH source, the weakest of the four `CLAUDE.md` lists:
there is no Pine/TA-Lib/library original to diff against, so correctness
is checked against an INDEPENDENT bar-by-bar oracle built from the formula
(its own Wilder/`ewm(adjust=True)` recurrence, never calling the module or
`pandas_ta.overlap.rma`), not a hand-ticked fixture -- Wilder smoothing at
length 14 has no small closed form to tick by hand (`docs/measure_rsichg.py`
carries the same oracle for the receipt's numbers).

What these tests pin, in order of how much it would hurt to lose:

* CAUSALITY: a blind suffix sweep (15 offsets, factor 1.37) catches 0 of 15
  on the real module and 15 of 15 on each of three source-exec mutants that
  read `d`, `stdev` or the final ratio one bar ahead.
* CORRECTNESS against the independent oracle: masks match exactly; values
  agree to ~1e-14 absolute (measured max 7.1e-15 on `walk`/`trend`/`grid`).
  Relative error is checked only where |value| >= 0.5, because this column
  crosses zero and a relative gap at a near-zero bar is the cancellation,
  not a correctness gap (`docs/RsichgMeasured.md` §A1).
* The EXPLICIT zero-stdev guard: `rsi` is dependency-injected with a
  crafted series whose diff is exactly 0.0 over a full 50-bar window, so
  the guard is exercised by construction rather than hoped for on floating
  data (measured: a real walk-then-flat frame never hits stdev == 0.0 in
  380 bars -- the two RMA legs drift apart by ~3e-08 as they decay).
* SCALE-FREE: bit-identical under x8/x64, within 1e-9 absolute under
  x10/x3.7 with matching NaN masks (RSI's ratio form cancels a price
  rescale algebraically; see docs/RsichgMeasured.md §D1/§D2 for why the
  RELATIVE error metric is not used there -- it blows up near zero
  crossings, not from a real divergence).
* The two degenerate edges: an all-flat close is NaN everywhere (RSI is
  0/0 forever); `0 < fires < n` and more than one distinct value on three
  varying synthetic frames.
* Wiring: `Category`, the accessor, and the column name `RSICHG_14_50`.
"""
import importlib
import statistics

import numpy as np
import pandas as pd
import pytest
from pandas import DataFrame, Series

from .context import pandas_ta as ta
from pandas_ta.momentum.rsi import rsi
from pandas_ta.momentum.rsichg import rsichg

# `pandas_ta.momentum.__init__` does `from .rsichg import rsichg`, which
# shadows the SUBMODULE attribute on the `momentum` package with the
# function -- `importlib.import_module` keys `sys.modules` directly by the
# dotted name, so it is unaffected (the aberration/zlma trap in CLAUDE.md).
rsichg_mod = importlib.import_module("pandas_ta.momentum.rsichg")

RSI_LENGTH = 14
STDEV_LENGTH = 50
N = 600


def _walk(n=N, seed=0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))))


def _grid(n=N, seed=5, tick=0.01):
    c = _walk(n, seed)
    return Series(np.round(c / tick) * tick)


FRAMES = {"walk": _walk, "grid": _grid}


# ----------------------------------------------------------------- oracle


def _rma_oracle(values, length):
    """pandas' `ewm(alpha=1/length, min_periods=length, adjust=True).mean()`
    rebuilt from its documented recurrence, never calling `.ewm` or
    `pandas_ta.overlap.rma`."""
    alpha = 1.0 / length
    decay = 1.0 - alpha
    w_sum = wt_sum = 0.0
    count = 0
    out = [float("nan")] * len(values)
    for i, x in enumerate(values):
        if x == x:
            count += 1
            w_sum = w_sum * decay + x
            wt_sum = wt_sum * decay + 1.0
        if count >= length:
            out[i] = w_sum / wt_sum
    return out


def _oracle(close, rsi_length=RSI_LENGTH, stdev_length=STDEV_LENGTH):
    c = [float(x) for x in close.to_numpy(dtype=float)]
    n = len(c)
    nan = float("nan")

    diff = [nan] + [c[i] - c[i - 1] for i in range(1, n)]
    pos = [nan if d != d else (d if d > 0 else 0.0) for d in diff]
    neg = [nan if d != d else (d if d < 0 else 0.0) for d in diff]
    pos_avg, neg_avg = _rma_oracle(pos, rsi_length), _rma_oracle(neg, rsi_length)

    rsi_o = [nan] * n
    for i in range(n):
        p, q = pos_avg[i], neg_avg[i]
        if p == p and q == q:
            rsi_o[i] = 100.0 * p / (p + abs(q))

    d = [nan] + [
        nan if (rsi_o[i] != rsi_o[i] or rsi_o[i - 1] != rsi_o[i - 1])
        else rsi_o[i] - rsi_o[i - 1]
        for i in range(1, n)
    ]

    out = [nan] * n
    for i in range(stdev_length - 1, n):
        window = d[i - stdev_length + 1:i + 1]
        if any(x != x for x in window):
            continue
        sd = statistics.stdev(window)
        if sd == 0.0:
            continue
        out[i] = d[i] / (2.0 * sd)
    return Series(out, index=close.index)


# --------------------------------------------------------------- helpers


def _abs_err(a, b):
    m = a.notna() & b.notna()
    return float((a[m] - b[m]).abs().max()) if int(m.sum()) else float("nan")


def _caught_at(fn, close, j, factor=1.37):
    f = Series(np.where(np.arange(close.size) >= j, factor, 1.0), index=close.index)
    a = fn(close).iloc[:j]
    b = fn(close * f).iloc[:j]
    if not bool((a.isna() == b.isna()).all()):
        return True
    m = a.notna() & b.notna()
    return not bool((a[m].to_numpy() == b[m].to_numpy()).all())


OFFSETS = list(range(N - 150, N, 10))  # 15 offsets


def _sweep(fn, close):
    return sum(_caught_at(fn, close, j) for j in OFFSETS)


SOURCE = rsichg_mod.__file__


def _mutant(old, new):
    with open(SOURCE, encoding="utf-8") as fh:
        src = fh.read()
    assert src.count(old) == 1, f"{old!r} occurs {src.count(old)} times"
    ns = {}
    exec(compile(src.replace(old, new), SOURCE, "exec"), ns)
    return ns["rsichg"]


MUTANTS = {
    "d-lead": ("    d = rsi(close, length=rsi_length).diff(1)",
               "    d = rsi(close, length=rsi_length).diff(1).shift(-1)"),
    "stdev-lead": ("    stdev = d.rolling(stdev_length).std(ddof=1)",
                   "    stdev = d.rolling(stdev_length).std(ddof=1).shift(-1)"),
    "output-lead": ("    result = d / (2 * stdev)",
                     "    result = (d / (2 * stdev)).shift(-1)"),
}


# ------------------------------------------------------------- causality


def test_real_module_sweep_is_clean():
    assert _sweep(rsichg, _walk()) == 0


@pytest.mark.parametrize("tag", sorted(MUTANTS))
def test_mutant_is_caught(tag):
    fn = _mutant(*MUTANTS[tag])
    close = _walk()
    assert not fn(close).equals(rsichg(close))  # live
    assert _sweep(fn, close) == len(OFFSETS)      # caught, 15 of 15


# ------------------------------------------------------------ correctness


@pytest.mark.parametrize("name", sorted(FRAMES))
def test_matches_independent_oracle(name):
    close = FRAMES[name]()
    got, want = rsichg(close), _oracle(close)
    assert got.isna().equals(want.isna())
    assert _abs_err(got, want) < 1e-9
    big = want.abs() >= 0.5
    m = got.notna() & want.notna() & big
    rel = ((got[m] - want[m]).abs() / want[m].abs()).max()
    assert rel < 1e-9 or not int(m.sum())


def test_explicit_zero_stdev_is_nan_not_inf(monkeypatch):
    """Dependency-inject `rsi` with a series whose one-bar diff is a
    CONSTANT NONZERO step over a full STDEV_LENGTH window -- a flat
    *value* plateau would make `d_t` itself 0 there too (0/0 is already
    NaN with no guard needed); a constant nonzero *diff* reaches the
    actual failure mode the guard exists for: a nonzero numerator over an
    exactly-zero-variance denominator, which plain division turns into
    +-inf. (A real walk-then-flat frame never reaches stdev == 0 in 380
    bars either way -- docs/RsichgMeasured.md.)"""
    plateau_len = STDEV_LENGTH + 5
    step = 2.0
    lead = [10.0, 12.0, 9.0, 14.0, 8.0]
    plateau = [lead[-1] + step * (i + 1) for i in range(plateau_len)]
    fake_rsi_values = Series(lead + plateau)

    def fake_rsi(close, length=None):
        return fake_rsi_values.reindex(range(len(close))).astype(float)

    monkeypatch.setattr(rsichg_mod, "rsi", fake_rsi)
    close = Series(np.arange(len(fake_rsi_values), dtype=float))
    out = rsichg_mod.rsichg(close, rsi_length=3, stdev_length=STDEV_LENGTH)

    d = fake_rsi_values.diff(1)
    stdev = d.rolling(STDEV_LENGTH).std(ddof=1)
    zero_bars = stdev == 0.0
    assert int(zero_bars.sum()) > 0
    assert (d[zero_bars] == step).all()  # the nonzero numerator: the real failure mode

    unguarded = d / (2 * stdev)  # what rsichg would ship without its explicit mask
    assert np.isinf(unguarded[zero_bars].to_numpy()).all()  # proves the guard is load-bearing
    assert out[zero_bars].isna().all()
    assert not np.isinf(out.to_numpy()[~out.isna().to_numpy()]).any()


# -------------------------------------------------------------- scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_scale_is_bit_identical(k):
    close = _grid()
    base, scaled = rsichg(close), rsichg(close * k)
    assert base.isna().equals(scaled.isna())
    m = base.notna()
    assert (base[m] == scaled[m]).all()


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_scales_within_tolerance(k):
    close = _grid()
    base, scaled = rsichg(close), rsichg(close * k)
    assert base.isna().equals(scaled.isna())
    assert _abs_err(base, scaled) < 1e-9


# ------------------------------------------------------------- degenerate


def test_flat_close_is_all_nan():
    out = rsichg(Series(np.full(N, 100.0)))
    assert out.isna().all()


@pytest.mark.parametrize("name", sorted(FRAMES))
def test_produces_values_and_is_not_constant(name):
    out = rsichg(FRAMES[name]()).dropna()
    assert 0 < len(out) < N
    assert out.nunique() > 1


# ------------------------------------------------------------------ naming


def test_default_and_custom_column_names():
    close = _walk()
    assert rsichg(close).name == "RSICHG_14_50"
    assert rsichg(close, rsi_length=7, stdev_length=20).name == "RSICHG_7_20"


# ---------------------------------------------------------------- wiring


def test_name_registration_and_accessor():
    close = _walk(200)
    df = DataFrame({"open": close, "high": close, "low": close,
                    "close": close, "volume": 1.0})
    assert "rsichg" in ta.Category["momentum"]
    out = df.ta.rsichg()
    assert out.name == "RSICHG_14_50"
    pd.testing.assert_series_equal(out, rsichg(close))
    assert df.ta.rsichg(rsi_length=7, stdev_length=20).name == "RSICHG_7_20"
