# Run manifest — SEASONS pre-push gate round 1 fixes (issue #439)

## Task

Fix every CRITICAL and MAJOR finding of the pre-push review gate (round 1 of 3,
HEAD `a92101f753b8`), quoted verbatim in the invocation. Fix MINOR/NIT findings only
when cheap and safe. Verify with the named PandasTa test modules, never the whole
suite (the launcher runs that).

## Clarifications

None needed — the gate's findings named exact file/line locations and concrete fixes.
One constraint not in the gate's own text: this worktree's own operating rules (the
issue-solver system prompt) allow only *new* files under `docs/reviews/**`, never edits
to an existing one. Two of the gate's MINOR fixes named existing files there
(`docs/reviews/auto-2026-12-06-seasons-439/99-summary.md` and `01-seasons.md`) as
locations to change. Conservative reading: leave those two files untouched (they are
historical run records, not the receipt itself) and apply the substance of the fix
to the actual receipt (`docs/SeasonsMeasured.md`) and the test docstring
(`tests/test_seasons.py`), which both files may be edited. Logged as an ASSUMPTION.

## Execution map

One task, single file set already edited this session (`docs/SeasonsMeasured.md`,
`tests/test_seasons.py`), both small and sequential — main thread, no parallel lanes.

## Findings addressed

- MAJOR: Gate C row said real-data counts were owed while "To close" claimed all
  gates cleared. Fixed: Gate C row now states the real counts (395,823 of 398,849
  pooled bars non-NaN, all non-zero, from the Gate E run already in the ledger row).
- MINOR: "Six hand-computed cases" undercounted; the suite has seven
  `test_hand_computed_*` functions. Fixed in `docs/SeasonsMeasured.md` and
  `tests/test_seasons.py`'s docstring. NOT fixed in the two `docs/reviews/auto-.../`
  files per the ASSUMPTION above.
- MINOR: Gate B row overclaimed "caught on every cut it can reach" without
  evidence the 8 silent cuts are unreachable rather than undetected. Fixed: replaced
  with the actual mechanism (a cut is only visible when the perturbation flips the
  discrete code at that bar).
- MINOR: Gate D row recorded only the rescale-invariance leg, not CLAUDE.md's second
  leg (`0 < fires < n`). Fixed: appended the already-measured figures.
- MINOR: Gate E disclosure quoted only the 0.0%-at-0.90 figure, omitting that all 89
  frames sit at |rho| >= 0.80 (uniform, not a pooled artefact). Fixed: added the
  per-frame range to both the Gate E row and the disclosure paragraph.
- MINOR: `ORD` tag on a cyclic 4-state code could be misread as asserting
  1 < 2 < 3 < 4. Fixed: the Wiring section now states `ORD` is the nearest tag
  available and that a consumer should one-hot rather than feed it ordered;
  `docs/IndicatorDictionary.md` itself (generated) was left untouched, per the
  gate's own fix instruction.

## Verification run

    python -m pytest -q tests/test_seasons.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
    -> 1 failed, 2184 passed, 7 skipped
    (the 1 failure is tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one,
    naming the pre-existing unrelated 'ovlp' indicator -- expected, named in the invocation)
