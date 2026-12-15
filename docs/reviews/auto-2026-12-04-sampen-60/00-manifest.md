# Auto run sampen-60 — 2026-12-04

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | SAMPEN-60 | issue #473 (verbatim in session system prompt) | Port SAMPEN_60 (sample entropy of 60 log returns, m=2, r=0.2*sd) through Gates A-D, wiring, tests, docs/Sampen60Measured.md. Gate E and whole suites run by the launcher afterward. |

## Clarifications (asked ONCE, before execution)
- none needed — the issue's Definition section fully specifies N=60, m=2, r=0.2*sd(ddof=1),
  the shared-index-set template rule, the NaN rules, and the three correlation comparators
  (ENTLZ_20, TS_PERMENT_20_3, TS_KURT_60). No ambiguity required a conservative-reading call.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| SAMPEN-60 | main thread | single task, touches the five wiring files + tests + docs; no parallel scope to split |
