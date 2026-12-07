# Auto run mpdisc250 — 2026-12-07

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | MPDISC-250 | issue #501 | Port the matrix-profile discord indicator (last 10 closes vs earlier 250-bar non-overlapping candidates) through Gates A-D, wiring, tests and the receipt doc |

## Clarifications (asked ONCE, before execution)
- Q: none asked (AskUserQuestion unavailable in this headless issue-solver session; ambiguities resolved conservatively and logged below) → A: n/a

## Assumptions (conservative reading, logged instead of asked)
- ASSUMPTION: the issue's own "Output: `MPDISC_250`" line (no `_10` suffix) is read literally -- `m = 10` is a fixed module constant, not an exposed keyword argument, matching the sibling fixed-window port `medbrp_60` (`N`/`F` as module constants, no suffix for the non-window parameter).
- ASSUMPTION: the per-window "sd(the W log closes)" used in the flat-shape threshold uses population sd (ddof=0), matching the issue's own z() definition, which is explicit about ddof=0; the issue does not separately specify the window-sd's ddof.
- ASSUMPTION (found while implementing, not in the issue): an exactly-flat window or subsequence can measure a tiny nonzero `.std()` (~1e-16) due to floating-point rounding in the mean/variance reduction, which the issue's literal `sd < 1e-8 * sd(window)` test cannot distinguish from real shape when both sides carry the same rounding-noise order of magnitude. Closed with an exact, rounding-free `ptp(window) == 0` override to sd = 0 in that one case; logged in docs/MpDisc250Measured.md as "not in the issue, found while testing".

## Execution map
| Task | Lane | Why |
|------|------|-----|
| MPDISC-250 | main thread | single task, already implemented; no scope overlap to parallelize |
