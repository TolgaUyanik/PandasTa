# Summary

| task | status | rounds | files touched | follow-ups |
|---|---|---|---|---|
| Fix pre-push gate findings in `docs/AstochErMeasured.md` | PASS | 1 | `docs/AstochErMeasured.md` | none |

5 findings from the round-1 pre-push review gate (2 MAJOR, 1 MINOR, 2 NIT) were all
fixed in `docs/AstochErMeasured.md`, each verified against the raw Gate E run files
and the committed ledger row rather than re-typed. The gate reviewer PASSed round 1
with one further stylistic NIT, which was also fixed (cheap, safe, no numbers
changed). Required test modules
(`test_readme_counts`, `test_altport2_ports`, `test_wiring_accessors`,
`test_ml_companions`, `test_gate_e_ledger`, `test_pine_coverage_csv`,
`test_prose_counts_match_the_csvs`) pass unchanged: `1813 passed, 7 skipped`.
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` is green
because the ledger row for `astoch_er` already exists and is recorded STRUCK; it is
not the "Gate E owed" case described in this session's rules (that applies before a
row exists).
