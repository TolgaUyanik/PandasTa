# Heavy-Volume Balance — measured (`hvbal`)

PandasTa issue #469. Source: William J. O'Neil, *How to Make Money in Stocks: A Winning System in
Good Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 2, "Big Volume Clues Are Valuable": it is
constructive when the number of weeks closing up on above-average weekly volume outnumbers the
number of weeks closing down on above-average volume while the stock is in its base. O'Neil states
it on weekly bars with no averaging length. The daily version, the 50-bar average volume, the
25-bar count window and the division by 25 are the issue writer's choices. The issue's own words:
"Nothing here tests predictive value. Existence, not evidence."

**Status: Gates A–F measured. SHIP. Ledger row recorded.**
`hvbal` is wired into `Category["volume"]`.

Shipped: `pandas_ta/volume/hvbal.py`, one column `HVBAL_{length}_{adv}` (default `HVBAL_25_50`).
Tests: `tests/test_hvbal.py` (16). Numbers: `python docs/measure_hvbal.py` and
`python docs/measure_hvbal_cpu.py`. Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4.
Measured 2026-12-04.

## Gate A — the formula, read literally from the issue's own "What" line

    heavy_t  = volume_t > mean(volume_(t-50) .. volume_(t-1))
    HVBAL_t  = (sum(heavy_i and close_i > close_(i-1))
                - sum(heavy_i and close_i < close_(i-1))) / 25
               over i in t-24..t

`length=25` and `adv=50` are the issue's own stated parameters, shipped as keyword arguments with
those defaults rather than hard constants (this fork's convention for a fixed-suffix port, e.g.
`rd_obv_dev5`, `osap_retskew_21`). The average volume excludes bar `t` itself
(`volume.shift(1).rolling(adv).mean()`), the comparison is strict (`>`), and an unchanged close
counts as neither up nor down — all three read directly from the issue body, not inferred.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass | An independent per-bar Python loop built straight from the issue's formula (plain NumPy, never the module's own vectorised code) matches the shipped column on 626 of 626 compared bars of a 700-bar synthetic close/volume walk, max\|diff\| = 0.0 (`python docs/measure_hvbal.py`). A hand-computed 8-bar window with `length=4, adv=3` checked by hand in `tests/test_hvbal.py::test_hand_computed_window` matches to `abs=1e-12`. Two further unit tests pin the literal reading: an always-flat close (every `diff` is exactly 0) produces `HVBAL == 0.0` on every fired bar regardless of volume (`test_strict_comparison_and_unchanged_close_counts_for_nothing`), and constant volume (never strictly above its own trailing mean) produces `HVBAL == 0.0` on every fired bar regardless of close direction (`test_equal_to_average_is_not_heavy`) — pinning that the comparison is strict, not `>=`. |
| B Causality | pass | 14-cut future-perturbation sweep (bars from each cut onward rewritten to an unrelated close/volume walk, volume additionally rescaled x50): real module leaks at 0 of 14 cuts. A mutant (`inspect.getsource`, the final result shifted one bar toward the future with `.shift(-1)`, `exec`'d in memory) is live and leaks at 10 of 14 (`python docs/measure_hvbal.py`'s causality_sweep; `tests/test_hvbal.py::test_real_module_never_reads_the_future` / `::test_mutant_is_caught`). |
| C Reachability | pass | Synthetic: 900-bar close/volume walk (seeds 0/1): 826 of 900 finite bars (74-bar warm-up = `adv + length - 1` = `50 + 25 - 1`, matching the issue's own worked number — bar index 74, the 75th bar), 20 distinct values, range [-0.400000, 0.360000]. First non-NaN bar index measured at exactly 74. Ten independent 900-bar seed pairs: 826 non-NaN of 900 on every seed, 15–20 distinct values each. `tests/test_hvbal.py::test_first_valid_bar_is_index_74` pins the 74-bar warm-up directly; `test_nan_volume_propagates_through_the_rolling_sum` pins that a single NaN volume inside the window reaches forward into later bars' output. Real data (launcher's Gate E run, 89 frames, 398,849 pooled bars): 392,263 non-NaN, 344,271 non-zero — `non_nan`/`non_zero` in `overlap_max.csv`. |
| D Scale-free | pass | In REAL arithmetic both halves are exactly invariant to any positive rescale: the up/down read is only the SIGN of `close.diff()` (unaffected by any positive `k`), and the heavy test `volume_t > mean(volume window)` has `mean(k·x) = k·mean(x)` by linearity, so the comparison's truth value is unchanged for any positive `k`. In FLOATING POINT this is guaranteed bit-exact only for a power-of-two `k` (an exponent shift, no mantissa rounding); for an arbitrary `k` the 50-term sum behind the mean is not bit-associative with scaling the sum, so a `volume_t` within roughly one ULP of its own trailing mean could in principle flip under a non-power-of-two rescale — the same rounding risk `rd_obv_dev5.py` documents for its own SMA-linearity claim. Measured (`python docs/measure_hvbal.py`'s scale_tolerance): price-only and volume-only rescale (x8/x64/x10/x3.7) both bit-identical on all 826 fired bars at every tested factor, max\|diff\| = 0.0 — including x10/x3.7, which is NOT a mathematical guarantee, only this test data's outcome (no `volume_t` landed near enough to its own 50-bar mean to flip). `tests/test_hvbal.py` only asserts bit-identity at x8/x64 (power of two, exact by construction) and tolerance (`rtol=1e-9`) at x10/x3.7, matching house convention — it does not claim or rely on exact bit-identity at non-power-of-two factors. `0 < 826 < 900` fires, 20 distinct values (non-constant). The near-tie is not merely theoretical: `python docs/measure_hvbal.py`'s `near_tie_probe()`, a deliberately crafted flat 50-bar volume window with `volume_t` one ULP above its own mean, flips from heavy to not-heavy under k=7.1, 1000.3 and 0.37 (on this machine; the exact flipping set is a CPU/numpy-kernel sum-order artifact, not pinned) and stays heavy under k=3.7, 10.0, 1.3, 2.5, 9.9, 1.1, 5.5. `tests/test_hvbal.py::test_near_tie_volume_rescale_is_not_bit_exact_by_guarantee` pins the one thing that must hold regardless of which factors flip: a volume-only rescale can move a day's contribution only between `{+1, 0}` or `{-1, 0}`, never directly between `+1` and `-1` (direction comes solely from `close`). Re-run clean with `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (`docs/measure_hvbal_cpu.py`): same 16/16 tests pass — no exact bit-count or digit beyond a stated tolerance is pinned, so CPU-variant kernels on a GitHub runner cannot break this suite. |
| E Attribution | **SHIP** | Launcher's `gate_e_overlap.py` run (`is469-hvbal-ee3abdfd`, measured 2026-12-04), 89 frozen ALTPORT-1 BIST frames, 687 comparators (329 `compute_all` + 358 `ml_features` manifest), pooled n = 392,253–392,263 bars. `HVBAL_25_50` max \|ρ\| = 0.7044423375994548 against `OBV_Slope_norm` (manifest set); per-frame max median \|ρ\| = 0.7017877568645429, also against `OBV_Slope_norm`, 0 of 89 frames ≥ 0.90. Both pooled and per-frame-median are below the 0.76 SHIP line — verdict `SHIP`. Ledger row recorded: `python docs/gate_e_ledger.py record <run dir> --measured 2026-12-04`. |
| F Suites | this repo only (per the porting rules, the launcher runs both whole suites) | See "Suite run" below. Whole suites: run by issue-solver in clean worktrees (see the PR body). |

The issue also asks to "report rho against `VSUMD_20`, `G191_040_26` and `RD_OBV_DEV5_5_20`" —
none of the three is in the 687-column `compute_all` ∪ `ml_features` set the launcher's harness
ran against (that set has been frozen at 329 + 358 since 2026-10-23, while this fork has kept
adding columns), so the launcher's run could not report them. Measured here instead, as the
Shockvr pattern (`docs/ShockvrMeasured.md`) does, on **synthetic** data only, as a sanity figure,
not a substitute for the real Gate E run above:

- 900-bar synthetic close/volume walk (seeds 0/1, same frame as the Gate C reachability run
  above), 826 bars where `HVBAL_25_50` is defined (`python docs/measure_hvbal.py`'s
  `named_comparator_rho`, measured 2026-12-04):

  | comparator | n co-defined | Spearman rho |
  |---|---|---|
  | `VSUMD_20` | 826 | -0.012701582570673848 |
  | `G191_040_26` | 826 | 0.7441525194677896 |
  | `RD_OBV_DEV5_5_20` | 826 | 0.22574046989911306 |

  Each comparator shares at most one primitive with `HVBAL_25_50`, not both: `VSUMD_20` splits
  volume by the sign of volume's own day-over-day change (`volume.diff()`) — no price term, no
  heavy-volume threshold at all. `G191_040_26` splits volume by the sign of close's day-over-day
  change (`close.diff()`) — the same close-direction bucketing `HVBAL_25_50` uses, but no
  heavy-volume threshold. `HVBAL_25_50` is the only one of the three that combines a heavy-volume
  (above-trailing-50-bar-average) threshold with a close-direction split. `G191_040_26`'s higher
  rho on this synthetic walk plausibly comes from sharing that close-direction bucketing with
  `HVBAL_25_50`, not from sharing "the same two primitives." None of these three numbers decides
  SHIP/DISCLOSE/STRUCK — only the real-data run against the 687-comparator set does, and that run
  already verdicts `SHIP` above.

## Not measured

- The three issue-named comparators (`VSUMD_20`, `G191_040_26`, `RD_OBV_DEV5_5_20`) against
  `HVBAL_25_50` on **real** BIST data — they are outside the launcher's 687-comparator set, so no
  real-data run against them exists; only the synthetic figures above do.
- Any correlation involving `HVBAL_25_50` on a universe other than the 89 frozen ALTPORT-1 BIST
  frames, or against a comparator set other than the frozen 687.

## Wiring

`hvbal` added to `Category["volume"]` (sorted, one line). Accessor `df.ta.hvbal(length=None,
adv=None, offset=None)` forwards `close` and `volume` under their own names — pinned by
`tests/test_hvbal.py::test_accessor_forwards_volume_under_its_own_name`, the `supertrend` failure
mode a plain `hasattr` check cannot see. `docs/IndicatorDictionary.md` regenerated: `hvbal` row
added (`C/V`, `length=None, adv=None`, `HVBAL_25_50 SF`, warm-up 74), diff is additive only (2
inserted lines, 0 deletions — `git diff --numstat docs/IndicatorDictionary.md`). No
count anywhere needed a bump (#331): README's "400+" headline, `docs/MLCompanionContract.md` and
`tests/test_altport2_ports.py`'s `test_category_lists_are_sorted_unique_and_complete` all read the
package directly, not a retyped number.

## Suite run

Round 1 (initial port, before the brutally-honest-review fix below): `python -m pytest -q
tests/test_hvbal.py tests/test_readme_counts.py tests/test_altport2_ports.py
tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py
tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py` — 2,034 passed, 7
skipped, 1 failed, measured 2026-12-04.

## Review round 1 — MAJOR finding, fixed

A `/brutally-honest-review --auto` pass caught one MAJOR: the module docstring's and this receipt's
Gate D section claimed the heavy-volume comparison (`volume_t > mean(window)`) is "bit-identical for
ANY positive k, not merely a power of two" and called this "stronger than the house pattern"
(`rd_obv_dev5` / `vsumd`, which only claim power-of-two bit-identity). That overclaimed: the claim is
exact in REAL arithmetic, but the 50-term sum behind the mean is not bit-associative with scaling the
sum in FLOATING POINT, so a `volume_t` within about one ULP of its own trailing mean can flip the
strict comparison under a non-power-of-two rescale — the same rounding risk `rd_obv_dev5` already
documents and this formula is not exempt from. Fixed: the module docstring (`pandas_ta/volume/hvbal.py`,
SCALE-FREE paragraph) and this file's Gate D row now state the real-arithmetic/floating-point
distinction explicitly and drop the "stronger than the house pattern" line. Added
`docs/measure_hvbal.py::near_tie_probe()`, which constructs the near-tie directly and measures that it
DOES flip under k=7.1, 1000.3, 0.37 on this machine (and does not under k=3.7, 10.0, 1.3, 2.5, 9.9,
1.1, 5.5) — a concrete demonstration, not a hypothetical. Added
`tests/test_hvbal.py::test_near_tie_volume_rescale_is_not_bit_exact_by_guarantee`, which does not pin
the exact flipping factors (a CPU/numpy-kernel sum-order artifact) but pins the invariant that must
hold regardless: a volume-only rescale can move a day's contribution only within `{+1, 0}` or
`{-1, 0}`, never directly between `+1` and `-1`.

Round 2 (after the fix), same command: `python -m pytest -q tests/test_hvbal.py
tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py
tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
tests/test_prose_counts_match_the_csvs.py` — 2,035 passed, 7 skipped, 1 failed, measured 2026-12-04.
The 1 failure in both rounds is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected per this
session's rules: `hvbal` has no ledger row until the launcher's Gate E run records it.

Round 3 (receipt session, after the launcher's Gate E run and `docs/gate_e_ledger.py record`), same
command: `python -m pytest -q tests/test_hvbal.py tests/test_readme_counts.py
tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py
tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py`
— 2,043 passed, 7 skipped, 0 failed, measured 2026-12-04. The ledger test now passes: `hvbal`'s row is
recorded.
Whole suites: run by issue-solver in clean worktrees (see the PR body).

Re-run under `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` via
`python docs/measure_hvbal_cpu.py` (this module alone, after the fix): 16 passed, measured
2026-12-04 — no CPU-variant finding; see Gate D above for the exact feature string disabled and what
remained enabled (`SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX, AVX512_CNL,
AVX512_ICL`).

Gate E: measured. `HVBAL_25_50` max \|ρ\| = 0.7044423375994548 against `OBV_Slope_norm` (manifest),
n = 392,253, per-frame max median \|ρ\| = 0.7017877568645429 (89 frames, 0% ≥ 0.90) — verdict `SHIP`.
Ledger row recorded 2026-12-04 (`is469-hvbal-ee3abdfd`).

`pandas_ta/volume/hvbal.py`'s module docstring still reads "Gate E ... and the fork's own Gate E
ledger run are owed", stale now that the run above is recorded with verdict `SHIP`. It cannot
simply be edited: `docs/gate_e_ledger.csv`'s row pins `candidate_source_sha1 = 21b424b0…` against
this exact module text, so touching the module invalidates the recorded row. This sentence is
superseded by this file; the docstring line stays wrong until a future session re-runs Gate E
after an edit that touches the module anyway.
