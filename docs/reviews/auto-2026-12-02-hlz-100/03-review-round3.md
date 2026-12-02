# Review round 3 -- Fletcher (Explore subagent), HLZ-100

VERDICT: PASS

FINDINGS:
  - severity: MINOR
    location: tests/test_hlz_100.py (`test_extreme_collapse_bounded_near_recovers_far` docstring)
    problem: "Both numbers have at least 10x headroom" is false for the near bucket (~7.5x, not
      10x), while the receipt's own wording got it right.
    fix: State the real per-bucket figures (~5000x far, ~7.5x near).
  - severity: MINOR
    location: docs/measure_hlz_100.py (`report_hostile_collapse`'s near/far split), mirrored in
      test docstrings, the receipt, and the module docstring
    problem: The "near" bucket is a fixed-distance heuristic, not a direct per-bar check of whether
      that bar's own block spans the collapse; the stronger claim ("the one block whose slice spans
      it") overclaims the classification's precision, even though the measured maxima remain valid.
    fix: Soften every "the one block whose slice spans it" claim to the script's own hedge ("a block
      that may still span it").
  - severity: NIT
    location: docs/Hlz100Measured.md ("Review rounds 2 and 3")
    problem: The receipt's "Round 2"/"Round 3" labels are offset by one from the review-file
      numbering (`01-review-round1.md`, `02-review-round2.md`).
    fix: Add a one-line mapping note, or renumber to match.
  - severity: NIT
    location: pandas_ta/statistics/hlz_100.py (untracked, no prior commit)
    problem: Claims about what changed since round 2 can't be diff-verified pre-commit.
    fix: No action required; commit at natural checkpoints going forward.

SUMMARY: The fix is real. `n1=n2=1200` genuinely clears every block size that can occur
(`_lookback`'s fixed 396, `_window_stats`'s variable up to 400 across `Lb` in [5, 100]); the far
bucket recovers to 1.97e-13 (matching `halflife`'s own disclosed 7.8e-14), and the near bucket's
0.67% bound is real and correctly attributed to a single block's worth of residue, not an unbounded
drift. No CRITICAL or MAJOR. PASS.

## Fixes applied after this PASS (all MINOR/NIT, no re-review needed)

- Corrected the "10x headroom" claim in `test_extreme_collapse_bounded_near_recovers_far`'s
  docstring to the real per-bucket figures (~5000x far, ~7.5x near), matching the receipt.
- Softened "the one block whose slice spans it" to "a block that may still span it" / "close enough
  that its own block may still span it" everywhere it appeared overclaimed: the module docstring
  (`pandas_ta/statistics/hlz_100.py`), both test docstrings
  (`test_large_collapse_matches_oracle`, `test_extreme_collapse_bounded_near_recovers_far`), the
  inline comment at `t_near`, and `docs/Hlz100Measured.md`'s "Hostile input" section (prose and the
  far-bucket headroom figure, corrected from "~1e4x" to the accurate "~5000x").
- Added a numbering-mapping note to `docs/Hlz100Measured.md`'s "Review rounds 2 and 3" header,
  reconciling its offset-by-one convention against this directory's `NN-review-roundN.md` files.
- Re-ran `tests/test_hlz_100.py` after all edits: 21 passed, unchanged.
