# DeMark Pivot Point and Reversal Levels — measured (`dempivot`)

Issue #461. Tom DeMark's pivot point (P), first resistance (R1) and first support (S1),
read in ta4j's `DeMarkPivotPointIndicator` / `DeMarkReversalIndicator` (MIT licence; ta4j
links the StockCharts pivot-points page and cites no book or page, so none is given here
either). Anchored to the single PRIOR bar only (ta4j anchors to a day/week/month period;
using only the prior bar is the issue-writer's choice), and shipped as a fraction of the
current close rather than as a price level, because price levels are not scale-free.

**Status: Gates A, B, D cleared on synthetic data; Gate C on real data and Gate E are
owed to the launcher.** `dempivot` is in `Category`, so it is picked up by any
`df.ta.strategy()` sweep.

Shipped: `pandas_ta/overlap/dempivot.py`, three columns `DMP_P`, `DMP_R1`, `DMP_S1`
(no parameters — previous bar only). Tests: `tests/test_dempivot.py` (14). Numbers:
`python docs/measure_dempivot_proxy.py`. Environment: pandas 2.3.3, numpy 1.26.4 (per
`CLAUDE.md`'s pinned CI versions), Python 3.11. Measured 2026-12-03.

## Formula

    O, H, L, C = the prior bar's (t-1) open, high, low, close

    X = H + 2L + C   if C < O
    X = 2H + L + C   if C > O
    X = H + L + 2C   if C == O   (exact float equality, as ta4j codes it)

    P  = X / 4
    R1 = X / 2 - L
    S1 = X / 2 - H

    DMP_P  = (close_t - P)  / close_t
    DMP_R1 = (close_t - R1) / close_t
    DMP_S1 = (close_t - S1) / close_t

NaN on the first bar, whenever any of the prior bar's O/H/L/C is NaN, and whenever the
current close is 0 or NaN.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass | hand-computed against the formula quoted above, for all three branches of `X` including the exact-equality tie `C == O` (`test_correctness_hand_computed_all_three_branches`). No book or page is cited by the source (ta4j), and none is given here either — this is checked against the formula in the issue body, not against a prototype. |
| B Causality | pass | future-perturbation sweep over 22 offsets on a 600-bar synthetic OHLC walk (seed 0): real module leaks at **0 of 22**. Four mutants (`.shift(1)` → `.shift(-1)`, one per prior-bar input, each read via `importlib` + `exec`, never hand-copied) are each live. `prior_close`, `prior_high` and `prior_low` — which feed the X/P/R1/S1 arithmetic directly — are each caught at **22 of 22**. `prior_open` — which only selects the C-vs-O branch, never a magnitude — is caught at **11 of 22**: a materially weaker but still real catch rate, measured rather than assumed, and the same shape as CLAUDE.md's `smc_sweep` 87/775 finding (a mutant whose reach is partial is still a causality proof, not a discarded one). |
| C Reachability | synthetic only | same 600-bar walk: 599 of 600 rows finite (1 NaN warm-up row), all three columns non-zero on **599 of 599** finite rows, 599 distinct values each. **Real-data counts owed to the launcher.** |
| D Scale-free | pass | ×8 / ×64 bit-identical (max\|diff\| `0.0`) on all three columns; ×10 within `5.58e-16`, ×3.7 within `5.90e-16` (both far inside the 1e-12 bar — expected, since `(close - level) / close` is a pure ratio that cancels any positive scale in exact arithmetic, and the residual is floating-point rounding only); NaN masks match in every case. |
| E Attribution | **OWED, run by issue-solver after this session** | launcher's Gate E run against `../Backtesting/Backtesting/scripts/analysis/gate_e_overlap.py`; ledger row recorded by a later receipt session. |
| F Suites | this repo only | `python -m pytest -q tests/test_dempivot.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py` → **1 failed, 1985 passed, 7 skipped** (2026-12-03). The 1 failure is `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` — expected per the rules above this receipt, not a finding. Re-run with CI's CPU kernels disabled (`python docs/measure_dempivot_cpu.py`, which disabled `AVX512F AVX512_SKX AVX2 FMA3` — the full set this machine has, against `tests/test_dempivot.py tests/test_wiring_accessors.py tests/test_gate_e_ledger.py`): **1 failed, 1906 passed**, same single expected failure. Whole suites: run by issue-solver in clean worktrees (see the PR body). |

## Why the tolerance numbers are so tight

Every column is `(close - level) / close`, and `level` is built only from sums and
`/4`/`/2` of the prior bar's O/H/L/C. Scaling every OHLC input by a constant `k` scales
both `close` and `level` by `k`, so the ratio is invariant under *any* positive `k` in
exact arithmetic — not only powers of two. The measured ×10/×3.7 diffs (≤ 5.9e-16) are the
floating-point rounding from the multiplication itself, not from the ratio construction;
this is a stronger invariance than the ×8/×64-only guarantee most ratio columns in this
fork get, and `test_other_scales_within_tolerance` pins the 1e-12 floor rather than the
tighter measured number, so a future change that loosens it slightly (e.g. a different
operation order) does not fail the test for no reason.

## To close

1. Launcher runs Gate E; if STRUCK, revert (remove the module, wiring and tests, keep
   this file) or the owner waives it.
2. A later receipt session records the Gate E ledger row with
   `python docs/gate_e_ledger.py record <run dir> --measured YYYY-MM-DD`.
3. Both repos' whole suites, run by the launcher in clean worktrees.
