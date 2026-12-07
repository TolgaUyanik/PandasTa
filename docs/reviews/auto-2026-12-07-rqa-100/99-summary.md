# Run summary — rqa-100 (2026-12-07)

| Task | Status | Rounds | Files touched | Follow-ups |
|------|--------|--------|---------------|------------|
| RQA-100 | PASS | 3 | `pandas_ta/statistics/rqa_100_3.py` (new), `tests/test_rqa_100_3.py` (new), `docs/measure_rqa_100_3.py` (new), `docs/measure_rqa_100_3_cpu.py` (new), `docs/RqaMeasured.md` (new), `pandas_ta/__init__.py`, `pandas_ta/core.py`, `pandas_ta/statistics/__init__.py`, `docs/IndicatorDictionary.md` | Gate E owed (launcher runs it); pre-existing `ovlp` ledger gap noted, out of scope, left untouched |

Task-file write-back: skipped — no local task-file convention applies (this is an issue-solver
headless run against GitHub issue #505, not a TODO.md-tracked task).

## What round 1 and round 2 caught

Both REVISE rounds were the same category of defect: a Spearman-rho count ("9 of 10 GBM seeds at
or above the 0.90 redundancy line") that was simply miscounted — the true count is 6 of 10 — and
that false count was the headline evidence behind the decision to ship `RQADET_100_3` only and not
`RQALAM_100_3`. Round 1 caught it in three places (two docstring copies, one receipt section);
round 2 caught a fourth, missed copy in the receipt's closing summary. Round 3 confirmed, via an
independent repo-wide grep and hand-recomputation of mean/median from the raw seed values, that no
further stray copy exists and all four corrected locations now agree. The ship-DET-only decision
itself survived the correction: mean 0.9070 and median 0.9073 across the 10 GBM-noise seeds still
sit almost exactly on the 0.90 line, so the softer "6 of 10 individually clear it" framing still
supports the same call, honestly stated.

Gate A (the recurrence-matrix formula and the lmin=2 line-counting shortcut), causality, and
scale-free claims were not touched by any finding across all three rounds.
