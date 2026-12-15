# Auto run svdent-60 — 2026-12-01

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | SVDENT-60 | issue #447 (verbatim, given in the invocation) | Port `svdent_60`: SVD entropy of the lag-embedded 60-bar log-return window, through Gates A-D, wiring, tests and `docs/Svdent60Measured.md`; Gate E and the whole suites are owed/run by the launcher. |

## Clarifications (asked ONCE, before execution)
- none needed — the issue text fixes every parameter (length 60, order 3, delay 1, normalise by
  log2(order), output name `SVDENT_60`), so no ambiguity needed a question. The one open design
  choice (order/delay exposed as kwargs or fixed module constants) was decided conservatively by
  precedent: `ts_perment_20.py` fixes its own analogous constants (`DIMENSION`, `TAU`) rather than
  exposing them, for the same reason stated there (a kwarg would let a caller emit a `SVDENT_*`
  column that is not this embedding) — logged as an ASSUMPTION in `01-SVDENT-60.md`.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| SVDENT-60 | main thread | single task, no parallel scope to split; implementation already in progress when this run folder was opened |
