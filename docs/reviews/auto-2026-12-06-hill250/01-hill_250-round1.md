# HILL-250 -- review round 1

VERDICT: REVISE

FINDINGS:
  - severity: MAJOR
    location: docs/Hill250Measured.md (Gate B) vs docs/measure_hill_250.py (section_c_causality)
    problem: The receipt asserted "leaks on 20 of 20 swept offsets" for the write-index mutant, but
      no committed script actually computed that number -- the test only asserted `_leaks(mutant)
      > 0`, and the measurement script measured only the real module's leak count. A claim written
      before it was measured.
    fix: Add a mutant-measurement block to docs/measure_hill_250.py's Section C (mirroring
      docs/measure_burst_250.py's own Gate B block): build `_mutant()` independently in the
      measurement script, run `_leaks` over it, print live/leaked/worst|diff|, and point the
      receipt's citation at that printout.
  - severity: NIT
    location: docs/reviews/auto-2026-12-06-hill250/ (untracked)
    problem: A stray review-manifest directory outside the port's declared deliverable list.
    fix: Confirm intent to commit it (issue-solver's own task rules require committing this run
      folder) -- no action taken; this NIT does not block.

SUMMARY: Arithmetic, causality alignment, Gate D, and every other receipt number reproduced
exactly on independent re-run. The one real defect: a specific, falsifiable mutant-leak count
("20 of 20") existed only in prose, not in any re-runnable measurement -- exactly the class of
defect this repo's CLAUDE.md names as its dominant historical failure mode.

## Fix applied

Added `_leaks()` (shared helper) and an independently-rebuilt `_mutant()` to
`docs/measure_hill_250.py`; Section C now prints the real module's leak count AND the mutant's
(`live=True, leaked at 20 of 20 offsets, worst|diff|=3.024e-01`). Re-ran
`python docs/measure_hill_250.py` and updated `docs/Hill250Measured.md`'s Gate B section to cite
that printout instead of the test's `> 0` assertion. Re-ran the named Gate F test subset: 1 failed
(Gate E owed for `hill_250` and the pre-existing unrelated `ovlp` row -- expected), 2264 passed,
7 skipped -- unchanged.

The NIT (review folder itself) is not actioned: issue-solver's system prompt requires this run
folder be committed as part of the deliverable, so leaving it in place is correct, not an oversight.
