# MPDISC-250 — port the matrix-profile discord indicator

Task text (verbatim, from the issue-solver invocation):

> MPDISC-250: port the indicator of issue #501 through Gates A-D, the wiring, the tests and
> docs/<Name>Measured.md, per the issue and the rules in your system prompt (how well the shape of
> the last 10 closes has already occurred earlier in the last 250 bars (low = no earlier analogue,
> a discord).). Gate E and the whole suites are run by the launcher afterwards.

Clarifications / assumptions: see `00-manifest.md`.

## Execution log

- Scaffolded the five touch points with `python docs/new_indicator.py statistics mpdisc_250`.
- Wrote `pandas_ta/statistics/mpdisc_250.py`: W=250/M=10 module constants, 231 non-overlapping
  candidates, population-sd z-normalisation, Pearson correlation via one `einsum` call batched
  over all bars (no per-bar, no per-candidate Python loop).
- First draft used a shared `LN(close)` array; measured (Gate D) that x8/x64 price rescale was
  NOT bit-identical (~1e-14 diffs) and that a fully flat window produced a tiny nonzero
  `.std()` (8.888e-16), which combined with an equally tiny threshold to make the flat-window
  edge case wrongly return 1.0 everywhere instead of NaN.
- Refactored to compute every window's log values as `LN(close / the window's own first close)`
  (the `rd_quadfit_resid_20` / `level_shift_size` ratio-to-first-close device). Re-measured:
  bit-identical at x8/x64, tol ~5.8e-15 at x10/x3.7. Added a `ptp(window) == 0` override to force
  sd to exactly 0 on a fully flat window (carried over from the pre-refactor fix, not re-derived).
- Wrote `tests/test_mpdisc_250.py` (independent Python-loop oracle, mutant, scale, edge cases,
  wiring) and `docs/measure_mpdisc_250.py` / `docs/measure_mpdisc_250_cpu.py`.
- Regenerated `docs/IndicatorDictionary.md`; wrote `docs/MpDisc250Measured.md`.
- Ran the named Gate F subset: 1 failed (`test_every_indicator_that_needs_a_row_has_one`, naming
  `['mpdisc_250', 'ovlp']` -- both Gate-E-owed, expected), 2314 passed, 7 skipped.
- Committed (`a82ba0a`).

## Review round 1

```
VERDICT: PASS
FINDINGS:
  - severity: MINOR
    location: docs/MpDisc250Measured.md:90-100 (also pandas_ta/statistics/mpdisc_250.py:27-37, 82-87)
    problem:  You hand me a story about an 8.888e-16 ghost that supposedly turns the flat-window test into 1.0, and you want me to just nod. I did the arithmetic you dared me to redo instead. Under THIS module's own ratio-to-first-close scheme, a literally-constant close series makes every division x/x land on exactly 1.0 and every log(1.0) land on exactly 0.0 -- IEEE-754 guarantees both, no exceptions. That means `rel` for the flat-window test is bit-for-bit zero from the first element to the last. Standard deviation of an array of exact zeros has nothing to round: 0+0=0, 0²=0, 0/n=0, sqrt(0)=0, every single step, no mantissa drift possible. Rip the ptp guard out of the shipped code today and `test_flat_window_is_nan_everywhere` still passes, because plain `.std()` on all-zero input was NEVER going to return anything but 0. Whatever version coughed up 8.888e-16 was feeding `.std()` a nonzero constant (plain `LN(close)` = ln(100) = 4.605..., repeated, pre-dating the ratio rewrite) -- not the module sitting in front of me. You wrote the receipt like the ghost still haunts this file. It doesn't, and you didn't say so.
    fix:      Either (a) re-run docs/measure_mpdisc_250.py's flat-window section with the ptp override deleted on the CURRENT module and report the actual (zero) delta, replacing the 8.888e-16 claim with an honest note that the guard is not load-bearing for this edge case under the ratio-anchored arithmetic -- or (b) if the number really was measured on a pre-ratio-rewrite draft, say so explicitly instead of letting it read as a property of the shipped file.
SUMMARY: I went through the index arithmetic, the z-normalization, the causality, the scale-free claims, the flat-shape masking, and every number in that receipt by hand, then ran the exact commands you were told to run, and the code does what the issue asked -- W=250, m=10, 231 non-overlapping candidates, population sd, causal write index, bit-identical power-of-two rescale, all of it checks out, and the named Gate F subset failed exactly where it was supposed to (['mpdisc_250', 'ovlp'], 2314 passed, 7 skipped, matching to the decimal). The only place you got sloppy is explaining your own fix: you told me a ghost story about floating-point rounding that doesn't haunt the file you actually shipped, because the ratio-to-anchor rewrite already makes that exact scenario mathematically impossible to reproduce. That's a receipt-honesty nit, not a correctness bug -- the guard itself is harmless and arguably still worth keeping for a case nobody tested. Barely acceptable. Fix the story or stop telling it as if it's about this file.
```

### Fixes applied (even though the verdict was PASS, the MINOR finding was verified and acted on)

- Verified empirically (option a): temporarily removed the `ptp` override from
  `pandas_ta/statistics/mpdisc_250.py` and ran `tests/test_mpdisc_250.py` -- all 18 tests,
  including `test_flat_window_is_nan_everywhere`, still passed. Confirmed directly in
  `docs/measure_mpdisc_250.py` (Section G) that on the flat-window frame, `rel` is exactly `0.0`
  everywhere and `rel.std(axis=1).max() == 0.000e+00`.
- Removed the `ptp`-based override from the shipped module (it was dead code once the
  ratio-to-first-close rewrite landed) and updated the module's two docstrings' flatness
  commentary accordingly.
- Rewrote `docs/MpDisc250Measured.md`'s flatness section to state plainly that the 8.888e-16
  number came from a pre-ratio-rewrite draft and does not reproduce on the shipped module, with
  the measured `0.000e+00` in its place.
- Re-ran the full named Gate F subset (same result: 1 expected failure naming
  `['mpdisc_250', 'ovlp']`, 2314 passed, 7 skipped) and `docs/measure_mpdisc_250_cpu.py` (18
  passed) to confirm nothing regressed.

## Outcome

PASS (round 1), MINOR finding fixed rather than left open.
