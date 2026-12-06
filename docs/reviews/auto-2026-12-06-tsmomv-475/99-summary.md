# TSMOMV-3 (issue #475) — run summary

| task | status | rounds | files touched | follow-ups |
|---|---|---|---|---|
| tsmomv (#475) | PASS | 3 (REVISE, REVISE, PASS) | `pandas_ta/momentum/tsmomv.py` (new), `pandas_ta/momentum/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py`, `tests/test_tsmomv.py` (new, 15 tests), `docs/TsmomvMeasured.md` (new), `docs/measure_tsmomv.py` (new), `docs/measure_tsmomv_cpu.py` (new), `docs/IndicatorDictionary.md` (regenerated) | Gate E owed — launcher runs `gate_e_overlap.py`, a receipt session records `docs/gate_e_ledger.csv` and fills in `docs/TsmomvMeasured.md`'s Gate E row (pooled/per-frame max ρ, including the issue-named `INTMOM_126_252`/`YTD_RET`/`MTD_RET` comparators) |

Gates A-D cleared on synthetic frames; wiring and the named Gate F test subset green
(1 expected failure: the owed `tsmomv` Gate E ledger row, alongside a pre-existing
unrelated `ovlp` owed row). Gate E and both repos' whole suites are the launcher's.

No task-file write-back: this repo tracks open work in `docs/issues/` (gitignored,
owner-only machine), which this worktree cannot write to or read conventions from beyond
what CLAUDE.md documents; no status convention detected in a trackable file.
