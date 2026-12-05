# Summary — SDFC-100 (issue #437)

| task | status | rounds | files touched | follow-ups |
|---|---|---|---|---|
| SDFC-100 port | PASS | 2 | `pandas_ta/statistics/sdfc_100.py`, `tests/test_sdfc_100.py`, `docs/Sdfc100Measured.md`, `docs/measure_sdfc_100_scratch.py`, `docs/measure_sdfc_100_cpu.py`, `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py`, `docs/IndicatorDictionary.md` | Gate E (launcher); ledger row + Gate E numbers (receipt session) |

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
