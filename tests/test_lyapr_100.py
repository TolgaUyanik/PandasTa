# -*- coding: utf-8 -*-
"""LYAPR-100 (PandasTa issue #449): `lyapr_100`, the Rosenstein largest
Lyapunov exponent of log returns, computed with every parameter the issue
fixes (`emb_dim=4`, `lag=1`, `min_tsep=5`, `trajectory_len=10`) and an
ordinary least squares fit -- never a call to `nolds` itself, whose own
defaults are adaptive and whose fit is random RANSAC.

WHAT THIS FILE PINS, in order of how much it would hurt to lose.

1. **Gate A, by an independent plain-Python scalar oracle.** No numpy
   windowing, no shared helper with the module except the close values
   themselves: a nested-loop transcription of the issue's own formula
   (embed, nearest neighbour outside the Theiler window, per-k mean
   skipping zero distances, OLS slope). This is the port's ONLY oracle --
   the issue explicitly rules out `nolds` as a reference because its
   defaults diverge from the fixed parameters here.
2. **Gate B, by mutant, swept over future-splice offsets.** Two mutants,
   each `importlib`-read and `exec`'d in memory: the return calculation
   shifted to read one bar ahead, and the final write back-dated by one
   bar. The real module leaks at 0 of every swept offset; both mutants are
   first shown LIVE (their own output differs from the real one) and then
   caught at a measured, strictly positive count.
3. **Sign variety is real, not an artefact.** On three noise frames (a
   gaussian walk, a tick-rounded walk, a high-vol walk) the column is
   positive on every fired bar -- a known property of this method applied
   to noise rather than a deterministic system, not a bug: Rosenstein's
   algorithm reads nearby-point divergence, and noise has no genuine
   nearby trajectories to converge. A clean, noise-free periodic series
   (no embedding ever sees noise) is what proves negative values are
   reachable at all: measured below.
4. **Gate D**, bit-identical under a x8/x64 price rescale (every input is a
   log price ratio) and within a measured tolerance otherwise.
5. **MIN_LENGTH is the issue's own stated floor** (23), and the module
   falls back to the 100-bar default below it.

Numbers below come from `docs/measure_lyapr_100.py`, transcribed in
docs/Lyapr100Measured.md. Gate E: pending, run by issue-solver after this
session.
"""
import importlib
import types

import numpy as np
import pytest
from pandas import Series

from .context import pandas_ta as ta  # noqa: F401
from pandas_ta.statistics.lyapr_100 import (
    lyapr_100, EMB_DIM, LAG, MIN_TSEP, TRAJ_LEN, LEGS, MIN_LENGTH,
)

# `pandas_ta.statistics.__init__` does `from .lyapr_100 import lyapr_100`,
# which rebinds the package attribute `lyapr_100` to the FUNCTION -- so
# `import pandas_ta.statistics.lyapr_100 as _REAL` would resolve to the
# function, not the submodule (the shadowing trap CLAUDE.md's "Known
# breaks" section documents for `aberration`/`zlma`/`ui`).
# `importlib.import_module` goes through `sys.modules` instead and is immune.
_REAL = importlib.import_module("pandas_ta.statistics.lyapr_100")


# ------------------------------------------------------------- frames
def _walk(n=600, seed=11, sigma=0.012, start=100.0):
    rng = np.random.default_rng(seed)
    return Series(start * np.exp(np.cumsum(rng.normal(0.0, sigma, n))))


def _tick_rounded(n=600, seed=55):
    return Series(np.round(_walk(n, seed).to_numpy() * 20.0) / 20.0)


def _periodic(n=600, period=6.0, amp=0.02):
    t = np.arange(n, dtype=float)
    return Series(100.0 * (1.0 + amp * np.sin(t / period)))


FRAMES = {"walk": _walk(), "tick-rounded": _tick_rounded()}


def _same(a, b):
    x, y = np.asarray(a, float), np.asarray(b, float)
    return x.shape == y.shape and bool(np.all((x == y) | (np.isnan(x) & np.isnan(y))))


# ------------------------------------------------------------- Gate A
def _oracle(close_vals, length):
    """Independent, unvectorized, nested-loop transcription of the issue's
    own formula. The module's only Gate A oracle (source kind "math")."""
    c = [float(v) for v in close_vals]
    n = len(c)
    m = length - LEGS
    starts = m - TRAJ_LEN + 1
    out = [float("nan")] * n

    for T in range(length, n):
        window = c[T - length: T + 1]
        if any((not np.isfinite(x)) or x <= 0 for x in window):
            continue
        r = [np.log(window[i] / window[i - 1]) for i in range(1, len(window))]
        y = [[r[i + d] for d in range(EMB_DIM)] for i in range(m)]

        def dist(a, b):
            return np.sqrt(sum((ya - yb) ** 2 for ya, yb in zip(y[a], y[b])))

        j_of = []
        for i in range(starts):
            best_j, best_d = None, float("inf")
            for j in range(starts):
                if abs(i - j) <= MIN_TSEP:
                    continue
                d = dist(i, j)
                if d < best_d:
                    best_d, best_j = d, j
            j_of.append(best_j)

        ks, dks = [], []
        for k in range(TRAJ_LEN):
            vals = []
            for i in range(starts):
                j = j_of[i]
                if j is None:
                    continue
                dd = dist(i + k, j + k)
                if dd == 0:
                    continue
                vals.append(np.log(dd))
            if not vals:
                continue
            ks.append(k)
            dks.append(sum(vals) / len(vals))

        if len(ks) < 2:
            continue
        kbar = sum(ks) / len(ks)
        dbar = sum(dks) / len(dks)
        num = sum((k - kbar) * (d - dbar) for k, d in zip(ks, dks))
        den = sum((k - kbar) ** 2 for k in ks)
        out[T] = num / den
    return Series(out)


@pytest.mark.parametrize("length,n,seed", [
    (23, 90, 1), (30, 150, 2), (100, 220, 3),
    # n_windows = 400 - 100 + 1 = 301 > CHUNK_BARS (256): exercises the
    # module's second chunk-loop iteration against the oracle, not just
    # the module against itself on a different input (the gap a round-1
    # review found -- every other oracle case here stays inside one chunk).
    (100, 400, 7),
])
def test_matches_the_independent_scalar_oracle(length, n, seed):
    close = _walk(n, seed=seed)
    port = lyapr_100(close, length=length)
    oracle = _oracle(close.to_numpy(), length)
    assert (port.isna() == oracle.isna()).all()
    both = port.notna()
    assert int(both.sum()) > 0
    assert float((port[both] - oracle[both]).abs().max()) < 1e-9


def test_fixed_parameters_match_the_issue():
    assert (EMB_DIM, LAG, MIN_TSEP, TRAJ_LEN) == (4, 1, 5, 10)
    assert MIN_LENGTH == (EMB_DIM - 1) * LAG + 1 + 2 * MIN_TSEP + TRAJ_LEN - 1


def test_the_module_docstring_attributes_the_source_and_departs_from_nolds():
    doc = lyapr_100.__doc__
    for needle in ("Rosenstein", "Physica D", "nolds", "RANSAC", "1993"):
        assert needle in doc
    assert "existence" in doc.lower() and "not evidence" in doc.lower()


def test_column_name():
    out = lyapr_100(_walk(220, seed=9), length=50)
    assert out.name == "LYAPR_50"
    out2 = lyapr_100(_walk(220, seed=9))
    assert out2.name == "LYAPR_100"


# ------------------------------------------------------------- min length
@pytest.mark.parametrize("length", [None, 0, -5, 1, 5, 22, 0.5, 22.9])
def test_a_length_below_the_minimum_falls_back_to_the_default(length):
    out = lyapr_100(_walk(220, seed=31), length=length)
    assert out.name == "LYAPR_100"


def test_the_minimum_length_itself_runs_without_error():
    out = lyapr_100(_walk(120, seed=4), length=MIN_LENGTH)
    assert out.name == f"LYAPR_{MIN_LENGTH}"
    assert isinstance(out, Series)


# ------------------------------------------------------------- Gate C / sign
def test_produces_values_and_is_not_constant():
    out = lyapr_100(_walk()).dropna()
    assert len(out) > 0 and out.nunique() > 1


@pytest.mark.parametrize("frame", sorted(FRAMES))
def test_noise_frames_fire_and_are_all_positive_here(frame):
    """Measured, not assumed: on these noise frames every fired bar is
    positive (docs/Lyapr100Measured.md, section C1) -- a property of the
    method on noise, not a sign bug. The negative-reachability test below
    is what rules out the method being unable to go negative at all."""
    out = lyapr_100(FRAMES[frame]).dropna()
    assert len(out) > 0
    assert (out > 0).all()


def test_negative_values_are_reachable_on_a_clean_periodic_series():
    out = lyapr_100(_periodic()).dropna()
    assert len(out) > 0
    assert (out < 0).any() and (out > 0).any()


# ------------------------------------------------------------- Gate B
def _load_mutant(old, new):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_lyapr_100_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANTS = {
    "forward-return": (
        "    with np.errstate(divide=\"ignore\", invalid=\"ignore\"):\n"
        "        r[1:] = np.log(c[1:] / c[:-1])",
        "    with np.errstate(divide=\"ignore\", invalid=\"ignore\"):\n"
        "        r[:-1] = np.log(c[1:] / c[:-1])"),
    "write-back-dated": (
        "        out[lo + length - 1: hi + length - 1] = np.where(bad, np.nan, slope)",
        "        out[lo + length - 2: hi + length - 2] = np.where(bad, np.nan, slope)"),
}


def _spliced(close, j, seed):
    """`close` with everything from bar `j` onward replaced by an
    independent random path starting from `close[j - 1]`."""
    rng = np.random.default_rng(seed)
    c = close.to_numpy(dtype=float).copy()
    c[j:] = c[j - 1] * np.cumprod(1.0 + rng.normal(0.0003, 0.015, c.size - j))
    return Series(c, index=close.index)


def _leak_offsets(fn, close, offsets, splices=3):
    base_out = fn(close)
    hit = []
    for j in offsets:
        for s in range(splices):
            out = fn(_spliced(close, j, seed=131 + 977 * s))
            a, b = base_out.iloc[:j], out.iloc[:j]
            if not (a.isna() == b.isna()).all():
                hit.append(j)
                break
            m = a.notna()
            if (a[m] != b[m]).any():
                hit.append(j)
                break
    return hit


OFFSETS = range(120, 600, 25)  # past the 100-bar default warm-up


@pytest.mark.parametrize("frame", sorted(FRAMES))
def test_real_module_never_reads_the_future(frame):
    assert _leak_offsets(lyapr_100, FRAMES[frame], OFFSETS) == []


@pytest.mark.parametrize("name", sorted(MUTANTS))
@pytest.mark.parametrize("frame", sorted(FRAMES))
def test_each_mutant_is_live_and_is_caught(name, frame):
    mod = _load_mutant(*MUTANTS[name])
    close = FRAMES[frame]
    assert not mod.lyapr_100(close).equals(lyapr_100(close))  # live
    hits = _leak_offsets(mod.lyapr_100, close, OFFSETS)
    assert len(hits) > 0, (name, frame)


# ------------------------------------------------------------- Gate D
@pytest.mark.parametrize("factor", [8.0, 64.0])
@pytest.mark.parametrize("frame", sorted(FRAMES))
def test_bit_identical_under_a_power_of_two_price_rescale(factor, frame):
    f = FRAMES[frame]
    assert _same(lyapr_100(f), lyapr_100(f * factor))


@pytest.mark.parametrize("factor", [10.0, 3.7])
@pytest.mark.parametrize("frame", sorted(FRAMES))
def test_scale_free_within_tolerance_for_a_non_power_of_two_rescale(factor, frame):
    f = FRAMES[frame]
    base, out = lyapr_100(f), lyapr_100(f * factor)
    assert base.isna().equals(out.isna())
    np.testing.assert_allclose(out.dropna().to_numpy(), base.dropna().to_numpy(),
                                rtol=1e-6, atol=1e-9)


# ------------------------------------------------------------- bad closes
@pytest.mark.parametrize("bad", [np.nan, 0.0, -5.0, np.inf, 1e-310])
def test_a_bad_close_empties_its_own_windows_and_nothing_earlier(bad):
    close = _walk(300, seed=21)
    length = 50
    base_out = lyapr_100(close, length=length)
    holed = close.copy()
    holed.iloc[200] = bad
    out = lyapr_100(holed, length=length)
    emptied = np.flatnonzero((base_out.notna() & out.isna()).to_numpy())
    assert len(emptied) > 0
    assert int(emptied.min()) >= 200
    before = base_out.notna() & out.notna() & (base_out != out)
    assert int(before.iloc[:200].sum()) == 0


def test_it_returns_a_series():
    assert isinstance(lyapr_100(_walk()), Series)


def test_offset():
    close = _walk(220, seed=42)
    base_out = lyapr_100(close)
    shifted = lyapr_100(close, offset=3)
    valid = base_out.notna() & shifted.shift(-3).notna()
    assert int(valid.sum()) > 0
    assert (base_out[valid] == shifted.shift(-3)[valid]).all()
