# Manifest — SMT-100 auto run

**Run folder:** `docs/reviews/auto-2026-11-29-smt-100/`
**Mode:** C (batch task execution), one free-form task.

## Task

> SMT-100: port the indicator of issue #436 through Gates A-D, the wiring,
> the tests and docs/<Name>Measured.md, per the issue and the rules in your
> system prompt (how strongly the last 100 closes are accelerating away
> (exploding), for four trend shapes: the largest normalised trend t-ratio
> over all start points.). Gate E and the whole suites are run by the
> launcher afterwards.

Source: PandasTa issue #436 (SMT-100), `CLAUDE.md`'s porting protocol, and
the issue-solver system prompt's rules overriding the issue text (no Gate E
run here, no whole-suite run here).

## Phase 2 — clarify

Checked against the task: indicator name, the four trend-shape formulas and
the se(b_hat)/stat formulas (fully spelled out in the issue body), default
parameters (`length=100, min_length=20, phi=0.5`), output column names,
module category (`statistics`), and the gates owed (A-D, wiring, tests,
receipt; E and F's whole-suite run deferred to the launcher) are all
explicit in the issue and the system prompt. No gaps found — **no
clarifying questions needed**.

## Phase 3 — execution map

Single task, no parallel lanes: implementation on the main thread (new
module + wiring + tests + measurement scripts + receipt), gated by a
Fletcher reviewer subagent, re-gated after applying round 1's fix.

| task | lane | why |
|---|---|---|
| SMT-100 port | main thread | one indicator (four columns from one module), five wiring touch points plus docs — no independent sub-scopes to parallelize |
