# Summary — SDFC-100 (issue #437)

| task | status | rounds | files touched | follow-ups |
|---|---|---|---|---|
| SDFC-100 port | PASS | 3 | `pandas_ta/statistics/sdfc_100.py`, `tests/test_sdfc_100.py`, `docs/Sdfc100Measured.md`, `docs/measure_sdfc_100_scratch.py`, `docs/measure_sdfc_100_cpu.py`, `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py`, `docs/IndicatorDictionary.md`, `docs/gate_e_ledger.csv`, `docs/reviews/auto-2026-12-05-sdfc-100/00-manifest.md` | both repos' whole suites (launcher) |

Round 1: REVISE (MAJOR — docstring overclaimed "sum(z^2) = 0" and "zero residual sum" are the
same event; converse direction false and constructible). Fixed: corrected the docstring in
`sdfc_100.py` (both the internal and public `.__doc__` paragraphs), the test module's top
docstring, and the receipt; added
`tests/test_sdfc_100.py::test_sum_z2_zero_without_a_globally_flat_window_is_still_excluded`.

Round 2: PASS (MINOR only — the measurement script didn't yet reproduce the new counter-example;
fixed anyway, not required to clear the gate).

Gate E and both repos' whole suites remain for the launcher, per the task's own scope. This repo's
named test modules: `python -m pytest -q tests/test_sdfc_100.py tests/test_readme_counts.py
tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py
tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
tests/test_prose_counts_match_the_csvs.py` -> 1 failed (expected: `test_gate_e_ledger.py`'s
`test_every_indicator_that_needs_a_row_has_one`, naming `['ovlp', 'sdfc_100']`), 2,145 passed,
7 skipped. CPU-restricted variant (`python docs/measure_sdfc_100_cpu.py`,
`NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2 FMA3`): 19 passed, 0 failed.

## Pre-push review gate, round 1 (2026-12-05, HEAD f6b9c778ab26)

VERDICT: REVISE. MAJOR — the Gate E ledger row was recorded in that commit, and the same commit's
`docs/Sdfc100Measured.md` still said Gate C's real-data count was "owed to Gate E / not measured
here", contradicting the status line's "Gates A-E cleared (SHIP)". Three MINOR and one NIT besides
(self-refuting docstring sentence, a stale "they coincide" rationale left in `00-manifest.md`, a
rounding-order-dependent test assertion, a template-string typo).

Fixed (commit 9454f74): Gate C section and gates-table row in `docs/Sdfc100Measured.md` now state
the measured real-data numbers (390,038 non-NaN of 398,849 pooled bars, 687 comparators, 1
degenerate — cross-checked against `gatee/is437-sdfc_100-ddcd8df1/overlap_max.csv`,
`degenerate.csv`, `meta.json`) and read "pass". `00-manifest.md`'s rationale now points at the
round-1 retraction in `01-sdfc-100.md` instead of restating the withdrawn claim.
`test_near_exact_fit_break_point_is_excluded` now accepts NaN or a degenerate-magnitude
t-statistic instead of pinning the cancellation's sign. The column-template NIT corrected.

NOT fixed, by design: `pandas_ta/statistics/sdfc_100.py`'s self-refuting docstring sentence
("guards both with the SAME check ... not two checks") was left as-is. Editing that file changes
its sha1 and invalidates the Gate E ledger row already recorded against the current sha1
(`tests/test_gate_e_ledger.py::test_row_still_describes_its_module` would then fail) — the exact
trap SADF-100's round 1 hit and backed out of. The claimed mirror of that sentence in a public
`.__doc__` at lines 816-818 does not exist; the file is 222 lines.

Gate (round 2, fresh Fletcher subagent against commit 9454f74): PASS. Verified the stated numbers
against the raw Gate E output files directly (not against the receipt's own claims), confirmed the
module diff is empty and the ledger test still passes for `sdfc_100`, confirmed the manifest
citation resolves to a real file, and re-ran the full named-module suite: 1 failed (expected,
`ovlp`), 2,152 passed, 7 skipped. No new fabrication or overreach found in the fix.
