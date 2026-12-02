# Run manifest — ENVK-22

## Task

One task, taken as given (free-form, not a TODO tag): port the indicator of issue #456
through Gates A-D, the wiring, the tests and `docs/ElderEnvelopeMeasured.md`, per the issue
body and the system-prompt rules (Gate E and whole suites run by the launcher afterwards).

## Clarifications (Phase 2)

None asked — the issue body is fully specified (exact formulas, defaults, seeding, warm-up,
column names, and the conditional fallback if Gate E strikes the position column). One
reading is not fully determined by the issue and is logged as an ASSUMPTION, conservative
reading (smaller scope / smaller blast radius):

- **ASSUMPTION:** ship both `ENVPOS_22_100` and `ENVK_22_100` now. The issue's fallback
  ("ship the half-width alone") is conditioned on Gate E striking the position column, and
  Gate E has not run yet (it runs after this session, per the system prompt's override).
  Reverting a column pre-emptively, before it is measured, would be the larger scope change
  (undoing shipped work) relative to shipping both and letting the receipt session revert one
  if Gate E strikes it.
- **ASSUMPTION:** column names encode only `length` and `window`, never `coverage`, because
  the issue states the exact output names `ENVPOS_22_100` / `ENVK_22_100` literally, even
  though this diverges from the fork's general "every parameter is in the name" convention
  (documented as a deliberate deviation in the module docstring and the receipt).

## Execution map

Single task, non-parallelizable (one indicator, sequential Gate A->B->C->D->wiring->tests->
receipt). Main thread, no subagent lanes.

## Files touched

- `pandas_ta/overlap/elder_envelope.py` (new)
- `pandas_ta/overlap/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py` (wiring)
- `tests/test_elder_envelope.py` (new)
- `docs/ElderEnvelopeMeasured.md` (new, receipt)
- `docs/measure_elder_envelope.py`, `docs/measure_elder_envelope_cpu.py` (new, measurement scripts)
- `docs/IndicatorDictionary.md` (regenerated)
