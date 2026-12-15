# Task 01 -- VDU-5-50 port (issue #476)

## Implementation summary

Scaffolded with `python docs/new_indicator.py volume vdu`, then wrote `pandas_ta/volume/vdu.py`
(min-over-5 / mean-over-50 volume ratio, mirroring `maxvol_adv`'s structure), fixed the
scaffold's generic `close`/`length` signature to the issue's `volume`/`short`/`long` in both
`vdu.py` and the `core.py` accessor, wrote `tests/test_vdu.py` (15 tests: hand-computed,
independent-loop, zero-volume, zero/negative-average, short>long, edge-case warm-up/NaN
propagation, causality mutants + future-perturbation leak test, scale-free x8/x64/x10/x3.7,
not-constant, wiring), regenerated `docs/IndicatorDictionary.md`, wrote three scratch measurement
scripts (`docs/measure_vdu.py`, `docs/measure_vdu_cpu.py`, `docs/measure_vdu_cpu_values.py`) to
produce the numbers the receipt cites, and wrote `docs/VduMeasured.md`.

## Review round 1

```
VERDICT: REVISE
FINDINGS:
  - severity: CRITICAL
    location: docs/VduMeasured.md:53-58 (Gate F section, "Result: **1 failed, 2068 passed, 7 skipped.**")
    problem:  The receipt claims the cited 8-module command produces "1 failed, 2068 passed,
              7 skipped". Running that exact command on this working tree gives "1 failed, 2083
              passed, 7 skipped" -- 2068 was the pass count for the other 7 modules WITHOUT
              tests/test_vdu.py's own 15 tests (which the same receipt separately states pass as
              "15 passed" two lines later).
    fix:      Re-run the exact cited pytest command, paste the real result, and correct the
              figure so it is internally consistent with the "15 passed" test_vdu.py-alone figure.
SUMMARY: Code, wiring, and test arithmetic all check out; the one CRITICAL is a wrong headline
number in the receipt -- the entire point of a Measured.md.
```

Fix applied: `docs/VduMeasured.md` Gate F number corrected from 2068 to 2083 (verified by
re-running the exact cited command: `1 failed, 2083 passed, 7 skipped, 3380 warnings`).

## Review round 2

```
VERDICT: PASS
FINDINGS: (none)
SUMMARY: The Round 1 fix holds and reproduces exactly; every other number in the receipt was
independently re-verified against a fresh run of its cited script/command, including the
2083 - 15 = 2068 cross-check. No residual inconsistency.
```

## Status: PASS (round 2 of 3 max)
