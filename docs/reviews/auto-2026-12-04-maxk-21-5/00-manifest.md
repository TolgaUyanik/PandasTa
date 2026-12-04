# MAXK-21-5 -- batch run manifest

## Task

Single free-form task, from the invocation:

> MAXK-21-5: port the indicator of issue #470 through Gates A-D, the wiring, the tests and
> docs/<Name>Measured.md, per the issue and the rules in the system prompt (the average of the k
> largest one-bar returns in a rolling window, so one outlier day no longer sets the value). Gate E
> and the whole suites are run by the launcher afterwards.

Source: issue #470 body (verbatim, quoted in the session's system prompt). Scope: PandasTa.

## Clarify (Phase 2)

AskUserQuestion is unavailable in this headless session (issue-solver rule: take the most
conservative reading and log it as an ASSUMPTION). Gaps found and their resolutions:

- **ASSUMPTION 1 -- `k` validation vs. `length`'s house convention.** The issue says "Validate 1 <=
  k <= length" but does not say what to do with an invalid `length` on its own. House convention
  (`max_return`, `garman_klass`, ...) silently clamps an invalid `length` to its default rather than
  raising. Conservative reading: apply the issue's explicit "Validate" instruction only to `k`
  (raise `ValueError` when `k` is given and falls outside `[1, length]`), and leave `length`'s
  existing silent-clamp convention untouched, since the issue does not ask to change it. Smaller
  blast radius: raising on `length` would change behaviour the issue never asked to change.
- **ASSUMPTION 2 -- comparator OHLC for the rho report.** The issue asks to "report rho against
  MAXRET_21, GKVOL_20, YZVOL_20 and RSVOL_20"; the latter three need open/high/low, which the
  session's synthetic close-only walk fixture does not provide. Conservative reading: synthesize a
  minimal valid OHLC band around the same close series (`high = max(open, close) * 1.004`, `low =
  min(open, close) * 0.996`, `open = close.shift(1)`) purely to satisfy each comparator's own
  validity gate, and label the resulting numbers as a synthetic sanity figure only (the `hvbal`/
  Shockvr precedent for issue-named comparators outside the frozen 687-set), never as a Gate E
  verdict.
- **ASSUMPTION 3 -- Gate E section wording.** Per the session's override rules (not the issue text),
  `docs/MaxkMeasured.md` states "Gate E: pending, run by issue-solver after this session" rather than
  attempting to run or guess at Gate E.

No question needed asking the user; both assumptions are logged above instead.

## Execution map

One task, sequential, file-scope spans the five wiring touch points plus tests and docs -- no
parallel lane is useful. Executed on the main thread:

1. Scaffold five touch points: `python docs/new_indicator.py performance maxk`.
2. Write `pandas_ta/performance/maxk.py` (Gate A formula, docstring, source attribution).
3. Wire `k` through the `core.py` accessor (scaffold only forwarded `length`/`offset`).
4. Write `tests/test_maxk.py` (Gate B mutant tests, Gate D scale tests, the issue's k=1 oracle test,
   wiring tests).
5. Regenerate `docs/IndicatorDictionary.md`.
6. Write `docs/measure_maxk.py` and `docs/measure_maxk_cpu.py`, run both.
7. Write `docs/MaxkMeasured.md`.
8. Run the named test set; confirm the only failure is the expected Gate E ledger gap.
9. Gate (this run folder): dispatch a Fletcher reviewer subagent against the diff.

## Gate

Reviewer: `Explore` subagent, Fletcher persona on, same dispatch as Mode A. Report:
`01-maxk-21-5.md` in this folder. Round cap: 3 REVISE rounds, escalate after.
