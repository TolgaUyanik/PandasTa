# Task — fix pre-push review gate round 1 findings (issue #439)

## Round 1

Implemented (see `00-manifest.md` for the full list): rewrote the Gate C row to carry
the real-data counts and drop the "owed" contradiction, fixed the "six"->"seven"
hand-computed-case count in `docs/SeasonsMeasured.md` and `tests/test_seasons.py`,
replaced the Gate B row's unsupported "caught on every cut it can reach" with the
actual mechanism, appended the `0 < fires < n` leg to the Gate D row, added the
uniform-per-frame figure to the Gate E row and disclosure paragraph, and clarified the
Wiring section's `ORD` tag against the cyclic-label docstring claim.

Verification:

    python -m pytest -q tests/test_seasons.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
    -> 1 failed, 2184 passed, 7 skipped (the 1 failure: pre-existing unrelated 'ovlp' ledger row, expected)

Gate (Fletcher, Explore, read-only):

```
VERDICT: REVISE
FINDINGS:
  - severity: MAJOR
    location: docs/SeasonsMeasured.md:35 (Gate D row, `0 < fires < n` clause)
    problem:  The clause cited `test_produces_values_and_is_not_constant` for a 1,000-bar
      synthetic count AND a real-data count it never measures -- that test runs a 600-bar
      walk and asserts only nunique() > 1.
    fix:      Split the citation: the 966-of-1,000 figure belongs to
      `test_warmup_and_value_spread_measured_on_a_1000_bar_walk`; the real-bar figure has
      no committed test behind it and the row should say so.
  - severity: MINOR
    location: docs/reviews/auto-2026-12-06-seasons-439/99-summary.md:5 and 01-seasons.md:37
    problem:  Both still read stale open items with no pointer to their later closure.
    fix:      Drop a new file in the same folder pointing at the later fix.
SUMMARY: (abridged -- see tool transcript) the Gate C fix, Gate B mechanism, uniform-frame
figure and Wiring/ORD clarification all held up; the Gate D citation was wrong and the
stale review-folder pointer was missing.
```

## Round 2

Applied both fixes: corrected the Gate D row's citations (split the 1,000-bar synthetic
figure to its real test, flagged the real-bar figure as ledger-only / untested); added
`docs/reviews/auto-2026-12-06-seasons-439/02-resolution.md` (new file, no edits to the
frozen `99-summary.md`/`01-seasons.md`).

Verification: re-ran the same command above -> 1 failed (same pre-existing 'ovlp'), 2184
passed, 7 skipped.

Gate (Fletcher, Explore, read-only):

```
VERDICT: PASS
FINDINGS: (none)
SUMMARY: Gate D row now cites the right test for the right number and correctly flags
the real-bar figure as ledger-only. 02-resolution.md points precisely at what closed
and where, without touching the frozen files. "That was acceptable. Barely."
```

PASS after round 2 of the allowed 3. Task closed.
