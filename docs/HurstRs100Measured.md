# Corrected rescaled-range (R/S) Hurst exponent — measured (`hurstrs_100`)

Issue #468 (2026-11-30), from a screen of time-series feature libraries. The R/S Hurst exponent
of Hurst, "The problem of long-term storage in reservoirs", Hydrological Sciences Bulletin 1(3):
13-27 (1956), with the Anis-Lloyd-Peters expected-R/S correction per Weron, "Estimating
long-range dependence: finite sample properties and confidence intervals", Physica A 312(1):
285-299 (2002), as implemented in `hurst_rs` of the nolds library (MIT; `corrected=True,
unbiased=True`). The issue's own departures from the library: input is log returns over a fixed
100-return window; the sub-series length grid is the library's default grid for 100 points,
fixed as a constant; the line fit is ordinary least squares (the library's `fit='poly'`, not its
default RANSAC); sub-series with a zero range are dropped as the library does, and the column is
NaN when fewer than 2 grid lengths remain.

**Status: Gates A-E cleared, SHIP (max \|rho\| 0.1293). Shipped.**

## Review round 1 (Fletcher, verdict PASS: 2 MINOR) — fixed here

- **MINOR**: `_rs_n`'s docstring asserted "dropping on `R == 0` alone cannot leave a
  zero-division behind" as an absolute guarantee, but `R` (linear, from a cumsum) and `S` (from a
  squared sum) do not underflow at the same point in floating point, so the claim overclaimed past
  what IEEE-754 actually guarantees. Fixed: the guard is now `nonzero = (r > 0) & (s > 0)`
  (the same defensive style `lean_hurst_100.py`'s `NOISE_FLOOR` already uses in this package), and
  the docstring states the real reason rather than an absolute claim.
- **MINOR**: the `bad_window` override's inline comment called the pre-override slope
  "necessarily NaN-propagated", which is false: `_rs_n`'s `r > 0` drop test is also false for a
  NaN `r`, so a bad close that corrupts only some of a grid length's sub-series gets that
  sub-series excluded rather than NaN-propagated, and the slope can still come out finite from
  incomplete data if other sub-series survive. Fixed: the comment now states why `bad_window` is
  load-bearing (built from the raw window, independent of the per-length dropping) rather than
  implying it is redundant insurance over an already-NaN result.

Both fixes are in `pandas_ta/statistics/hurstrs_100.py`; no behavioral change to any already
-measured number above (the `s > 0` guard only excludes sub-series that were already going to
produce `inf`/`nan`, never reachable at the log-return magnitudes used in any run here). Re-ran
the full required subset after the fix, before the ledger row existed: unchanged,
2,025 passed / 7 skipped / 1 failed (`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`,
expected -- Gate E owed at that point). Re-measured after the ledger row landed (below, Gate F):
2,033 passed / 7 skipped / 0 failed.

Shipped: `pandas_ta/statistics/hurstrs_100.py`, one column `HURSTRS_100`. Tests:
`tests/test_hurstrs_100.py` (14). Numbers below: `python docs/measure_hurstrs_100.py`, run from
the repo root (needs `scipy` for the Spearman rho section; it is already a direct dependency).
Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4 (`python docs/measure_hurstrs_100_env.py`,
not committed). Measured 2026-12-04.

## The formula, as implemented

For end bar T, with `length = 100` log returns (`length + 1 = 101` closes):

1. `GRID = (6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16)` -- nolds' `logmid_n(100, ratio=1/4,
   nsteps=15)`, fixed as a constant. Verified once against the formula the issue states
   (`round(exp(l * 0.375 + l * 0.25 * k / 15))` for `k = 0..14`, `l = ln(100)`, duplicates
   dropped): the 15 raw values are `[6, 6, 7, 7, 8, 8, 9, 10, 10, 11, 12, 13, 14, 15, 16]`,
   which dedupe to exactly the 11 values above -- matching the issue's stated grid.
2. For each `n` in GRID: `m = 100 // n` non-overlapping sub-series of `n` returns each, taken
   from the START of the window (the last `100 % n` returns dropped). For each sub-series:
   subtract its own mean, cumulative-sum it, `R` = max - min of that cumulative sum, `S` = sample
   sd (ddof=1). Sub-series with `R == 0` are dropped (which is also, by construction, exactly the
   sub-series with `S == 0`, so no division-by-zero case survives the drop: `R == 0` iff every
   partial sum of the demeaned sub-series is 0, which can only happen if every individual term is
   0, i.e. the sub-series is literally constant).
3. `RS_n` = mean of `R / S` over the surviving sub-series; missing if none survive.
4. `E[RS_n]` = the Anis-Lloyd-Peters Gamma formula from the issue body, computed once per grid
   value with `math.gamma` at import time (exact for `n <= 340`, which covers the whole grid).
5. `HURSTRS_100` = `0.5 +` the ordinary-least-squares slope of `ln(RS_n) - ln(E[RS_n])` on
   `ln(n)`, over the grid lengths with a defined `RS_n`. NaN if fewer than 2 remain.

A bad close (NaN, infinite, zero, negative or subnormal) anywhere in the window blanks the whole
bar, overriding the slope computation -- the same convention `LEAN_HURST_100_20` and
`MFHURST_DH_100` use.

## Gate A — correctness

`nolds` is not installed in this worktree and web access is unavailable, so (per
docs/ImplementingAnIndicator.md) this is the weakest of the four source kinds: a hand fixture, not
a diff against the library's own code.

- `tests/test_hurstrs_100.py::test_hand_fixture_one_grid_length`: a 17-close window
  (`length=16=MIN_LENGTH`), grid length `n=6` worked by hand (2 sub-series, R and S computed with
  plain numpy slicing independent of the module's reshape/vectorised path) and checked against the
  module's own `_rs_n` helper to `rel=1e-12`.
- `tests/test_hurstrs_100.py::test_against_independent_python_reimplementation`: the FULL
  11-grid-length, OLS-slope pipeline re-derived in plain Python/`math` (no numpy, no code shared
  with the module beyond the cited `_expected_rs` Gamma formula itself) on a 150-close synthetic
  window, checked to `rtol=1e-9` against the module's output. All 11 grid lengths survive on that
  frame.
- Grid-derivation check (worked once while writing the module, not a committed test): the 15 raw
  `logmid_n` values dedupe to exactly the issue's stated 11, as in step 1 above.

## Gate B — causality

`tests/test_hurstrs_100.py::test_no_look_ahead_and_the_mutant_is_caught`: `_reach` on the real
module returns 0 (no bar before a perturbation cut moves); `_reach` on a mutant that reads the
result one bar ahead returns >= 1.

## Gate C — synthetic + real-data reachability

`python docs/measure_hurstrs_100.py` (`gate_c`), 1,200-bar iid-normal-return synthetic path:
1,100 finite values of 1,100 possible bars (first valid bar index 100, i.e. after 101 closes),
1,100 distinct values, range [0.2371, 0.7519].

Real data, from the launcher's Gate E run (`gatee/is468-hurstrs_100-da21d9e4`,
`overlap_max.csv`/`meta.json`, same numbers recorded in `docs/gate_e_ledger.csv`): 389,949 of
398,849 pooled bars non-NaN (97.77%) over the 89 frozen ALTPORT-1 BIST frames, all 389,949
non-zero. The 8,900-bar gap is exactly 89 x 100 -- the 100-bar warm-up this column needs (101
closes), with zero unexplained NaN. `degenerate.csv`'s single flagged row (`squeeze_SQZ_NO`,
constant) is an excluded comparator, not this column.

## Gate D — scale-free

`python docs/measure_hurstrs_100.py` (`gate_d`), 600-bar synthetic path:

- x8, x64 (powers of two): bit-identical to the un-rescaled column.
- x10: max abs diff 2.998e-15, max rel diff 5.401e-15.
- x3.7: max abs diff 2.109e-15, max rel diff 5.061e-15.

Both well under the `rtol=1e-9` test tolerance.

## Semantics: the corrected level is not measurably biased on a 100-bar window

Unlike `LEAN_HURST_100_20` (median 0.4199 on the same style of window, per its own receipt) and
`MFHURST_DH_100` (median 0.0193 against a true 0 for monofractal), this column's correction term
leaves white noise close to its theoretical 0.5. Measured on 200 independent 250-bar iid-normal
-return paths (`python docs/measure_hurstrs_100.py`, `white_noise_level`): 30,000 fired values
(150 per path), median 0.5034, mean 0.5022, sd 0.0851, p10 0.3921, p90 0.6102, above 0.5 on
51.52% of bars -- close to the 50% a statistic truly centred at 0.5 would give.

The ordering moves monotonically with return persistence (`ordering_ar1`, 30 1,500-bar AR(1)
-return paths per phi, 42,000 values per phi):

| phi   | median | mean   |
|-------|--------|--------|
| +0.8  | 0.7794 | 0.7765 |
| +0.4  | 0.6360 | 0.6355 |
|  0.0  | 0.5013 | 0.5015 |
| -0.4  | 0.3720 | 0.3734 |
| -0.8  | 0.2222 | 0.2255 |

## Companions (the issue's own ask, not Gate E)

Spearman rho against `LEAN_HURST_100_20`, `TS_KURT_60` and `TS_PERMENT_20_3`, on three synthetic
1,500-bar frames (`rho_vs_companions`):

| frame                    | n    | vs LEAN_HURST_100_20 | vs TS_KURT_60 | vs TS_PERMENT_20_3 |
|--------------------------|------|-----------------------|---------------|---------------------|
| iid normal               | 1400 | -0.3727               | -0.0264       | 0.0052              |
| AR(1) phi=+0.4 returns   | 1400 | -0.3795               | 0.1287        | -0.0539             |
| AR(1) phi=-0.4 returns   | 1400 | -0.2753               | -0.0997       | 0.0928              |

All three companions stay under \|rho\| 0.38 on every frame tried, so none is redundant with this
column on the frames measured here -- three synthetic frames, not Gate E's real-data sweep, which
is the authoritative check. The sign against `LEAN_HURST_100_20` is consistently negative across
all three frames: `LEAN_HURST_100_20`'s own receipt documents that estimator as biased LOW on a
100-bar window, so the two estimators' biases move in different directions on the same underlying
process even though both aim at the same exponent -- a measured fact about these two specific
estimators' small-sample behavior, not a claim about the Hurst exponent itself.

## Cost

`python docs/measure_hurstrs_100.py` (`cost`), single-threaded, this machine:

| n       | time   | peak memory |
|---------|--------|-------------|
| 5,000   | 0.145s | 13.9 MB     |
| 20,000  | 0.602s | 56.3 MB     |
| 100,000 | 3.219s | 282.6 MB    |

No per-bar Python loop: the 11 grid lengths are each one reshape of the window plus one
cumulative sum and one range per sub-series, vectorised with `numpy.lib.stride_tricks
.sliding_window_view` over the whole return series at once; the only Python-level loop is over the
11 fixed grid lengths.

## Gate E

Run `is468-hurstrs_100-da21d9e4`, 89 frozen ALTPORT-1 BIST frames, 687 comparators over 398,849
pooled bars; the max \|rho\| is measured on n = 383,799 overlapping bars:

| column | max \|rho\| | against | n | per-frame max median \|rho\| | frames >= 0.90 | verdict |
|---|---|---|---|---|---|---|
| HURSTRS_100 | 0.1293 | BB_Squeeze_Age | 383,799 | 0.1363 | 0 / 89 | SHIP |

Well under the 0.76 SHIP line (CLAUDE.md Gate E bands). Recorded in `docs/gate_e_ledger.csv`.
Zero frames reach the 0.90 per-frame threshold either; `compute_all`-only pooled max is 0.1262 vs
`BB_BWidth`, n = 389,949 (from the launcher's Gate E run output, not carried in the ledger CSV).

## Gate F

Commands run (this worktree only; both repos' whole suites are run by the launcher in clean
worktrees -- see the PR body):

```
python -m pytest -q tests/test_hurstrs_100.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py \
  tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result before the ledger row existed: 2,025 passed, 7 skipped, 1 failed
(`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`) -- expected per the
"Gate E owed" convention, not a finding: this indicator had no ledger row yet at that point.
Re-run after `docs/gate_e_ledger.csv` recorded the `hurstrs_100` row (this tree, HEAD): **2,033
passed, 7 skipped, 0 failed** -- the row now resolves that failure, matching the ship commit's own
message.

CPU-variant check (CLAUDE.md / issue-solver rule: CI's GitHub runner lacks AVX-512 and this
machine's wider SIMD kernels): `python docs/measure_hurstrs_100_cpu.py` reports this machine has
none of `AVX512F AVX512_SKX AVX2 FMA3` in the first place (`__cpu_features__` shows up through
`AVX`/`F16C` only), so `NPY_DISABLE_CPU_FEATURES` disables an empty set and the run is identical to
the plain one: `tests/test_hurstrs_100.py` -- 14 passed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).
