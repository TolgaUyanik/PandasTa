# HILL-250 auto run summary

| task | status | rounds | files touched | follow-ups |
|---|---|---|---|---|
| Port HILL-250 (issue #497) | PASS | 2 | `pandas_ta/statistics/hill_250.py`, wiring (`pandas_ta/__init__.py`, `pandas_ta/core.py`, `pandas_ta/statistics/__init__.py`), `tests/test_hill_250.py`, `docs/measure_hill_250.py`, `docs/measure_hill_250_cpu.py`, `docs/Hill250Measured.md`, `docs/IndicatorDictionary.md` | Gate E ledger row (owner/launcher, after the launcher's Gate E run) |

## Round 1 (REVISE)

MAJOR: the receipt's mutant-leak count ("20 of 20") was asserted but never actually measured by a
committed, re-runnable script. Fixed: added `_leaks()`/`_mutant()` to `docs/measure_hill_250.py`'s
Section C, printing the real module's and the mutant's leak counts; updated the receipt to cite
that printout (measured: mutant live=True, leaked at 20 of 20 offsets, worst|diff|=3.024e-01).

NIT: the review-run folder itself sitting untracked -- not actioned; issue-solver's task rules
require committing it.

## Round 2 (PASS)

Independently rebuilt the mutant from source, reran the measurement script and the named Gate F
subset, and confirmed every number in the receipt now traces to an actual printout. No findings.

Full round reports: `01-hill_250-round1.md`.
