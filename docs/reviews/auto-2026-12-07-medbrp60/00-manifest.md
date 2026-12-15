# Auto run medbrp60 -- 2026-12-07

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | MEDBRP-60 | issue #500 | Port MEDBRP_60 (share of last 60 log closes within 10% of the window range around the median) through Gates A-D, wiring, tests, docs/MedBrp60Measured.md |

## Clarifications (asked ONCE, before execution)
- (or: none needed) -- the issue body (reproduced verbatim in the session's system prompt) gives
  the exact formula, window (60), f (0.10), output name (`MEDBRP_60`), NaN rules (until 60 closes;
  flat window; non-positive/NaN close) and the three named rho comparators, leaving no open
  question that AskUserQuestion would otherwise resolve (which is unavailable in this headless
  run per the issue-solver's own rules anyway).

## Execution map
| Task | Lane | Why |
|------|------|-----|
| MEDBRP-60 | main thread | single task, touches the five wiring points plus docs; no scope overlap to parallelize |
