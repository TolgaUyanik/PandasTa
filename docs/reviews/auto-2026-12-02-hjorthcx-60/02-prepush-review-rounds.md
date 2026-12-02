# Pre-push review rounds — HJORTHCX-60 (issue #454)

HEAD at start: c431c82 ("record Gate E ledger row, SHIP max |rho| 0.2680 vs mad_pct").

## Round 1 (given verbatim in the invocation)

VERDICT: REVISE — 1 MAJOR, 4 MINOR, 1 NIT. All fixed:

- MAJOR: `docs/HjorthComplexity60Measured.md` Gate F said the ledger test
  "fails... Gate E owed" when HEAD's commit c431c82 already recorded the
  ledger row and the test passes; Disclosure closer was stale future tense.
  Fixed: past-tense Gate F note + re-run count (2,004 passed, 0 failed);
  Disclosure closer rewritten to point at the already-recorded Gate E
  section.
- MINOR: test docstring misattributed 4.441e-16 (A5's number) to the A2
  `sliding_window_view` oracle. Fixed: A2 now cites 4.440892e-15, A5 keeps
  4.441e-16.
- MINOR: Disclosure invented a "0.95" restatement threshold absent from
  CLAUDE.md. Fixed: states the real bands (0.76/0.80/0.90), says they govern
  Gate E's 687 comparators not pandas_ta siblings, notes where 0.876-0.927
  would land if they did apply.
- MINOR: Gate C/E never stated the real-data fire count available in the
  launcher's `overlap_max.csv`. Fixed: added the 393,509/398,849 line with
  the 89x60 warm-up arithmetic.
- MINOR: dead code in `docs/measure_hjorthcx_60.py` gate_a/A4 (`simple_module_v0`,
  `scalar_simple` loop, duplicate `n` print, `import math` inside a loop).
  Fixed: deleted, hoisted the import.
- NIT: "four" rolling-variance passes (should be three); Guards section
  skipped Guard 2; "35 offsets (J = 100..1,499, step 40)" overstated the
  range end. Fixed: "three"; Guard 2 line added; range corrected to 1,460.

## Round 2 (dispatched re-review)

VERDICT: REVISE — found 2 new issues the round-1 pass missed:

- MAJOR: `tests/test_hjorthcx_60.py`'s own docstring carried the identical
  stale claim ("...fails for this module -- expected, not a finding") that
  round 1 had already fixed in the receipt file. Fixed: rewritten to past
  tense naming the launcher run id.
- MINOR: `docs/measure_hjorthcx_60.py`'s `gate_b()` printed the offset range
  via `OFFSETS.stop - 1` (1499) instead of the real last swept value (1460),
  contradicting the just-corrected doc line. Fixed: `list(OFFSETS)[-1]`.

## Round 3 (dispatched re-review)

VERDICT: REVISE — found 1 new issue, introduced by the round-2 fix pass:

- MAJOR: Disclosure section stated the `TS_AC1_60` Spearman range as both
  "0.876-0.927" (correct, line 173) and "0.879-0.927" (wrong — 0.879 is only
  the walk value, not the true minimum 0.876 from white-noise) two sentences
  apart. Fixed: both mentions now read "0.876-0.927".

## Round 4 (dispatched re-review — final allowed round)

VERDICT: REVISE — found 1 MAJOR + 1 NIT:

- MAJOR: test docstring claimed x10/x3.7 scale-free tolerance "agree to
  1.07e-14", but the measured ar1 x3.7 value is 1.132427e-14 (~6% higher) —
  1.07e-14 only matched the smaller ar1 x10 value. Fixed: corrected to
  1.13e-14.
- NIT: Cost section's "46-67 ms" range had a lower bound (46) above a
  fresh run's observed minimum (44 ms). Fixed: reworded as host-dependent
  wall-clock, range widened to 44-67 ms.

Both fixes applied and the required test subset re-run green (2,004 passed,
7 skipped, 0 failed). This was round 4 of the 4-round cap (round 1 + 3
re-reviews) set by the project's global review-loop rule — no 5th dispatched
review was run. The fixes are small, mechanical, numeric corrections
verified directly against `python docs/measure_hjorthcx_60.py` output, not
re-verified by a subsequent subagent pass.

## Final state

Files touched this session (uncommitted on top of c431c82, now committed):
`docs/HjorthComplexity60Measured.md`, `docs/measure_hjorthcx_60.py`,
`tests/test_hjorthcx_60.py`.

Required test subset: 2,004 passed, 7 skipped, 0 failed, including
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
(passes — the `hjorthcx_60` ledger row from c431c82 is present).
