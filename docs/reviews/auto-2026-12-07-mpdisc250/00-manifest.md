# Auto run mpdisc250 — 2026-12-07

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | MPDISC-250 | issue #501 | Port the matrix-profile discord indicator (last 10 closes vs earlier 250-bar non-overlapping candidates) through Gates A-D, wiring, tests and the receipt doc |

## Clarifications (asked ONCE, before execution)
- Q: none asked (AskUserQuestion unavailable in this headless issue-solver session; ambiguities resolved conservatively and logged below) → A: n/a

## Assumptions (conservative reading, logged instead of asked)
- ASSUMPTION (round 1, WRONG -- fixed round 2, see `docs/reviews/auto-2026-12-07-mpdisc250/01-mpdisc-250.md`): this originally read "the issue's own 'Output: `MPDISC_250`' line (no `_10` suffix) is read literally", but the issue's `Output:` line names the column `MPDISC_250_10` -- that quotation was wrong, not a literal reading of the issue, and the round-1 Fletcher review (REVISE, MAJOR) caught it. The shipped column is `MPDISC_250_10`; `m = 10` is still a fixed module constant, not an exposed keyword argument, matching the sibling fixed-window port `medbrp_60` (`N`/`F` as module constants), but that fact never justified dropping the suffix.
- ASSUMPTION: the per-window "sd(the W log closes)" used in the flat-shape threshold uses population sd (ddof=0), matching the issue's own z() definition, which is explicit about ddof=0; the issue does not separately specify the window-sd's ddof.
- ASSUMPTION (found while implementing, not in the issue; superseded in round 1): an exactly-flat window or subsequence can measure a tiny nonzero `.std()` (~1e-16) due to floating-point rounding in the mean/variance reduction, which the issue's literal `sd < 1e-8 * sd(window)` test cannot distinguish from real shape when both sides carry the same rounding-noise order of magnitude. An exact, rounding-free `ptp(window) == 0` override was tried first; it was removed in round 1 once the shipped ratio-to-first-close scheme was shown to make `rel` exactly 0 on a flat window (no override needed) -- see `01-mpdisc-250.md` and the "Floating-point flatness, revisited" section of `docs/MpDisc250Measured.md`.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| MPDISC-250 | main thread | single task, already implemented; no scope overlap to parallelize |
