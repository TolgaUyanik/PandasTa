# MEDBRP-60 -- pre-push review gate round 1 fixes

Task: fix every CRITICAL and MAJOR finding of the pre-push review gate (round 1 of 3, HEAD
`1414db9ccc5a`), fix MINOR/NIT only when cheap and safe.

## Round-1 pre-push gate findings (verbatim)

VERDICT: REVISE

- MAJOR `tests/test_medbrp_60.py:168-178` -- Gate D's single 4-way tolerance test permits the
  column's own quantum (1/60), so it would pass a build whose count flips by one at every bar
  under rescale, even though Section D measured bit-identical at all four scales.
- MAJOR `docs/measure_medbrp_60.py:152` / `docs/MedBrp60Measured.md:67-80` -- the issue's third
  owed rho (vs `NM_PRICE_DENSITY_10`) is a NaN cell because the synthetic proxy (`high = low =
  close`) makes that comparator's numerator identically 0.
- MINOR `pandas_ta/statistics/medbrp_60.py:99-101` -- docstring says "roughly 2 of the 60 points"
  where the ladder arithmetic gives 12.
- MINOR `docs/MedBrp60Measured.md:61-65,108-120` -- Gate C owes real-data fire counts; the receipt
  states only synthetic counts.
- NIT `pandas_ta/statistics/medbrp_60.py:55` -- `valid = np.isfinite(m) & (h > 0.0)` carries a
  dead `isfinite(m)` clause, unlabelled.

## Fixes applied

- **MAJOR 1 (Gate D split)**: `tests/test_medbrp_60.py` -- replaced the single parametrized test
  with `test_power_of_two_scale_is_bit_identical` (k=8.0/64.0, exact equality `(base[m] ==
  scaled[m]).all()`) and `test_other_scales_within_tolerance` (k=10.0/3.7, `tol=TOL`=1e-9), both
  checking NaN-mask equality. Updated the module header docstring to say "bit-identical under
  x8/x64 and within tolerance under x10/x3.7" instead of the old blanket tolerance claim.
- **MAJOR 2 (third rho)**: `docs/measure_medbrp_60.py`, `section_f_rho_against_comparators` --
  changed the proxy band from `high = low = close` to `high = close * 1.002`, `low = close *
  0.998` (close itself unchanged). Reran the script: NM_PRICE_DENSITY_10 rho -0.0695 (n=1941),
  C22MODE10_100 -0.2154 (n=1900, was -0.2154), TTR_SNR_20 0.0639 (n=1941, was 0.0622). Updated
  `docs/MedBrp60Measured.md` Section F's table and dropped the degeneracy postmortem paragraph.
- **MINOR (Gate C real counts)**: added "398849 pooled bars over 89 frames; 393598 non-NaN, 393350
  of those non-zero" to the Gate C paragraph in `docs/MedBrp60Measured.md`, verified against
  `docs/gate_e_ledger.csv`'s `medbrp_60` row fields (`pooled_bars`, `non_nan`, `non_zero`,
  `n_frames`). After the round-2 gate (below) flagged that the figures belonged in the `## Gate E`
  section too (the section a reader actually consults for Gate-E-run facts), added the same line
  there as well.
- **MINOR ("2 of 60") and NIT (dead clause)**: **not applied.** Both findings anchor in
  `pandas_ta/statistics/medbrp_60.py`, whose current byte content is pinned as `module_sha1` in
  the already-recorded, SHIP-verdict Gate E ledger row (`docs/gate_e_ledger.csv`, run
  `is500-medbrp_60-82c71734`). Editing the file -- confirmed empirically -- makes
  `tests/test_gate_e_ledger.py::test_row_still_describes_its_module[medbrp_60:MEDBRP_60]` fail
  locally (it only skips under CI's `GATE_E_PENDING_OK=1`), stranding the row as stale with no way
  for this session to re-run Gate E (launcher-only) and re-record it. Reverted both edits back to
  the committed text; logged both as an explicit "owed, not yet applied" note in
  `docs/MedBrp60Measured.md`'s Gate E section instead, naming the exact lines and the reason, so a
  future commit that re-runs Gate E for this module can pick them up in the same commit as the
  re-record.
- ASSUMPTION: "fix MINOR/NIT only when cheap and safe" reads safe as "does not break a passing
  gate or invalidate a recorded measurement" -- not merely "small diff". A one-line docstring
  wording fix is cheap in isolation but not safe here, since it desynchronizes a GitHub-pull
  ledger row from the code it was measured against.

## Review round 1 (this fix)

VERDICT: PASS
FINDINGS:
  - severity: MINOR
    location: pandas_ta/statistics/medbrp_60.py:99-101
    problem: round-1's MINOR survives verbatim (confirmed unedited against HEAD and confirmed
      load-bearing against the ledger's module_sha1).
    fix: file a one-line owed-item tracking that the wording fix and a Gate E re-record must land
      together.
  - severity: NIT
    location: pandas_ta/statistics/medbrp_60.py:55
    problem: same deferral, same verified constraint, no comment marking it deliberate.
    fix: bundle with the fix above in the same future commit; add a one-line marker to the receipt
      now.
  - severity: NIT
    location: docs/MedBrp60Measured.md:99-111
    problem: the real-data fire counts landed in the Gate C paragraph, not the Gate E section
      round 1 named.
    fix: add the same clause to the Gate E paragraph itself.
SUMMARY: Both MAJORs genuinely closed and verified by rerun (Gate D's split test matches
CLAUDE.md's literal row; the new proxy band's rho/n figures reproduce exactly from
`python docs/measure_medbrp_60.py`; the Gate C real-data counts check out byte-for-byte against
`docs/gate_e_ledger.csv`). The two deliberately-skipped MINOR/NIT findings are confirmed unedited
and confirmed load-bearing against the ledger's module_sha1 pin -- a legitimate deferral, not a
dodge -- but were shipping with no tracking artifact forcing their return, which the owed-item note
above now fixes.

### Fixes applied (round 2 of this gate)
- Added the fire-count line to the `## Gate E` section itself (not only Gate C).
- Added the "owed, not yet applied" tracking note for the two deferred findings to the Gate E
  section, naming both lines and the reason, so a future Gate-E-re-record commit picks them up
  together.

## Outcome

PASS (round 1 of this fix-gate; verified by rerun of the required test subset: 1 failed
(`test_every_indicator_that_needs_a_row_has_one`, naming `['ovlp']` -- pre-existing, unrelated),
2311 passed, 7 skipped).
