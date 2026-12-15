# Run manifest — grimesfree pre-push gate, revise round 1

Mode C (`--auto`, free-form task, single task).

## Task

Fix every CRITICAL and MAJOR finding of the pre-push review gate run against
`HEAD ad1eab3` (round 1 of 3), fix MINOR/NIT only when cheap and safe. Verify
with the named test subset, never the whole suite.

## Clarifications

None needed — findings and fix text were concrete and actionable as quoted.

## Execution map

One task, main thread (overlapping scope: `docs/GrimesfreeMeasured.md` and,
potentially, `pandas_ta/volatility/grimesfree.py`; sequential, no parallel
lane justified).

## Findings addressed (final state, after 3 gate rounds — see `99-summary.md`)

- MAJOR (Gate C real-data firing count missing) — fixed in
  `docs/GrimesfreeMeasured.md` Gate C section: pasted the measured
  `non_nan`/`non_zero` numbers from the Gate E run (24,100 / 397,069 =
  6.07%), plus the Table 7.1 cross-check (3.4% vs 6.07%, ~1.8x).
- MINOR (TR identity vs `non_zero_range` epsilon) — round 1 fixed this in
  `docs/GrimesfreeMeasured.md` Decision 3 ONLY, reasoning that editing the
  shipped module would invalidate the Gate E ledger row's `module_sha1`
  (verified: edit, run `test_row_still_describes_its_module`, it failed,
  reverted). Round 1's gate reviewer called this a MAJOR: the repo has a
  sanctioned precedent for exactly this (`docs/Svdent60Measured.md`,
  "Finding-fix session") — fix the module, delete the stale ledger row,
  revert Gate E to "owed, not failed." Round 2 did that: added the caveat
  to the module's top-level docstring, deleted the `grimesfree` row from
  `docs/gate_e_ledger.csv`. Round 3 hedged the caveat's own "never flipping
  a comparison" absolute (round-2 gate MINOR) to "argued, not measured" in
  both the module and the receipt.
- MINOR (`ema` seed `skipna` exception) — same path: round 1 receipt-only,
  round 2 added it to the module's top-level docstring. Round 2's gate
  reviewer caught that the file has a SECOND docstring
  (`grimesfree.__doc__`, what `help()`/autodoc actually render) whose
  `Returns:` block still carried the old unqualified claim — round 3 fixed
  that block too, then fixed a round-3 gate MINOR (a "see above" pointer
  that resolves to nothing inside `help()`) with a location-independent
  cross-reference.
- NIT (pooled n label) — fixed in `docs/GrimesfreeMeasured.md` Gate E
  section: `397,069 (of 398,849 pooled bars)`.

## Verification (final, round 3)

`python -m pytest -q tests/test_grimesfree.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py`
— **2,014 passed, 7 skipped, 1 failed** (`test_every_indicator_that_needs_a_row_has_one`,
expected: Gate E is owed again since round 2 deleted the stale ledger row).
`tests/test_grimesfree.py` alone: 11 passed, unchanged across all three
rounds — every module edit was comment/docstring-only
(`git diff ad1eab3 -- pandas_ta/volatility/grimesfree.py` touches no
executable line).
