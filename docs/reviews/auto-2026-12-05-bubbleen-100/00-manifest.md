# BUBBLEEN-100 auto run manifest

## Task

BUBBLEEN-100: port the indicator of issue #491 through Gates A-D, the wiring, the tests and
docs/BubbleenMeasured.md, per the issue and the launcher's rules (Bubble Entropy of log returns
over 100 bars, m=6, Renyi order-2 swap counts; report rho against TS_PERMENT_20_3 and ENTLZ_20).
Gate E and the whole suites are run by the launcher afterwards.

Single task, resolved from the user's free-form ask (not a plan file, not TODO tags).

## Clarifications

None needed: the issue body fully specifies the formula, parameters (length=100, m=6, delay=1),
output name (`BUBBLEEN_100_6`), NaN rules (warm-up, flat window) and the two named comparators.

## Execution map

Single task, implemented on the main thread (not parallelizable -- one indicator, sequential
touch points). Gated by one Fletcher reviewer subagent per the standard dispatch.

## Files touched

- `pandas_ta/statistics/bubbleen_100.py` (new)
- `pandas_ta/statistics/__init__.py` (scaffolded import line)
- `pandas_ta/__init__.py` (Category line)
- `pandas_ta/core.py` (accessor)
- `tests/test_bubbleen_100.py` (new)
- `docs/BubbleenMeasured.md` (new)
- `docs/measure_bubbleen_100.py` (new)
- `docs/measure_bubbleen_100_cpu.py` (new)
- `docs/IndicatorDictionary.md` (regenerated)
