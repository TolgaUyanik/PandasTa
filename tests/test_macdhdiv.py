# -*- coding: utf-8 -*-
"""`macdhdiv` -- issue #443. Alexander Elder's MACD-Histogram divergence
(*The New Trading for a Living*, Wiley 2014, ch. 23; *Come Into My Trading
Room*, Wiley 2002, ch. 6), the 20-40 bar / half-depth filters credited
there to Kerry Lovvorn's research.

What is pinned, in order of how much it would hurt to lose:

1. Gate A: the recursion itself, against HAND-BUILT `H`/high/low arrays
   fed straight into `_macdhdiv_core` -- the module's own helper, isolated
   from the real MACD computation because nobody can derive a real
   MACD-Histogram value by hand (`test_bullish_signal_...`,
   `test_bearish_signal_mirrors`, `test_strict_zero_when_*`,
   `test_no_signal_without_a_previous_run`, `test_equal_low_is_not_a_
   divergence`, `test_a_tied_run_minimum_is_not_a_new_strict_minimum`).
2. Gate B: the module reads only bars <= t. `test_no_look_ahead_on_a_
   synthetic_price_walk` measures 0 bars of look-ahead on a synthetic
   600-bar GBM walk (seed 0);
   `test_the_shift_mutant_is_caught_on_a_dense_fixture` proves the catch
   itself on a dense hand-built fixture (a random walk's divergence
   events are too sparse for that, the same escape `test_altport2_
   ports.py`'s `smc_sweep` tests document for a different sparse
   column), against a mutant whose three output arrays are shifted one
   bar into the future.
3. Gate D: the signal/strict flags measured bit-identical under
   high/low/close * 8 / * 64 (an exact exponent shift) and measured
   EXACTLY equal (not merely close) under * 10 / * 3.7 on these
   fixtures -- not a general proof: a value landing within floating
   rounding noise of a sign boundary could in principle classify into a
   different run under a different scale, the risk every sign-based
   column in this fork shares (see the module docstring's SCALE-FREE
   section). `MACDHDIV_DEPTH`, a pure ratio, is checked to `rtol=1e-9`
   (`test_scale_free`), plus `0 < fires < n` so a constant column cannot
   pass (`test_produces_values_and_is_not_constant`).
4. `test_accessor_forwards_non_default_parameters_under_the_right_name`
   pins that `df.ta.macdhdiv()` forwards all six parameters under their
   own names, not swapped -- the `supertrend` failure mode CLAUDE.md
   names, invisible to an all-default accessor check.

Measured on synthetic frames only; Gate C's real-data counts are owed to
the owner's Gate E run (`docs/MacdhdivMeasured.md`).
"""
import inspect
import sys

import numpy as np
import pandas as pd

from pandas_ta.momentum.macdhdiv import macdhdiv, _macdhdiv_core

N = 600


def _walk(n=N, seed=0, sigma=0.02, start=100.0):
    rng = np.random.default_rng(seed)
    c = start * np.exp(np.cumsum(rng.normal(0, sigma, n)))
    h = c * (1.0 + np.abs(rng.normal(0, 0.006, n)))
    l = c * (1.0 - np.abs(rng.normal(0, 0.006, n)))
    return pd.Series(h, index=pd.RangeIndex(n)), pd.Series(l, index=pd.RangeIndex(n)), pd.Series(c, index=pd.RangeIndex(n))


HI, LO, CL = _walk()
SIG_COL = "MACDHDIV_12_26_9"
DEPTH_COL = "MACDHDIV_DEPTH"
STRICT_COL = "MACDHDIV_STRICT"


def _reach(fn, n=N):
    """Largest number of bars before a cut whose output moves when only
    bars >= cut of high/low/close change together."""
    h, l, c = _walk(n)
    base = fn(h, l, c)
    worst = 0
    for cut in range(100, n - 20, 25):
        ph, pl, pc = h.copy(), l.copy(), c.copy()
        ph.iloc[cut:] *= 1.37
        pl.iloc[cut:] *= 1.37
        pc.iloc[cut:] *= 1.37
        moved = fn(ph, pl, pc)
        for col in base.columns:
            head_b, head_m = base[col].iloc[:cut], moved[col].iloc[:cut]
            diff = ~((head_b == head_m) | (head_b.isna() & head_m.isna()))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff.to_numpy())))
    return worst


def _mutant_core():
    """Same recipe, applied to `_macdhdiv_core` itself: its three
    returned arrays shifted one bar INTO THE FUTURE right before
    `return sig, depth, strict`."""
    src = inspect.getsource(sys.modules["pandas_ta.momentum.macdhdiv"])
    line = "    return sig, depth, strict"
    assert src.count(line) == 1, "update the mutant: the core's return line moved"
    shift_block = (
        "    sig = np.concatenate([sig[1:], [np.nan]])\n"
        "    depth = np.concatenate([depth[1:], [np.nan]])\n"
        "    strict = np.concatenate([strict[1:], [np.nan]])\n"
    )
    src = src.replace(line, shift_block + line)
    ns = {"__name__": "macdhdiv_core_mutant"}
    exec(compile(src, "macdhdiv_core_mutant", "exec"), ns)
    return ns["_macdhdiv_core"]


def _dense_fixture(n=400):
    """A hand-built H/Low/High array engineered to fire MANY bullish
    divergences in a row, specifically so the causality mutant below has
    something to catch: Elder's conjunction of conditions is narrow
    enough that a plain random walk's events are too SPARSE for a
    future-perturbation sweep to reliably trip a one-bar shift (the same
    `smc_sweep`/CANDLE-1 escape `tests/test_altport2_ports.py`
    documents for a different sparse +/-1 column). Each negative run is
    SHALLOWER than the one before it (a shrinking sawtooth) while price
    keeps grinding to a NEW LOWER low each cycle -- a textbook bullish
    divergence ladder, firing on nearly every cycle transition."""
    h = np.zeros(n)
    low = np.full(n, 1e6)
    high = np.zeros(n)
    run_len = 14                             # bars strictly inside the negative run
    block = run_len + 2                      # + the uptick bar + the zero bar
    depth0 = 50.0
    price0 = 1000.0
    confirm_bars = []
    i = 1
    cyc = 0
    while i + block < n:
        amp = depth0 / (1.2 ** cyc)          # shrinks every cycle: shallower bottoms
        trough_price = price0 - 5.0 * cyc    # drops every cycle: lower lows
        for k in range(run_len):             # strictly monotonic descent (each k deeper)
            h[i + k] = -1.0 - amp * (k + 1)
            low[i + k] = trough_price
        h[i + run_len] = -0.2                # the uptick: confirms the signal
        low[i + run_len] = trough_price
        h[i + run_len + 1] = 0.0             # zero bar: closes the run cleanly
        if cyc >= 1:                         # cycle 0 has no previous run: never confirms
            confirm_bars.append(i + run_len)
        i += block
        cyc += 1
    return h, low, high, confirm_bars


def _core_reach(fn, n=400):
    """Causality, tested at the exact bar where it is decidable: a
    confirmation (uptick) bar `t` on the dense fixture. Perturbing ONLY
    `h_v[t]` itself -- turning the uptick back into a continued decline,
    `h_v[t] = h_v[t-1] - 1.0` -- changes `h_t > h_(t-1)` from true to
    false, so a CAUSAL function's bar `t` output must change (it reads
    `h_v[t]`) while every bar `< t` must stay IDENTICAL (a causal
    function never reads bar `t` to decide bar `t-1` or earlier). Sweeps
    every confirmation bar the fixture produces, not just one, for the
    same reason `test_altport2_ports.py`'s `smc_sweep` test sweeps many
    J values rather than trusting a single pick. Returns `(worst, caught)`:
    `worst` is the largest look-ahead reach found, `caught` is how many of
    the fixture's confirmation bars showed a pre-cut head diff at all."""
    h, low, high = _dense_fixture(n)[:3]
    confirm_bars = _dense_fixture(n)[3]
    base = fn(h, low, high, min_gap=1, max_gap=1000, max_depth=1.0)
    worst = 0
    caught = 0
    for cut in confirm_bars:
        ph = h.copy()
        ph[cut] = ph[cut - 1] - 1.0
        moved = fn(ph, low, high, min_gap=1, max_gap=1000, max_depth=1.0)
        bar_caught = False
        for b_arr, m_arr in zip(base, moved):
            b_head, m_head = b_arr[:cut], m_arr[:cut]
            diff = ~((b_head == m_head) | (np.isnan(b_head) & np.isnan(m_head)))
            if diff.any():
                worst = max(worst, cut - int(np.argmax(diff)))
                bar_caught = True
        if bar_caught:
            caught += 1
    return worst, caught


def test_it_returns_a_dataframe_with_three_named_columns():
    out = macdhdiv(HI, LO, CL)
    assert isinstance(out, pd.DataFrame)
    assert list(out.columns) == [SIG_COL, DEPTH_COL, STRICT_COL]


def test_signal_is_zero_or_one_in_magnitude_and_strict_is_a_subset():
    out = macdhdiv(HI, LO, CL)
    sig = out[SIG_COL].dropna()
    strict = out[STRICT_COL].dropna()
    assert set(sig.unique()) <= {-1.0, 0.0, 1.0}
    assert set(strict.unique()) <= {-1.0, 0.0, 1.0}
    # Every non-zero STRICT bar must equal the same sign on the main column.
    nonzero_strict = strict[strict != 0]
    assert (sig.loc[nonzero_strict.index] == nonzero_strict).all()


def test_depth_is_nan_off_a_signal_bar():
    out = macdhdiv(HI, LO, CL)
    off_signal = out[out[SIG_COL] == 0]
    assert off_signal[DEPTH_COL].isna().all()


def test_no_look_ahead_on_a_synthetic_price_walk():
    """Sanity floor on the real module, a synthetic 600-bar GBM walk
    (seed 0): 0 bars of look-ahead. This does NOT also demand the mutant is caught here --
    Elder's conjunction of conditions is narrow enough that a 600-bar
    random walk's events are too sparse for a future-perturbation sweep
    to reliably trip a one-bar shift (see `test_the_shift_mutant_is_
    caught_on_a_dense_fixture` for the fixture built specifically to
    have that power, and `tests/test_altport2_ports.py`'s `smc_sweep`
    tests for the same documented escape on a different sparse column)."""
    assert _reach(macdhdiv) == 0


def test_the_shift_mutant_is_caught_on_a_dense_fixture():
    """`_macdhdiv_core` (the actual recursion `macdhdiv()` calls) is
    causal, and a mutant that shifts its three outputs one bar into the
    future is caught -- on the dense, hand-built fixture above that
    fires on nearly every cycle, not on a sparse random walk. Pinned as a
    count, not merely `>= 1`: the mutant is caught at every one of the
    fixture's 23 confirmation bars, measured, not assumed."""
    real_worst, real_caught = _core_reach(_macdhdiv_core)
    assert real_worst == 0
    assert real_caught == 0
    confirm_bars = _dense_fixture(400)[3]
    assert len(confirm_bars) == 23
    mutant_worst, mutant_caught = _core_reach(_mutant_core())
    assert mutant_worst >= 1
    assert mutant_caught == len(confirm_bars) == 23


def _flag_equal(a, b):
    """NaN-aware equality for the discrete 0/+1/-1 columns: both NaN at
    the same bar counts as equal (the shared warmup mask)."""
    return ((a == b) | (np.isnan(a) & np.isnan(b))).all()


def test_scale_free():
    base = macdhdiv(HI, LO, CL)
    for f in (8.0, 64.0):           # powers of two: bit-identical
        scaled = macdhdiv(HI * f, LO * f, CL * f)
        for col in (SIG_COL, STRICT_COL):
            a, b = base[col].to_numpy(), scaled[col].to_numpy()
            assert _flag_equal(a, b), f"{col} not bit-identical x{f}"
        a, b = base[DEPTH_COL].to_numpy(), scaled[DEPTH_COL].to_numpy()
        assert _flag_equal(a, b), f"DEPTH not bit-identical x{f}"
    for f in (10.0, 3.7):           # arbitrary factor: measured exactly equal here, see docstring
        scaled = macdhdiv(HI * f, LO * f, CL * f)
        for col in (SIG_COL, STRICT_COL):
            a, b = base[col].to_numpy(), scaled[col].to_numpy()
            assert _flag_equal(a, b), f"{col} x{f}"
        np.testing.assert_allclose(
            base[DEPTH_COL].dropna().to_numpy(), scaled[DEPTH_COL].dropna().to_numpy(),
            rtol=1e-9, atol=0,
        )


def test_produces_values_and_is_not_constant():
    """A floor, not Gate C: the main signal column fires (both signs) on
    at least one of several long synthetic walks -- Elder's divergence
    is a narrow conjunction of conditions, so a single short walk is not
    guaranteed to trip it."""
    found_pos = found_neg = False
    for seed in range(8):
        h, l, c = _walk(n=3000, seed=seed)
        sig = macdhdiv(h, l, c)[SIG_COL].dropna()
        found_pos = found_pos or (sig == 1).any()
        found_neg = found_neg or (sig == -1).any()
        if found_pos and found_neg:
            break
    assert found_pos, "no bullish signal fired on any of 8 long synthetic walks"
    assert found_neg, "no bearish signal fired on any of 8 long synthetic walks"


def test_nan_while_the_macd_histogram_is_nan():
    from pandas_ta.momentum.macd import macd as _macd
    out = macdhdiv(HI, LO, CL)
    hist = _macd(CL, fast=12, slow=26, signal=9).iloc[:, 1]
    first_valid = hist.first_valid_index()
    assert first_valid is not None and first_valid > 0
    for col in (SIG_COL, STRICT_COL):
        assert out[col].iloc[:first_valid].isna().all()
        assert out[col].iloc[first_valid] == 0.0
    assert out[DEPTH_COL].iloc[:first_valid].isna().all()


def test_accessor_matches_the_direct_call():
    df = pd.DataFrame({"high": HI.to_numpy(), "low": LO.to_numpy(), "close": CL.to_numpy()})
    direct = macdhdiv(HI, LO, CL)
    via_accessor = df.ta.macdhdiv()
    pd.testing.assert_frame_equal(via_accessor, direct, check_names=False)


def test_accessor_forwards_non_default_parameters_under_the_right_name():
    """All-default args can't catch a keyword mislabelled in core.py's
    accessor (the `supertrend` failure mode CLAUDE.md warns about): a
    swap would still produce the same output at defaults. Non-default
    fast/slow/signal/min_gap/max_gap/max_depth together change the
    output or the column name, so a mislabelled forward would show up."""
    df = pd.DataFrame({"high": HI.to_numpy(), "low": LO.to_numpy(), "close": CL.to_numpy()})
    kwargs = dict(fast=10, slow=20, signal=7, min_gap=15, max_gap=35, max_depth=0.6, offset=1)
    direct = macdhdiv(HI, LO, CL, **kwargs)
    via_accessor = df.ta.macdhdiv(**kwargs)
    pd.testing.assert_frame_equal(via_accessor, direct, check_names=False)
    assert list(direct.columns) == ["MACDHDIV_10_20_7", "MACDHDIV_DEPTH", "MACDHDIV_STRICT"]


# ---------------------------------------------------------------------------
# Gate A -- hand-built H/high/low arrays against `_macdhdiv_core` directly.
# No human can derive a real MACD-Histogram value by hand, so these fixtures
# drive the recursion itself, isolated from the EMA computation (which is
# independently covered by `tests/test_macd.py`).
# ---------------------------------------------------------------------------

def _arr(*vals):
    return np.array(vals, dtype=float)


def test_bullish_signal_fires_with_exact_boundary_values_gap20_depth_half():
    """Run 1 (idx 1-3): H = -2, -10, -3 -> B1 = -10 at idx 2, lows 100, 98,
    99 -> P1 = 98. Separator idx 4-5 (positive, zero) ends run 1 and
    latches `prev_neg`. Run 2 (idx 6-22): H decreases monotonically from
    -1.0 to -5.0 in steps of 0.25 (17 bars) -> B2 = -5.0 at idx 22,
    strictly below every earlier bar of its own run (monotonic).
    |B2|/|B1| = 5/10 = 0.5, exactly the half-depth boundary. gap = 22 -
    2 = 20, exactly the min_gap boundary. Lows in run 2 are all 90
    (< P1 = 98) -> P2 = 90 < 98. Uptick at idx 23: H = -4.0 > -5.0.
    Expect: signal/strict = +1 at t=23, depth = 0.5 exactly.
    """
    n = 24
    h = np.zeros(n)
    low = np.full(n, 1000.0)
    high = np.zeros(n)

    # Run 1: B1 = -10 at idx 2 (deep enough that the half-depth line sits at -5.0)
    h[1], h[2], h[3] = -2.0, -10.0, -3.0
    low[1], low[2], low[3] = 100.0, 98.0, 99.0
    h[4] = 0.5   # positive separator bar: closes run 1, latches prev_neg
    h[5] = 0.0   # zero bar: no run

    # Run 2: idx 6..22, monotonically decreasing -1.0 -> -5.0 in 0.25 steps
    for k, i in enumerate(range(6, 23)):
        h[i] = -1.0 - 0.25 * k
        low[i] = 90.0
    assert h[22] == -5.0

    h[23] = -4.0   # uptick, confirmation bar t = 23
    low[23] = 90.0

    sig, depth, strict = _macdhdiv_core(h, low, high, min_gap=20, max_gap=40, max_depth=0.5)

    assert sig[23] == 1.0
    assert depth[23] == 0.5
    assert strict[23] == 1.0
    # No spurious signal anywhere else.
    assert np.nansum(np.abs(sig)) == 1.0
    assert np.nansum(np.abs(strict)) == 1.0


def test_strict_zero_when_gap_too_small():
    """Same shape as above but run 2 starts right after run 1 (gap = 3,
    below min_gap=20): main signal still fires, strict does not."""
    n = 12
    h = np.zeros(n)
    low = np.full(n, 1000.0)
    high = np.zeros(n)

    h[1], h[2], h[3] = -2.0, -10.0, -3.0
    low[1], low[2], low[3] = 100.0, 98.0, 99.0
    h[4] = 0.5
    h[5] = 0.0

    h[6], h[7] = -1.0, -3.0   # B2 = -3 at idx 7 (ratio 0.3, well under 0.5)
    low[6] = low[7] = 90.0
    h[8] = -1.5               # uptick, t = 8

    sig, depth, strict = _macdhdiv_core(h, low, high, min_gap=20, max_gap=40, max_depth=0.5)

    gap = 7 - 2
    assert gap == 5
    assert sig[8] == 1.0
    assert abs(depth[8] - 0.3) < 1e-12
    assert strict[8] == 0.0


def test_strict_zero_when_depth_ratio_too_high():
    """Gap in range (25) but the second bottom is DEEPER than half of the
    first (ratio 0.8): main signal fires, strict does not."""
    n = 30
    h = np.zeros(n)
    low = np.full(n, 1000.0)
    high = np.zeros(n)

    h[1], h[2], h[3] = -2.0, -10.0, -3.0
    low[1], low[2], low[3] = 100.0, 98.0, 99.0
    h[4] = 0.5
    h[5] = 0.0

    for k, i in enumerate(range(6, 28)):   # 22 steps, k = 0..21
        h[i] = -1.0 - 7.0 * k / 21         # k=21 (i=27) -> exactly -8.0
    assert h[27] == -8.0   # ratio 8/10 = 0.8
    for i in range(6, 28):
        low[i] = 90.0
    h[28] = -7.0   # uptick, t = 28

    sig, depth, strict = _macdhdiv_core(h, low, high, min_gap=20, max_gap=40, max_depth=0.5)

    gap = 27 - 2
    assert gap == 25
    assert sig[28] == 1.0
    assert abs(depth[28] - 0.8) < 1e-9
    assert strict[28] == 0.0


def test_no_signal_without_a_previous_run():
    """A clean negative run (monotonic decrease then uptick) with NO
    earlier negative run anywhere in the series: the signal must stay 0
    even though every other condition (new-minimum, H_(t-1) < H_(t-2),
    uptick) holds."""
    n = 10
    h = _arr(0, -1, -2, -3, -4, -2, 0, 0, 0, 0)
    low = np.full(n, 90.0)
    high = np.zeros(n)

    sig, depth, strict = _macdhdiv_core(h, low, high, min_gap=1, max_gap=40, max_depth=1.0)

    assert np.nansum(np.abs(sig)) == 0.0
    assert np.isnan(depth).all()
    assert np.nansum(np.abs(strict)) == 0.0


def test_equal_low_is_not_a_divergence():
    """P2 == P1 exactly (not strictly lower): the issue's own rule says
    equal lows are not a divergence -- no signal, despite every H
    condition holding."""
    n = 12
    h = np.zeros(n)
    low = np.full(n, 1000.0)
    high = np.zeros(n)

    h[1], h[2], h[3] = -2.0, -10.0, -3.0
    low[1], low[2], low[3] = 100.0, 98.0, 99.0
    h[4] = 0.5
    h[5] = 0.0
    h[6], h[7] = -1.0, -3.0
    low[6] = low[7] = 98.0    # EQUAL to P1, not lower
    h[8] = -1.5

    sig, depth, strict = _macdhdiv_core(h, low, high, min_gap=1, max_gap=40, max_depth=1.0)

    assert sig[8] == 0.0
    assert np.isnan(depth[8])


def test_bearish_signal_mirrors():
    """The exact mirror of the boundary-value bullish fixture: positive
    runs, Highs, P2 > P1."""
    n = 24
    h = np.zeros(n)
    low = np.zeros(n)
    high = np.full(n, 1000.0)

    h[1], h[2], h[3] = 2.0, 10.0, 3.0
    high[1], high[2], high[3] = 100.0, 102.0, 101.0   # peak high = 102 = P1
    h[4] = -0.5
    h[5] = 0.0

    for k, i in enumerate(range(6, 23)):
        h[i] = 1.0 + 0.25 * k
        high[i] = 110.0
    assert h[22] == 5.0

    h[23] = 4.0   # downtick, t = 23
    high[23] = 110.0

    sig, depth, strict = _macdhdiv_core(h, low, high, min_gap=20, max_gap=40, max_depth=0.5)

    assert sig[23] == -1.0
    assert depth[23] == 0.5
    assert strict[23] == -1.0
    assert np.nansum(np.abs(sig)) == 1.0


def test_a_tied_run_minimum_is_not_a_new_strict_minimum():
    """Run: -1, -5 (running min), -3, -5 (TIES the earlier min: not
    strictly below it), then an uptick to -2. At the uptick's
    confirmation bar, H_(t-1) (the second -5) is NOT a new strict
    minimum of its run (an earlier bar already reached -5), so no signal
    may fire there even though H_(t-1) < H_(t-2) (-5 < -3) and the
    uptick condition both hold. A previous run exists so every OTHER
    gate is open; only the tie gate must block it.

    This fixture's H == 0 bar at idx 2 closes the FIRST negative run
    (idx 1) alone, with no positive bar in between -- the module's own
    reading that a bar with H == 0 closes a run by itself (see the
    module docstring's run paragraph). That makes idx 2's `prev_neg`
    already populated when the SECOND run's own running minimum (idx 4,
    H = -5) upticks at t = 5, so the module fires there too: pinned
    below, not merely incidental, so the tie-gate assertion at t = 7
    cannot be mistaken for the fixture firing nowhere at all."""
    n = 12
    h = np.zeros(n)
    low = np.full(n, 1000.0)
    high = np.zeros(n)

    # An earlier, separate negative run so `prev_neg` is populated.
    h[1] = -20.0
    low[1] = 50.0
    h[2] = 0.0

    h[3], h[4], h[5], h[6] = -1.0, -5.0, -3.0, -5.0   # tie at idx 6
    low[3], low[4], low[5], low[6] = 10.0, 10.0, 10.0, 10.0
    h[7] = -2.0   # uptick right after the tie, t = 7

    sig, depth, strict = _macdhdiv_core(h, low, high, min_gap=1, max_gap=40, max_depth=1.0)

    # The second run's own FIRST uptick (t=5, off its running min -5 at idx 4)
    # fires: idx 2's lone H==0 bar already closed run 1 and latched prev_neg.
    assert sig[5] == 1.0
    assert strict[5] == 1.0
    assert depth[5] == 0.25

    assert sig[7] == 0.0, "a tied (non-strict) run minimum must not confirm a signal"
