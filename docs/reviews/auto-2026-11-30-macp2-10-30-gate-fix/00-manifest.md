# Manifest — fix pre-push review gate findings (macp2_10_30, issue #442)

## Task

Single task, given verbatim by the invocation: fix every CRITICAL and MAJOR finding of
the pre-push review gate (round 1 of 3, HEAD `5fb302097ad9`) against
`docs/Macp21030Measured.md` and the adjacent run-folder index, applying MINOR/NIT fixes
only when cheap and safe. The gate's full contract (VERDICT: REVISE, five findings — one
MAJOR, three MINOR, one NIT) was supplied in the invocation and is not repeated here; see
the review rounds below for how each was resolved.

## Clarification

None needed. The gate's findings were concrete file:line pointers with stated fixes; no
ambiguity to resolve.

## Execution map

One task, file scope limited to `docs/Macp21030Measured.md` and
`docs/reviews/auto-2026-11-30-macp2-10-30/99-summary.md` — no overlap with any other
work, executed on the main thread (not worth a subagent lane for a single doc-only task).

## Assumptions

- ASSUMPTION: for the "dead measurement scripts" MINOR finding, which offered two
  options (delete-and-cite vs. keep-and-justify), the conservative reading is the
  smaller-blast-radius one: this session's rules forbid deleting or renaming any file
  outside the issue's explicit "remove the module, its wiring and its tests" carve-out,
  and `docs/measure_macp2_10_30.py` / `docs/measure_macp2_10_30_cpu.py` are measurement
  scripts, not module/wiring/tests. Chose "keep and justify" (option b).
