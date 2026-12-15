# Auto run rsichg50 — 2026-12-03

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|-----------------|
| 1 | RSICHG-50 | issue #462 | Port the one-bar RSI(14) change over twice its 50-bar sample stdev as `rsichg` (momentum), Gates A-D + wiring + tests + receipt; Gate E and whole suites deferred to the launcher. |

## Clarifications (asked ONCE, before execution)
- none needed — the issue's formula, parameters (`rsi_length=14`, `N=50`, `ddof=1`), output name
  (`RSICHG_14_50`) and done criterion (ship with the receipt, or measured revert) were all fully
  specified in the issue body and the session's system rules.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| RSICHG-50 | main thread | single task, file scope spans the five wiring touch points plus docs; no parallelism to gain |

Outcome (post-run): Gate E STRUCK (pooled \|ρ\| 0.9638 vs `log_return`); module, wiring, tests
and measure scripts reverted. See `99-summary.md`'s outcome line and `docs/RsichgMeasured.md`.
