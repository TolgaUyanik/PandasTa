# Resolution — pre-push review gate, round 2 of 3 (HEAD f96240ea03e7)

Findings quoted verbatim in the user's round-2 invocation; fixed on top of HEAD
`f96240e`, no re-measurement of Gate E/the ledger (none of the three findings touched
those numbers).

## MAJOR — the "real-pipeline mid-series NaN" test claimed a gap that cannot occur

`close.iloc[150] = np.nan` does not reach `MACDh_12_26_9`: `ema` is `close.ewm(span=...,
adjust=False).mean()`, and pandas' `ewm` (`ignore_na=False`) carries the prior weighted
mean through a NaN input instead of emitting one, so the histogram stays finite at bar
150. Verified directly: re-running the renamed test under
`python -m pytest -q tests/test_seasons.py` passes, and the new in-test assertions
(`hist.isna().sum() == 33`, `not hist.iloc[149:152].isna().any()`) hold -- the NaN is
absorbed, not propagated.

Fixed by:
- renaming `test_a_nan_in_the_middle_of_close_propagates_exactly_one_bar_further_than_the_histogram`
  to `test_a_nan_in_the_middle_of_close_is_absorbed_by_macds_ewm_leaving_only_the_warmup_gap`
  (`tests/test_seasons.py`) and rewriting its docstring to state the measured mechanism
  (absorption by `ewm`, not a mid-series gap), adding the two assertions above that pin
  the absorption directly rather than only inferring it from the NaN-mask equality;
- rewriting the module docstring's second bullet (`tests/test_seasons.py:22-28`) to match;
- rewriting `docs/SeasonsMeasured.md`'s Gate A evidence cell to describe the same
  measured mechanism instead of the false "costs seasons exactly one extra bar" framing,
  and to cite the renamed test.
- `docs/reviews/auto-2026-12-06-seasons-439/01-seasons.md:43-47` is a historical review
  report under the new-files-only rule for `docs/reviews/**`; not edited. This file
  records the correction instead, per the pattern in `02-resolution.md`.

The real gap-propagation claim (a NaN actually inside the histogram) stays where it is
actually exercised: `test_hand_computed_nan_gap_resets_the_two_value_requirement`
(hand-built array, `tests/test_seasons.py`), unchanged.

## MINOR — "caught at every cut it can reach" left standing in the test docstring

The round-1 fix corrected this in `docs/SeasonsMeasured.md:33` (12/20, stated as a
floor) but the test module's own docstring (`tests/test_seasons.py:29-32`) still said
"caught at every cut it can reach" -- an unmeasured "every" per CLAUDE.md. Replaced with
the receipt's wording: the mutant leaks at 12 of the 20 cuts tried, visible only where
the perturbation flips the discrete code at that bar, so 12/20 is a floor, not a ceiling.
Also added the same framing to `_mutant()`'s own docstring for anyone reading the test
file without the module header.

## MINOR — Gate F count didn't match the run it claimed to be

`docs/SeasonsMeasured.md`'s Gate F block said "1 failed, 2177 passed, 7 skipped" for the
run taken "after recording the Gate E ledger row", but 2177 is the pre-record count
(commit `efc2580`, when the failure was seasons' own owed row). Recording the row adds 7
parametrised tests in `tests/test_gate_e_ledger.py`. Re-ran the named command in this
session:

    python -m pytest -q tests/test_seasons.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
    -> 1 failed, 2184 passed, 7 skipped

(the 1 failure is the same pre-existing `'ovlp'` owed-row case named in the original
text). Updated `docs/SeasonsMeasured.md` to the measured 2184 and added one clause
explaining the 2177-vs-2184 gap. Also re-ran the CPU-feature variant after the test-file
edits: `python docs/measure_seasons_cpu.py` -> 17 passed (test count unchanged by the
MAJOR fix -- a rename plus two added assertions inside the existing function, no new
test function).

## Scope

No code module (`pandas_ta/momentum/seasons.py`) changed -- test-module docstring/name/
assertions and `docs/SeasonsMeasured.md` prose only, matching the gate's SUMMARY ("Three
edits, no code changes, no re-measurement").
