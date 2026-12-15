# Mode C manifest — stetsonj-pv-20

**Run folder:** `docs/reviews/auto-2026-12-07-stetsonj-pv-20/`
**Date:** 2026-12-07

## Task

One free-form task (not a TODO-tag lookup):

> STETSONJ-PV-20: port the indicator of issue #506 through Gates A-D, the
> wiring, the tests and docs/<Name>Measured.md, per the issue and the rules
> in your system prompt (whether big price moves coincide with big volume
> changes in the last 20 bars, with each pair's contribution square-rooted
> so one extreme pair cannot dominate (positive = moves and volume surges
> go tog). Gate E and the whole suites are run by the launcher afterwards.
> You and every subagent verify with `python -m pytest -q <the port's test
> modules> tests/test_readme_counts.py tests/test_altport2_ports.py
> tests/test_wiring_accessors.py tests/test_ml_companions.py
> tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
> tests/test_prose_counts_match_the_csvs.py` plus any PandasTa test module a
> finding names, never the whole suite (the launcher runs it). Until the
> launcher's Gate E run and the receipt record this port's ledger row,
> `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
> fails: expected, not a finding.

Scope/done criterion: actionable as written — the issue (#506) states the
formula, the departures, the NaN rules, and the issue-solver's system
prompt states the exact Gates A-D definitions, the editable-file list, and
the Gate E/F deferral. No gap needing a question.

## Phase 2 — Clarify

None needed. The task, the issue body, and the issue-solver's own system
prompt (including the override rules on Gate E/F) between them specify the
formula, the window, the NaN rules, the file-scope limits, and the test
subset to run. No ambiguity surfaced during implementation.

## Phase 3 — Execution map

Single task, no parallel lanes. Main thread, already executed before this
manifest was written (implementation + its own test run came first, per
the issue-solver's existing workflow; this review gate is the verification
step the skill invocation asks for on top of that work):

- `pandas_ta/volume/stetsonj_pv_20.py` (new module)
- `pandas_ta/volume/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py` (wiring)
- `tests/test_stetsonj_pv_20.py` (new test module, 23 tests)
- `docs/IndicatorDictionary.md` (regenerated)
- `docs/StetsonjPv20Measured.md`, `docs/measure_stetsonj_pv_20.py`,
  `docs/measure_stetsonj_pv_20_cpu.py` (receipt + measurement scripts)

Committed as `50d06b8` before this gate ran.
