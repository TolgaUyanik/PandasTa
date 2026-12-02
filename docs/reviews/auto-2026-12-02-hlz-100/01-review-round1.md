# Review round 1 -- Fletcher (Explore subagent), HLZ-100

VERDICT: REVISE

FINDINGS:
  - severity: CRITICAL
    location: pandas_ta/statistics/hlz_100.py:26-34 (`_lookback`, the `sxx`/`lam` computation)
    problem: >
      `_lookback` detects a "singular (flat) regression window" with `sxx > 0`, where `sxx =
      prev.rolling(PAIRS, min_periods=PAIRS).var(ddof=1)`. This is the exact same
      `.rolling().cov()/.var()` pattern that this repo's own sibling module,
      `pandas_ta/statistics/halflife.py`, was found to have a real, measured bug in during its
      "review round 2" (commit `9ab5b45`): "pandas 3 can leave a ~1e-12 residue in a flat window's
      rolling var, so a flat stretch followed by a move emitted half-lives of 68..105,244 bars on 43
      of 200 series (0 on pandas 2)." `halflife.py`'s fix was to stop trusting `sxx > 0` and instead
      test flatness exactly (`prev.rolling(...).max() == prev.rolling(...).min()`), pinned by
      `tests/test_halflife.py::test_flat_then_move_is_nan`. `hlz_100.py`'s `_lookback` reintroduces
      the unguarded `sxx > 0` pattern with no exact-flatness check and no equivalent test.
    fix: >
      Add an exact-flatness guard mirroring `halflife.py`'s `_slope` (independently implemented, not
      imported). Port `tests/test_halflife.py::test_flat_then_move_is_nan` into `tests/test_hlz_100.py`.
  - severity: MAJOR
    location: pandas_ta/statistics/hlz_100.py:26-34 (`_lookback`, the rolling `sxy`/`sxx` sums)
    problem: >
      The same `halflife.py` fix commit identified a second defect: an unblocked online rolling sum
      carries the rounding of departed values (5.5% off after a 1e5 -> 1 collapse). `hlz_100.py`'s
      `_lookback` computes `sxy`/`sxx` as one continuous `.rolling()` call over the whole series with
      no blocking.
    fix: >
      Apply the same blocked-sum structure from `halflife.py` (block size `4 * length`, each slice
      starting early) to `_lookback`, independently reimplemented. Add a hostile-input regression test.
  - severity: MINOR
    location: docs/Hlz100Measured.md (Gate A section)
    problem: >
      The receipt states a "~1e-5 relative mismatch ... measured informally while developing the
      test" that is not printed by any script or asserted by any test -- unreproducible.
    fix: >
      Either measure and print it, or delete the specific figure and keep only the qualitative
      mechanism.
  - severity: NIT
    location: pandas_ta/statistics/hlz_100.py (per-length rolling loop)
    problem: O(96 * n) rather than O(n) for the SMA/STD computation across up to 96 distinct `Lb` values.
    fix: No action required now.

SUMMARY: The formula, causality, scale-free behavior, wiring, and docstring attribution are all
correct and independently verified. But `_lookback`'s rolling cov/var reuses the exact unguarded
pattern a previous review round in this very package (`halflife.py`, commit `9ab5b45`) already
caught, measured, and fixed for a real pandas-3 precision bug. Fix the two gaps lifted from that
commit, add the pandas-3-relevant test, and tidy the one unreproducible number in the receipt.

(Full prompt and dispatch context: this review was run via the Agent tool, subagent_type Explore,
against `pandas_ta/statistics/hlz_100.py`, `tests/test_hlz_100.py`, `docs/Hlz100Measured.md`,
`docs/measure_hlz_100.py`, `docs/measure_hlz_100_cpu.py`, and the wiring diffs, as they stood before
round 2's fixes.)
