# HILL-250 auto run manifest

## Task

Port HILL-250 (issue #497): Hill tail index of the upper, lower and absolute tails of 250 returns,
through Gates A-D, the wiring, the tests and `docs/Hill250Measured.md`, per the issue and the
launcher's system-prompt rules (Gate E and whole suites run by the launcher afterwards).

## Clarifications

None needed. The issue fully specifies the formula, parameters (W=250, k=13, k_abs=25), NaN rules,
and output column names. No ambiguity requiring a question.

## Execution map

Single task, executed on the main thread (not delegated to a parallel subagent): it is one
self-contained port touching the five standard wiring points plus docs, with no independent
file-scope split that would benefit from parallelism.

## Files touched

- `pandas_ta/statistics/hill_250.py` (new)
- `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py` (wiring)
- `tests/test_hill_250.py` (new)
- `docs/measure_hill_250.py`, `docs/measure_hill_250_cpu.py` (new)
- `docs/Hill250Measured.md` (new)
- `docs/IndicatorDictionary.md` (regenerated, +2 lines)
