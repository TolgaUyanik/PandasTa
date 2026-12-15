# Meyers Range Roving — measured (`rrove`)

Issue #458 (RROVE-6). How far today's high reaches above the low of `n` bars ago (and today's
low above the high of `n` bars ago), in ATR units scaled by `n**power`, as the highest signed
value over the last `n` bars. Source: Dennis Meyers, "Range Roving", Active Trader (March
2003), as Perry Kaufman presents it in *Trading Systems and Methods* (5th ed., Wiley 2013)
ch. 17 "Adaptive Techniques", section "Adaptive Intraday Breakout System" (Kaufman's footnote
11). Only the normalized-range formula is ported; the book's two entry thresholds belong to
Meyers' trading rule and are not part of this column.

**Status: SHIP, both columns, with disclosure.** Gates A-D cleared on synthetic data below.
Gate E ran on real data 2026-12-02 (issue-solver, run `is458-rrove-c07edc0f`): both columns
landed `DISCLOSE_GAP` (0.80 <= |rho| < 0.90) -- ship as-is, no waiver, disclosed below.

Shipped: `pandas_ta/volatility/rrove.py`, two columns `RROVE_HR_<length>_<power>` and
`RROVE_LR_<length>_<power>` (default `_6_0.75`). Tests: `tests/test_rrove.py` (13 tests). Every
number below is printed by `python docs/measure_rrove.py`, except the Gate E numbers (the
launcher's run, read from its `overlap_max.csv`/`meta.json`) and the suite counts under Gate F,
which are the literal `pytest` summary line. Environment: pandas 2.3.3, numpy 1.26.4, Python
3.11.2. Measured 2026-12-02.

## Formula shipped

    TR_t    = max(high_t, close_(t-1)) - min(low_t, close_(t-1)), computed
              directly in the module, NOT via `pandas_ta.volatility.true_range`
              (its `non_zero_range` helper adds a hidden epsilon to every bar
              the moment any high==low bar exists anywhere in the series,
              which would make ATR_t == 0 -- an explicit NaN case the issue
              names -- nearly unreachable)
    ATR_t   = mean(TR_(t-n+1) .. TR_t), the SIMPLE (not Wilder's, not this
              fork's `atr`) mean, bar t included
    HR_t    = high_t - low_(t-n)
    LR_t    = low_t - high_(t-n)
    NHR_t   = HR_t / (n**power * ATR_t); NaN when ATR_t == 0
    NLR_t   = LR_t / (n**power * ATR_t); NaN when ATR_t == 0
    HRmax_t = max(NHR_(t-n+1) .. NHR_t), of the SIGNED values
    LRmax_t = max(NLR_(t-n+1) .. NLR_t), of the SIGNED values

`pandas`'s `.rolling(length)` defaults `min_periods` to `length`, so any NaN inside either
rolling window (the ATR-averaging window or the HRmax/LRmax-maximizing window) blanks the
whole result for that bar, matching the issue's "a NaN input inside a window gives NaN".

## Gates

| gate | status |
|---|---|
| A Correctness | matched to an independent, hand-written plain-Python reference (`_ref_rrove` in the test module -- its own TR/ATR/HR/LR/NHR/NLR/HRmax/LRmax loops, no shared code with the module or with `pandas`'s `.rolling`) on a 40-bar frame with one fully-NaN bar at index 13, at `length=3, power=0.5`: NaN mask identical, values within 1e-9. The test also asserts the formula-derived poisoned zone (`bad .. bad + 2*length - 1`) is exactly NaN and bars past it are genuinely finite, proving recovery rather than a coincidental tail match. Weakest Gate A kind (paper/magazine, no reference implementation to diff against) |
| B Causality | future-perturbation over 26 cuts (bars 41..666, step 25) on a 700-bar frame: real module leaks 0 bars at every cut. A mutant that back-dates both output columns by one bar (`importlib`-read source, `exec`'d in memory) is caught -- leaks >= 1 bar -- at every cut tried |
| C Reachability | **synthetic**: 689 of 700 finite bars (first valid bar 11, zero-based, matching the issue's "NaN until 2n=12 bars exist" at the default `length=6`), HRmax 308 distinct values in [-0.701841, 1.417947] with 84 of 689 negative, LRmax 311 distinct values in [-1.078490, 1.133050] with 190 of 689 negative -- both columns measurably take negative values, as the issue states they can. A flat 60-bar price run (TR always 0, ATR_t == 0 post-warmup) emits NaN on every post-warmup bar of both columns (0 of 49 non-NaN). **Real data**: owed to the launcher's Gate E run |
| D Scale-free | x8, x64: max abs diff 0.0 (bit-identical), both columns. x10, x3.7: max abs diff <= 4.89e-15, both columns, far under the 1e-9 test bound. `0 < fires < n` holds (689 of 700 synthetic, both columns) |
| E Attribution | **DISCLOSE_GAP, both columns -- ships with the disclosure.** `RROVE_HR_6_0.75`: max \|rho\| **0.8170510211352736** vs `kdj_D_9_3` (compute_all), n = **397,781**, per-frame max median \|rho\| **0.8244706217745664** over 89 frames (0 of 89 frames >= 0.90). `RROVE_LR_6_0.75`: max \|rho\| **0.8390476481796093** vs `fisher_FISHERT_9_1` (compute_all), n = **397,870**, per-frame max median \|rho\| **0.844551787885765** over 89 frames (0 of 89 frames >= 0.90). 687 comparators, 89 frozen ALTPORT-1 BIST frames. Measured 2026-12-02, run `is458-rrove-c07edc0f`, recorded in `docs/gate_e_ledger.csv`. Neither column reaches STRUCK (pooled \|rho\| >= 0.90 or a top-5 per-frame median >= 0.90); no waiver needed |
| F Suites | this repo: `python -m pytest -q tests/test_rrove.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py` -> `1968 passed, 7 skipped` (the Gate E ledger row is now recorded, so `test_every_indicator_that_needs_a_row_has_one` passes). Re-run identically under `NPY_DISABLE_CPU_FEATURES='AVX512F AVX512_SKX AVX2 FMA3'` (this CPU's full subset of that list, via `python docs/measure_rrove_cpu.py`): same `1968 passed, 7 skipped`. Whole suites: run by issue-solver in clean worktrees (see the PR body) |

## Design decisions

| decision | why |
|---|---|
| TR computed directly in the module from `max(high_t, close_(t-1)) - min(low_t, close_(t-1))`, not reused from `pandas_ta.volatility.true_range` | measured: `true_range`'s `non_zero_range(high, low)` helper adds `np.finfo(float).eps` to the ENTIRE high-low difference series the moment any single bar has `high == low` anywhere in the frame, so a flat-price run's TR never actually reaches exactly 0 through that path (confirmed: `2.22e-16` instead of `0.0`) -- which would make the issue's explicit "NaN when ATR_t = 0" case unreachable through that helper. Computing TR from the issue's own formula, via `np.maximum`/`np.minimum` (which propagate NaN), sidesteps this |
| `ATR_t` is a plain `.rolling(length).mean()`, not `pandas_ta.volatility.atr(mamode="sma")` | the issue explicitly asks for "the simple mean of the true range over n bars (not the fork's `atr`, whose smoothing is not Wilder's)" -- Gate A starts from the formula in the issue body, not from any existing indicator's code path, even one that happens to produce the same numbers at `mamode="sma"` |
| explicit `.mask(atr == 0)` on NHR/NLR rather than relying on 0/0 resolving to NaN on its own | `HR_t`/`LR_t` need not be 0 when `ATR_t` is 0 (the two are computed from different bar pairs), so the division can be a genuine `+/-inf`, not an inert `0/0` -- confirmed by a dedicated `length=1` test that constructs exactly that case and checks the pre-mask quotient is `inf` before asserting the module's output is `NaN` |
| column names are the issue's stated output names literally, including `power` printed as given (`0.75`, not `0.75000` or `3/4`) | "Naming is API" (CLAUDE.md) -- a caller changing `power` gets a different column name, consistent with every other parameterized port in this fork |

## Done

Shipped through Gates A-F: both columns DISCLOSE_GAP on Gate E (0.80 <= max \|rho\| < 0.90, well
short of the 0.90 STRUCK line), no waiver needed, both kept. Wired into all five touch points,
docs regenerated, Gate E ledger row recorded (`docs/gate_e_ledger.csv`). Whole-suite runs are the
launcher's, per this repo's CLAUDE.md.
