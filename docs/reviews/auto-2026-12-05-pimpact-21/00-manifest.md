# Auto run pimpact-21 — 2026-12-05

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | PIMPACT-21 | issue #438 (owner's issue body, verbatim) | Port Kyle's & Hasbrouck's price-impact lambda t-values on bars as `pimpact_21` (volume category), two bar-level trade-sign proxies each, through Gates A-D, wiring, tests and `docs/Pimpact21Measured.md`; Gate E and both repos' whole suites run by the launcher afterward. |

## Clarifications (asked ONCE, before execution)
- (none needed — the issue's own Definition section and `CLAUDE.md`'s gate table fully specify the formula, the NaN conditions, the column names and the gate order; `AskUserQuestion` is unavailable in this headless session per the system prompt, so any genuine ambiguity would have been logged as an ASSUMPTION instead)

## Execution map
| Task | Lane | Why |
|------|------|-----|
| PIMPACT-21 | main thread | Single coherent task (one module, its wiring, its tests, its receipt); no independent sub-scope to parallelize, and the launcher-run rules (never run Gate E, never run the whole suite) need the same session's judgment throughout. |
