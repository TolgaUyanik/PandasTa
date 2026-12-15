# Auto run eta-60 — 2026-12-06

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|-----------------|
| 1 | ETA-60 | issue #495 | Port von Neumann's ratio on 60 log closes as `ETA_60` through Gates A-D, the wiring, the tests and `docs/Eta60Measured.md`; Gate E and the whole suites are deferred to the launcher. |

## Clarifications (asked ONCE, before execution)

`AskUserQuestion` is unavailable in this headless issue-solver session (per the session's own
system prompt). The task text was itself actionable (issue #495 gives the exact formula, window,
NaN rules and named rho comparators), so no gap needed a question. Two judgment calls were made
mid-run instead and are logged as ASSUMPTIONs in `01-ETA-60.md`, each resolved to the smaller-scope
reading:

- ASSUMPTION: the issue's "Also report rho" line names four in-repo PandasTa columns, not private
  engine comparators, so it is measured directly in `docs/measure_eta_60.py` on a synthetic walk
  and reported in `docs/Eta60Measured.md` as an explicit non-Gate-E sanity check, not deferred to
  the launcher.
- ASSUMPTION: Gate D's literal "bit-identical at x8/x64" (CLAUDE.md's gate table) does not hold for
  this column, because the issue's own formula takes `ln(close)` directly rather than a price
  ratio; the conservative reading is to measure the actual achieved tolerance honestly rather than
  force a per-window reconstruction the issue never asked for, and to say so plainly in both the
  module docstring and the receipt rather than silently relax the test.
- (no destructive step, no AskUserQuestion-worthy gap)

## Execution map
| Task | Lane | Why |
|------|------|-----|
| ETA-60 | main thread | single task, no parallel scope to split; the issue-solver system prompt already constrains tools/files, so this ran as ordinary implementation work, gated below by one Fletcher reviewer pass |
