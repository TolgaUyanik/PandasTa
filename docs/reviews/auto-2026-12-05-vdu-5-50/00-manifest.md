# VDU-5-50 -- auto run manifest

## Task

Port the indicator of issue #476 ("VDU_5_50" -- O'Neil volume dry-up: the quietest volume of the
last 5 bars over the 50-bar average volume) through Gates A-D, the wiring, the tests and
`docs/VduMeasured.md`, per the issue body and the session's system-prompt rules. Gate E and the
whole test suites are run by the launcher afterward, not this session.

Source: `/brutally-honest-review --auto "VDU-5-50: port the indicator of issue #476 ..."`.

## Clarifications (Phase 2)

None needed. The issue body fixes the formula, parameters (short=5, long=50), output name
(`VDU_5_50`), category (volume), and the NaN rules exactly; the session's system prompt fixes
which files may change, the shell command allowlist, the CPU-feature test requirement, and that
Gate E/whole-suite runs are the launcher's job, not this session's. No ambiguity surfaced during
implementation.

ASSUMPTION (conservative reading, logged per Mode C rules): the issue does not state what happens
when `short > long`; `maxvol_adv` (the mirror indicator named in the issue) handles this by letting
whichever window is longer set the warm-up and the NaN-propagation length. `vdu` copies that
behavior rather than rejecting the parameter combination, since the issue gives no reason to
diverge and rejecting would be a new, unstated constraint.

## Execution map (Phase 3)

Single task, main thread (no parallel lane: one indicator touches a fixed, small, overlapping set
of wiring files and there is no independent sub-task to split out).

## Scope touched

- `pandas_ta/volume/vdu.py` (new)
- `pandas_ta/volume/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py` (wiring)
- `tests/test_vdu.py` (new)
- `docs/IndicatorDictionary.md` (regenerated row)
- `docs/VduMeasured.md` (new, receipt)
- `docs/measure_vdu.py`, `docs/measure_vdu_cpu.py`, `docs/measure_vdu_cpu_values.py` (new, scratch
  measurement scripts cited by the receipt)
