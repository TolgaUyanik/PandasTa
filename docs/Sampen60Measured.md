# Sample entropy of log returns — measured (`sampen_60`)

Richman and Moorman's sample entropy ("Physiological time-series analysis using approximate
entropy and sample entropy", American Journal of Physiology - Heart and Circulatory Physiology
278(6): H2039-H2049, 2000), as implemented in `sample_entropy` of the antropy library
(BSD-3-Clause) and `sampen` of the nolds library (MIT), issue #473: `-ln(A / B)` over 58
template pairs of length 2 and 3, drawn from a fixed 60-log-return window, tolerance
`r = 0.2 * sd(window, ddof=1)`.

**Status: Gates A-D cleared. Gate E: pending, run by issue-solver after this session.**

Shipped: `pandas_ta/statistics/sampen_60.py`, one column `SAMPEN_60`, dimensionless. Takes
`close` and `offset` (int, default 0) plus the `fillna` kwarg, same as the rest of the category;
no indicator-specific keyword (every parameter -- window length, `m`, `r`'s multiplier -- is
fixed by the issue). Tests: `tests/test_sampen_60.py` (15). Numbers: `python
docs/measure_sampen_60.py`. CPU-variant check: `python docs/measure_sampen_60_cpu.py`.
Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2 (measured via `python
docs/measure_sampen_60.py`). Measured 2026-12-04.

## Departures from the libraries (the issue's own choices)

| | antropy / nolds | `sampen_60` |
|---|---|---|
| input | the raw series (price or any signal) | LOG RETURNS over a FIXED 60-return window |
| `m` (template length) | library default 2 | 2 (fixed, not a keyword) |
| `r` (tolerance) | library default `0.2 * sd` | same -- the library default, fixed |
| match rule | distance strictly `<` r (both libraries) | same |
| `A = 0` or `B = 0` | antropy: `inf` if only A = 0 (B = 0 undefined); nolds: `inf`/`-inf` | NaN |

⚠ Neither antropy nor nolds is installed in this worktree and web access is unavailable, so Gate
A is checked against the issue's restated formula and the cited paper, not against a read of
either library's own source -- the weakest of the four Gate A kinds
(`docs/ImplementingAnIndicator.md`, step 4).

## Index set, precisely

A length-2 template at index `i` (0-based) needs returns `i, i+1`; a length-3 template at the
same `i` needs `i, i+1, i+2`. Over 60 returns, length-2 templates alone admit `i = 0 .. 58` (59 of
them), length-3 templates `i = 0 .. 57` (58 of them). The issue fixes both at the SAME index set,
`i = 0 .. 57` (58 templates each) -- the length-3 bound -- so the length-2 templates' own 59th
entry (`i = 58`, which has no length-3 partner at `i = 58`: that would need return index 60, which
does not exist in a 60-return window) is dropped. `T = WINDOW_LEN - M = 58` in the module.

Every matching length-3 pair is automatically a matching length-2 pair (the length-3 Chebyshev
distance is a max over a superset of coordinates, so it can only be `>=` the length-2 one), so
`A <= B` always: `SAMPEN_60` is bounded below by 0 and attains it (measured, see Gate A below); it
is not bounded above in general.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass -- a from-the-paper fixture, the **weakest of the four Gate A kinds** (no antropy/nolds read, no prototype) | two independent re-derivations, neither sharing code with `_sampen_rows`: (1) `tests/test_sampen_60.py::test_hand_built_periodic_window_is_zero` -- a 60-return alternating `0, 0.01` window whose 58 templates of each length collapse to exactly two shapes, so `A = B = 2 * C(29, 2) = 812` and `SAMPEN_60 = -ln(1) = 0` exactly, matched at `abs=1e-12`; (2) `test_oracle_matches_the_module_over_several_bars` -- a brute-force double loop over template pairs (no `sliding_window_view`, no `np.triu_indices`), matched bar-by-bar over 18 bars of a 250-bar frame at `abs=1e-9` |
| B Causality | pass | `tests/test_sampen_60.py::test_real_module_never_reads_the_future` (29-offset future-perturbation sweep, 0 leaks) and `test_mutant_is_caught` (an `exec`'d three-bars-ahead mutant of the real module source, caught at all 29 offsets -- see "Mutant depth" below) |
| C Reachability | pass (synthetic only; real data is the launcher's Gate E run) | 1,500-bar GBM walk (seed 1): 1,192 / 1,500 non-NaN (first 60 bars are the warm-up, the rest NaN on `A = 0` or `B = 0` windows), 102 distinct values, range [1.0296, 3.1781], median 2.2513 |
| D Scale-free | pass | ×8 / ×64 bit-identical with matching NaN masks; ×10 / ×3.7 max \|diff\| exactly 0.0 (both < the 1e-9 test tolerance); `test_column_is_not_constant` pins >1 distinct value |
| E Attribution | **pending** | the private-repo harness (`../Backtesting`) is run by the issue-solver launcher after this session, not here |
| F Suites | this repo only, this worktree | see below |

### Mutant depth

`SAMPEN_60`'s `A = 0` / `B = 0` → NaN rule fires on about a fifth of windows of iid gaussian
returns (not a bug -- see Gate C above), so the future-perturbation leak check, which can only see
a leak at ONE specific bar per offset (the bar whose value depends on exactly the first perturbed
bar), sometimes lands on a bar that reads NaN in both the clean and the mutant run, hiding a leak
that genuinely exists in the code. Measured directly: a mutant reading **one** bar ahead is caught
at 26 of 29 offsets, **two** bars ahead at 28 of 29, **three** bars ahead at all 29 -- so the
shipped test's mutant shifts by three bars. `test_real_module_never_reads_the_future` (0 of 29
leaks on the REAL module) is unaffected by this -- it has nothing to leak.

### Gate F

```
python -m pytest -q tests/test_sampen_60.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 2067 passed, 1 failed, 7 skipped. The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected per this
session's instructions: `sampen_60` is new to `Category["statistics"]` with no ledger row yet,
and `GATE_E_PENDING_OK` is not set in this local run (it is set on CI's PRs into `dev`), so the
"Gate E owed" condition fails here instead of skipping. Not a defect in this port.

```
python docs/measure_sampen_60_cpu.py
```
Sets `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (this machine has all four) before
numpy's first import, then runs `tests/test_sampen_60.py`: 15 passed, matching the default-CPU
run.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Correlation against `ENTLZ_20`, `TS_PERMENT_20_3` and `TS_KURT_60` (the issue's own ask)

Not Gate E -- a direct report the issue text requests. Spearman ρ of `SAMPEN_60` on one
1,500-bar synthetic GBM walk (seed 1), pooled over the 1,192 non-NaN bars:

| comparator | ρ |
|---|---|
| `ENTLZ_20` | −0.0273 |
| `TS_PERMENT_20_3` | −0.0049 |
| `TS_KURT_60` | 0.1793 |

None is close to redundant on this one synthetic frame. Nothing here is Gate E and nothing here
is evidence of predictive value -- existence, not evidence, per the issue.

## Qualitative check: regular vs. irregular

The issue's own expectation ("low = regular, high = irregular") on two 1,500-bar frames:

| frame | non-NaN | distinct | min | max | mean | median |
|---|---|---|---|---|---|---|
| GBM walk (irregular) | 1,192 / 1,500 | 102 | 1.0296 | 3.1781 | 2.2414 | 2.2513 |
| clean sine + small noise (regular) | 1,440 / 1,500 | 64 | 0.0351 | 0.3228 | 0.2121 | 0.2136 |
| tick-rounded GBM walk | 1,185 / 1,500 | 99 | 0.9555 | 3.2189 | 2.1698 | 2.1595 |

The regular (sine-shaped) frame reads about an order of magnitude lower than the irregular
(gaussian-noise) frame on this one synthetic pair, consistent with the issue's qualitative claim,
pinned in `tests/test_sampen_60.py::test_structured_series_reads_lower_than_noise`. Both frames
are synthetic; this is a sanity check on the formula's direction, not a general proof that the
column reads "regularity" in real price series.

A hand-built perfectly periodic fixture (60 returns alternating `0, 0.01`) reads exactly `0.0`
(`test_hand_built_periodic_window_is_zero`), and a hand-built flat fixture (`sd = 0`, so
`tol = 0` and no pair's distance -- always `>= 0` -- can be strictly below it) reads NaN on every
window, the issue's own example of the `A = 0` / `B = 0` rule.

## Cost

Per bar: an O(T²) pairwise-distance pass over `T = 58` templates per length (1,653 pair
comparisons per length, 3,306 total), vectorised over the pair axis by broadcasting. The module
batches bars in chunks of 200 for the distance step, bounding memory to O(chunk · N_PAIRS · m)
rather than O(all_bars · N_PAIRS · m) -- the same chunking `corrdim_100.py` uses for its own
O(n²) per-bar pass. Not independently profiled against a target budget here; `python
docs/measure_sampen_60.py` runs 3 × 1,500-bar frames plus 4 scale checks plus 2 hand-built
fixtures in about 2.35s on this machine, which is the only timing measured.

## To close

Gate E is owed: the launcher runs `gate_e_overlap.py` after this session and records the ledger
row, or a later receipt session reverts the column if that run strikes it. Gates A-D are
satisfied with the numbers recorded here.
