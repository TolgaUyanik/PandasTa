# Mode C manifest — FISPIKE-44 (issue #452)

## Task

Single free-form task, resolved from the `/brutally-honest-review --auto` invocation:

> FISPIKE-44: port the indicator of issue #452 through Gates A-D, the wiring, the tests and
> `docs/<Name>Measured.md`, per the issue and the rules in the session's system prompt (the
> 2-day EMA of Force Index divided by the typical size of its own recent moves in the same
> direction, so that a spike reads as a multiple). Gate E and the whole suites are run by the
> launcher afterwards.

Scope: one indicator port, `fispike` (volume category). File scope is bounded by the
issue-solver's own allowed-paths list (see the session's system prompt): at most one new
`pandas_ta/volume/*.py`, one new `tests/test_*.py`, `docs/FispikeMeasured.md`, `docs/measure_*.py`,
plus the five fixed wiring files.

## Phase 2 — clarify

Checked: goal, scope and "done" criterion are all stated explicitly in the issue body and the
session's system prompt (Gates A-D + wiring + tests + receipt; Gate E and whole-suite runs
explicitly deferred to the launcher). No gaps found — no clarifying questions needed.
`AskUserQuestion` is unavailable in this session regardless (headless issue-solver run); the
conservative reading would have been the smaller scope, but no ambiguity existed to apply it to.

## Phase 3 — execution map

One task, sequential dependency chain (scaffold -> implement -> test -> measure -> document),
needing main-context judgment throughout (formula derivation, NaN-propagation design choice,
hand-fixture arithmetic). Executed entirely on the main thread, not a parallel subagent lane.

## Phase 4 — gate

One Fletcher reviewer round (Explore subagent, `--fletcher` persona, read-only, independent
`python -m pytest` / `python docs/measure_fispike.py` reruns). Full exchange logged in
`01-fispike.md`.
