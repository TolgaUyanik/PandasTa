# Summary — basedepth (BASEDEPTH-35, issue #464)

| task | status | rounds | files touched | follow-ups |
|---|---|---|---|---|
| basedepth (BASEDEPTH-35) | PASS | 2 (1 REVISE + 1 PASS) | `pandas_ta/performance/basedepth.py` (new), `pandas_ta/performance/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py`, `tests/test_basedepth.py` (new), `docs/measure_basedepth.py` (new), `docs/measure_basedepth_cpu.py` (new), `docs/BasedepthMeasured.md` (new), `docs/IndicatorDictionary.md` | Launcher's Gate E run; receipt session records the ledger row and the Gate E attribution numbers, including confirming whether `RD_DIP_DEPTH_10_25_10_25` is in the harness's own comparator set. |

Run folder: `docs/reviews/auto-2026-12-03-basedepth-35/` (`00-manifest.md`, `01-basedepth.md`,
this file).

One task, resolved hands-off end to end. Round 1 caught a real correctness bug (the
running-max shortcut silently wrong, not NaN, on a negative-low window — a case the issue's
own "equivalent form" wording glosses over); round 2 confirmed the fix was real, not cosmetic.
No task file with a status convention exists for this single free-form ask (not a `TODO.md`/
board task), so there is nothing to write back beyond this run folder.
