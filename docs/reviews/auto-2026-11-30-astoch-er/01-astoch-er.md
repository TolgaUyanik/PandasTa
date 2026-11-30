# Task: ASTOCH-ER port (issue #441)

## Implementation log

- Wrote `pandas_ta/momentum/astoch_er.py`: vectorized the adaptive look-back by
  precomputing rolling max/min for every window size in `[fast, slow]` once (29
  passes at defaults), then selecting per-bar by that bar's truncated `per_t`.
  Kaufman ER (same numerator/denominator shape as `pandas_ta/overlap/kama.py`'s
  internal ER, but with the issue's explicit zero-denominator -> ER=0 rule, which
  `kama.py` does not apply). Followed the fork's `macd`/`apo` convention of
  swapping `fast`/`slow` if given out of order, rather than raising.
- Wired all five touch points: module, `pandas_ta/momentum/__init__.py` import,
  `pandas_ta/__init__.py` Category["momentum"] entry, `pandas_ta/core.py` accessor,
  `tests/test_astoch_er.py`.
- Wrote 13 tests (hand-fixture Gate A with a forced flat-plateau zero-denominator
  case, two bar-level fast/slow-lookback checks, Gate B shift(-1) mutant + `_reach`,
  Gate D scale invariance, NaN-floor check, accessor parameter-forwarding check,
  fast/slow swap check, short-series check, registration check).
- Regenerated `docs/IndicatorDictionary.md` (one row + one shortlist line added,
  confirmed via `git diff`).
- Wrote `docs/measure_astoch_er_proxy.py` and `docs/measure_astoch_er_cpu.py`, ran
  both, wrote `docs/AstochErMeasured.md` from their output.
- Ran the required subset: 1 failed (expected, Gate E owed), 1824 passed, 7 skipped.
- Committed (`aafc7dc`).

## Review round 1

Dispatched a Fletcher reviewer (Explore subagent) against commit `aafc7dc`.

VERDICT: PASS
FINDINGS:
  - severity: NIT
    location: pandas_ta/momentum/astoch_er.py:34-38, docs/AstochErMeasured.md
    problem:  "the clip never fires on any fixture" was asserted in prose/comment
      but not pinned by any test.
    fix:      Add an assertion recomputing `per_t` before the clip and asserting
      it already lands in [fast, slow] on the fixtures this file exercises.
  - severity: NIT
    location: docs/AstochErMeasured.md "Proxy correlation" table
    problem:  (confirmation only) every number reproduced bit-for-bit on an
      independent rerun; no fix needed.
SUMMARY: "This port does what it claims and nothing it doesn't... This is a clean
port; the only gaps are two NITs, one of which is a missing assertion for a claim
that is otherwise true, and neither blocks."

## Fixes applied (PASS with NITs -- applied anyway, no re-review needed since the
gate rule treats MINOR/NIT-only as PASS)

- Added `test_per_truncation_never_needs_the_clip_guard` to
  `tests/test_astoch_er.py`, recomputing `per_t` pre-clip on four fixtures (the
  module-level walk, a pure uptrend, a flat-then-break series, the hand-fixture's
  flat plateau) and asserting it already sits in `[2, 30]`. 13 -> 14 tests.
- Updated `docs/AstochErMeasured.md`'s claim to cite that test instead of narrating
  the fact, and bumped the test count (13 -> 14) and the Gate F pass count
  (1824 -> 1825) to match the rerun.
- Re-ran the required subset (1 failed [expected], 1825 passed, 7 skipped) and the
  CPU-restricted run (`python docs/measure_astoch_er_cpu.py`, 14 passed) after the
  fix -- both green.

## Outcome

PASS. Status: DONE (Gates A-D shipped on synthetic data; Gate E and real Gate C are
owed to the launcher's run, as instructed -- not a blocker on this session's scope).
