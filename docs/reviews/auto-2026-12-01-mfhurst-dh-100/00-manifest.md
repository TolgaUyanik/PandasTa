# Mode C manifest — mfhurst_dh_100

## Task

MFHURST-DH-100: port the indicator of issue #448 through Gates A-D, the wiring, the tests
and `docs/<Name>Measured.md`, per the issue and the rules in the issue-solver system prompt
(how differently small and large log-close moves scale with the horizon over 100 bars; 0
for a monofractal, positive when large moves scale differently from small ones). Gate E and
the whole suites are run by the launcher afterwards.

Single free-form task, one scope (the 5 wiring touch points + tests + receipt doc for one
indicator) — no split needed.

## Phase 2 — clarify

No gaps found. The issue fully specifies the formula (`c_q(d) = mean(|diff|^q)` over a fixed
lag grid, OLS slope / q = H(q), column = H(1) - H(3)), the parameters (length = 100 returns,
q = (1, 3), D = [1, 2, 3, 5, 7, 11, 17], all fixed constants per the issue's own wording), the
output name (`MFHURST_DH_100`), and the NaN rule. One open design choice not fixed by the
issue: whether `length` stays an adjustable kwarg (with the fixed lag grid D NOT recomputed
from it) or is hard-coded entirely. ASSUMPTION: kept `length` adjustable with default 100 and
a floor at `MIN_LENGTH = max(D) = 17` (the largest lag's one-pair requirement), matching this
fork's standard shape for every other length-style indicator (`smt`, `ts_kurt_60`, `arch_lm`,
`lean_hurst_100`) — the conservative, smaller-footprint reading, since it changes nothing
about the issue's stated default behaviour and costs nothing extra to support.

AskUserQuestion is unavailable in this environment (per the issue-solver system prompt);
this ASSUMPTION is logged here instead of asked.

## Phase 3 — execution map

One task, main thread (sequential dependency across the 5 wiring touch points: module →
package export → Category → core.py accessor → tests). No parallel lane.

## Phase 4 — gate

Two review rounds, both dispatched against the committed diff and the full task ask, each
instructed to re-derive Gate A independently and re-run the test commands and the
measurement script itself rather than trust the receipt.

- Round 1: REVISE (1 MAJOR, 2 MINOR, 1 NIT). Fixed in commit `5827cbd`.
- Round 2: PASS (1 MINOR — a transcription slip in the receipt, unrelated to round 1's
  findings). Fixed directly (commit `274ba0a`) since PASS does not require a re-dispatch.

Reports: `01-mfhurst-dh-100.md` in this folder.
