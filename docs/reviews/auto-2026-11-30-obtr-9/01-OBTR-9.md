# OBTR-9 — Bierovic on-balance true range minus its 9-bar EMA, in ATR units

Issue #440. Task text: port the formula through Gates A-D, the five wiring touch
points, tests, and `docs/<Name>Measured.md`, per the issue's own pseudocode. Gate E and
the whole suites are run by the launcher afterward.

## Execution log

- Scaffolded the five touch points: `python docs/new_indicator.py momentum obtr`.
- Wrote `pandas_ta/momentum/obtr.py`: `sign(close.diff()) * true_range`, seeded to 0 on
  the first bar with a previous close, `cumsum()`, minus `ema(line, 9)`, divided by
  `atr(..., 14)` (this fork's default `mamode="rma"`), masked to NaN at `ATR_t = 0`.
- Updated `pandas_ta/core.py`'s `obtr` accessor to take `high`/`low`/`close` and forward
  `signal`/`atr_length`/`offset` under their own names.
- Wrote `tests/test_obtr.py` (10 tests): Gate A hand fixture (independent bar-by-bar
  Python loop over the issue's pseudocode), Gate B mutant (sourced `exec`, one write
  index shifted), Gate D scale tests (x8/x64 bit-identical, x10/x3.7 tolerance),
  accessor tests (direct-call match, non-default kwargs forwarded under the right name),
  and two tests around the issue's `ATR_t = 0` NaN rule.
- ASSUMPTION: the issue's "OBTR is 0 on the first bar that has a previous close" seeds
  the recursion at bar 1 (0-indexed), leaving bar 0 (no previous close at all) NaN. Read
  conservatively as "bar 1 is a base case, not computed via the recurrence" rather than
  "bar 1 accumulates `sign_1 * TR_1` onto an implicit `OBTR_0 = 0`" (the two readings
  differ only on bar 1's seeded direction, resolved here by the issue's own wording: the
  seed bar's value IS 0, not `0 ± TR_1`).
- Built `docs/measure_obtr_proxy.py` and `docs/measure_obtr_cpu.py`, ran both, and wrote
  `docs/ObtrMeasured.md` from their output plus the Gate F subset run.
- While building the Gate D / `ATR_t = 0` test, measured that an exact `ATR = 0` does
  not arise on this fork (`non_zero_range` floors it at float64 epsilon) — the same fact
  `tvstop`'s docstring already records — and that the output's residual AT that floor is
  CPU/kernel-sensitive (0.0 on this CPU, 2.0 with AVX-512/AVX2/FMA3 disabled). Rewrote
  the test to pin only the structural fact (finite, not NaN/inf) before it went green
  under both CPU configurations, per CLAUDE.md's CPU-variant warning.
- Regenerated `docs/IndicatorDictionary.md`; diff is exactly one new `obtr` row and one
  new shortlist line (OBTR is already scale-free, so it lands in the "no transform
  needed" list, not the "needs a transform" one).
- Ran the mandated Gate F subset: 1 failed (expected: the ledger row doesn't exist yet),
  1813 passed, 7 skipped.

## Review round 1

VERDICT: PASS
FINDINGS:
  - severity: MINOR
    location: pandas_ta/momentum/obtr.py:32
    problem: `sign = close.diff().apply(lambda d: 1.0 if d > 0 else (-1.0 if d < 0 else 0.0))` maps a NaN diff into the "unchanged" bucket (0.0), not NaN — `NaN > 0` and `NaN < 0` are both `False` in Python, so NaN silently falls through to the `else`. In the module's own composition this is currently invisible only because `true_range`'s own leading NaN (bar 0) happens to coincide and `0.0 * NaN = NaN` rescues that one case. But `true_range` at row i depends on `high_i`, `low_i`, and `close_{i-1}` — NOT `close_i` — so a gap in `close` alone (current row's close missing, a realistic vendor-feed scenario, while high/low are present) produces a perfectly finite `tr_i` and an incorrectly-zeroed `sign_i`, so `contrib_i` becomes a real `0.0` ("unchanged") instead of undefined, silently absorbing a data gap into the OBTR line rather than flagging that bar. The issue's recursion's "else" branch is specified as `close_t == close_(t-1)`, not "close is missing" — this is unaddressed by the issue text, so it's a latent fragility rather than a stated-spec violation, but worth hardening before real BIST frames (which can have gaps) hit it in Gate E.
    fix: Replace the manual lambda with something that propagates NaN, e.g. `sign = np.sign(close.diff())` (numpy's `sign` returns `nan` for `nan` input), or explicitly `d = close.diff(); sign = d.where(d.isna(), np.sign(d))`.
  - severity: MINOR
    location: pandas_ta/momentum/obtr.py:20-25
    problem: `verify_series(high)` / `verify_series(low)` / `verify_series(close)` are called with no `min_length`, unlike the sibling `pgo.py` (same cross-category `ema`+`atr` composition), which calls `verify_series(high, length)` using the same `length` it later feeds to `atr`/`ema`, guaranteeing those never get called on too-short input. Here, if `high`/`low`/`close` are shorter than `signal` (9) or `atr_length` (14), `ema()`'s own internal `verify_series(close, length)` returns `None`, and `result = (obtr_line - obtr_signal) / atr_val` then raises an unhandled `TypeError` (Series - NoneType) instead of the clean `None`/NaN return the rest of the fork uses for under-length input.
    fix: Pass a real floor to the top-of-function `verify_series` calls, e.g. `min_len = max(signal, atr_length); high = verify_series(high, min_len)` (and same for low/close), and bail out (`if high is None or low is None or close is None: return`) as already written.
SUMMARY: The recursion, seed rule, column name, NaN/ATR=0 masking, Gate A/B/D test design (genuine independent loop fixture, real sourced-exec mutant with a shifted write index, bit-identical/tolerance scale checks, non-default accessor forwarding on all three kwargs), and the receipt are all solid — I reran the test suite and both measure scripts myself and every number in `docs/ObtrMeasured.md` reproduced exactly (1 failed/1813 passed/7 skipped, the x8/x64 zero-diff, the x10/x3.7 diffs, the proxy correlation table, the CPU-variant 10-passed), Gate E is correctly left as "pending", and the import-order concern checks out safe against precedent (`ao.py`/`inertia.py` already pull `overlap`/`volatility` into `momentum` well before `obtr` loads). The two MINOR findings — a NaN-diff mis-mapped to "unchanged" instead of propagating, and no length floor before handing off to `atr`/`ema` — are real but narrow robustness gaps, not spec violations; fix them before this becomes someone else's 2am page. That was acceptable. Barely.

### Fixes applied

- `pandas_ta/momentum/obtr.py`: `sign` now computed as `diff.where(diff.isna(),
  np.sign(diff))` so a NaN gap in `close` propagates instead of being read as
  "unchanged".
- `pandas_ta/momentum/obtr.py`: `verify_series(high/low/close, min_length)` with
  `min_length = max(signal, atr_length)`, matching `pgo.py`'s precedent.
- Re-ran `tests/test_obtr.py` (10 passed), `docs/measure_obtr_cpu.py` (10 passed),
  `docs/measure_obtr_proxy.py` (all numbers identical to before the fix), and the Gate F
  subset (1 failed [expected] / 1813 passed / 7 skipped) — no PASS verdict was voided by
  these fixes, so no re-review round was spent.

## Outcome
PASS (round 1, two MINOR findings fixed post-verdict)
