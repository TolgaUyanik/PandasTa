# Auto run hvbal-25-50 — 2026-12-04

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | hvbal | issue-solver session prompt, PandasTa issue #469 | Port HVBAL_25_50 (O'Neil heavy-volume up/down day balance) through Gates A-D, the wiring, the tests and docs/HvbalMeasured.md |

## Clarifications (asked ONCE, before execution)
- none needed — the issue body fully specifies the formula, parameters (length=25, adv=50),
  output name, category (volume), NaN rules and the strict-comparison / unchanged-close
  conventions. Gate E and the whole suites are explicitly out of scope for this session (run
  later by the launcher), per the task text and the session's system-prompt rules.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| hvbal | main thread | single task, no parallel scope to split; needed main-context judgment for the Gate A formula reading and the scaffold |
