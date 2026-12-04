# -*- coding: utf-8 -*-
"""O'Neil overhead supply (issue #471, OVSUP-504): `ovsup` -- the share of the
volume traded over the previous `length` bars at closes above today's close.
O'Neil (2009, ch. 2) states the idea, not a formula; the 504-bar window
(252/year x 2), the volume weighting, using close as each bar's price, and
the strict `>` comparison are the issue's own choices. Existence, not
evidence: nothing here tests predictive value. Gate E (89 BIST frames,
2026-12-04): DISCLOSE_GAP, max |rho| 0.8826 vs `Range_Pos_252` (manifest),
n=353,993; see docs/OvsupMeasured.md.

WHAT THIS FILE PINS, in order of how much it would hurt to lose.

1. **Gate A, by a hand-derived fixture.** `close=[10,12,8,11,9]`,
   `volume=[100,200,150,300,250]`, `length=3`. Bar 3: window = bars [0,1,2],
   `close[3]=11`; only bar 1 (12) is above; `vol_above=200`, `vol_total=450`,
   ratio exactly `4/9`. Bar 4: window = bars [1,2,3], `close[4]=9`; bars 1
   (12) and 3 (11) are above; `vol_above=500`, `vol_total=650`, ratio
   exactly `10/13`. Cross-checked against an independent per-bar Python loop
   with no shared helper.
2. **Gate B, by future-perturbation sweep plus two mutants, each
   `importlib`-read and `exec`'d in memory.** The real module leaks at 0 of
   every swept offset; both mutants -- the final write shifted `length` bars
   into the future, and the comparison level `close[t]` read one bar ahead
   (`close[t+1]`) -- are shown live (differ from the real module) and caught
   at every swept offset.
3. **Only one masking condition beyond NaN propagation: a zero-volume
   window.** A flat-close window (every close in `[t-length, t]` equal)
   still produces a DEFINED ratio (`0.0`, since no bar can close strictly
   above an equal close) -- it does NOT blank, as long as volume is nonzero.
4. **Gate C reachability** on a synthetic frame, and that `length=1` is
   informative (both 0 and 1 occur): the window is just `close[t-1]`, so the
   ratio collapses to a binary "did yesterday close above today" flag.
5. **Gate D**, on two independent axes (price, volume) and both together:
   bit-identical under a x8/x64 rescale, within a measured tolerance under
   x10/x3.7.
6. **Five-point wiring** and the dictionary row.

Every count below comes from `docs/measure_ovsup.py`, transcribed in
docs/OvsupMeasured.md.
"""
import importlib
import types

import numpy as np
import pandas as pd
import pytest
from pandas import Series

from .context import pandas_ta as ta
from pandas_ta.volume.ovsup import ovsup

LENGTH = 504
_REAL = importlib.import_module("pandas_ta.volume.ovsup")


# ------------------------------------------------------------- frames
def _cv(n=1500, seed=11, vol_seed=23):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.015, n)))
    rng3 = np.random.default_rng(vol_seed)
    volume = np.abs(rng3.normal(1_000_000.0, 300_000.0, n)) + 1.0
    idx = pd.RangeIndex(n)
    return Series(close, index=idx), Series(volume, index=idx)


CLOSE, VOLUME = _cv()
_BASE = {}


def base(length=LENGTH):
    if length not in _BASE:
        _BASE[length] = ovsup(CLOSE, VOLUME, length=length)
    return _BASE[length]


def same(a, b):
    x, y = np.asarray(a, float), np.asarray(b, float)
    return x.shape == y.shape and bool(
        np.all((x == y) | (np.isnan(x) & np.isnan(y))))


# ------------------------------------------------------------- Gate A
def test_hand_derived_five_bars():
    """close=[10,12,8,11,9], volume=[100,200,150,300,250], length=3 --
    see the module docstring above."""
    close = Series([10.0, 12.0, 8.0, 11.0, 9.0])
    volume = Series([100.0, 200.0, 150.0, 300.0, 250.0])

    out = ovsup(close, volume, length=3)

    assert out.name == "OVSUP_3"
    assert out.iloc[:3].isna().all()
    assert float(out.iloc[3]) == pytest.approx(4.0 / 9.0, abs=1e-12)
    assert float(out.iloc[4]) == pytest.approx(10.0 / 13.0, abs=1e-12)


def test_matches_an_independent_scalar_loop():
    """Independent per-bar computation in plain Python, no numpy
    `sliding_window_view` call, no shared helper with the module."""
    close, volume = CLOSE.iloc[:400], VOLUME.iloc[:400]
    length = 50
    port = ovsup(close, volume, length=length)

    c = [float(x) for x in close.to_numpy()]
    v = [float(x) for x in volume.to_numpy()]

    expected = [float("nan")] * len(v)
    for t in range(length, len(v)):
        win_c = c[t - length:t]
        win_v = v[t - length:t]
        tot = sum(win_v)
        if tot == 0:
            continue
        above = sum(vi for ci, vi in zip(win_c, win_v) if ci > c[t])
        expected[t] = above / tot

    oracle = Series(expected, index=close.index)
    assert (port.isna() == oracle.isna()).all()
    m = port.notna()
    assert int(m.sum()) == 400 - length
    assert float((port[m] - oracle[m]).abs().max()) < 1e-9


def test_the_module_docstring_attributes_the_source():
    doc = ovsup.__doc__
    for needle in ("O'Neil", "2009", "Overhead Supply"):
        assert needle in doc
    assert "existence" in doc.lower() and "not evidence" in doc.lower()


@pytest.mark.parametrize("length", [None, 0, -5, 0.5])
def test_a_length_at_or_below_zero_falls_back_to_the_default(length):
    out = ovsup(CLOSE.iloc[:1000], VOLUME.iloc[:1000], length=length)
    assert out.name == "OVSUP_504"


# ------------------------------------------------------------- min length
def test_a_one_bar_window_is_informative_not_a_forced_constant():
    """At length=1, the window is just close[t-1]: the ratio collapses to a
    plain {0.0, 1.0} flag (did yesterday close above today), which still
    varies bar to bar."""
    out = ovsup(CLOSE.iloc[:400], VOLUME.iloc[:400], length=1)
    vals = set(np.round(out.dropna().to_numpy(), 9))
    assert vals == {0.0, 1.0}
    assert (out == 0.0).sum() > 0
    assert (out == 1.0).sum() > 0


# ------------------------------------------------------------- Gate B
def _load_mutant(old, new):
    src = open(_REAL.__file__, encoding="utf-8").read()
    assert src.count(old) == 1, f"mutation target {old!r} not unique"
    mod = types.ModuleType("_ovsup_mutant")
    mod.__file__ = _REAL.__file__
    exec(compile(src.replace(old, new), _REAL.__file__, "exec"), mod.__dict__)
    return mod


MUTANTS = {
    "write-shift": (
        "    result = Series(out, index=close.index)",
        "    result = Series(out, index=close.index).shift(-length)"),
    "future-close-t": (
        "    c_t = c[length:]",
        "    c_t = c[length:]\n    c_t = np.roll(c_t, -1)"),
}

OFFSETS = range(600, 1500, 60)  # past the 504-bar default warm-up


def _spliced(close, volume, j, seed):
    """`close`/`volume` with everything from bar `j` onward replaced by an
    independent synthetic path."""
    oc, ov = _cv(len(close), seed=seed, vol_seed=seed + 1)
    c, v = close.copy(), volume.copy()
    c.iloc[j:] = oc.iloc[j:].to_numpy()
    v.iloc[j:] = ov.iloc[j:].to_numpy()
    return c, v


def _leak_offsets(fn, close, volume, offsets=OFFSETS, splices=3):
    base_out = fn(close, volume)
    hit = []
    for j in offsets:
        for s in range(splices):
            c, v = _spliced(close, volume, j, seed=909 + 7919 * s)
            out = fn(c, v)
            a, b = base_out.iloc[:j], out.iloc[:j]
            if not (a.isna() == b.isna()).all():
                hit.append(j)
                break
            m = a.notna()
            if (a[m] != b[m]).any():
                hit.append(j)
                break
    return hit


def test_real_module_never_reads_the_future():
    assert _leak_offsets(ovsup, CLOSE, VOLUME) == []


@pytest.mark.parametrize("name", sorted(MUTANTS))
def test_each_mutant_is_live_and_caught_at_every_swept_offset(name):
    mod = _load_mutant(*MUTANTS[name])
    assert not mod.ovsup(CLOSE, VOLUME).equals(ovsup(CLOSE, VOLUME))  # live
    hits = _leak_offsets(mod.ovsup, CLOSE, VOLUME)
    assert len(hits) == len(list(OFFSETS)), (name, len(hits))


# ------------------------------------------------------------- Gate C
def test_every_bar_with_a_full_window_fires_on_the_default():
    s = base()
    assert int(s.notna().sum()) == len(s) - LENGTH
    assert s.iloc[:LENGTH].isna().all()
    assert pd.notna(s.iloc[LENGTH])


def test_zero_lt_fires_lt_n_and_the_column_is_not_constant():
    s = base()
    fired = s.dropna()
    assert 0 < int(s.notna().sum()) < len(s)
    assert fired.nunique() > 1
    assert float(fired.min()) >= 0.0
    assert float(fired.max()) <= 1.0


def test_a_zero_volume_window_blanks_its_own_bar():
    close = CLOSE.iloc[:700]
    length = 100
    volume = VOLUME.iloc[:700].copy()
    volume.iloc[50:50 + length] = 0.0  # every bar in this window has 0 volume
    out = ovsup(close, volume, length=length)
    assert pd.isna(out.iloc[50 + length])


def test_a_flat_close_window_computes_a_defined_zero_not_a_blank():
    """close == a CONSTANT level throughout the window AND at bar t: no bar
    can close STRICTLY above an equal close, so the ratio is a defined 0.0,
    not NaN, as long as volume is nonzero."""
    volume = VOLUME.iloc[:700]
    length = 100
    flat = Series(100.0, index=CLOSE.iloc[:700].index)
    out = ovsup(flat, volume, length=length)
    assert out.iloc[length:].notna().all()
    assert (out.iloc[length:] == 0.0).all()


def test_a_nan_close_inside_the_window_blanks_that_bar_only():
    close = CLOSE.iloc[:700].copy()
    volume = VOLUME.iloc[:700]
    length = 100
    t = 300
    j = t - 30  # inside bar t's window [t-length, t-1]
    close.iloc[j] = np.nan
    out = ovsup(close, volume, length=length)
    assert pd.isna(out.iloc[t])
    # bar j-1's window ends at j-2, so it never reads index j
    assert pd.notna(out.iloc[j - 1])


def test_a_nan_volume_inside_the_window_blanks_that_bar_only():
    close = CLOSE.iloc[:700]
    volume = VOLUME.iloc[:700].copy()
    length = 100
    t = 300
    j = t - 30
    volume.iloc[j] = np.nan
    out = ovsup(close, volume, length=length)
    assert pd.isna(out.iloc[t])
    assert pd.notna(out.iloc[j - 1])


def test_a_nan_close_at_bar_t_blanks_only_that_bar():
    close = CLOSE.iloc[:700].copy()
    volume = VOLUME.iloc[:700]
    length = 100
    t = 300
    close.iloc[t] = np.nan
    out = ovsup(close, volume, length=length)
    assert pd.isna(out.iloc[t])
    # bar t+length+1's window starts at t+1, so it never reads bar t
    assert pd.notna(out.iloc[t + length + 1])


def test_a_zero_volume_bar_inside_the_window_adds_nothing_to_either_sum():
    """Zeroing one bar's volume inside a window (without zeroing the whole
    window) reproduces the ratio computed by summing only the OTHER bars --
    the zeroed bar contributes 0 to both the numerator and the denominator,
    the same as if it were simply absent from the window."""
    close = CLOSE.iloc[:700].to_numpy()
    volume = VOLUME.iloc[:700].to_numpy().copy()
    length = 100
    t = 300
    j = t - 30  # inside bar t's window [t-length, t-1]

    win_c = close[t - length:t]
    win_v = volume[t - length:t]
    other = np.arange(length) != (j - (t - length))
    expected = float((win_v[other] * (win_c[other] > close[t])).sum() / win_v[other].sum())

    volume[j] = 0.0
    out = ovsup(Series(close), Series(volume), length=length)
    assert float(out.iloc[t]) == pytest.approx(expected, abs=1e-12)


# ------------------------------------------------------------- Gate D
@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_price_scale_is_bit_identical(k):
    base_out = base()
    scaled = ovsup(CLOSE * k, VOLUME)
    assert same(base_out, scaled)


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_price_scales_within_tolerance(k):
    base_out = base()
    scaled = ovsup(CLOSE * k, VOLUME)
    assert (base_out.isna() == scaled.isna()).all()
    m = base_out.notna()
    assert float((base_out[m] - scaled[m]).abs().max()) < 1e-6


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_volume_scale_is_bit_identical(k):
    base_out = base()
    scaled = ovsup(CLOSE, VOLUME * k)
    assert same(base_out, scaled)


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_volume_scales_within_tolerance(k):
    base_out = base()
    scaled = ovsup(CLOSE, VOLUME * k)
    assert (base_out.isna() == scaled.isna()).all()
    m = base_out.notna()
    assert float((base_out[m] - scaled[m]).abs().max()) < 1e-6


@pytest.mark.parametrize("k", [8.0, 64.0])
def test_power_of_two_combined_scale_is_bit_identical(k):
    base_out = base()
    scaled = ovsup(CLOSE * k, VOLUME * k)
    assert same(base_out, scaled)


@pytest.mark.parametrize("k", [10.0, 3.7])
def test_other_combined_scales_within_tolerance(k):
    base_out = base()
    scaled = ovsup(CLOSE * k, VOLUME * k)
    assert (base_out.isna() == scaled.isna()).all()
    m = base_out.notna()
    assert float((base_out[m] - scaled[m]).abs().max()) < 1e-6


def test_a_short_input_returns_none_until_one_window_exists():
    assert ovsup(CLOSE.iloc[:LENGTH], VOLUME.iloc[:LENGTH]) is None
    out = ovsup(CLOSE.iloc[:LENGTH + 1], VOLUME.iloc[:LENGTH + 1])
    assert int(out.notna().sum()) == 1
    assert pd.notna(out.iloc[-1])


# ------------------------------------------------------------- edge, guards
def test_fractional_lengths_that_truncate_the_same_are_identical():
    pd.testing.assert_series_equal(
        ovsup(CLOSE.iloc[:700], VOLUME.iloc[:700], length=50.9),
        ovsup(CLOSE.iloc[:700], VOLUME.iloc[:700], length=50))


def test_distinct_lengths_produce_distinct_names_and_values():
    a = ovsup(CLOSE.iloc[:700], VOLUME.iloc[:700], length=20)
    b = ovsup(CLOSE.iloc[:700], VOLUME.iloc[:700], length=50)
    assert (a.name, b.name) == ("OVSUP_20", "OVSUP_50")
    m = a.notna() & b.notna()
    assert int(m.sum()) > 100
    assert (a[m] != b[m]).any()


def test_the_offset_and_the_fill_are_the_house_ones():
    s = ovsup(CLOSE, VOLUME, offset=2)
    assert same(s.to_numpy()[2:], base().to_numpy()[:-2])
    s = ovsup(CLOSE, VOLUME, fillna=-99)
    assert int(s.isna().sum()) == 0
    assert int((s == -99).sum()) == LENGTH


def test_fill_method_rejects_a_typo():
    with pytest.raises(ValueError):
        ovsup(CLOSE.iloc[:700], VOLUME.iloc[:700], length=50, fill_method="bogus")


# ------------------------------------------------------------- wiring
def test_name_registration_and_accessor():
    df = pd.DataFrame({"close": CLOSE, "volume": VOLUME})
    assert "ovsup" in ta.Category["volume"]
    assert hasattr(df.ta, "ovsup")
    length = 50
    direct = ovsup(CLOSE, VOLUME, length=length)
    through = df.ta.ovsup(length=length)
    pd.testing.assert_series_equal(through, direct, check_names=True)
    assert through.name == "OVSUP_50"
    assert direct.category == "volume"


def test_the_dictionary_row_describes_this_column():
    import pathlib
    root = pathlib.Path(_REAL.__file__).resolve().parent.parent.parent
    text = (root / "docs" / "IndicatorDictionary.md").read_text(encoding="utf-8")
    assert "OVSUP_504" in text
    lines = [ln for ln in text.splitlines() if "ovsup" in ln]
    assert lines, "no row for ovsup in the dictionary"
