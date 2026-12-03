# DeMark Pivot Point and Reversal Levels — measured (`dempivot`)

Issue #461. Tom DeMark's pivot point (P), first resistance (R1) and first support (S1),
read in ta4j's `DeMarkPivotPointIndicator` / `DeMarkReversalIndicator` (MIT licence; ta4j
links the StockCharts pivot-points page and cites no book or page, so none is given here
either). Anchored to the single PRIOR bar only (ta4j anchors to a day/week/month period;
using only the prior bar is the issue-writer's choice), and shipped as a fraction of the
current close rather than as a price level, because price levels are not scale-free.

**Status: REVERTED 2026-12-03.** Gate E struck all three columns (table below). Per
`CLAUDE.md`'s Gate E bands and the issue's *Done when*, this is a measured revert, not a
ship: `pandas_ta/overlap/dempivot.py`, `tests/test_dempivot.py`,
`docs/measure_dempivot_proxy.py`, `docs/measure_dempivot_cpu.py` are removed, and all
five wiring touch points (the module and test file above, plus
`pandas_ta/overlap/__init__.py`, `pandas_ta/__init__.py` `Category` and the
`pandas_ta/core.py` accessor) are reverted. This file is kept as the
receipt. The Gate E ledger carries the three STRUCK rows permanently
(`docs/gate_e_ledger.csv`, run `is461-dempivot-9fb0f91b`, 2026-12-03).

Was shipped (now removed): `pandas_ta/overlap/dempivot.py`, three columns `DMP_P`,
`DMP_R1`, `DMP_S1` (no parameters — previous bar only). Gates A, B, D cleared on
synthetic data before the revert; Gate A/B/D evidence is kept below for the record.
Environment: pandas 2.3.3, numpy 1.26.4 (per `CLAUDE.md`'s pinned CI versions), Python
3.11. Measured 2026-12-03.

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
| C Reachability | pass (synthetic + real, from the Gate E run) | synthetic: 600-bar walk, 599 of 600 rows finite (1 NaN warm-up row), all three columns non-zero on **599 of 599** finite rows, 599 distinct values each. Real data, from this Gate E run: 398,760 non-NaN of 398,849 pooled bars over the 89 frames; non-zero on 396,964 (`DMP_P`), 398,257 (`DMP_R1`), 398,185 (`DMP_S1`). |
| D Scale-free | pass | ×8 / ×64 bit-identical (max\|diff\| `0.0`) on all three columns; ×10 within `5.58e-16`, ×3.7 within `5.90e-16` (both far inside the 1e-12 bar — expected, since `(close - level) / close` is a pure ratio that cancels any positive scale in exact arithmetic, and the residual is floating-point rounding only); NaN masks match in every case. |
| E Attribution | **STRUCK, all three columns** | launcher's Gate E run (`is461-dempivot-9fb0f91b`, 89 frames, 398,849 pooled bars, 398,760 non-NaN, 687 comparators, canary bit-equal), 2026-12-03, against `manifest`: `DMP_P` max \|ρ\| **0.9861** vs `Dist_to_PP_pct` (per-frame max median 0.9857, 89/89 frames ≥ 0.90); `DMP_R1` max \|ρ\| **0.9583** vs `Dist_to_R1_pct` (per-frame max median 0.9566, 89/89 ≥ 0.90); `DMP_S1` max \|ρ\| **0.9515** vs `Dist_to_S1_pct` (per-frame max median 0.9506, 89/89 ≥ 0.90). All three clear the `r3-perframe-0.90` STRUCK band (pooled \|ρ\| ≥ 0.90 **or** a top-5 comparator's per-frame median ≥ 0.90 — both legs hold here) against the engine's own prior-bar pivot-distance columns, already in the `ml_features` manifest under different names. Recorded in `docs/gate_e_ledger.csv`. |
| F Suites | this repo only | Before the revert: `python -m pytest -q tests/test_dempivot.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py` → **1 failed, 1985 passed, 7 skipped** (2026-12-03), the 1 failure being the then-owed Gate E row (expected). After the revert (module, wiring and tests removed): `python -m pytest -q tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py` → **1977 passed, 7 skipped** (2026-12-03), 0 failed. Whole suites: run by issue-solver in clean worktrees (see the PR body). |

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

## Closed

Gate E STRUCK all three columns against the `manifest`'s own prior-bar pivot-distance
comparators (`Dist_to_PP_pct`, `Dist_to_R1_pct`, `Dist_to_S1_pct`), each at pooled
\|ρ\| ≥ 0.95 and per-frame-median \|ρ\| ≥ 0.95, with 89 of 89 frames above 0.90. Per
`CLAUDE.md`'s Gate E bands, this is
a revert, not a waiver candidate (no `#461` entry exists in `ALLOWED_WAIVERS`, nor
should one: the correlation is structural — the fork already ships these three levels
as distances to close under other names — not a measurement artifact). `docs/measure_dempivot_proxy.py`,
`docs/measure_dempivot_cpu.py` and the five wiring touch points listed above are removed;
this file and the three STRUCK rows in
`docs/gate_e_ledger.csv` are the receipt. Both repos' whole suites: run by the launcher
in clean worktrees.
