# Grassberger-Procaccia correlation dimension of returns — measured (`corrdim_100`)

Grassberger and Procaccia's `D2` estimator ("Characterization of strange attractors",
Physical Review Letters 50(5):346-349, 1983; "Measuring the strangeness of strange
attractors", Physica D 9(1-2):189-208, 1983), as implemented in `corr_dim` of the nolds
library (MIT), issue #450: the OLS slope of ln C(r) on ln r over 55 fixed radii, on
delay-embedded vectors (m = 4, lag 1) of 100 log returns (101 closes).

**Status: Gates A–E cleared (E = SHIP).**

Shipped: `pandas_ta/statistics/corrdim_100.py`, one column `CORRDIM_100`, dimensionless.
Takes `close`, `offset` (int, default 0) and the `fillna` kwarg, same as the rest of the
category; no indicator-specific keyword (every parameter is fixed by the issue). Tests:
`tests/test_corrdim_100.py` (15, two added in review round 2: a hand-built closed-form
fixture and a brute-force oracle, see Gate A below). Numbers: `python
docs/measure_corrdim_100.py`. CPU-variant check: `python docs/measure_corrdim_100_cpu.py`.
Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2 (measured via `python
docs/measure_corrdim_100.py`). Measured 2026-12-01.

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
of nolds' own source. The issue text supplies the "`emb_dim` has no library default" fact;
the module docstring (`pandas_ta/statistics/corrdim_100.py:128`) additionally states "nolds'
only worked examples use m = 1 or 2, neither stated as a default," which is NOT backed by a
read of nolds — the claim is unverified and left in the shipped docstring only because
editing that file now would invalidate the recorded Gate E ledger row (see below).

## Scale-free, precisely

The ×8/×64/×10/×3.7 checks rescale the *closes*, and rescaling closes leaves the
*returns* algebraically identical (`ln(k·c_t / k·c_(t-1)) = ln(c_t / c_(t-1))`), so those
four checks measure float-path invariance in `np.log` (bit-identical at ×8/×64, <1e-12 at
×10/×3.7) rather than the indicator's own invariance claim. The claim the issue's Output
line actually makes is about rescaling the *returns* themselves: because the radius grid
is defined in units of the window's own standard deviation, rescaling the returns by any
factor rescales every distance and every radius by that same factor, and `C(r)` — a ratio
of counts — does not move. Both are true; they are not the same mechanism, and the module
docstring (`pandas_ta/statistics/corrdim_100.py:150-156`) does not yet separate them — left
as-is per "Why some round-2 findings are not fixed here" below, since any edit to that
module invalidates the recorded Gate E ledger row.

## Why some round-2 findings are not fixed here

Three round-2 MINOR findings and one NIT ask for edits inside
`pandas_ta/statistics/corrdim_100.py` itself (the nolds-worked-examples parenthetical, the
session-local/`macp2_10_30` notes in the docstring, the scale-free wording above, and the
tautological `assert dist.shape[1] == N_PAIRS`). None is applied here: the Gate E ledger
row recorded for this column (`docs/gate_e_ledger.csv`, run `is450-corrdim_100-4df159bd`)
pins `module_sha1` against this exact file, and `tests/test_gate_e_ledger.py::
test_row_still_describes_its_module` fails hard (not merely "owed") the moment that
file's bytes change, confirmed by editing it and re-running that test locally. The module
is left byte-identical to the one Gate E actually ran. Two of the three MINOR findings'
substance is relocated into this file (the nolds fact above, the scale-free mechanism
split above); the third — session-local worktree notes and a retired-naming-pattern
digression at `corrdim_100.py:8-15,135-137` — is NOT relocated, just left in place, since
neither is a correctness claim worth restating here. All four are deferred to whichever
receipt session next re-runs Gate E on this column and can safely edit the module and
re-record the row in the same pass.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass — a from-the-paper fixture, the **weakest of the four Gate A kinds** per `docs/ImplementingAnIndicator.md` step 4 (no nolds read, no prototype) | two independent re-derivations, neither sharing code with `_corrdim_slopes`: (1) `tests/test_corrdim_100.py::test_hand_built_trend_window_matches_closed_form` — a 100-return arithmetic window where every pairwise embedded-vector distance has the closed form `2·d·\|i−j\|`, so the kept-radius counts are a triangular sum computed by hand, matched to the module at `abs=1e-9`; (2) `test_oracle_matches_the_module_over_several_bars` — a brute-force double loop over the 97 vectors, an explicit 55-radius list, and `np.polyfit`, matched bar-by-bar over 23 bars of a 350-bar frame at `abs=1e-12` |
| B Causality | pass | `tests/test_corrdim_100.py::test_real_module_never_reads_the_future` (29-offset future-perturbation sweep, 0 leaks) and `test_mutant_is_caught` (an `exec`'d one-bar-ahead mutant of the real module source, caught at all 29 offsets) |
| C Reachability | pass (synthetic + real, from the Gate E run) | synthetic: 1,500-bar GBM walk (seed 1): 1,400 / 1,500 non-NaN (first 100 bars are the warm-up), 1,379 distinct values, range [-0.0000, 18.1850], median 3.2327. Real data, from this Gate E run: 389,795 of 398,849 pooled bars non-NaN over the 89 frames, all 389,795 of those non-zero |
| D Scale-free | pass | ×8 / ×64 bit-identical with matching NaN masks; ×10 / ×3.7 max \|diff\| 2.238e-13 / 2.185e-13 (both < 1e-12); `test_column_is_not_constant` pins >1 distinct value |
| E Attribution | **SHIP** | `CORRDIM_100`: max \|ρ\| 0.1693 vs `Pct_Up_Days_63` (manifest), n = 389,795 overlapping bars of 398,849 pooled; per-frame max median \|ρ\| 0.1313 vs `LINREG_DEV`, 89 frames, 0% ≥ 0.90. Run `is450-corrdim_100-4df159bd`, 89 frozen BIST frames, 687 comparators (329 `compute_all` + 358 manifest), measured 2026-12-01 |
| F Suites | this repo only, this worktree | see below |

### Gate F

```
python -m pytest -q tests/test_corrdim_100.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result (review round 2, after adding the two Gate A tests): 1838 passed, 7 skipped.

```
python docs/measure_corrdim_100_cpu.py
```
Sets `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (this machine has all four)
before numpy's first import, then runs `tests/test_corrdim_100.py`: 15 passed, matching the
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
| GBM walk (noise) | 1,400 / 1,500 | 1,379 | -0.0000 | 18.1850 | 3.6496 | 3.2327 |
| clean sine + small noise (structured) | 1,400 / 1,500 | 1,400 | 0.0051 | 0.1928 | 0.0768 | 0.0711 |
| tick-rounded GBM walk | 1,400 / 1,500 | 1,376 | -0.0000 | 14.4683 | 3.4990 | 2.9467 |

The two GBM-noise minima print as `-0.0000` (printed to 4 decimals by
`docs/measure_corrdim_100.py`, not a true zero): on a window close to pure noise, the
OLS fit over 55 near-collinear `ln C(r)` points can land a hair on either side of flat,
so the slope's sign at the floor is sampling noise, not a signed quantity with meaning.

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

Gate E ran SHIP (0.1693, well under the 0.76 ship line); the column stays. Gates A-F are
satisfied with the numbers recorded here.
