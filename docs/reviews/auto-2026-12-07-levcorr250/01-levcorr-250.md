# Task: LEVCORR-250 (issue #499)

## Implementation log

1. Scaffolded the five touch points with `python docs/new_indicator.py statistics levcorr_250`.
2. Implemented `levcorr_250` as a vectorised prefix-sum Pearson correlation (no tunable `length`
   parameter -- the issue fixes `W = 250`, `tau = 1..5`): computed rolling sums of `r`, `r^2`,
   `r^4` and the tau-shifted cross term `r[t] * r[t+tau]^2` via `np.cumsum`, deriving each lag's
   Pearson correlation from the sum identities, then taking the plain (not `nanmean`) mean of the
   five lags so any one lag's zero-variance NaN propagates to the whole bar, per the issue's own
   rule.
3. **Bug found and fixed during self-measurement**: the first cut used plain `np.cumsum` on raw
   `r`/`r^2`/`r^4`. A single non-finite return poisons every later cumulative-sum entry (`NaN - NaN
   = NaN`, not a cancellation), so a bad close at position 400 of a 1200-bar frame corrupted 800
   downstream bars instead of the expected 251. Fixed with the "safe" (zero-substituted) sums plus
   a separate bad-return-count prefix sum per sub-range, mirroring `hill_250`'s device for its
   sliding windows -- re-measured at exactly 251 affected bars after the fix.
4. Wrote `tests/test_levcorr_250.py` (16 tests: Gate A loop-oracle match, hand-built
   constant-return NaN case, future-perturbation + write-index mutant for causality, x8/x64/x10/x3.7
   scale-free, NaN-until-251-closes, bad-close blanking, flat-window, wiring).
5. Wrote `docs/measure_levcorr_250.py` (the receipt's source of every number) and
   `docs/measure_levcorr_250_cpu.py` (CPU-dispatch variant: `AVX512F AVX512_SKX AVX2 FMA3`
   disabled -- 16/16 pass).
6. Regenerated `docs/IndicatorDictionary.md` -- only the `levcorr_250` row and its shortlist line
   added, nothing else moved.
7. Wrote `docs/Levcorr250Measured.md` with every number traced to a command, including the Section
   F synthetic-proxy rho against the three named comparators, and `Gate E: pending, run by
   issue-solver after this session` per the launcher override.
8. Ran the named Gate F subset: 1 failed (`test_every_indicator_that_needs_a_row_has_one`, naming
   `['levcorr_250', 'ovlp']` -- both expected/owed, not findings), 2296 passed, 7 skipped.
9. After the launcher's Gate E run, 35fe0bb replaced the receipt's Gate E section with the measured
   `is499-levcorr_250-a45fc9d0` numbers (SHIP, max|rho| 0.2403) and recorded the ledger row -- the
   receipt no longer says "pending", and the Gate F paragraph above describes the branch state as of
   item 8, not HEAD (see the pre-push review round 1 fix for the re-run at HEAD).

## Gate (Fletcher reviewer, Explore subagent, round 1)

VERDICT: **PASS**

FINDINGS:
- NIT -- `docs/measure_levcorr_250.py` section_g_edge_cases / receipt Section G: the
  "alternating-zero-return" fixture doesn't actually force any tau's sd to 0 (measured result is
  finite, -0.0388), so it's a non-event dressed as an edge case, though the receipt is honest about
  that. Not acted on: the constant-return fixture already proves the NaN branch; a second,
  non-forcing fixture is informative but not load-bearing, and the reviewer's own fix suggestion
  ("delete it or replace it") is optional polish, not a correctness gap.
- NIT -- stylistic: the bad-close-propagation comment in `levcorr_250.py` is three lines where
  `hill_250.py`'s analogous comment is one. Not acted on: correctness over terseness here, and the
  reviewer flagged it as not worth a standalone edit.

Both findings are NIT-severity by the reviewer's own gate rule (CRITICAL/MAJOR force REVISE; NIT
does not). No fixes required before shipping.

SUMMARY (reviewer, verbatim): "The algebra is right -- I re-derived the prefix-sum Pearson
correlation by hand, index range by index range, and the tau-shifted cross term lines up exactly
with the ranges the bad-count mask covers, so the 'bad_x==0 & bad_y==0 is sufficient' comment is
true, not just asserted. Causality is correct and the mutant test actually breaks when exercised
(confirmed by running it). Every number in docs/Levcorr250Measured.md reproduces bit-for-bit
against a live run of docs/measure_levcorr_250.py and the named Gate F subset (1 failed/2296
passed/7 skipped, failure naming exactly `['levcorr_250', 'ovlp']`) -- nothing invented, nothing
stale. Wiring is minimal and correct with no leftover scaffold cruft (no spurious `length` param),
docstring attribution matches the issue's own citation discipline, and scope is contained to the
nine expected files with only two lines added to IndicatorDictionary.md. Ship it."

## Status: PASS, round 1. Done.
