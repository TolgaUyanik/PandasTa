# Review round 2 -- Fletcher (Explore subagent), HLZ-100

VERDICT: REVISE

FINDINGS:
  - severity: CRITICAL
    location: docs/measure_hlz_100.py (`report_hostile_collapse`) and tests/test_hlz_100.py
      (`test_large_collapse_matches_oracle`), validating `pandas_ta/statistics/hlz_100.py`'s
      `_lookback` (block = `4 * PAIRS` = 396) and `_window_stats` (block = `4 * length`, up to 400)
    problem: >
      The round-1-fix's hostile-collapse fixture used `n1, n2 = 150, 150` -- a 300-bar series,
      shorter than both block sizes it was meant to exercise. `range(0, n, block)` with `block >= n`
      executes exactly once at `start = 0`: no block split at all, the computation degenerates to a
      single unblocked pass. So the measured "12% clear-of-collapse error at x1e5" described the
      PRE-FIX failure mode, not the fix, for every drop magnitude tested (`_lookback` is always
      affected, since 396 > 300 regardless of drop; `_window_stats` is affected whenever `Lb >= 75`).
      The receipt's explanation of why straddling windows are more precise ("block boundaries, not
      window boundaries, determine where imprecision enters") is unsupported, since no block
      boundary is ever crossed in this fixture.
    fix: >
      Rebuild the fixture with `n1, n2 >= 1000` each (several multiples of the largest block, 400),
      re-measure all four drop magnitudes, and update the receipt and docstring claims to match
      what is actually measured once blocking is genuinely exercised.

SUMMARY: The two bugs round 1 actually found -- the inexact flatness check and `_lookback`'s
unblocked rolling sums -- are genuinely fixed and verified correct. But the fixture built to
validate the SMA/STD half's parallel fix (and to exercise `_lookback`'s blocking under hostile
conditions at all) was shorter than the block sizes it needed to exercise, so the reported 12%
error at x1e5 is a measurement of the unfixed code path, not the fix. Re-measure with a long-enough
fixture before trusting the "disclosed, not a bug" call.

(Full prompt and dispatch context: this review re-examined `pandas_ta/statistics/hlz_100.py`,
`tests/test_hlz_100.py`, `docs/Hlz100Measured.md`, `docs/measure_hlz_100.py`, and
`docs/measure_hlz_100_cpu.py` as they stood after round 1's CRITICAL/MAJOR fixes, confirming those
fixes landed correctly against `pandas_ta/statistics/halflife.py`'s precedent, before finding the
fixture-length defect above. It also confirmed: no import from `halflife.py` was introduced; all 20
tests and both measurement scripts passed with numbers matching the receipt at the time; the
`00-manifest.md` and `01-review-round1.md` accounts were accurate.)
