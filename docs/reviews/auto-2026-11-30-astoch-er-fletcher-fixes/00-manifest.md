# Mode C manifest — astoch_er receipt fixes (round 1 pre-push gate)

## Task

Single task, free-form (not a TODO tag): fix every CRITICAL/MAJOR finding of the
pre-push review gate run against HEAD `af6003f8b27b` (round 1 of 3), quoted verbatim
in the invocation. Fix MINOR/NIT findings only when cheap and safe. Scope: one file,
`docs/AstochErMeasured.md`.

## Clarification (Phase 2)

None needed — every finding named exact line ranges, exact wrong numbers, and a
concrete `fix:` string. No ambiguity to resolve.

## Execution map (Phase 3)

Single task, single file, no ordering dependency to coordinate: executed on the main
thread, not delegated to a parallel subagent.

## Findings addressed

| # | severity | location | status |
|---|---|---|---|
| 1 | MAJOR | AstochErMeasured.md:6-9 status block — 95.5% glued to wrong comparator | fixed |
| 2 | MAJOR | AstochErMeasured.md:58 Gate C row / :145-146 — "0 or 100" misread of `non_zero` | fixed |
| 3 | MINOR | AstochErMeasured.md:70-74 / :140-144 — false "only outputs file" claim | fixed |
| 4 | NIT | AstochErMeasured.md:4 / :65-67 — two shas for one state | fixed |
| 5 | NIT | AstochErMeasured.md:87 — doubled `%%` | fixed |

All five were fixed and verified against the raw Gate E run files
(`gatee/is441-astoch_er-d9c2c06c/{overlap_max,top25,perframe,degenerate}.csv`,
`meta.json`) and the committed `docs/gate_e_ledger.csv` row, not just re-read.
