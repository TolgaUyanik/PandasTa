# Manifest -- CLMX-120 (issue #465)

## Task

CLMX-120: port the indicator of issue #465 through Gates A-D, the wiring, the tests and
`docs/ClmxMeasured.md`, per the issue and the issue-solver's system prompt. Today's close-to-close
return divided by the largest prior up return (and by the largest prior down return), and today's
volume divided by the largest prior volume, over 120 bars. Gate E and the whole suites are run by
the launcher afterwards.

## Clarifications (Phase 2)

None needed. The issue states the formula, the window (120 bars, today excluded), the NaN rules,
the parameter (`length=120`), the output column names, and the category (`statistics`) explicitly.
One ambiguity was found and resolved during implementation, not before it (see task log):
`CLMX_VOL`'s own data would technically let it warm up one bar earlier than `CLMX_UP`/`CLMX_DN`,
but the issue states "all three columns are NaN until 120 prior returns exist" -- read literally
(the more conservative, narrower-scope reading: a shared warm-up tied to return availability, not
a looser per-column one), so `CLMX_VOL` is masked by the same return-readiness signal.

## Execution map (Phase 3)

Single task, main thread (sequential wiring across 5 touch points + docs; no parallel lane).

## Task log (Phase 4)

- Implemented `pandas_ta/statistics/clmx.py` (Gate A formula, causality argument, scale-free
  argument, NaN rules), wired into `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py`
  (`Category["statistics"]`), `pandas_ta/core.py` (`df.ta.clmx()`), and `tests/test_clmx.py` (25
  tests: Gate A oracle + hand fixtures, Gate B mutant + splice sweep, Gate D price/volume scale,
  NaN rules, Gate C reachability, wiring).
- First implementation let `CLMX_VOL` warm up independently (its own data is ready one bar
  earlier); `tests/test_clmx.py::test_warmup_is_length_plus_one_bars` and
  `test_matches_a_literal_scan_of_the_window` caught the mismatch against the issue's literal "all
  three columns" wording before this manifest was written. Fixed: `CLMX_VOL` now also gated by
  `prior_max_r.notna()`.
- `python docs/measure_clmx.py` and `python docs/measure_clmx_cpu.py` (native/disable/features)
  written and run; numbers copied into `docs/ClmxMeasured.md`.
- `python docs/gen_indicator_dictionary.py` regenerated `docs/IndicatorDictionary.md` (adds one
  `clmx` row).
- Required test command: `python -m pytest -q tests/test_clmx.py tests/test_readme_counts.py
  tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py
  tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
  tests/test_prose_counts_match_the_csvs.py` -- **2,012 passed, 7 skipped, 1 failed** (the one
  failure is `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected: Gate
  E owed, no ledger row recorded yet).
- `python docs/measure_clmx_cpu.py disable pytest` -- **25 passed** (CPU-variant check on
  `tests/test_clmx.py` alone).

## Review (Phase 4, gate)

See `01-clmx-120.md`.
