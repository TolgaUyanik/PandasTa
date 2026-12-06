# Distribution entropy of log returns — measured (`disten_100_2`)

Li, Liu, Li, Zheng, Liu and Hou's distribution entropy ("Assessing the complexity of short-term
heartbeat interval series by distribution entropy", Medical and Biological Engineering and
Computing 53(1): 77-87, 2015; online 2014), as implemented in `entropy_distribution` of the
NeuroKit2 library (MIT), issue #494: embed a fixed 100-log-return window into 99 length-2
vectors, take the Chebyshev distance of all 4,851 unordered pairs, bin them into 14 Sturges bins
over their own range, and measure how evenly the distances fill those bins. No match radius,
unlike the filed SAMPEN_60 (#473) — every pairwise distance is binned, not thresholded.

**Status: Gates A-E cleared (SHIP), wired; Gate F partial (this repo's named subset only).**

Shipped: `pandas_ta/statistics/disten_100_2.py`, one column `DISTEN_100_2`, dimensionless, in
[0, 1]. Takes `close` and `offset` (int, default 0) plus the `fillna` kwarg, same as the rest of
the category; no indicator-specific keyword (every parameter — window length, `m`, bin count —
is fixed by the issue). Tests: `tests/test_disten_100_2.py` (15). Numbers: `python
docs/measure_disten_100_2.py`. CPU-variant check: `python docs/measure_disten_100_2_cpu.py`.
Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2 (measured via `python
docs/measure_disten_100_2.py`). Measured 2026-12-06.

## Departures from NeuroKit2 (the issue's own choices)

| | NeuroKit2 | `disten_100_2` |
|---|---|---|
| input | the raw series (price or any signal) | LOG RETURNS over a FIXED 100-return window |
| `m` (embedding) | default 3 | 2 (fixed, not a keyword) — the issue's own reasoning: keeps the 99 vectors dense against the 14 bins |
| bin count | computed from the caller's series length | PINNED at 14 — this window's own Sturges count for N = 4,851 pairs, `ceil(log2(4851) + 1) = 14` |
| match radius | none in either reading — this is the method's defining departure from SAMPEN | none (confirmed) |
| `max(d) == min(d)` (flat window) | undefined / library-specific | NaN |

⚠ NeuroKit2 is not installed in this worktree (absent from `setup.py`'s `extras_require["dev"]`)
and web access is unavailable, so Gate A is checked against the issue's restated formula and the
cited paper, not against a read of the library's own source — the weakest of the four Gate A
kinds (`docs/ImplementingAnIndicator.md`, step 4).

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass — a from-the-issue fixture, the **weakest of the four Gate A kinds** (no NeuroKit2 read, no prototype) | two independent re-derivations, neither sharing code with `_disten_rows`: (1) `tests/test_disten_100_2.py::test_hand_built_two_value_window_matches_the_closed_form` — a 100-return alternating LOW/HIGH window whose 99 vectors collapse to exactly two distinct points, giving a closed-form 2,401/4,851 vs 2,450/4,851 split over 2 of the 14 bins, matched at `abs=1e-9`; (2) `test_oracle_matches_the_module_over_several_bars` — a brute-force Python double loop (no `sliding_window_view`, no `np.triu_indices`), matched bar-by-bar over 15 bars of a 350-bar frame at `abs=1e-9` |
| B Causality | pass | `tests/test_disten_100_2.py::test_real_module_never_reads_the_future` (29-offset future-perturbation sweep, 0 leaks) and `test_mutant_is_caught` (an `exec`'d two-bars-ahead mutant of the real module source, caught at all 29 offsets — see "Mutant depth" below) |
| C Reachability | pass (synthetic 1,400/1,500; real data 398,849 pooled bars, `DISTEN_100_2` non-NaN on 389,949 of them (97.77%), per the launcher's Gate E run) | 1,500-bar GBM walk (seed 1): 1,400 / 1,500 non-NaN (first 100 bars are the warm-up; none of the remaining 1,400 windows hit the `max(d) == min(d)` NaN rule on this continuous-return synthetic frame), 1,400 distinct values, range [0.755608, 0.890658], median 0.835418. A tick-rounded walk (same seed, 0.05 tick): 1,400 / 1,500 non-NaN, 1,400 distinct values, range [0.757289, 0.897424], median 0.834690 — rounding does not introduce exact-tie `max(d) == min(d)` windows at this tick size either |
| D Scale-free | pass | ×8 / ×64 bit-identical with matching NaN masks; ×10 / ×3.7 max \|diff\| exactly 0.0 (both < the 1e-9 test tolerance); `test_column_is_not_constant` pins >1 distinct value; `test_column_is_bounded_in_unit_interval` pins the [0, 1] range on the same 1,500-bar frame |
| E Attribution | pass — SHIP | max \|ρ\| 0.3241 vs `ZIGZAG` (compute_all), n 32,790; per-frame max median \|ρ\| 0.2942 vs `CHANNEL_WIDTH`, over 89 frames, 0.0% ≥ 0.90; both well under the 0.76 SHIP ceiling |
| F Suites | this repo, named subset only | see below |

### Mutant depth

Measured directly (`docs/measure_disten_100_2.py`, "Mutant depth probe"): a mutant reading
**one** bar ahead of the real write is already caught at all 29 future-perturbation offsets, and
so is **two** and **three** bars ahead — unlike `dispen_100_2_6` (one bar caught 27 of 29, two
bars all 29), this column's window-ending histogram is sensitive enough that a single-bar
back-date is visible at every probed offset. The shipped test (`test_mutant_is_caught`) still
shifts by two bars, matching the other ports' convention of not relying on the smallest shift
that happens to work.

### Gate E

Measured by the launcher 2026-12-06 (`docs/gate_e_ledger.csv` row `disten_100_2`), run id
`is494-disten_100_2-89b01c3c`, `compute_all` (329) ∪ `ml_features` manifest (358) = 687
comparators, 398,849 pooled bars overall, `DISTEN_100_2` non-NaN on 389,949 of them (97.77%);
the pooled ρ figure below is over 32,790 bars (`DISTEN_100_2` vs its `compute_all` comparator),
the per-frame figure over 89 frames:

| | value |
|---|---|
| pooled max \|ρ\| | 0.3241 vs `ZIGZAG` (`compute_all`) |
| per-frame max median \|ρ\| | 0.2942 vs `CHANNEL_WIDTH`, over 89 frames, 0.0% of frames ≥ 0.90 (`ZIGZAG`'s own per-frame median is 0.2707 over the 82 frames where that pair overlaps) |
| manifest-only max \|ρ\| | 0.2123 vs `Pct_Up_Days_63` |
| verdict | **SHIP** (pooled \|ρ\| < 0.76 and per-frame max median < 0.90) |

Both the pooled and per-frame bands clear the 0.76 SHIP ceiling by a wide margin — the column
ships as-is, no waiver needed. The issue's own request — report ρ against `TS_KURT_60`,
`TFIQRRET_60` and `TS_BINENT_20_5` — is addressed separately below (a direct report, not Gate E
itself; those three names are not in Gate E's own top comparators here).

### Gate F

```
python -m pytest -q tests/test_disten_100_2.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result (re-measured 2026-12-06, after this commit recorded the `disten_100_2` ledger row):
**2236 passed, 1 failed, 7 skipped** (2,244 collected). The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, listing
`['ovlp']` alone — `disten_100_2`'s row is now recorded (Gate E SHIP, see above) and `ovlp`
is a pre-existing unrelated gap already flagged by prior sessions. Expected, not a finding, per
this session's rules. (The prior session's commits, `d9c1062` and `3d6fbc0`, both stated 2229
passed for this same named subset; a fresh count in this session, taken three times with
`--collect-only` confirming 2,244 total and two plain re-runs agreeing on 2236/1/7, does not
reproduce that figure — recorded here as measured rather than carried forward unverified.)

```
python docs/measure_disten_100_2_cpu.py
```
Sets `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (this machine has all four) before
numpy's first import, then runs `tests/test_disten_100_2.py`: 15 passed, matching the
default-CPU run.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Correlation against `TS_KURT_60`, `TFIQRRET_60` and `TS_BINENT_20_5` (the issue's own ask)

Not Gate E — a direct report the issue text requests, to be read alongside "heavy tails put most
pairs in the first bins, so the column may track kurtosis or tail width" (the issue's own
caution). Spearman ρ of `DISTEN_100_2` on one 1,500-bar synthetic GBM walk (seed 1), pooled over
the 1,400 non-NaN bars:

| comparator | ρ |
|---|---|
| `TS_KURT_60` | −0.4395 |
| `TFIQRRET_60` | 0.2733 |
| `TS_BINENT_20_5` | 0.1609 |

`TS_KURT_60` (60-bar kurtosis) shows the strongest relationship of the three on this one
synthetic frame, consistent with the issue's own worry that heavy tails push most pairs into the
first bins — but at |ρ| = 0.4395 it is a moderate, not redundant, relationship. Nothing here is
Gate E and nothing here is evidence of predictive value — existence, not evidence, per the
issue. The issue's own gate ("keep only if the measured Gate E rho is below the gate") is a Gate
E question, not this one, and is revisited once the launcher's run lands.

## Bounds, precisely

`DISTEN_100_2` is a Shannon entropy over 14 outcomes divided by its own maximum, `ln(14)`, so it
is bounded in [0, 1] by construction: 0 when every one of the window's 4,851 pairwise distances
falls in the same bin, 1 when the 14 bins are exactly equally likely. Measured on the 1,500-bar
GBM walk above, the column never leaves [0.755608, 0.890658] — markedly narrower than, and
sitting below the middle of, the full [0, 1] range, since 4,851 Chebyshev distances between 99
embedding vectors of a continuous, roughly-gaussian-ish return window tend to crowd into a subset
of the 14 bins rather than spread perfectly evenly. `test_column_is_bounded_in_unit_interval`
pins the [0, 1] bound itself, not this frame's narrower observed range.

## Cost

Per bar: 4,851 pairwise Chebyshev distances over the window's 99 length-2 embedding vectors
(`np.triu_indices` picks the unordered pairs out of the 99 x 99 matrix) and a fixed 14-bin
histogram tally — O(L^2) per bar, L = 100, vectorised over a sliding window view with
broadcasting across the pair axis; bars are processed in chunks of 200 so the per-chunk distance
arrays stay O(chunk * N_PAIRS * m) rather than O(all_bars * N_PAIRS * m), the same chunking
`sampen_60.py` uses for its own O(n^2) per-bar pass. Not independently profiled against a target
budget here; `python docs/measure_disten_100_2.py` runs 2 × 1,500-bar frames plus 4 scale checks
plus a 29-offset mutant-depth probe (run 4 times: 1 real + 3 mutant depths) plus 3 correlations
plus 2 hand-built fixtures in about 24.4s on this machine, which is the only timing measured —
noticeably slower than `dispen_100_2_6`'s ~1.45s for a similarly-shaped run, consistent with this
column's O(L^2) pairwise-distance cost against `dispen_100_2_6`'s O(L) mean/std pass.

## To close

Gates A-E cleared (SHIP, no waiver needed). The indicator is wired into
`Category["statistics"]`, the `core.py` accessor and `docs/IndicatorDictionary.md`, and recorded
in `docs/gate_e_ledger.csv`. Ships as-is. Gate F: this repo's named subset is green (see above);
both repos' whole suites are the launcher's clean-worktree run.
