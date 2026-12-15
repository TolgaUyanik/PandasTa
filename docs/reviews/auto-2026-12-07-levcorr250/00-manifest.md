# LEVCORR-250 -- Mode C batch run (single task)

Invocation: `/brutally-honest-review --auto "LEVCORR-250: port the indicator of issue #499 through
Gates A-D, the wiring, the tests and docs/<Name>Measured.md, ..."`

## Phase 1 -- select

One task: port the LEVCORR_250 indicator (issue #499 / LEVCORR-250) through Gates A-D, wiring,
tests, and the receipt. Gate E and the whole-suite Gate F are explicitly deferred to the launcher
per the issue-solver system prompt's override.

## Phase 2 -- clarify

No gaps found in the task as given -- the issue body is a fully specified math formula (`L(tau) =
corr(r_t, r_(t+tau)^2)`, `LEVCORR = mean of L(tau), tau = 1..5`, `W = 250`), the comparator columns
to report rho against are named (`OSAP_RETSKEW_21`, `IEASYM_260_2.0`, `TS_MEDSKEW_20`), and all
three already exist in the repo under those exact column names. No AskUserQuestion round needed.

## Phase 3 -- execution map

Single task, main thread (no parallel lane needed -- one indicator, sequential steps: scaffold,
implement, test, measure, document, review-gate, commit).

## Phase 4/5

See `01-levcorr-250.md` for the implementation log and the Fletcher gate verdict; `99-summary.md`
for the run summary.
