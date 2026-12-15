# mfhurst_dh_100 — task log

## Implementation

Scaffolded the 5 touch points with `python docs/new_indicator.py statistics mfhurst_dh_100`,
then:

- `pandas_ta/statistics/mfhurst_dh_100.py`: `x = log(close)`; for each lag `d` in the fixed
  constant `LAGS = (1, 2, 3, 5, 7, 11, 17)` and each `q` in `(Q_LOW=1, Q_HIGH=3)`, diffs
  spelled as ONE logarithm of a price RATIO (`log(x[t+d] / x[t])`, not a difference of two
  separately-taken logarithms) so a close rescaled by a power of two cancels exactly before
  `log` runs, matching the device `lean_hurst_100` and `ts_kurt_60` already use. Exact-zero
  diffs dropped per the issue's own wording ("the library does"); `c_q(d)` is the mean of
  the survivors' `|diff|^q`; `s_q` is the OLS slope of `ln(c_q(d))` on `ln(d)` over the 7
  lags; `H(q) = s_q / q`; column is `H(1) - H(3)`. `MIN_LENGTH = max(LAGS) = 17` (the floor
  at which the largest lag has exactly one valid pair); a smaller or missing `length` falls
  back to the default 100. Any ONE lag with no surviving non-zero diff blanks the whole bar,
  per the issue's NaN rule, not only when every lag is simultaneously degenerate.
- `tests/test_mfhurst_dh_100.py`: Gate A by hand (an 18-close, one-lag fixture checked
  against the module's own `_c_q` helper, plus a fully independent plain-Python/`math`
  re-derivation of the whole 7-lag, two-q, OLS-slope pipeline on a 150-close window, no
  numpy, no shared code); Gate B's `_reach`/`_mutant` device; Gate D's bit-identical x8/x64
  and tolerance x10/x3.7; the issue's own per-lag NaN rule (a period-2 price oscillation
  isolates lag 2 — the only even lag in the grid — as all-zero while every other lag keeps
  real diffs, with a period-4 sanity check that no single lag is ever all-zero there); a
  bad-close propagation test; `length` fallback and `MIN_LENGTH`-boundary tests; an `offset`
  test; and a `df.ta.mfhurst_dh_100()` wiring test.
- `docs/measure_mfhurst_dh_100.py`, `docs/measure_mfhurst_dh_100_cpu.py`: Gate C/D numbers,
  a monofractal-bias sanity check against iid-normal paths, heavy-tail/volatility-clustering
  comparison paths, the issue's own ask (Spearman rho vs `TS_KURT_60` and `ARCHLM_100` on
  synthetic frames), and cost timings.
- `docs/IndicatorDictionary.md`: regenerated via `docs/gen_indicator_dictionary.py`; diff is
  exactly the new row (tagged SF) and its shortlist entry.
- `docs/MfhurstDh100Measured.md`: the receipt (Gates A-D measured; Gate E left "pending, run
  by issue-solver after this session" per the rules override; Gate F records only the
  commands run here).

Verification before gating: the named 8-module command — 1826 passed, 1 failed
(`test_every_indicator_that_needs_a_row_has_one`, expected: no ledger row yet), 7 skipped.
`python docs/measure_mfhurst_dh_100_cpu.py` — 11 of 11 passed under
`NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2 FMA3`.

Committed as `c252d3b`.

## Review round 1

Dispatched a Fletcher reviewer (`Explore`, read-only) against the committed diff and the
full task ask, instructed to verify (not trust) the Gate A arithmetic, the causality/
scale-free claims, and every number in the receipt by re-running the test suite and the
measurement script itself.

```
VERDICT: REVISE
FINDINGS:
  - severity: MAJOR
    location: pandas_ta/statistics/mfhurst_dh_100.py:146-150 (docstring)
    problem:  The docstring asserted "the two columns are not redundant with each other" (MFHURST_DH_100 vs LEAN_HURST_100_20) backed only by a construction argument (H(2) cancels out algebraically); no rho between the two columns was ever computed anywhere in the port.
    fix:      Add a Spearman rho computation between MFHURST_DH_100 and LEAN_HURST_100_20 to the measure script, report the number, and rewrite the docstring to cite it rather than assert the conclusion unsupported.
  - severity: MINOR
    location: tests/test_mfhurst_dh_100.py
    problem:  No test exercised the `offset` kwarg.
    fix:      Add a test mirroring lean_hurst_100's offset test.
  - severity: MINOR
    location: tests/test_mfhurst_dh_100.py
    problem:  No test called the public mfhurst_dh_100() entry point at length == MIN_LENGTH itself.
    fix:      Add a test calling mfhurst_dh_100(close, length=17) directly and asserting a finite, boundary-honoring value.
  - severity: NIT
    location: pandas_ta/statistics/mfhurst_dh_100.py (_c_q)
    problem:  The lag-d log-ratio diff was recomputed independently for q=1 and q=3, doubling the hottest arithmetic for no reason.
    fix:      Split into a once-per-lag diff computation and a cheap per-q reduction.
SUMMARY: The arithmetic is right and thoroughly checked -- the formula matches the issue's
"What" section line for line, Gate B's mutant is wired to real source, Gate D's bit-identity
is both structurally true and correctly tested, and every number re-run from the receipt
reproduced exactly. The docstring throws away some of that discipline by asserting empirical
non-redundancy with no measurement behind it, in a codebase whose own convention is to back
exactly this kind of claim with a number. Fix that, add the missing offset and
MIN_LENGTH-boundary coverage, and stop computing the same log-ratio twice per lag, then this
passes.
```

### Fixes applied

- Added `rho_vs_companions()`'s third comparator, `LEAN_HURST_100_20`, to
  `docs/measure_mfhurst_dh_100.py`; re-ran it (0.2897 iid normal, -0.2933 student-t(3),
  -0.2842 AR(1) latent-vol — all well under the 0.90 STRUCK band and opposite in sign
  between frames); rewrote the docstring paragraph to cite those numbers instead of
  asserting non-redundancy outright, and added the same numbers to
  `docs/MfhurstDh100Measured.md`.
- Added `test_offset` (both `offset=2` and `offset=-2` against `base.shift()`).
- Added `test_min_length_boundary_is_honored_not_defaulted`, calling the public
  `mfhurst_dh_100()` at `length=MIN_LENGTH=17` on a 60-close frame too short for the
  length=100 default (which correctly returns `None`), asserting the boundary value is
  finite.
- Split `_c_q` into `_lag_diff(windows, d)` (computed once per lag) and
  `_mean_q(diff, nonzero, bad, q)` (the per-q reduction); `mfhurst_dh_100()`'s per-lag loop
  now calls `_lag_diff` once and `_mean_q` twice, not `_c_q` twice. `_c_q` kept as a thin
  wrapper for the Gate A hand fixture's direct use.

Re-ran the named 8-module command (13 tests now, up from 11): 1828 passed, 1 failed
(same expected ledger gap), 7 skipped. Re-ran `python docs/measure_mfhurst_dh_100_cpu.py`:
13 of 13 passed.

Committed as `5827cbd`.

## Review round 2

Re-dispatched a fresh Fletcher reviewer against the fix commit, instructed to verify each
of round 1's four fixes actually landed (not merely renamed/relabeled) and to do an
independent fresh pass.

```
VERDICT: PASS
FINDINGS:
  - severity: MINOR
    location: docs/MfhurstDh100Measured.md:172
    problem:  Prose states the LEAN_HURST_100_20 rho is "0.24 to 0.29 in magnitude", but the
      table two lines above shows the actual magnitudes are 0.2897, 0.2933, 0.2842 -- the
      real range is 0.28 to 0.29, not 0.24. Traced to a copy-paste from the unrelated
      TS_KURT_60 range stated in the same sentence group ("0.24 to 0.64", where 0.24 rounds
      0.2355). A fresh error introduced by round 1's own fix, not something round 1 could
      have caught.
    fix:      Change "0.24 to 0.29" to "0.28 to 0.29" to match the table.
SUMMARY: All four round-1 findings are genuinely fixed, not just relabeled. The MAJOR now has
a real, reproducible Spearman rho vs LEAN_HURST_100_20; both MINOR test gaps are closed with
tests that actually exercise what they claim and would genuinely fail on the bugs they guard
against; the NIT is a real fix (confirmed by reading the diff: _lag_diff is called once,
_mean_q twice). Full test suite and the named 8-module command both reproduce exactly the
counts claimed. The only new issue is a harmless transcription slip in the receipt's own
prose, inconsistent with its own table. Round 1's findings are correctly resolved; this one
MINOR slip doesn't block.
```

### Fix applied

Corrected the one-line transcription in `docs/MfhurstDh100Measured.md` ("0.24 to 0.29" →
"0.28 to 0.29"). No re-dispatch needed per the review loop rule (PASS does not require
another round).

Committed as `274ba0a`.
