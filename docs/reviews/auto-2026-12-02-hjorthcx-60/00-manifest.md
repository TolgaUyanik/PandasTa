# Manifest — HJORTHCX-60 (issue #454)

Mode C, single free-form task, 2026-12-02.

## Task

HJORTHCX-60: port the indicator of issue #454 through Gates A-D, the wiring,
the tests and `docs/<Name>Measured.md`, per the issue and the issue-solver
system prompt's rules. Gate E and the whole suites are run by the launcher
afterwards.

## Clarification (Phase 2)

None needed — the issue text fully specifies the formula, the window, the
parameter, the output name and the NaN rule; the issue-solver system prompt
fully specifies the Gate E / whole-suite deferral and the file-scope limits.

## Execution map (Phase 3)

One task, no parallel candidates: main thread.

1. Scaffold the five wiring touch points with `docs/new_indicator.py statistics hjorthcx_60`.
2. Write the indicator (`pandas_ta/statistics/hjorthcx_60.py`), fixing the
   scaffold's naive column-name template (`HJORTHCX_60_{length}` ->
   `HJORTHCX_{length}`).
3. Write `docs/measure_hjorthcx_60.py` (Gate A-D measurements, the
   TS_AC1_60/TS_AGGAC_60_10 disclosure the issue asks for by name, guards,
   cost) and run it.
4. Write `tests/test_hjorthcx_60.py` (mutant Gate B, scale-free Gate D,
   reachability Gate C, the issue's own worked examples, NaN rules, wiring).
5. Write `docs/measure_hjorthcx_60_cpu.py` (CPU-feature-disabled rerun) and
   run it.
6. Regenerate `docs/IndicatorDictionary.md`.
7. Write `docs/HjorthComplexity60Measured.md` (the receipt), Gate E section
   marked pending per the issue-solver rules.
8. Gate with a Fletcher reviewer (Explore subagent, read-only).
