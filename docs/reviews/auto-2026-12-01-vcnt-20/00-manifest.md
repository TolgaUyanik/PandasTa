# Auto run vcnt-20 — 2026-12-01

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | VCNT-20 | issue #444 | Port Kaufman's Volume Count Indicator as `vcnt_20` (20-bar mean of rising-volume-day signs, rescaled to [-1, 1]) through Gates A-D, the five wiring touch points, tests, and `docs/Vcnt20Measured.md`. Gate E and the whole suites are owed to the launcher. |

## Clarifications (asked ONCE, before execution)
- none needed — the issue states the formula explicitly (`s_t`, `VCNT_t`), the parameter
  (`length=20`), the output name, range, and the NaN/tie rules. AskUserQuestion is
  unavailable in this headless run per the system prompt; no gap required a question.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| VCNT-20 | main thread | single task, needs judgment across the five wiring touch points, the gate protocol, and the receipt doc; not independently parallelizable |

## Assumptions (logged, conservative reading taken)
- `length` kept as an adjustable kwarg (default 20), matching every other length-style
  indicator in this fork and the `macp2_10_30` precedent, rather than hard-coded — smaller
  blast radius (keeps the existing kwarg convention) than inventing a parameterless form.
- Input is `volume` only (no `close`): the issue's formula reads only `volume_t` and
  `volume_(t-1)`, and says "ignoring price" explicitly.
- Equal volume (`diff == 0`) counts as -1, per the issue's explicit instruction to keep
  Kaufman's "otherwise" literal.
