# Auto run hurstrs-100 — 2026-12-04

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|-----------------|
| 1 | HURSTRS-100 | issue #468 | Port the corrected R/S Hurst exponent of log returns over 100 bars through Gates A-D, wiring, tests and docs/HurstRs100Measured.md; Gate E and whole suites are run by the launcher afterwards. |

## Clarifications (asked ONCE, before execution)
- none needed — the issue states the formula, grid, NaN rules and companions explicitly; `AskUserQuestion` is unavailable in this headless session per the issue-solver rules, so any genuine ambiguity would be resolved by the most conservative reading and logged as an ASSUMPTION below rather than asked.

## Assumptions (conservative readings, logged per issue-solver rules)
- The `length` constructor parameter (returns per window, default 100) is kept as a tunable argument with a floor at `MIN_LENGTH = max(GRID) = 16`, mirroring `mfhurst_dh_100`'s precedent of keeping a `length` parameter while the lag/grid constant stays fixed regardless of `length` — the issue states the grid is "fixed as a constant", not that `length` itself must be hard-coded to 100 with no parameter at all.
- Gate E and the Gate E ledger row are intentionally left owed per the session rules (the launcher runs Gate E afterwards); `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` failing is expected, not a finding.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| HURSTRS-100 | main thread | Single task touching the five wiring points plus docs; needs full in-context knowledge of CLAUDE.md's porting rules, MIN_LENGTH/NaN-rule design decisions and the existing `lean_hurst_100`/`mfhurst_dh_100` precedents it must stay consistent with — not parallelizable against itself. |

Gate: one Fletcher reviewer subagent (Explore, read-only) against the full diff before closing the task.
