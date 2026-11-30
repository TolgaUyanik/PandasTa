# Task: fix pre-push gate findings against docs/Macp21030Measured.md

## Implementation

Applied the gate's five findings to `docs/Macp21030Measured.md` and
`docs/reviews/auto-2026-11-30-macp2-10-30/99-summary.md`:

- MAJOR (Gate C row): replaced "synthetic only ... Real-data counts owed" with the
  measured real-data counts from `docs/gate_e_ledger.csv`'s `macp2_10_30` row
  (396,357 of 398,849 pooled bars non-NaN over 89 frames, 396,342 of those non-zero),
  Result column changed to "pass (synthetic + real, from the Gate E run)".
- MINOR (Gate A citation): added a new "The formula, as it was implemented" section
  restating the derivation in prose, citing `git show b7a93e6:pandas_ta/trend/macp2_10_30.py`
  and `git show b7a93e6:tests/test_macp2_10_30.py`.
- MINOR (dead measurement scripts): chose to keep both scripts (not delete, per
  00-manifest.md's assumption) and added a paragraph explaining why this port departs
  from the three prior reverts' precedent.
- MINOR (pooled bars vs. overlap n conflation): changed "89 frames, 687 comparators,
  pooled n = 396,357" to "89 frames, 687 comparators, pooled bars 398,849, overlap
  n = 396,357".
- NIT (99-summary.md): appended "Superseded 2026-11-30 — Gate E STRUCK, port reverted
  in `5fb3020`; see `docs/Macp21030Measured.md`."

Verified every number against `docs/gate_e_ledger.csv`'s `macp2_10_30` row before
writing it. Ran the required test subset after each edit:

```
python -m pytest -q tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

1815 passed, 7 skipped (expected — see CLAUDE.md "Known breaks"), both times.

## Review round 1

VERDICT: REVISE

FINDINGS:
  - severity: MAJOR
    location: docs/Macp21030Measured.md:19-26 (the "kept, even though both now import the deleted module" paragraph)
    problem:  The paragraph claimed the Gate A loop at docs/measure_macp2_10_30.py:47-51 "is the one place in the tree the formula still executes end to end." False: the same script's top-level line 18 imports the deleted module and raises ModuleNotFoundError before main() is reached, directly contradicting the adjacent sentence that the scripts "cannot run."
    fix:      Stop claiming present-tense execution, or make it literally true by editing the script. Chose the former: reworded to describe the loop as a runnable-looking restatement of the formula, not something that currently executes.
SUMMARY: Four of five round-1 findings genuinely fixed and verified field-for-field against the ledger row; the fixer's own new prose (the keep-vs-delete justification) made a false claim about the kept script's current behavior.

Fix applied: reworded the paragraph to stop claiming the loop "executes end to end," stating instead that it "states the formula as runnable Python" without claiming the surrounding script currently runs.

## Review round 2

VERDICT: REVISE

FINDINGS:
  - severity: MAJOR
    location: docs/Macp21030Measured.md:21-23
    problem:  The reworded sentence generalized "both [scripts] import the deleted module at their top level ... and crash with ModuleNotFoundError" — false for the second script. docs/measure_macp2_10_30_cpu.py does not import the deleted module at all; it runs its own CPU-dispatch setup to completion and only fails later inside pytest.main() with a collection error ("file or directory not found"), not a ModuleNotFoundError.
    fix:      Split the sentence per script instead of using "both".
SUMMARY: The round-1 contradiction is gone, but the fix traded one false claim for an adjacent one by over-generalizing across two scripts with different, unverified failure modes.

Fix applied: ran both scripts (`python docs/measure_macp2_10_30.py`, `python docs/measure_macp2_10_30_cpu.py`) to observe their actual failure modes, then rewrote the paragraph to describe each separately: script 1 crashes with ModuleNotFoundError at line 18 before main(); script 2 runs its setup to completion and fails inside pytest.main() with a "file or directory not found" collection error.

## Review round 3

VERDICT: PASS

FINDINGS: (none)

SUMMARY: Both scripts' described behavior verified by actually running them: script 1's traceback matches line 18 / ModuleNotFoundError exactly; script 2 prints its CPU-dispatch setup to completion then fails with the exact pytest collection error string claimed. Line number 18 confirmed against the file. No new defects. Round-1 MAJOR resolved.

## Status

PASS at round 3 (of the 3-round cap). Task complete.
