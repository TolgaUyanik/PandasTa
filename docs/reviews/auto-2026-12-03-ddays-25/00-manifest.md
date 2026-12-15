# Run manifest — DDAYS-25 (`/brutally-honest-review --auto`, Mode C)

**Task (free-form, taken as given — no TODO tag):**

> DDAYS-25: port the indicator of issue #466 through Gates A-D, the wiring, the tests and
> docs/<Name>Measured.md, per the issue and the rules in the system prompt (the fraction of the
> last 25 bars that closed down by more than 0.2% on volume higher than the previous bar's). Gate E
> and the whole suites are run by the launcher afterwards.

## Phase 2 — Clarify

No gaps found: the issue (#466, DDAYS-25) states the formula, parameters, output name, category and
NaN rules literally; the task names the gates owed (A-D here, E/F by the launcher) and the exact
verification command. No questions needed; no ASSUMPTION beyond the one logged in
`docs/DdaysMeasured.md` decision 1 (resolved during the review round below, not left open).

## Phase 3 — Execution map

One task, no parallelism: implemented on the main thread (new module `pandas_ta/volume/ddays.py`,
wiring across `pandas_ta/volume/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py`, test
file `tests/test_ddays.py`, receipt `docs/DdaysMeasured.md`, measurement scripts
`docs/measure_ddays.py` / `docs/measure_ddays_cpu.py`).

## Phase 4 — Execute + gate

See `01-ddays.md` for the full log: implementation, round 1 Fletcher review (4 MAJOR findings),
fixes applied, round 2 Fletcher review (PASS, 1 MINOR, fixed anyway).

## Phase 5 — Summary

| task | status | rounds | files touched | follow-ups |
|---|---|---|---|---|
| ddays (#466, DDAYS-25) | PASS | 2 | pandas_ta/volume/ddays.py (new), pandas_ta/volume/__init__.py, pandas_ta/__init__.py, pandas_ta/core.py, tests/test_ddays.py (new), docs/DdaysMeasured.md (new), docs/measure_ddays.py (new), docs/measure_ddays_cpu.py (new), docs/IndicatorDictionary.md | Gate E (launcher, owed), then a receipt session records the ledger row and applies the SHIP/DISCLOSE/STRUCK verdict |

No task file convention to write back to (this is a GitHub issue driven by the issue-solver
protocol, not a TODO.md board) — nothing written back per Phase 5 step 14's "no convention
detectable" rule.
