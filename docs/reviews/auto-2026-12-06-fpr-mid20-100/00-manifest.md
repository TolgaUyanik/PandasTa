# Manifest — FPR-MID20-100 (issue #496)

## Task

Single task, given verbatim via `/brutally-honest-review --auto`:

> FPR-MID20-100: port the indicator of issue #496 through Gates A-D, the wiring, the tests and
> docs/<Name>Measured.md, per the issue and the rules in your system prompt (how peaked the last
> 100 daily log returns are: the width of the middle 20% of returns over the width of the 5%-95%
> span (volatility cancels, so it is a pure shape column).). Gate E and the whole suites are run by
> the launcher afterwards. You and every subagent verify with `python -m pytest -q <the port's test
> modules> tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py
> tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
> tests/test_prose_counts_match_the_csvs.py` plus any PandasTa test module a finding names, never
> the whole suite (the launcher runs it). Until the launcher's Gate E run and the receipt record
> this port's ledger row, `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
> fails: expected, not a finding.

## Clarifications

None needed — the task, the issue text (reproduced in the session's system prompt) and the repo's
CLAUDE.md porting protocol fully specify scope, parameters, and the NaN/edge-case rules. No
AskUserQuestion round was run.

## Execution map

One task, no overlapping-scope concern, no parallel lane needed — implemented on the main thread in
this session (scaffold via `docs/new_indicator.py`, module, tests, measure scripts, receipt), then
gated by the Fletcher reviewer per Mode C step 9.

## Destructive/irreversible steps

None required or taken. No force-push, deletion, deploy, or external publish.
