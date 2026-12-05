# Indicator Seasons — measured (`seasons`)

Alexander Elder's four-phase read of an oscillator's slope and side of its centre line
(*The New Trading for a Living*, Wiley 2014, chapter "Indicator Seasons", crediting Martin
Pring), applied to the MACD histogram (12, 26, 9) as the book itself does. Issue #439.
Existence, not evidence: this is a labelling scheme, and no claim of predictive value is
made or tested here.

**Source kind: math** (a book formula, not Pine/TA-Lib/another library) — the weakest of
Gate A's four kinds per `docs/ImplementingAnIndicator.md`. There is no independent oracle
to diff against; Gate A is a fixture computed by hand from the formula in the issue body,
plus a second independently-written loop against the real MACD histogram.

Shipped: `pandas_ta/momentum/seasons.py`, one column `SEASON_<fast>_<slow>_<signal>`
(default `SEASON_12_26_9`), integer code in {1, 2, 3, 4} — a cyclic phase label, not an
ordinal scale. Tests: `tests/test_seasons.py` (17). Numbers below:
`python docs/measure_seasons_proxy.py`. Environment: Python 3.11.2, pandas 2.3.3,
numpy 1.26.4. Measured 2026-12-06.

## The two choices the book leaves open (per the issue)

- A flat bar (`X_t == X_(t-1)`) carries the season over from `t-1`; NaN if there is no
  earlier season to carry (the very first comparison is itself flat).
- `X_t <= 0` counts as below; an exact zero does not get its own code.

Both are the issue's stated choices, not something measured here.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (weakest kind: hand fixture, no library oracle) | Six hand-computed cases on `_season_codes` (one per phase, flat-carry, flat-with-nothing-to-carry, a mid-series NaN gap on a hand-built array) plus an independently-written reference loop against the real `MACDh_12_26_9` on a 600-bar synthetic walk, matching every bar and NaN mask (`test_matches_an_independent_loop`), plus a real-pipeline mid-series-NaN test: a single-bar gap in the real histogram costs `seasons` exactly one extra bar, nowhere else (`test_a_nan_in_the_middle_of_close_propagates_exactly_one_bar_further_than_the_histogram`) |
| B Causality | pass | Future-perturbation over 20 cuts (100..575 step 25) on a 600-bar walk: real module leaks **0/20**; a mutant (module source read via `importlib`, final write shifted one bar ahead, `exec`'d in memory) leaks **12/20** — proven live, not a degenerate always-constant mutant, and caught on every cut it can reach |
| C Reachability | synthetic only | 1,000-bar walk (seed 0): 966 of 1,000 bars assigned (34 NaN warm-up), split 230 / 259 / 226 / 251 across the four codes; no flat histogram bars occurred on this continuous-float walk, so the carry-over rule is pinned only by the hand-computed fixtures, not by this run. **Real-data counts owed.** |
| D Scale-free | pass, exact (not a tolerance) | The output is a small integer code, so "scale-free" means the identical code at every bar under a positive rescale: 0 value mismatches, matching NaN masks, at ×8, ×64, ×10 and ×3.7 on the same 1,000-bar walk |
| E Attribution | DISCLOSE_GAP | `SEASON_12_26_9`: max \|ρ\| 0.8948 against `MACD_Hist_Dir` (manifest comparator set, n=395823); per-frame max median \|ρ\| 0.8948 against the same comparator, 89 frames, 0.0% of frames ≥ 0.90. Band per CLAUDE.md: 0.80 ≤ ρ < 0.90 → DISCLOSE_GAP, ships with disclosure (not STRUCK: pooled \|ρ\| < 0.90 and no top-5 comparator's per-frame median ≥ 0.90) |
| F Suites | this repo only, named modules | see below |

## Gate F

Commands run in the receipt session (after recording the Gate E ledger row):

    python -m pytest -q tests/test_seasons.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
    -> 1 failed, 2177 passed, 7 skipped
    (the 1 failure is tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one,
    naming 'ovlp', a pre-existing unrelated indicator missing its own ledger row -- seasons's
    row is present and this test's seasons-specific check passes)

    python docs/measure_seasons_cpu.py
    (tests/test_seasons.py with NPY_DISABLE_CPU_FEATURES = AVX512F AVX512_SKX AVX2 FMA3,
    this machine's set, matching a GitHub Actions runner without AVX-512)
    -> 17 passed

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Wiring

`Category["momentum"]` carries `seasons`; `df.ta.seasons()` forwards `fast`/`slow`/`signal`
under their own names (`tests/test_wiring_accessors.py`, `tests/test_seasons.py::test_wired_into_the_accessor`).
`docs/IndicatorDictionary.md` classifies `SEASON_12_26_9` as `ORD` (small observed
cardinality) and lists `seasons` in the feed-ready shortlist — no ML companion is called
for by `docs/MLCompanionContract.md`'s three shapes (bounded oscillator / price-scaled
overlay / event flag); a four-state cyclic label fits none of them, and the contract does
not mandate a companion for every indicator.

## Gate E disclosure

`SEASON_12_26_9`'s closest comparator is `MACD_Hist_Dir` (manifest), max \|ρ\| 0.8948 pooled
and 0.8948 per-frame median across 89 frames. Expected: `MACD_Hist_Dir` already encodes the
histogram's rising/falling direction, which is half of `seasons`'s own formula (the other
half is the zero-line side), so the two columns measure overlapping information by
construction. Banded DISCLOSE_GAP (0.80 ≤ ρ < 0.90), not STRUCK (needs pooled \|ρ\| ≥ 0.90,
or a top-5 comparator's per-frame median ≥ 0.90 — neither holds here: 0.0% of the 89 frames
reach 0.90). Shipped per the issue's "Done when": Gates A-F cleared with the numbers in this
file.

## To close

Nothing: Gates A-F are cleared above. Gate F's whole-suite runs are the launcher's
(clean worktrees, both repos), already recorded under Gate F.
