# Mode C manifest — macp2_10_30

## Task

MACP2-10-30: port the indicator of issue #442 through Gates A-D, the wiring, the tests and
`docs/<Name>Measured.md`, per the issue and the rules in the issue-solver system prompt
(how far, as a fraction of today's close, tomorrow's close would have to move for the
10-bar and 30-bar SMAs to be equal tomorrow). Gate E and the whole suites are run by the
launcher afterwards.

Single free-form task, one scope (the 5 wiring touch points + tests + receipt doc for one
indicator) — no split needed.

## Phase 2 — clarify

No gaps found. The issue fully specifies the formula, the parameters (fast=10, slow=30),
the output name (`MACP2_10_30`) and column semantics (`p_t / close - 1`). The only open
design choice — whether `fast`/`slow` stay adjustable kwargs or are hard-coded — is not
fixed by the issue; ASSUMPTION: keep them adjustable with defaults 10/30, matching every
other length-style indicator in this fork ("Naming is API" in CLAUDE.md implies parameters
should drive the column name, which only works if they are adjustable). Conservative/smaller-
scope reading: adjustable kwargs is the repo-standard, lower-risk choice (consistent with
`pfe`, `kalman_trend`, etc.), versus inventing a fixed-parameter-only indicator shape that
has no precedent for a hand-derived (non-"numbered-variant") formula like this one.

AskUserQuestion is unavailable in this environment (per the issue-solver system prompt);
this ASSUMPTION is logged here instead of asked.

## Phase 3 — execution map

One task, main thread (sequential dependency across the 5 wiring touch points: module →
package export → Category → core.py accessor → tests). No parallel lane.

## Phase 4 — gate

Reviewer dispatched against the committed diff (commit `b7a93e6`) and the full task ask.
Report: `01-macp2-10-30.md` in this folder.
