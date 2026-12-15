# Auto run polvar-100 — 2026-12-07

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | POLVAR-100 | issue #503 | Port the Wessel POLVAR share of 4-step runs of calm or large moves in 100 bars (POLVAR_100_LO, POLVAR_100_HI) through Gates A-D, wiring, tests, docs/Polvar100Measured.md |

## Clarifications (asked ONCE, before execution)
- (or: none needed) — the issue body gives the full formula (window, step definition, sigma,
  threshold, run length, greedy scan, NaN rules) and the exact output column names
  (`POLVAR_100_LO`, `POLVAR_100_HI`, in its own "Output:" line) explicitly; AskUserQuestion is
  unavailable in this session, but nothing here was underspecified enough to need it. One
  ASSUMPTION was logged instead of asked: the command's parenthetical shorthand
  (`POLVAR_LO`/`POLVAR_HI`) is not the real column name — the issue's own "Output:" line
  (`POLVAR_100_LO`/`POLVAR_100_HI`) is canonical, per this fork's own precedent
  (`MPDISC_250_10`'s round-1 fix renamed a column to match the issue's "Output:" line over a
  looser shorthand). Gate E and the whole-suite runs are explicitly out of scope per the
  launcher's rules (run by the launcher/issue-solver afterwards), so no clarification was needed
  there either.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| POLVAR-100 | main thread | single task, no parallel scope to split; needs main-context judgment on the formula, the greedy-scan vectorisation, and consistency with established repo conventions (`mpdisc_250`, `otsu_60`'s anchor-ratio and chunking devices) |
