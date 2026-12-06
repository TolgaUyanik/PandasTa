# Mode C manifest — ROUGHH-120 (issue #451)

**Run folder:** `docs/reviews/auto-2026-12-06-roughh120-451/`

## Task

Single free-form task (issue-solver's own command, verbatim):

> ROUGHH-120: port the indicator of issue #451 through Gates A-D, the wiring, the tests and
> docs/<Name>Measured.md, per the issue and the rules in your system prompt (how rough the
> volatility path is over the last 120 bars (Hurst exponent of ln of absolute return), and how
> much that log-volatility proxy varies over the last 60 bars.). Gate E and the whole suites are
> run by the launcher afterwards.

## Phase 2 — clarify

No gaps: the issue body fully specifies the formula (`p_t = ln(|r_t|+1e-8)`, the log-variogram,
the OLS slope, the clamp, the vol-of-vol spread), the parameters (120 / 10 / 60 / 1e-8 / 1e-12 /
[0.01, 0.49]), the output names (`ROUGH_H_120`, `ROUGH_VV_60`) and the shared-warmup NaN rule. No
AskUserQuestion round needed.

## Phase 3 — execution map

One task, implemented on the main thread (not a parallel-subagent lane): it is a single
indicator port touching the five wiring points plus docs, with no independent sub-scope to
parallelize, and judgment calls throughout (naming, parameter exposure, Gate A fixture design)
that benefit from one continuous context rather than a lane boundary.

## Phase 4 — gate

Fletcher reviewer dispatched per round; see `01-roughh120.md` in this folder for the log and every
verdict verbatim.
