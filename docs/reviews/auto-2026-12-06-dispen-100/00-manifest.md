# Run manifest — DISPEN-100 (issue #493)

## Task

Single free-form task (Mode C, one item): port the dispersion-entropy indicator of issue #493
through Gates A-D, the wiring, the tests and `docs/DispenMeasured.md`-equivalent receipt, per
the issue and the launching session's system-prompt rules. Gate E and the whole suites are run
by the launcher afterwards, not by this session.

## Clarification pass (Phase 2)

No AskUserQuestion round was run: the issue text and the session's system-prompt rules fully
pin every parameter (window length 100, m = 2, c = 6, delay 1, class rule, normalisation,
column name `DISPEN_100_2_6`, category `statistics`), and the rules override already state how
to handle Gate E (pending) and the ledger row (left owed, not filled in). One naming choice was
resolved conservatively and is logged as an ASSUMPTION below rather than asked.

ASSUMPTION: the module/function/test-file name is `dispen_100_2_6` — the full column name
lower-cased — following the existing convention for other issue-fixed-parameter indicators in
this category (e.g. `sampen_60.py` for column `SAMPEN_60`, `adnorm_100.py` for `ADNORM_100`).
The issue's own section header uses the shorter slug "DISPEN-100", but the issue's "Output"
line states the full column name `DISPEN_100_2_6` explicitly, so the longer name is read
directly off the issue text, not inferred.

ASSUMPTION: the issue's own cross-reference to SAMPEN-60 ("keep both only if Gate E allows") is
left unresolved in this session, because Gate E has not run yet (it is owed, run by the
launcher after this session per the rules). No action is needed now; a later receipt session
decides once the launcher's Gate E numbers land.

## Execution map (Phase 3)

Single task, non-parallel, main thread: implementation needs the main thread's judgement (the
exact amplitude-class math, the mutant-depth measurement, the receipt numbers), so it was not
delegated to a parallel subagent. The gate (Phase 4) dispatches one independent Fletcher
reviewer subagent against the diff.

## Files touched

- `pandas_ta/statistics/dispen_100_2_6.py` (new) — the indicator
- `pandas_ta/statistics/__init__.py` (modified) — package export
- `pandas_ta/__init__.py` (modified) — `Category["statistics"]` entry
- `pandas_ta/core.py` (modified) — `df.ta.dispen_100_2_6()` accessor
- `tests/test_dispen_100_2_6.py` (new) — Gate A/B/D tests, bounds, wiring
- `docs/measure_dispen_100_2_6.py` (new) — receipt-number script
- `docs/measure_dispen_100_2_6_cpu.py` (new) — CPU-feature-variant wrapper
- `docs/Dispen10026Measured.md` (new) — the receipt
- `docs/IndicatorDictionary.md` (modified, regenerated) — one new row, one shortlist line

## Gate F subset run (this session)

```
python -m pytest -q tests/test_dispen_100_2_6.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 2221 passed, 1 failed (expected: `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`,
Gate E owed), 7 skipped.

```
python docs/measure_dispen_100_2_6_cpu.py
```
15 passed under `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`.
