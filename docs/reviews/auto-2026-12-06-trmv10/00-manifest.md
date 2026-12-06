# Auto run trmv10 — 2026-12-06

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | TRMV-10 | issue #457 / command args | Port Kaufman's TR-scaled momentum-volume as `trmv` through Gates A-D, wiring, tests, docs/TrmvMeasured.md |

## Clarifications (asked ONCE, before execution)
- (none needed — the issue body fully specifies the formula, parameters
  (n=10, p=20, m=60), output name (`TRMV_10_20_60`), category (volume), NaN
  rules, and the "Done when" criterion; Gate E/F scope is fixed by the
  session's system prompt, not left to interpretation)

## Execution map
| Task | Lane | Why |
|------|------|-----|
| TRMV-10 | main thread | touches shared wiring files (`pandas_ta/__init__.py`, `pandas_ta/core.py`, `pandas_ta/volume/__init__.py`) that a parallel lane would risk conflicting on; needs judgment on Gate A/B/D test design |
