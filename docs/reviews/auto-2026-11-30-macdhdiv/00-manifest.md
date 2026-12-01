# Auto run macdhdiv — 2026-11-30

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | MACDHDIV | issue #443 (free-form task description, `/brutally-honest-review --auto "..."`) | Port Elder's MACD-Histogram divergence (causal flag, depth ratio, strict 20-40/half-depth filter) through Gates A-D, wiring, tests, `docs/MacdhdivMeasured.md` |

## Clarifications (asked ONCE, before execution)
- none needed — the issue-solver task prompt (issue body + rules) already fully specifies scope, formula, parameters and Gate boundaries; no ambiguity required a user question. One reading decision was made conservatively and logged as an ASSUMPTION in the task log below ("bars between the two bottoms" = plain bar-index difference, matching this package's own `rsi_divergence` convention).

## Execution map
| Task | Lane | Why |
|------|------|-----|
| MACDHDIV | main thread | single task, no parallel scope to split; file scope (one new indicator module + wiring + tests + docs) is small enough for one lane |
