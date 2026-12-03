# Summary -- CLMX-120 (issue #465)

| task | status | rounds | files touched | follow-ups |
|---|---|---|---|---|
| CLMX-120 | PASS | 1 | pandas_ta/statistics/clmx.py (new), pandas_ta/statistics/__init__.py, pandas_ta/__init__.py, pandas_ta/core.py, tests/test_clmx.py (new), docs/ClmxMeasured.md (new), docs/measure_clmx.py (new), docs/measure_clmx_cpu.py (new), docs/IndicatorDictionary.md | Gate E run by launcher; receipt session records the ledger row afterward |

No escalations. Fletcher's review passed on round 1 with zero findings.

Required test command, this session (`python docs/measure_clmx_cpu.py disable pytest` for the
CPU-feature variant covered separately in `docs/ClmxMeasured.md`):

```
python -m pytest -q tests/test_clmx.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py \
    tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result: 2,012 passed, 7 skipped, 1 failed (the expected Gate-E-owed ledger failure).
