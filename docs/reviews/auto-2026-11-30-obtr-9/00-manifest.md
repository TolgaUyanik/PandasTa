# Auto run auto-2026-11-30-obtr-9 — 2026-11-30

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | OBTR-9 | issue #440 | Port Bierovic's On-Balance True Range (Kaufman ch. 20) as `obtr`: OBV's rule with true range, minus its 9-bar EMA signal, in ATR(14) units. Gates A-D, the five wiring touch points, tests, docs/ObtrMeasured.md. Gate E and whole suites run by the launcher afterward. |

## Clarifications (asked ONCE, before execution)
- AskUserQuestion is unavailable in this headless issue-solver session (per the governing
  system prompt). No clarifying questions were asked; any ambiguity was resolved by the
  most conservative reading and logged as an ASSUMPTION in `01-OBTR-9.md`.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| OBTR-9 | main thread | single task, needs judgment (formula interpretation, import-order safety, CPU-variant floating point), not parallelizable |
