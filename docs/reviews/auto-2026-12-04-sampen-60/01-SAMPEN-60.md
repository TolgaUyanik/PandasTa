# SAMPEN-60 — port issue #473

Task text (verbatim, see `00-manifest.md` for the full ask): port SAMPEN_60 (sample entropy of
60 log returns, m=2, r=0.2*sd) through Gates A-D, the wiring, the tests and
`docs/Sampen60Measured.md`. Gate E and the whole suites run by the launcher afterward.

## Execution log

- Scaffolded the five touch points with `python docs/new_indicator.py statistics sampen_60`.
- Removed the stray `length` keyword the scaffold's generic template had added (the issue fixes
  every parameter — window length, m, r's multiplier — none is swept), from both the module and
  the `core.py` accessor.
- Wrote `pandas_ta/statistics/sampen_60.py`: fixed `WINDOW_LEN=60`, `M=2`, `R_MULT=0.2`; shared
  index set `T = WINDOW_LEN - M = 58` for both template lengths; pairwise Chebyshev distance via
  `np.triu_indices(T, k=1)` broadcasting, chunked in batches of 200 bars (same pattern as
  `corrdim_100.py`); NaN on bad closes, on A=0/B=0, and on the first 60 bars.
- Wrote `docs/measure_sampen_60.py` and ran it: Gate C (synthetic reachability), Gate D
  (scale-free x8/x64/x10/x3.7), the issue's own correlation ask (rho vs ENTLZ_20,
  TS_PERMENT_20_3, TS_KURT_60), a periodic-vs-noise qualitative check, and two hand-built
  fixtures (alternating-return periodic window, flat window).
- Wrote `tests/test_sampen_60.py` (15 tests): a hand-built periodic fixture (Gate A, closed form
  0.0), a brute-force double-loop oracle cross-check over 18 bars (Gate A), a future-perturbation
  sweep + exec'd mutant (Gate B), x8/x64/x10/x3.7 scale checks (Gate D), reachability/shape/wiring
  checks.
- ASSUMPTION: the mutant initially shifted the write by 1 bar (`result.shift(-1)`), matching the
  scaffold's template, but was caught at only 26 of 29 offsets because `SAMPEN_60`'s A=0/B=0 NaN
  rule fires on ~20% of iid-gaussian windows, so the single bar a 1-bar mutant exposes per offset
  sometimes coincides with a NaN in both runs. Measured 1/2/3-bar shifts (26/28/29 of 29 caught)
  with a throwaway debug script (`docs/_debug_leaks.py`, written, run, then deleted via
  `git add` + `git restore --staged --worktree` since `rm` is unavailable — never committed) and
  shipped the 3-bar mutant, documented in `docs/Sampen60Measured.md`'s "Mutant depth" section.
  Conservative reading: measure before picking a shift depth rather than guessing one that
  "should" work.
- Ran `python docs/measure_sampen_60_cpu.py` (CI's CPU-feature-disabled check): 15 passed.
- Regenerated `docs/IndicatorDictionary.md`; diff is exactly one new row + one shortlist line.
- Wrote `docs/Sampen60Measured.md` with every number from the two measure-script runs and the
  Gate F test run.

## Review round 1

```
VERDICT: PASS
FINDINGS:
  - severity: NIT
    location: pandas_ta/statistics/sampen_60.py:111-112
    problem:  The inline comment above the final write says "Window j covers r[j : j + WINDOW_LEN] ... which reads closes j .. j + WINDOW_LEN (WINDOW_LEN + 1 of them)." That's wrong by one on the lower bound: window j actually needs closes (j-1) .. (j+59), not j .. (j+60) — r[t] consumes close[t-1] and close[t], so the earliest close the window touches is j-1, not j. The code itself is correct (I derived the real range by hand and it matches the public docstring's "closes T-60..T" claim exactly, and the oracle test and the actual output line up bar-for-bar), so this is a wrong comment, not a wrong computation. Don't let a future maintainer "fix" a chunking bug that isn't there because they trusted this line.
    fix:      Rewrite the comment to read: "Window j covers r[j : j + WINDOW_LEN], which reads closes (j - 1) .. (j + WINDOW_LEN - 1) (WINDOW_LEN + 1 of them) -- bars <= t only," matching what the docstring already says correctly.
SUMMARY: You did the one thing this tier of port lives or dies on: the index-set arithmetic is exactly right, by hand, both directions — the shared i=0..57 window, the triu_indices pairing, the strict `<`, the NaN gate on A=0/B=0, the bad-close masking, the chunk-boundary independence. I re-derived the periodic fixture's claimed 29/29 split and 2*C(29,2)=812 counts myself and it holds to the decimal; I reran measure_sampen_60.py and measure_sampen_60_cpu.py and every number in the receipt — the non-NaN counts, the medians, the bit-identical scale checks, the three correlation rhos — came back identical to six decimals; I ran the full Gate F test set myself and got precisely 2067 passed, 1 failed (the expected Gate E ledger gap), 7 skipped. Wiring is surgical: one accessor with the right signature, one alphabetical Category entry, one import, and a two-line IndicatorDictionary diff. The single thing I'd put a red pen through is a code comment that describes a close-index range one bar off from what the line above it actually does — annoying because it's exactly the kind of thing that gets copy-pasted into the next port's comment wholesale. That was acceptable. Barely.
```

### Fixes applied
- NIT (comment off-by-one) — corrected the comment at `pandas_ta/statistics/sampen_60.py:111-112`
  to read "closes (j - 1) .. (j + WINDOW_LEN - 1)", matching the actual code and the public
  docstring. Re-ran the full required test set after the fix: 2067 passed, 1 failed (expected
  Gate E ledger gap), 7 skipped — unchanged.

## Outcome
PASS (round 1, one NIT fixed post-hoc; gate rule does not require a re-review for NIT-only
verdicts).
