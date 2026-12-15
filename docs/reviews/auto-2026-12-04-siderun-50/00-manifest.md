# Auto run siderun-50 — 2026-12-04

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | SIDERUN-50 | issue #474 (verbatim in session system prompt) | Port SIDERUN_50 (O'Neil signed run length of closes vs. the 50-bar mean, in 45-bar units) through Gates A-D, wiring, tests, docs/Siderun50Measured.md. Gate E and whole suites run by the launcher afterward. |

## Clarifications (asked ONCE, before execution)
- none needed — the issue's Definition section fully specifies the recursion, the first-valid-bar
  rule, the exact-tie (s=0) rule, and the NaN restart rule. No ambiguity required a
  conservative-reading call.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| SIDERUN-50 | main thread | single task, touches the five wiring files + tests + docs; no parallel scope to split |
