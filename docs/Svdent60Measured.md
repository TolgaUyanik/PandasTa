# SVD entropy of the lag-embedded log returns — measured (`svdent_60`)

Roberts, Penny and Rezek, "Temporal and spatial complexity measures for electroencephalogram
based brain-computer interfacing", Medical & Biological Engineering & Computing 37:93-98 (1999),
as implemented in antropy's `svd_entropy` (BSD-3-Clause; its docstring does not cite the paper,
confirmed against a bibliographic database, not antropy's own code — antropy is not installed in
this worktree and web access is unavailable). PandasTa issue #447 states the formula directly and
departs from antropy on three points, each the issue-writer's choice: the input is 60 LOG RETURNS
rather than a price level; `order=3`/`delay=1` are antropy's own defaults, not swept; the entropy is
normalised by `log2(order)` (antropy gates this behind `normalize=True`, default off).

**Status: Gates A-F cleared. SHIP.** `svdent_60` is in `Category`, so any `df.ta.strategy()` sweep
picks it up.

Shipped: `pandas_ta/statistics/svdent_60.py`, one column `SVDENT_{length}` (default `SVDENT_60`),
range [0, 1]. Tests: `tests/test_svdent_60.py` (11). Numbers: `python docs/measure_svdent_60.py`
and `python docs/measure_svdent_60_scale.py`. Environment: pandas 2.3.3, numpy 1.26.4 (per
`CLAUDE.md`'s CI pins; see `python docs/measure_svdent_60_cpu.py` below for the CPU-variant run).
Measured 2026-12-01.

## Gate A — correctness (weakest kind: a hand fixture, no installed oracle)

Four independent checks, none of them a read of antropy's own source:

1. **Degenerate rank-1 fixture.** A 61-close window growing at a CONSTANT log return every bar
   makes every row of the embedding matrix the identical vector `[r, r, r]`, so the matrix is rank
   1: one nonzero singular value, `sbar = [1, 0, 0]`, `SVDENT = -1·log2(1) = 0.0` exactly (SVD's own
   rounding noise allowed to `1e-9`; see `test_gate_a_hand_fixture_rank_one_is_zero`).
2. **Equal-singular-value fixture.** A 58×3 matrix built from `numpy.linalg.qr` has orthonormal
   columns, so its three singular values are exactly equal; `sbar = [1/3, 1/3, 1/3]` and
   `SVDENT = log2(3)/log2(3) = 1.0` to `1e-12` (pure-math check, no module call;
   `test_gate_a_hand_fixture_equal_singular_values_is_one`).
3. **Independent numerical path on real windows.** The module's singular values come from
   `numpy.linalg.svd`; a second path computes them as `sqrt(eigenvalues(Y.T @ Y))` via
   `numpy.linalg.eigh` instead, run window-by-window with Python slicing (no `sliding_window_view`,
   no batching). On 5 bars of a 600-bar walk (one at the NaN/valid boundary, four interior) the two
   paths agree to `1e-9` (`test_gate_a_independent_svd_path_agrees`).
4. **Real module call near the ceiling.** Fixture 2 is pure arithmetic and does not call
   `svdent_60` (an arbitrary orthonormal 58x3 matrix is not a valid lag embedding of any 60-return
   window: a sliding embedding is Hankel-structured, only 60 numbers free, not 174). To exercise
   the module's own `sbar`/`log2_sbar`/`log2(ORDER)` lines near that same boundary,
   `test_module_reads_near_one_on_near_isotropic_returns` runs `svdent_60` on an iid walk (whose
   returns carry no lag structure, so the embedding is close to isotropic) and asserts both a
   floor (>95% of fired bars read above 0.95) and a ceiling (`max <= 1.0 + 1e-9`, so a dropped
   `/ log2(ORDER)` normalisation would be caught rather than only making the floor assertion more
   true).

## Gate B — causality

Future-perturbation sweep (`_reach`, cut points every 25 bars from 100 to 580 of a 600-bar walk):
the module itself moves 0 bars before the cut; a mutant that reads the result one bar ahead is
caught (moves >= 1 bar). `test_no_look_ahead_and_the_mutant_is_caught`.

## Gate C — reachability (synthetic; real-data counts are owner-only)

`python docs/measure_svdent_60.py`, iid GBM walk (sigma=0.02, seed 11, n=3000):

| | value |
|---|---|
| fired | 2,940 / 3,000 |
| distinct values | 2,940 (none repeated to float64 precision) |
| min | 0.979545 |
| median | 0.997288 |
| max | 0.999989 |

An iid walk's returns carry almost no lag structure, so the embedding is close to isotropic and
the column sits near its ceiling. To confirm the column actually moves toward 0 under real
structure (not just asymptotically, as the Gate A fixture shows), the same script also runs two
AR(1) log-return paths (`phi` = +-0.9, same sigma and seed):

| regime | min | median | max |
|---|---|---|---|
| iid walk | 0.979545 | 0.997288 | 0.999989 |
| AR(1) phi=+0.90 (trending) | 0.568288 | 0.746424 | 0.917365 |
| AR(1) phi=-0.90 (alternating) | 0.560168 | 0.764567 | 0.908739 |

Both signs of strong autocorrelation pull the column well below 0.6 at its lowest, confirming it
reads STRUCTURE (any lag-1 correlation, not a direction) rather than only distinguishing "random"
from "not". **Real-data fired/distinct/min/max counts are owner-only** (the data lives in the
private Backtesting repo); this receipt states only the synthetic numbers above.

## Gate D — scale-free

`python docs/measure_svdent_60_scale.py`, same walk (n=600, seed 0). `sbar` is an exact ratio of
singular values in exact arithmetic, and log returns are themselves bit-identical under a
power-of-two price rescale — but `numpy.linalg.svd` is an iterative algorithm whose rounding
depends on the matrix's own magnitude, so even x8/x64 is NOT bit-identical here, unlike this
fork's ratio-spelled columns:

| factor | n compared | bit-equal | max \|diff\| | NaN masks match |
|---|---|---|---|---|
| x8 | 540 | 168 | 7.772e-16 | yes |
| x64 | 540 | 164 | 7.772e-16 | yes |
| x10 | 540 | 175 | 6.661e-16 | yes |
| x3.7 | 540 | 199 | 7.772e-16 | yes |

All four factors land at the same ~1e-15 noise floor regardless of whether the factor is a power
of two, which is why the test (`test_scale_free`) and the docstring price the whole set as a
tolerance (`rtol=1e-9, atol=1e-12`) rather than splitting bit-identical vs tolerance factors the
way e.g. `ts_ac1_60` does.

## Rho against TS_AC1_60 and TS_PERMENT_20_3 (issue-requested; NOT Gate E)

`python docs/measure_svdent_60.py`, same iid walk (n=3000, seed 11), n=2,940 after dropping rows
where any of the three columns is NaN:

| comparator | rho |
|---|---|
| `TS_AC1_60` | 0.0653 |
| `TS_PERMENT_20_3` | 0.0748 |

Both near zero: on this walk `SVDENT_60` is not a restatement of either sibling statistics-category
column. This is a single-frame measurement on synthetic data, not Gate E (687 comparators, 89
frozen BIST frames, pooled and per-frame) and does not substitute for it.

## Gate E — attribution (run by the launcher, 2026-12-01)

Private harness (`gate_e_overlap.py`), run dir `is447-svdent_60-05b5e803`, 89 frozen BIST frames,
687 comparators (329 `compute_all` + 358 `ml_features` manifest), `pooled_bars` 398,849.

| column | max \|rho\| | against | n | perframe max median \|rho\| | against (perframe) | verdict |
|---|---|---|---|---|---|---|
| `SVDENT_60` | 0.0994 | `CKSP_Width_pct` (manifest) | 393,509 | 0.1110 | `natr` | SHIP |

Max pooled \|rho\| 0.0994 and max per-frame median \|rho\| 0.1110, both far under the 0.76 SHIP
line (`r3-perframe-0.90` bands, CLAUDE.md). Recorded: `docs/gate_e_ledger.csv` (`svdent_60:SVDENT_60`).
Nothing STRUCK or waived — the column ships as built, no revert.

## Gate F — this repo's test subset (both repos' whole suites run by the launcher)

Commands run, this session:

```
python -m pytest -q tests/test_svdent_60.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py \
    tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result (receipt session, after the Gate E ledger row was recorded): 1,834 passed, 7 skipped, 0
failed — `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` now passes with the
`svdent_60:SVDENT_60` row in place.

Prior session (before the ledger row existed): same command, 1 failed (the same test, expected —
Gate E owed), 1,826 passed, 7 skipped. Re-run then through `python docs/measure_svdent_60_cpu.py`,
which sets `NPY_DISABLE_CPU_FEATURES=AVX512F,AVX512_SKX,AVX2,FMA3` (this machine's own features,
intersected with the GitHub-runner-lacks set named in the porting rules, before numpy is imported)
— same result: 1 failed (the same, expected, ledger row), 1,826 passed, 7 skipped. No CPU-variant
difference observed for `svdent_60`'s own tests.

`Whole suites: run by issue-solver in clean worktrees (see the PR body)`.
