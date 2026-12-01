# Grassberger-Procaccia correlation dimension of returns — measured (`corrdim_100`)

Grassberger and Procaccia's `D2` estimator ("Characterization of strange attractors",
Physical Review Letters 50(5):346-349, 1983; "Measuring the strangeness of strange
attractors", Physica D 9(1-2):189-208, 1983), as implemented in `corr_dim` of the nolds
library (MIT), issue #450: the OLS slope of ln C(r) on ln r over 55 fixed radii, on
delay-embedded vectors (m = 4, lag 1) of 100 log returns (101 closes).

**Status: Gates A, B, D cleared on this port; Gate C synthetic only (real-data counts
owed); Gate E PENDING, run by issue-solver after this session.**

Shipped: `pandas_ta/statistics/corrdim_100.py`, one column `CORRDIM_100`, dimensionless.
Tests: `tests/test_corrdim_100.py` (13). Numbers: `python docs/measure_corrdim_100.py`.
CPU-variant check: `python docs/measure_corrdim_100_cpu.py`. Environment: pandas 2.3.3,
numpy 1.26.4, Python 3.11.2 (measured via `python docs/measure_corrdim_100.py`).
Measured 2026-12-01.

## Departures from the library (the issue's own choices)

| | nolds `corr_dim` | `corrdim_100` |
|---|---|---|
| `emb_dim` | no library default | 4 (the issue's choice; noise fills 4-D) |
| line fit | RANSAC (random sampling) | OLS — RANSAC is non-deterministic |
| lag | configurable | 1 (fixed) |
| radius grid | `logarithmic_r(0.1·sd, 0.5·sd, 1.03)` | same — the library default |
| window | configurable | 100 returns (101 closes), fixed |

⚠ nolds is NOT installed in this worktree and web access is unavailable, so Gate A is
checked against the issue's restated formula and the two cited papers, not against a read
of nolds' own source.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (formula read from the issue body, not from any prototype — none exists for this issue) | module computes exactly: `C(r_k) = 2·(ordered-pair count ≤ r_k) / (n·(n-1))` with `n = 97`, `r_k = 0.1·sd·1.03^k` for `k = 0..54` (55 values, `floor(ln5/ln1.03) = 54`), slope = OLS of `ln C(r_k)` on `ln r_k` over the radii with `C(r_k) > 0`, NaN if fewer than 2 survive |
| B Causality | pass | `tests/test_corrdim_100.py::test_real_module_never_reads_the_future` (29-offset future-perturbation sweep, 0 leaks) and `test_mutant_is_caught` (an `exec`'d one-bar-ahead mutant of the real module source, caught at all 29 offsets) |
| C Reachability | synthetic only | 1,500-bar GBM walk (seed 1): 1,400 / 1,500 non-NaN (first 100 bars are the warm-up), 1,379 distinct values, range [≈0, 18.1850], median 3.2327. **Real-data counts owed.** |
| D Scale-free | pass | ×8 / ×64 bit-identical with matching NaN masks; ×10 / ×3.7 max \|diff\| 2.238e-13 / 2.185e-13 (both < 1e-12); `test_column_is_not_constant` pins >1 distinct value |
| E Attribution | **PENDING, run by issue-solver after this session** | `../Backtesting/scripts/analysis/gate_e_overlap.py` against the engine's `compute_all` ∪ `ml_features` manifest, the 89 frozen BIST frames |
| F Suites | this repo only, this worktree | see below |

### Gate F

```
python -m pytest -q tests/test_corrdim_100.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 1 failed, 1828 passed, 7 skipped. The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` — expected
and documented: `corrdim_100` has no ledger row until the launcher's Gate E run and a
receipt session records it (`GATE_E_PENDING_OK` is not set in this local run, so it fails
rather than skips; CI toward `dev` sets it and this becomes a skip, "Gate E owed").

```
python docs/measure_corrdim_100_cpu.py
```
Sets `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (this machine has all four)
before numpy's first import, then runs `tests/test_corrdim_100.py`: 13 passed, matching the
default-CPU run.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Correlation against `TS_KURT_60` and `TS_PERMENT_20_3` (the issue's own ask)

Not Gate E — a direct report the issue text requests. Spearman ρ of `CORRDIM_100` on one
1,500-bar synthetic GBM walk (seed 1), pooled over the 1,400 non-NaN bars:

| comparator | ρ |
|---|---|
| `TS_KURT_60` | 0.2489 |
| `TS_PERMENT_20_3` | −0.1011 |

Neither is close to redundant on this one synthetic frame. Nothing here is Gate E and
nothing here is evidence of predictive value — existence, not evidence, per the issue.

## Qualitative check: noise vs. structure

The issue's own expectation ("near m = 4 for noise that fills the space, lower for
structured series") on three 1,500-bar frames:

| frame | non-NaN | distinct | min | max | mean | median |
|---|---|---|---|---|---|---|
| GBM walk (noise) | 1,400 / 1,500 | 1,379 | ≈0 | 18.1850 | 3.6496 | 3.2327 |
| clean sine + small noise (structured) | 1,400 / 1,500 | 1,400 | 0.0051 | 0.1928 | 0.0768 | 0.0711 |
| tick-rounded GBM walk | 1,400 / 1,500 | 1,376 | ≈0 | 14.4683 | 3.4990 | 2.9467 |

The structured frame reads about two orders of magnitude lower than the noise frame on
this one synthetic pair, consistent with the issue's qualitative claim, pinned in
`tests/test_corrdim_100.py::test_structured_series_reads_lower_than_noise`. Both frames
are synthetic; this is a sanity check on the formula's direction, not a general proof that
the column tracks "structure" in real price series.

## Cost

Per bar: an O(n² · m) pairwise-distance pass over `n = 97` delay-embedded vectors
(≈38,000 flops, 4,656 pairs), then one sort and one `np.searchsorted` of the 55 radii
against the sorted pair distances. The module batches bars in chunks of 200 for the
distance step, bounding memory to O(chunk · pairs · m) rather than O(all_bars · pairs · m).
Not independently profiled against a target budget here; `python
docs/measure_corrdim_100.py` runs 3 × 1,500-bar frames plus 4 scale checks in about 3.3s on
this machine, which is the only timing measured.

## To close

1. Launcher runs Gate E (`gate_e_overlap.py`); a receipt session records the ledger row and
   fills in the real max |ρ|, its comparator, and the sample size, replacing the PENDING
   line above with SHIP / DISCLOSE / DISCLOSE_GAP / STRUCK per CLAUDE.md's bands.
2. On SHIP/DISCLOSE: fill Gate C from real frames (a measured revert needs this only if the
   owner later asks for a stronger receipt; the issue's "measured and reverted" path does
   not require it).
3. On STRUCK: remove the module, its wiring (`Category`, `pandas_ta/statistics/__init__.py`,
   core.py accessor) and its tests; keep this file as the receipt. That closes issue #450
   exactly as well as shipping.
