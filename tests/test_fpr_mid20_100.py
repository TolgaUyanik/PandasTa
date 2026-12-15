# -*- coding: utf-8 -*-
"""Tests for `pandas_ta.statistics.fpr_mid20_100` -- D'Isanto et al. (2016)'s
percentile ratio of a trailing window of log returns (feets'
`PercentageRatio`, cesium's `flux_percentile_ratio_mid20`): the width of the
middle 20% of returns (Q60 - Q40) over the width of the 5%-95% span
(Q95 - Q05). Measurements are in docs/FprMid20100Measured.md.

What these pin, in order of how much it would hurt to lose:

* GATE A: neither feets nor cesium is installed in this worktree (source
  kind "math"), so the oracle is an independent, module-free Python loop
  built directly from the formula (sort, then the textbook linear-
  interpolation blend -- no `np.quantile`, no module code), plus two
  hand-built windows: equally spaced ascending returns, whose ratio under
  `linear` is exactly the analytic 2/9 the issue itself quotes for a uniform
  distribution AT EVERY TESTED LENGTH (this one pins the P-VALUES and the
  ratio for the module's own convention); and a NON-uniformly spaced window,
  checked against a hand-computed exact rational, where `linear`, `lower`,
  `higher`, `midpoint` and `nearest` all give different answers -- that one
  pins the INTERPOLATION rule itself. ⚠ The ramp is NOT a reliable
  discriminator against the other conventions by itself: at `length` 20 and
  100 `lower`/`higher`/`midpoint` happen to land on 2/9 too (the
  `floor`/`ceil` offsets cancel there), while at `length` 2 and 5 they do
  not (`lower` ties all four quantiles at `length` 2, giving a zero
  denominator rather than 2/9; `lower` gives 1/3 at `length` 5) -- a
  length-dependent coincidence, not a general agreement, which is why the
  non-uniform window below exists.
* CAUSALITY by future-splice sweep and a mutant (the window-to-bar write
  index moved one bar earlier -- the module's source located via `importlib`,
  read from disk and `exec`'d in memory as a separate module object).
* SCALE-FREE under a positive price rescale: every return is a log price
  ratio and the rescale's `k` cancels before the log, so x8/x64
  (power-of-two) are bit-identical by construction; x10/x3.7 are held to a
  tolerance plus matching NaN masks.
* Bounds: Q(p) is non-decreasing in `p` for a fixed sorted window, so the
  column is in [0, 1] whenever it fires -- a consequence of monotonicity,
  not merely a measurement.
* Edge cases: NaN until `length + 1` closes; a bad close blanks exactly the
  `length + 1` windows touching either of its two adjacent returns; a zero
  denominator (Q95 == Q05) is NaN even when the window is NOT globally flat.
* Wiring (`Category`, the accessor, `FPR_MID20_100`).
"""
import importlib
import types
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.statistics.fpr_mid20_100 import MIN_LENGTH, Q, fpr_mid20_100

_REAL_MODULE = importlib.import_module("pandas_ta.statistics.fpr_mid20_100")

N = 400


def _walk(n=N, seed=0, sigma=0.02):
    rng = np.random.default_rng(seed)
    return Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))))


def _same(a, b):
    """Equal values and equal NaN masks."""
    return a.isna().equals(b.isna()) and a[a.notna()].equals(b[b.notna()])


def _from_returns(r, start=100.0):
    return Series(start * np.exp(np.concatenate([[0.0], np.cumsum(r)])))


# ------------------------------------------------------------- loop oracle


def _quantile_linear(sorted_vals, p):
    """pandas'/numpy's shared default: sort, blend the two order statistics
    around `p * (n - 1)` with the fractional part."""
    n = len(sorted_vals)
    idx = p * (n - 1)
    lo = int(idx)
    frac = idx - lo
    hi = min(lo + 1, n - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac


def _loop(close, length=100):
    """Independent per-window Python loop oracle: no module code, no
    `np.quantile`."""
    c = close.to_numpy(dtype=float)
    r = np.log(c[1:] / c[:-1])
    out = np.full(c.size, np.nan)
    for t in range(length - 1, r.size):
        window = r[t - length + 1:t + 1]
        if np.isnan(window).any():
            continue
        s = sorted(window)
        q05, q40, q60, q95 = (_quantile_linear(s, p) for p in Q)
        den = q95 - q05
        if den == 0.0:
            continue
        out[t + 1] = (q60 - q40) / den
    return out


def _mutant():
    """The module with the window-to-bar write index moved one bar earlier:
    a real non-causal implementation (window k's result lands on bar T - 1
    instead of T, so bar T - 1 would read a value that depends on close T)."""
    src = open(_REAL_MODULE.__file__, encoding="utf-8").read()
    old = "    values[length:length + rows] = fpr"
    new = "    values[length - 1:length - 1 + rows] = fpr"
    assert src.count(old) == 1, "update the mutant: the write-index line moved"
    mod = types.ModuleType("_fpr_mid20_100_mutant")
    mod.__file__ = _REAL_MODULE.__file__
    exec(compile(src.replace(old, new), _REAL_MODULE.__file__, "exec"), mod.__dict__)
    return mod.fpr_mid20_100


# -------------------------------------------------------------- Gate A


def test_neither_source_library_is_installed_here():
    """"feets' `PercentageRatio`, cesium's `flux_percentile_ratio_mid20`" is
    an ATTRIBUTION. Neither is importable in this worktree, so no test in
    this file compares against either library; what Gate A checks is the
    formula restated in the issue body."""
    with pytest.raises(ImportError):
        importlib.import_module("feets")
    with pytest.raises(ImportError):
        importlib.import_module("cesium")


def test_it_returns_a_series():
    assert isinstance(fpr_mid20_100(_walk()), pd.Series)


def test_matches_an_independent_loop():
    close = _walk(250, seed=2)
    out = fpr_mid20_100(close).to_numpy()
    ref = _loop(close)
    assert np.isnan(out[:100]).all()
    both = ~np.isnan(out) & ~np.isnan(ref)
    assert both.sum() > 0
    np.testing.assert_allclose(out[both], ref[both], rtol=1e-9, atol=1e-9)
    assert (np.isnan(out) == np.isnan(ref)).all()


@pytest.mark.parametrize("length", [MIN_LENGTH, 5, 20, 100, 250])
def test_consecutive_returns_give_the_analytic_uniform_ratio(length):
    """A window of `length` EQUALLY SPACED ascending returns is already its
    own sorted order, so under LINEAR interpolation `Q(p) = p * (length - 1)
    * eps` exactly, and the ratio `(0.6 - 0.4) / (0.95 - 0.05) = 2/9` does
    not depend on `eps` or on `length` at all -- the 0.222 the issue itself
    quotes for a uniform distribution. A closed-form check independent of
    `np.quantile` and of the loop oracle above.

    ⚠ This is NOT, by itself, a general check that the module uses `linear`
    and not `lower`/`higher`/`midpoint`/`nearest`: at `length` 20 and 100,
    `lower`/`higher`/`midpoint` happen to land on 2/9 too (verified by hand:
    at `length=100`, `lower` reads ranks 4/39/59/94, `higher` reads
    5/40/60/95, both give (20*eps)/(90*eps) = 2/9) -- but `nearest` does
    NOT, even at those two lengths (3/17 at `length` 20, 19/89 at `length`
    100). At `length` 2 every rank ties for `lower`/`higher`/`midpoint` (a
    zero denominator, not 2/9) and `nearest` gives 1.0; at `length` 5
    `lower` gives 1/3. The non-uniform window below is the test that
    actually discriminates `linear` from EVERY one of its neighbours,
    reliably, at one fixed length."""
    eps = 1e-5
    r = eps * np.arange(length, dtype=float)
    close = _from_returns(r)
    out = fpr_mid20_100(close, length=length).dropna()
    assert len(out) == 1
    assert out.iloc[0] == pytest.approx(2.0 / 9.0, rel=1e-6)


def test_hand_built_non_uniform_window_pins_the_linear_interpolation_rule():
    """10 returns whose SORTED values are `[0, 1, 2, 4, 100, 101, 102, 103,
    104, 1000]` (scaled by 1e-4 so the window is a legal return, not an
    arithmetic progression):

        idx(0.05)=0.45 -> Q05 = 0 + (1-0)*0.45       = 9/20
        idx(0.40)=3.6  -> Q40 = 4 + (100-4)*0.6      = 308/5
        idx(0.60)=5.4  -> Q60 = 101 + (102-101)*0.4  = 507/5
        idx(0.95)=8.55 -> Q95 = 104 + (1000-104)*0.55 = 2984/5
        FPR = (507/5 - 308/5) / (2984/5 - 9/20) = (199/5) / (11927/20)
            = 796/11927

    each quantile and the final ratio written out as a literal `Fraction`
    below (not a second implementation of the module's blend formula --
    that would share any floor/clamp bug with the module and `_quantile_
    linear` alike), so this is the test that is actually independent of the
    code on both sides. `lower` (ranks 0/3/5/8 = 0, 4, 101, 104 ->
    97/104 ~ 0.9327), `higher` (ranks 1/4/6/9 = 1, 100, 102, 1000 ->
    2/999 ~ 0.0020), `midpoint` (~0.0898) and `nearest` (ranks 0/4/5/9 = 0,
    100, 101, 1000 -> 1/1000 = 0.0010) each land somewhere else, checked
    below against `np.quantile`'s own `method=` kwarg rather than merely
    asserted."""
    s_int = [0, 1, 2, 4, 100, 101, 102, 103, 104, 1000]
    length = len(s_int)
    q05 = Fraction(9, 20)
    q40 = Fraction(308, 5)
    q60 = Fraction(507, 5)
    q95 = Fraction(2984, 5)
    expected = (q60 - q40) / (q95 - q05)
    assert expected == Fraction(796, 11927)  # the exact reduced ratio

    eps = 1e-4
    r = eps * np.array(s_int, dtype=float)
    close = _from_returns(r)
    out = fpr_mid20_100(close, length=length).dropna()
    assert len(out) == 1
    assert out.iloc[0] == pytest.approx(float(expected), rel=1e-6)

    s_arr = np.array(s_int, dtype=float)
    for method in ("lower", "higher", "midpoint", "nearest"):
        q = np.quantile(s_arr, [0.05, 0.40, 0.60, 0.95], method=method)
        alt = (q[2] - q[1]) / (q[3] - q[0])
        assert alt != pytest.approx(float(expected), rel=1e-3), method


# ------------------------------------------------------------- causality


OFFSETS = range(120, N, 40)
PAIRS = {
    "walk": (_walk(), _walk(seed=97)),
    "heavy-tailed": (
        _from_returns(np.clip(0.01 * np.random.default_rng(3).standard_t(2.0, N - 1), -0.5, 0.5)),
        _from_returns(np.clip(0.01 * np.random.default_rng(8).standard_t(2.0, N - 1), -0.5, 0.5)),
    ),
}


def _caught(fn, close, other, offsets=OFFSETS, **kwargs):
    """Offsets J at which replacing every close from bar J on moves a bar
    BEFORE J -- which a causal column cannot do."""
    base = fn(close, **kwargs)
    hits = []
    for j in offsets:
        p = close.copy()
        p.iloc[j:] = other.iloc[j:].values
        out = fn(p, **kwargs)
        a, b = base.iloc[:j], out.iloc[:j]
        if not (a.isna() == b.isna()).all():
            hits.append(j)
            continue
        m = a.notna()
        if (a[m] != b[m]).any():
            hits.append(j)
    return hits


@pytest.mark.parametrize("frame", sorted(PAIRS))
def test_real_module_leaks_nothing_under_the_splice_sweep(frame):
    close, other = PAIRS[frame]
    assert _caught(fpr_mid20_100, close, other) == []


def test_mutant_is_caught():
    mutant = _mutant()
    close, other = PAIRS["walk"]
    assert not mutant(close).equals(fpr_mid20_100(close))  # live
    assert _caught(mutant, close, other) == list(OFFSETS)


def test_prefix_truncation_is_clean():
    """Necessary and not sufficient on its own (it cannot see a back-dated
    write), but a port that fails even this is broken outright."""
    close = PAIRS["walk"][0]
    full = fpr_mid20_100(close)
    for j in OFFSETS:
        pre = fpr_mid20_100(close.iloc[:j])
        a, b = full.iloc[:j], pre
        assert bool((a.isna() == b.isna()).all()), j
        m = a.notna()
        assert bool((a[m] == b[m]).all()), j


# ------------------------------------------------------------ scale-free


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_price_scale_is_bit_identical(k):
    """A power-of-two rescale is an exact float multiply: the `k`s cancel
    bit-exactly inside every return's ratio before the log, so every
    quantile -- and the column -- is bit-identical, provably, not just
    measured."""
    close = _walk(seed=4)
    assert _same(fpr_mid20_100(close * k), fpr_mid20_100(close))


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_arbitrary_price_scale_matches_within_tolerance(k):
    """An arbitrary positive rescale is NOT provably bit-identical -- the two
    multiplications round independently -- so only a tolerance and matching
    NaN masks are guaranteed here."""
    close = _walk(seed=4)
    base = fpr_mid20_100(close)
    scaled = fpr_mid20_100(close * k)
    assert base.isna().equals(scaled.isna())
    np.testing.assert_allclose(
        base[base.notna()], scaled[scaled.notna()], rtol=1e-9
    )


# ----------------------------------------------------- chunking (internal)


def test_chunking_does_not_change_the_result(monkeypatch):
    """`CHUNK_CELLS` (module header, Cost) bounds the per-chunk NaN scan and
    `np.quantile` copy; no test above runs enough rows to cross a chunk
    boundary at the real `CHUNK_CELLS = 1 << 16`. Shrinking it forces many
    small chunks -- including, around the bad close below, at least one
    chunk that is ALL bad (covering the `if good.any()` skip branch) -- and
    the result must be identical to the unchunked run."""
    length = 100
    close = _walk(400, seed=6)
    close.iloc[150] = np.nan   # blanks every window touching return 149/150
    rows = close.size - 1 - length + 1

    monkeypatch.setattr(_REAL_MODULE, "CHUNK_CELLS", 256)  # step = 2 rows
    assert max(1, _REAL_MODULE.CHUNK_CELLS // length) < rows  # several chunks, not one
    chunked = fpr_mid20_100(close, length=length)
    monkeypatch.undo()                 # back to the real CHUNK_CELLS, not a hardcoded copy
    unchunked = fpr_mid20_100(close, length=length)

    assert _same(chunked, unchunked)
    assert chunked.notna().sum() > 0
    assert chunked.iloc[150:150 + length + 1].isna().all()


def test_fires_and_is_not_constant():
    out = fpr_mid20_100(_walk())
    assert 0 < out.notna().sum() < len(out)
    assert out.dropna().nunique() > 1


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_bounded_in_zero_one_on_ordinary_frames(seed):
    """`Q(p)` is non-decreasing in `p`, so the numerator span (0.40..0.60)
    lies inside the non-negative denominator span (0.05..0.95) whenever the
    column fires -- a consequence of quantile monotonicity, not merely a
    measurement."""
    out = fpr_mid20_100(_walk(seed=seed)).dropna()
    assert (out >= 0.0 - 1e-12).all()
    assert (out <= 1.0 + 1e-12).all()


# ------------------------------------------------------------- edge cases


def test_nan_on_the_warmup():
    out = fpr_mid20_100(_walk(150))
    assert out.iloc[:100].isna().all()
    assert out.iloc[100:].notna().any()


def test_first_fired_bar_is_length():
    out = fpr_mid20_100(_walk(102))
    assert bool(np.isnan(out.iloc[99]))
    assert out.iloc[100:].notna().any()
    assert fpr_mid20_100(_walk(100)) is None


def test_flat_window_is_nan():
    """Every return exactly 0.0: all four quantiles tie at 0.0, so the
    denominator is exactly 0.0."""
    close = Series([100.0] * 150)
    assert fpr_mid20_100(close).isna().all()


def test_zero_denominator_without_a_fully_flat_window_is_nan():
    """The window is NOT globally flat -- it holds 9 distinct values (8
    non-zero plus the zero block) -- but every rank the formula actually
    reads (4, 5, 39, 40, 59, 60, 94 and 95 of 100) sits inside one constant
    middle block, so Q(0.05) == Q(0.95)
    (and, here, Q(0.40) == Q(0.60) too) even though the tails differ. The
    module's check is on the DENOMINATOR, not on whether the window is
    flat, so this case is blanked by the same one line."""
    length = 100
    r = np.concatenate([
        np.array([-0.004, -0.003, -0.002, -0.001]),   # ranks 0..3
        np.zeros(92),                                  # ranks 4..95
        np.array([0.001, 0.002, 0.003, 0.004]),        # ranks 96..99
    ])
    assert len(set(r)) == 9  # 8 distinct non-zero + the zero block
    close = _from_returns(r)
    out = fpr_mid20_100(close, length=length)
    assert len(out) == length + 1
    assert bool(np.isnan(out.iloc[-1]))


@pytest.mark.parametrize("bad", [np.nan, 0.0, -1.0])
def test_a_bad_close_blanks_exactly_its_windows(bad):
    length = 40
    close = _walk(250, seed=1)
    base = fpr_mid20_100(close, length=length)
    c2 = close.copy()
    c2.iloc[150] = bad
    out = fpr_mid20_100(c2, length=length)
    # a bad close at p corrupts returns p-1 and p, which together touch
    # every window ending at close index p .. p + length (length + 1 bars)
    lo, hi = 150, 150 + length
    assert out.iloc[lo:hi + 1].isna().all()
    kept = list(range(0, lo)) + list(range(hi + 1, 250))
    pd.testing.assert_series_equal(out.iloc[kept], base.iloc[kept])


# -------------------------------------------------------------------- wiring


def test_wired_into_category_and_the_accessor():
    assert "fpr_mid20_100" in ta.Category["statistics"]
    close = _walk(150)
    df = pd.DataFrame({"close": close})
    out = df.ta.fpr_mid20_100()
    direct = fpr_mid20_100(close)
    assert out.name == "FPR_MID20_100"
    assert out.equals(direct)
    assert direct.category == "statistics"


def test_the_dictionary_row_describes_this_column():
    """Not just "the name appears somewhere" (the generator's own shortlist
    bullet, `- fpr_mid20_100`, would satisfy that even if the TABLE row were
    deleted) -- the one table row starting with the indicator name must
    itself carry the column name, the warm-up and the SF flag the receipt
    claims the generator produced."""
    import pathlib
    root = pathlib.Path(_REAL_MODULE.__file__).resolve().parent.parent.parent
    text = (root / "docs" / "IndicatorDictionary.md").read_text(encoding="utf-8")
    rows = [ln for ln in text.splitlines() if ln.startswith("| `fpr_mid20_100` |")]
    assert len(rows) == 1, rows
    cells = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    assert "FPR_MID20_100" in cells[3] and "SF" in cells[3], cells[3]
    assert cells[4] == "100", cells[4]  # the warm-up column, not a substring
