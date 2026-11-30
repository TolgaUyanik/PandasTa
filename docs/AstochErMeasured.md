# Adaptive Stochastic, Efficiency-Ratio look-back -- measured (`astoch_er`)

Perry Kaufman, *Trading Systems and Methods* (5th ed., Wiley 2013), ch. 17, "Making
Momentum Calculations Adaptive": a stochastic %K whose look-back is set each bar by
Kaufman's efficiency ratio (the same ER as KAMA), shortening in efficient (trending)
stretches and lengthening in noisy ones. Issue #441 (2026-11-29), owner's parameters
`er_length=10, fast=2, slow=30, smooth=3`. The book gives the fast/slow ends as "the
same as KAMA"; ER = 0 on a flat 10-bar path is the issue writer's choice, not stated
in the book.

**Status: Gates A-D cleared on synthetic data. Gate C's real-data counts and Gate E
are owed -- pending, run by issue-solver after this session.** `astoch_er` is wired
into `Category["momentum"]`, so `df.ta.strategy()` and a momentum-category run pick
it up once the ledger row exists.

Shipped: `pandas_ta/momentum/astoch_er.py`, one column `ASTOCH_10_2_30_3`. Tests:
`tests/test_astoch_er.py` (14). Numbers: `python docs/measure_astoch_er_proxy.py`.
Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-11-30.

## The formula, as implemented

    ER_t = ABS(close_t - close_(t-10)) / SUM(ABS(close.diff(1)), 10)
         = 0  when the denominator is 0           (issue writer's choice; the
                                                     book does not say)
    per_t = int(30 - 28 * ER_t), truncated toward zero
          in [2, 30] in exact arithmetic, by the triangle inequality
          |sum of signed diffs| <= sum of their absolutes
    HH_t  = highest high of the last per_t bars (bar t included)
    LL_t  = lowest low of the last per_t bars (bar t included)
    raw_t = 100 * (close_t - LL_t) / (HH_t - LL_t), NaN when HH_t == LL_t
    ASTOCH_10_2_30_3 = SMA(raw, 3), NaN if any of the 3 bars is NaN
    NaN until 30 bars and 10 close changes both exist

The module computes HH/LL for every window size in `[fast, slow]` once (29 rolling
`max`/`min` passes) and selects, per bar, the column matching that bar's `per_t` --
vectorized, no per-bar Python loop. `per_t` is additionally clipped to `[fast, slow]`
after truncation: a guard against float noise in the ER ratio pushing it a hair
outside the exact-arithmetic bound, not a change to the formula -- pinned by
`test_per_truncation_never_needs_the_clip_guard`, which recomputes `per_t` BEFORE the
clip on every fixture this test module exercises (a 600-bar walk, a pure uptrend, a
flat-then-break series, and the hand-fixture's flat plateau) and asserts it already
sits in `[2, 30]`: the clip is a measured no-op, not a narrated one.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (book formula; no reference implementation exists to diff against -- the weakest of the four source kinds, per `docs/ImplementingAnIndicator.md`) | `test_against_a_hand_fixture`: an independent bar-by-bar Python LOOP over the issue's own pseudocode (not this module's vectorized per-window-size selection), on a 70-bar synthetic walk (seed 7) with a 16-bar FLAT plateau forcing the ER denominator to exactly 0 at several bars, matches the module to `rtol=1e-9`. Two further bar-level checks, `test_trending_window_uses_the_fast_lookback` and `test_flat_window_uses_the_slow_lookback`, confirm by hand that a pure-uptrend 10-bar window drives `per_t` to `fast` (2) and a long flat run drives it to `slow` (30) |
| B Causality | pass | `_reach` (perturb only bars >= cut, by x1.37, on high/low/close together) measures **0** bars of look-ahead for the real module and >= 1 for a mutant whose output is shifted one bar into the future, on a 600-bar walk (seed 0) |
| C Reachability | pass on synthetic; real data owed (Gate E, below) | synthetic: 600-bar walk (seed 0), first valid bar 31, 569 of 600 bars non-NaN, 569 distinct values, 0 at exactly 0 or 100 |
| D Scale-free | pass | x8 / x64: bit-identical, max \|diff\| `0.000e+00`. x10 / x3.7: max abs diff `1.705e-13` / `2.132e-13` (float64 noise floor, well inside the `rtol=1e-9` the test asserts). `0 < 569 < 600` fires, 569 distinct values, bounded to `[1.5487, 97.8606]` within `[0, 100]` |
| E Attribution | owed | Gate E: pending, run by issue-solver after this session |
| F Suites | this repo only (parent repo is issue-solver's / launcher's) | see below |

## Gate F

Commands run, this session (Gate E still owed):

```
python -m pytest -q tests/test_astoch_er.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 1 failed, 1825 passed, 7 skipped -- the one failure being
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected
until the ledger row exists (Gate E owed, per the rules this session ran under).

```
python docs/measure_astoch_er_cpu.py
```
Runs `tests/test_astoch_er.py` with `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`
(this machine's set; numpy's dispatchable features still enabled after that:
`SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX, AVX512_CNL, AVX512_ICL`).
Result: 14 passed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Gate E

Pending, run by issue-solver after this session. The ledger row and the real-data
Gate C counts will be recorded once that run lands, and
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` will go
green then.

## Proxy correlation (NOT Gate E)

Spearman rho on one synthetic GBM walk (sigma = 0.02, seed 1, 1,200 bars, 1,169
comparable bars), against a few already-shipped columns:

| comparator | rho vs `ASTOCH_10_2_30_3` |
|---|---|
| `STOCHk_14_3_3` | 0.9136 |
| `RSI_14` | 0.9044 |
| `WILLR_14` | 0.8016 |
| `MOM_10` | 0.7848 |
| `CCI_14` | 0.7752 |

⚠ `STOCHk_14_3_3` and `RSI_14` read high on this ONE synthetic walk -- both are
bounded, range/momentum-normalized oscillators, and `astoch_er` is itself a
stochastic with a different (adaptive) look-back, so a high correlation to the plain
stochastic it generalizes is expected rather than a sign of a coding error. This is a
single-seed proxy, not a prediction: Gate E runs on 89 real BIST frames against 687
comparators and decides the verdict. Flagging it here so the owner's run is not a
surprise, not asserting an outcome this session cannot measure.

## Review

A Fletcher review (`docs/reviews/auto-2026-11-30-astoch-er/`) returned PASS with two
NITs: (1) the "clip never fires" claim was prose, not pinned by a test -- fixed by
adding `test_per_truncation_never_needs_the_clip_guard`, which recomputes `per_t`
before the clip on every fixture and asserts it already lands in `[2, 30]`; (2) a
confirmation-only note (every number in this receipt reproduced bit-for-bit on an
independent rerun), no fix needed.

## Not measured

- **Other seeds / other walk parameters.** The proxy correlation table above is one
  synthetic seed; superseded by the real Gate E run.
- **Comparators outside the 687-column Gate E set.** Not every indicator in the fork
  is in `compute_all` or the `ml_features` manifest.
- **Real BIST data.** Gate C's real-data counts and Gate E's attribution both need the
  private Backtesting repo's 89-frame universe, which this session does not have.
