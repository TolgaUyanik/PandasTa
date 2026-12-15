# SIDERUN-50 — port issue #474

Task text (verbatim, see `00-manifest.md` for the full ask): port SIDERUN_50 (O'Neil's signed run
length of closes above/below the 50-bar simple mean, in 45-bar units) through Gates A-D, the
wiring, the tests and `docs/Siderun50Measured.md`. Gate E and the whole suites run by the launcher
afterward.

## Execution log

- Derived the Gate A equivalence by hand: the issue's own recursion
  (`RUN_t = RUN_{t-1} + s_t if s_t != 0 and s_t == sign(RUN_{t-1}) else s_t`) collapses to a
  same-sign streak count (`RUN_t = RUN_{t-1} + s_t if s_t == s_{t-1} and s_t != 0 else s_t`) by
  induction, since `sign(RUN_{t-1})` always equals `s_{t-1}`. Verified by hand on a short sequence
  with a sign flip, a zero bar, and a restart after zero before writing any code.
- Wrote `pandas_ta/trend/siderun_50.py`: `LENGTH=50`, `SCALE=45` fixed (the issue fixes both, no
  keyword); `sma = close.rolling(50).mean()` (default `min_periods=50` gives the NaN rules — warm
  -up and NaN-close propagation — with no extra code); `s = sign(close - sma)`;
  `boundary = s.ne(s.shift(1))`; `group_id = boundary.cumsum()`;
  `streak = s.groupby(group_id).cumcount() + 1`; `run = (s * streak).where(s.notna())`; `/45`.
- Wrote `tests/test_siderun_50.py` (15 tests): an independent bar-by-bar Python-loop oracle
  (`_oracle`) that encodes the literal `sign(RUN_{t-1})` recursion, not the module's
  `s_{t-1}`-equality shortcut, checked on a clean series, on a hand-built sign-flip-and-tie
  fixture, and on a series with an injected mid-stream NaN close (Gate A); a future-perturbation
  sweep plus an `exec`'d 3-bars-ahead mutant of the real module source (Gate B); x8/x64/x10/x3.7
  scale checks (Gate D); reachability and wiring checks.
- ASSUMPTION: the first mutant attempt read `s.shift(-1)` in the boundary line (a direct one-line
  look-ahead, the same construction `rd_lh_run`'s own docstring uses). Caught at only 18 of 28
  swept offsets on a random-tail-splice perturbation, because this indicator depends only on the
  SIGN of `close - SMA` and a random independent tail has a real chance of landing on the same
  sign by coincidence (the SMA stays dominated by 49 unperturbed historical closes). Measured a
  3-bars-ahead final-write mutant (the `sampen_60` construction) at only 19 of 28 with the same
  random splice — still not all. Fixed the root cause instead of the shift depth: replaced the
  random tail splice with a deterministic perturbation (`_flip_sign_at`) that forces `close[j]`
  to the opposite side of its own 50-bar mean, guaranteeing a real sign flip rather than leaving
  it to chance; the 3-bars-ahead mutant then caught all 28 offsets. Measured with a throwaway
  debug script (`docs/_debug_mutant.py`, written, run, then deleted via `git add` +
  `git restore --staged --worktree` since `rm` is unavailable — never committed). Conservative
  reading: measure the actual catch rate rather than assume a shift depth "should" work, and fix
  the perturbation construction when the root cause is a coincidence risk, not just the shift
  depth.
- Ran `python docs/measure_siderun_50.py`: Gate C (synthetic reachability on a no-drift and a
  trending GBM walk, both signs fire on both), Gate D (scale-free x8/x64/x10/x3.7, 0 exact ties
  measured), and the mid-stream-NaN-close probe (exactly 50 blanked bars, restart at magnitude
  1/45).
- Ran `python docs/measure_siderun_50_cpu.py` (CI's CPU-feature-disabled check): 15 passed.
- Regenerated `docs/IndicatorDictionary.md`; diff is exactly one new row + one shortlist line.
- Wrote `docs/Siderun50Measured.md` with every number from the measure-script run and the Gate F
  test run; Gate E section marked pending, not faked.

## Review round 1

```
VERDICT: PASS
FINDINGS:
  - severity: MINOR
    location: tests/test_siderun_50.py:165-177 (`_flip_sign_at`)
    problem:  The deterministic sign-flip helper forced bar j's new close to `sma_j ∓ (|diff0| + 1000.0)`,
      a hardcoded absolute constant not derived from the series' own price scale. The "guaranteed flip"
      argument depends on 1000 dominating diff0 and the window's own 1/50 feedback shrinkage; that held
      for the current `_close()` fixture (price ~70-150) but wasn't tied to the data, so a future change
      to the fixture's scale could silently break the guarantee and reintroduce the coincidence risk the
      helper was built to eliminate.
    fix:      Derive the bump from the data instead of a magic number.
  - severity: NIT
    location: tests/test_siderun_50.py / docs/measure_siderun_50.py (mid-stream NaN probe)
    problem:  The "restarts regardless of which side it lands on" claim is proven by induction but only
      probed on one random NaN-gap draw, not on hand-built same-sign and opposite-sign cases.
    fix:      Add a hand-built case forcing both sides, if this ever needs re-touching.
  - severity: NIT
    location: pandas_ta/trend/siderun_50.py:63-67
    problem:  LENGTH/SCALE are fixed constants, not keywords, diverging from the calling convention of
      length-parameterized neighbors (defensible since the issue fixes both values).
    fix:      None required; note for a future sweep if the issue's fixed-parameter stance ever changes.
SUMMARY: Gate A induction proof holds under hand-verified stress cases, Gate B's mutant and deterministic
perturbation are mathematically sound and the "caught at all 28 offsets" claim is a provable property (not
luck), Gate D's power-of-two bit-identity argument is correct IEEE-754 reasoning, wiring is alphabetically
correct across all five touch points, scope is clean, and the receipt is honest about measured vs. proven
vs. still-owed (Gate E correctly pending). PASS, with one MINOR worth fixing.
```

### Fixes applied
- MINOR (magic-number bump) — `_flip_sign_at` now derives the bump from the series' own scale
  (`abs(diff0) + 10 * close.abs().max()`) instead of a fixed `1000.0`, so the forced-opposite-sign
  guarantee holds for any future change to the test fixture's price scale, not just the current
  one. Re-ran `tests/test_siderun_50.py` (15 passed, unchanged) and the full required Gate F test
  set (2075 passed, 1 failed — the expected Gate E ledger gap, 7 skipped — unchanged).
- NITs — left as-is; both are pre-acknowledged trade-offs (fixed parameters per the issue's own
  text; the single-draw NaN-gap probe is backed by the induction proof in the module docstring).

## Outcome
PASS (round 1, one MINOR fixed post-hoc; gate rule does not require a re-review for a PASS
verdict).
