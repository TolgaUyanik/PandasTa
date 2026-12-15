# Task 01 — pre-push gate fix (INCREN-100, issue #498)

## Implementation log — round 1 (fixing the given gate)

Applied the gate's MAJOR fix: rewrote `docs/Incren10022Measured.md`'s Gate F paragraph to the
re-run that actually happened, deleting the false "Gate E pending" / `['incren_100_2_2', 'ovlp']`
claim.

Applied the three MINOR fixes: replaced the stale "revisited once the launcher's run lands"
paragraph with the settled Gate E state; rewrote the two DISPEN/INCREN paragraphs to drop
"answered" and state the issue's removal condition was never evaluable by Gate E (DISPEN_100_2_6
is outside the 687-comparator ladder), not "shown not to track"; fixed the dead commit sha
(`e52d6c6` -> `9eb608a`) in `docs/reviews/auto-2026-12-07-incren-100/01-incren-100.md` and
`99-summary.md`.

Evaluated the NIT (`incren_100_2_2.py:75-76`, clip-before-cast) and deliberately did NOT apply
it: `docs/gate_e_ledger.csv` already carries a `module_sha1` for the as-shipped file from the
launcher's Gate E run; editing the module now would desync that row
(`test_gate_e_ledger.py::test_row_still_describes_its_module` would start failing) for a NIT the
gate itself called "conditionally harmless" today. Logged as an ASSUMPTION: skipping a NIT is
"safe" per the invocation's own instruction ("fix MINOR/NIT findings only when cheap and safe")
when fixing it is not cheap — here it costs an already-recorded Gate E measurement.

Verified: `python -m pytest -q tests/test_incren_100_2_2.py tests/test_readme_counts.py
tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py
tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
tests/test_prose_counts_match_the_csvs.py`: 2294 passed, 1 failed (`['ovlp']`, pre-existing
unrelated gap), 7 skipped.

## Review round 1 — REVISE

```
VERDICT: REVISE
FINDINGS:
  - severity: MAJOR
    location: docs/Incren10022Measured.md:86-87 (Gate F section)
    problem:  Claimed "2287 passed, 1 failed, 7 skipped" for the re-run; the actual command gives
    2294 passed (the new Gate E ledger row adds 7 parametrized test_gate_e_ledger.py cases) --
    the failure-list half of the MAJOR was fixed, the passed-count half was a stale number
    carried from an earlier commit message, not an actual re-run.
    fix:      Write 2294 passed, 1 failed, 7 skipped.
  - severity: MAJOR
    location: docs/reviews/auto-2026-12-07-incren-100/99-summary.md:7-8
    problem:  Untouched by the first fix pass -- still said "2287 passed, 1 failed (expected:
    ['incren_100_2_2', 'ovlp'] owed ledger rows), 7 skipped", contradicting its own table row two
    lines above which already says Gate E ran and shipped.
    fix:      Rewrite to 2294 passed, 1 failed (expected: ['ovlp'], a pre-existing unrelated
    gap), 7 skipped.
SUMMARY: (full text in the session; two of three Incren10022Measured.md findings and the sha fix
were correctly applied; the Gate F passed-count was transcribed from a stale commit message in
both files instead of an actual re-run -- exactly the defect class this whole gate exists to
catch.)
```

## Fix round 2

Re-ran the exact Gate F command at current HEAD, got `2294 passed, 1 failed, 7 skipped`
independently (not trusting the commit message), and wrote that exact number plus the mechanical
reason for the delta from 2287 (7 new parametrized ledger-row test cases) into both
`docs/Incren10022Measured.md` and `docs/reviews/auto-2026-12-07-incren-100/99-summary.md`.

## Review round 2 — PASS

```
VERDICT: PASS
FINDINGS: none
SUMMARY: Ran the exact Gate F command independently: 2294 passed, 1 failed, 7 skipped, sole
failure test_every_indicator_that_needs_a_row_has_one listing ['ovlp']. Both files now state
those exact numbers and no longer contradict themselves or each other. Read the rest of
Incren10022Measured.md, 00-manifest.md and 01-incren-100.md end to end; the two remaining "2287"
mentions in 01-incren-100.md are inside a round-1 implementation log and round-1 review quote,
correctly scoped to history (before the ledger row existed), not stale claims about current
state. No other finding.
```

## Status: PASS (round 2 of this pass; round 1 was the given gate verdict)
