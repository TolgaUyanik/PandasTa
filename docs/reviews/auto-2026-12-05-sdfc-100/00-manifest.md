# Mode C manifest — SDFC-100 (issue #437)

**Run folder:** `docs/reviews/auto-2026-12-05-sdfc-100/`

## Task

One task, taken as given (free-form, not a TODO tag or a plan file):

> SDFC-100: port the indicator of issue #437 through Gates A-D, the wiring, the tests and
> `docs/<Name>Measured.md`, per the issue and the rules in the issue-solver system prompt (the
> strongest evidence, inside the last 100 bars, that the log price switched from a random walk to
> an explosive path at some bar: the largest Chow-type Dickey-Fuller t-statistic over the break
> points). Gate E and the whole suites are run by the launcher afterwards.

## Clarify (Phase 2)

No gaps: the issue gives the exact formula (`dx_i = delta * x_i-1 * D_i(k) + e_i`), the fixed
parameters (`length=100`, `trim=0.15`), the output name (`SDFC_100_15`), the category
(`statistics`), and the anchor convention (`x_i = ln(close_i) - ln(close_1)`, per-window). No
question asked; none needed.

## Execution map (Phase 3)

One task, sequential wiring across five touch points plus docs — main thread, not a parallel
subagent lane (overlapping file scope: `pandas_ta/__init__.py`, `pandas_ta/core.py`,
`pandas_ta/statistics/__init__.py` are shared touch points for any statistics port, and the task
needs main-context judgment throughout: deriving the vectorized suffix-sum formula from the
issue's per-break-point regression, and the mathematical argument in the module docstring about
the skip conditions (the first draft's "they coincide" claim was wrong; see `01-sdfc-100.md`,
round 1)).

## Files touched

New:
- `pandas_ta/statistics/sdfc_100.py`
- `tests/test_sdfc_100.py`
- `docs/Sdfc100Measured.md`
- `docs/measure_sdfc_100_cpu.py`
- `docs/measure_sdfc_100_scratch.py`

Modified:
- `pandas_ta/statistics/__init__.py` (one import line)
- `pandas_ta/__init__.py` (one `Category` line)
- `pandas_ta/core.py` (one accessor)
- `docs/IndicatorDictionary.md` (regenerated, one row + one shortlist line)
