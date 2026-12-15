# Manifest -- BURST-250 (issue #492)

Mode C, single task (the whole port, handed in as one free-form task by the
issue-solver launcher's `/brutally-honest-review --auto` invocation).

## Task

Port issue #492 (BURST-250): Goh-Barabasi burstiness `B = (s - m) / (s + m)`
of the gaps between 1.5-sigma log-return moves in a 250-return window,
through Gates A-D, the five wiring touch points, tests, and
`docs/Burst250Measured.md`. Gate E and both repos' whole suites are run by
the launcher afterwards, not in this session.

## Clarifications

None needed -- the issue specifies the full formula, parameters (W=250,
k=1.5, min gaps=5), output name (`BURST_250`) and the two comparator columns
to report rho against (`C22OUTLIERTIMINGPOS_100`, `TS_PEAKS_20_2`)
explicitly. One naming ambiguity was resolved by the most conservative
reading, logged here as an ASSUMPTION:

* ASSUMPTION: `k` and `min gaps` are fixed constants of this specific
  operation (per the issue's own "Parameters" line), not user-tunable
  kwargs, mirroring how `ts_peaks_20.py` treats its own fixed `SUPPORT`
  constant and keeping the output column name literally `BURST_{length}`
  (`BURST_250` at the default), matching the issue's stated `Output:
  BURST_250` rather than growing a longer, parameter-encoding name.

## Execution map

Single task, main thread (the five wiring touch points are sequentially
dependent -- scaffold, then fill in the module, then tests, then docs -- not
eligible for parallel lanes). No subagent lanes used for implementation;
one Fletcher reviewer subagent per gate round (Explore, read-only).
