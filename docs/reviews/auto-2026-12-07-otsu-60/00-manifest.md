# Auto run otsu-60 — 2026-12-07

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | OTSU-60 | issue #502 | Port Otsu two-level split of 60 log closes (OTSU_ETA2_60, OTSU_GAP_60, OTSU_LOWSHARE_60) through Gates A-D, wiring, tests, docs/Otsu60Measured.md |

## Clarifications (asked ONCE, before execution)
- (or: none needed) — the issue body gives the full formula, the window, the three output
  names, the NaN rules and the tie-break rule explicitly; nothing was underspecified enough to
  need a question. Gate E and the whole-suite runs are explicitly out of scope per the launcher's
  rules (run by issue-solver/the launcher afterwards), so no clarification was needed there
  either.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| OTSU-60 | main thread | single task, no parallel scope to split; needs main-context judgment on the formula/vectorisation and the established repo conventions (eta_60, trend_scan, level_shift_size, mpdisc_250) |
