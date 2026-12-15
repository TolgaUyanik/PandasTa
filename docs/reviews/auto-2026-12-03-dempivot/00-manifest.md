# Manifest — DEMPIVOT (issue #461)

**Run:** `/brutally-honest-review --auto` (Mode C, single free-form task — the issue-solver
session's own DEMPIVOT port).

## Task

> DEMPIVOT: port the indicator of issue #461 through Gates A-D, the wiring, the tests and
> docs/<Name>Measured.md, per the issue and the rules in the session's system prompt (where
> the close sits relative to the DeMark pivot, first resistance and first support computed
> from the previous bar, as fractions of close). Gate E and the whole suites are run by the
> launcher afterwards.

## Clarifications

None needed. The issue body gives the exact formula (ta4j's `DeMarkPivotPointIndicator` /
`DeMarkReversalIndicator`, MIT), the output column names, the NaN rules, and the category
(overlap); the session's system prompt fixes everything about Gate E / Gate F deferral and
the ledger-test expected failure. No ambiguity to resolve.

## Execution map

One task, no parallel lanes: implemented on the main thread (not a subagent lane), because
it is the session's own primary deliverable and needs the full CLAUDE.md porting context
already loaded in this conversation. Gated by one Fletcher reviewer dispatch (Explore,
read-only) per Mode C step 9.
