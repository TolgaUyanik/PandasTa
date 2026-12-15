# Run summary — ATTEN-100

| task | status | rounds | files touched | follow-ups |
|---|---|---|---|---|
| ATTEN-100 | PASS | 2 | `pandas_ta/statistics/atten_100.py` (new), `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py`, `pandas_ta/core.py`, `tests/test_atten_100.py` (new), `docs/AttenMeasured.md` (new), `docs/measure_atten_100.py` (new), `docs/measure_atten_100_cpu.py` (new), `docs/IndicatorDictionary.md` (regenerated) | Gate E (launcher), real-data Gate C, both repos' whole suites (launcher), `docs/gate_e_ledger.py record` + ledger row + Gate E section of `docs/AttenMeasured.md` (a later receipt session) |

No task file with a status convention exists for this issue (it is tracked on GitHub, issue #490,
not in a local `TODO.md`), so there is nothing to write back per Mode C step 14 beyond this folder
itself.

Round 1: REVISE (one MAJOR — unhedged "never" rescale claim in two docstrings, contradicting the
repo's own named dominant-defect pattern). Fixed.
Round 2: PASS (one NIT — incomplete risk-model wording). Fixed anyway.

Verification command (never the whole suite, per the session's rules):

    python -m pytest -q tests/test_atten_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Final result: 1 failed (`test_every_indicator_that_needs_a_row_has_one`, expected — Gate E ledger
row owed to the launcher), 2103 passed, 7 skipped.
`python docs/measure_atten_100_cpu.py` (numpy AVX-512/AVX2/FMA3 disabled): 19 passed.
