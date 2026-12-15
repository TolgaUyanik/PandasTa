# Run manifest — SEASONS (issue #439)

## Task

Free-form single task, taken as given (Mode C Phase 1 step 1):

> SEASONS: port the indicator of issue #439 through Gates A-D, the wiring, the tests and
> `docs/<Name>Measured.md`, per the issue and the rules in the session's system prompt —
> which of four phases the MACD histogram is in, from its slope and its side of zero:
> spring (rising below zero), summer (rising above), autumn (falling above), winter
> (falling below). Gate E and the whole suites are run by the launcher afterwards.

Scope: `pandas_ta/momentum/seasons.py`, `pandas_ta/momentum/__init__.py`,
`pandas_ta/__init__.py`, `pandas_ta/core.py`, `tests/test_seasons.py`,
`docs/IndicatorDictionary.md`, `docs/SeasonsMeasured.md`, `docs/measure_seasons_proxy.py`,
`docs/measure_seasons_cpu.py`.

## Clarification (Phase 2)

Checked for gaps: the issue fully specifies the formula, the two choices the book leaves
open (flat-bar carry-over, zero counts as below), the parameters (12, 26, 9), the output
name (`SEASON_12_26_9`) and category (momentum). No gap found — **no clarification
needed.**

## Execution map (Phase 3)

One task, needing main-context judgment (it is the session's core deliverable, not an
independently-scoped unit) → **main thread**, not a parallel subagent lane.

## Gate (Phase 4)

A single Fletcher reviewer subagent reviews the implementation against the issue text and
the session's gate rules (Gates A-D, wiring, tests, the receipt). Report:
`01-seasons.md` in this folder.
