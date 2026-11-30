# Volume Count Indicator — measured (`vcnt_20`)

Issue #444. Perry Kaufman, *Trading Systems and Methods* (5th ed., Wiley 2013), ch. 12
"Volume, Open Interest, and Breadth", section "Volume Count Indicator": a running total
that adds one on a day volume rises from the day before and subtracts one otherwise, a
close relative of On-Balance Volume; no earlier author is named. Kaufman's line is a
cumulative level whose value depends on where it starts counting — not stationary, not
scale-free. The issue keeps Kaufman's per-bar sign rule (`s_t`) exactly but replaces the
running total with the mean of the last 20 signs, rescaled to [-1, 1] — the share of
up-volume days in the window. The 20-bar window, the rescaling, and keeping "otherwise"
literal (equal volume counts as -1) are the issue-writer's choices, not Kaufman's.

**Status: Gates A, B, D cleared; Gate C synthetic only (real-data counts owed); Gate E
pending, run by issue-solver after this session. Do not merge to `main` before Gate E**:
`vcnt_20` is in `Category`, so any `df.ta.strategy()` sweep in the parent repo picks it up.

Shipped: `pandas_ta/volume/vcnt_20.py`, one column `VCNT_<length>` (default `VCNT_20`),
range [-1, 1]. Tests: `tests/test_vcnt_20.py` (16). Numbers: `python docs/measure_vcnt_20.py`.
Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2. Measured 2026-12-01.

## The formula, as implemented

    diff_t = volume_t - volume_(t-1)                 # NaN if either side is NaN
    s_t    = +1 if diff_t > 0 else -1, NaN if diff_t is NaN
    VCNT_t = mean(s_(t-length+1) .. s_t)              # NaN unless all `length` signs are non-NaN

Matches the issue's `s_t = +1 if volume_t > volume_(t-1) else -1`,
`VCNT_t = mean(s_(t-19) .. s_t)` at `length=20`. `diff_t` is NaN whenever `volume_t` or
`volume_(t-1)` is NaN (plain subtraction), which is exactly the issue's "a NaN volume
makes `s_t` and the next bar's `s` NaN": `diff_t` uses `volume_t` and `volume_(t-1)`, so a
NaN at `volume_t` blanks both `diff_t` (next bar's `s`) and `diff_(t+1)`... — concretely,
`s_t` and `s_(t+1)` both go NaN when `volume_t` is NaN. The rolling window has exactly
`length` elements, so `rolling(length, min_periods=length).mean()` is NaN unless every one
of those `length` signs is non-NaN — not merely "enough" of them.

`length` is kept an adjustable kwarg (default 20, like every other length-style indicator
in this fork), so the column name is `VCNT_<length>` and changes with the parameter
("Naming is API", CLAUDE.md); the issue fixes `length=20` as the parameter value, not as a
hard-coded constant.

## Gate A — hand fixture (book/math source, the weakest of the four oracle kinds)

No running code exists to check the 20-bar-mean rescaling against — Kaufman's own text
gives only the cumulative running total, not this form. Hand-computed, `length=3`:

    volume = [10, 10, 15, 15, 5, 20, 20, 20, NaN, 30, 25]
    diff   = [NaN, 0, 5, 0, -10, 15, 0, 0, NaN, NaN, -5]
    s      = [NaN, -1, +1, -1, -1, +1, -1, -1, NaN, NaN, -1]
    VCNT   = [NaN, NaN, NaN, -1/3, -1/3, -1/3, -1/3, -1/3, NaN, NaN, NaN]

Index 1 (diff 0, a tie) reads -1, not a hole — pins "equal volume counts as -1" literally.
Index 8 is NaN volume; indices 8 and 9 of `s` both go NaN, and every 3-wide window of `s`
that touches either (`VCNT` indices 8, 9, 10) is NaN. `python docs/measure_vcnt_20.py`
reproduces this exactly; `test_hand_fixture_with_a_tie_and_a_nan` pins it in code.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (hand fixture; no running-code oracle for the issue's own rescaling — see above) | 11-bar fixture with a tie and a NaN matches by hand, reproduced in `docs/measure_vcnt_20.py` and pinned in `tests/test_vcnt_20.py::test_hand_fixture_with_a_tie_and_a_nan` |
| B Causality | pass | 31-offset future-perturbation sweep with a DETERMINISTIC sign flip from the cut onward (not a random resample — `s` is binary, so a random replacement matches the original sign by chance about half the time and would under-catch): real module 0 leaks; a look-ahead mutant (`sign.shift(-1)` before the rolling mean, read via `importlib` source + `exec`, never a hand copy) proven live, then caught 31 of 31 |
| C Reachability | synthetic only | 1,200-bar synthetic volume walk (seed 11): 1,180 of 1,200 finite (warm-up 20 = `length`), 14 distinct values, range [-0.5, 0.8], 0 bars at exactly -1.0 or +1.0 on this walk. **Real-data counts owed.** |
| D Scale-free | pass, more strongly than the usual x8/x64 check | `s_t` is the SIGN of a volume difference, so it is invariant under any positive rescaling of volume representable without float64 overflow/underflow, not only a power of two: bit-identical measured at x8, x64, x10, x3.7 **and x1,000,000** (all exact, no tolerance needed; real volume series never approach the ~1e300 boundary where overflow/underflow could flip a sign or a tie); `0 < 1,180 fires < 1,200` and `nunique == 14 > 1`, so a constant column cannot pass |
| E Attribution | **PENDING** — run by issue-solver after this session | `gate_e_overlap.py` (private repo); ledger row recorded by the receipt session |
| F Suites | this repo, listed modules only (below) | — |

## NaN propagation, measured

Blanking one volume bar (index 500 of the 1,200-bar seed-11 walk) adds exactly 21
(`= length + 1`) extra NaN `VCNT` bars over the unblanked run (20 baseline NaNs, 41 after):
`s` goes NaN at indices 500 and 501, and the union of every 20-wide window touching either
spans `VCNT` indices 500 through 520 inclusive — 21 bars.
`test_nan_volume_blanks_its_own_sign_and_the_next` pins this.

## Design decisions not fixed by the issue

- `length` stays an adjustable kwarg (default 20) rather than hard-coded, matching every
  other length-style indicator in this fork; the column name carries it.
- Ties (`diff == 0`) read -1, per the issue's explicit instruction to keep "otherwise"
  literal — Kaufman's own text does not address ties at all.

## Gate E

Pending: run by issue-solver after this session. The receipt session records the ledger
row (`python docs/gate_e_ledger.py record <run dir> --measured YYYY-MM-DD`) once the run
exists, per `docs/gate_e_ledger.csv`'s format and CLAUDE.md's bands (`r3-perframe-0.90`):
STRUCK if pooled |ρ| ≥ 0.90 or a top-5 comparator's per-frame median ≥ 0.90 · DISCLOSE_GAP
0.80 ≤ ρ < 0.90 · DISCLOSE 0.76 ≤ ρ < 0.80 · SHIP < 0.76.

## Gate F

Commands run this session, in this worktree:

```
python -m pytest -q tests/test_vcnt_20.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result: 1 failed (`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
— expected: `vcnt_20` has no ledger row yet, recorded by the receipt session after Gate E
runs), 1,831 passed, 7 skipped.

Also run under numpy's CPU dispatch restricted to the GitHub-runner-equivalent set
(`AVX512F AVX512_SKX AVX2 FMA3` disabled, confirmed disabled by the wrapper before the test
run), via `python docs/measure_vcnt_20_cpu.py`: 16 of 16 `tests/test_vcnt_20.py` tests pass.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

1. In the parent repo, run `gate_e_overlap.py build` (if stale) then
   `run --module pandas_ta.volume.vcnt_20 --name vcnt_20`.
2. Record the ledger row (`python docs/gate_e_ledger.py record <run dir> --measured
   YYYY-MM-DD`) and fill in the Gate E table above with the measured max |ρ|, comparator,
   sample size, and verdict.
3. Fill Gate C from the same real frames (non-NaN / non-zero counts, distinct values).
4. Apply CLAUDE.md's bands. On STRUCK, delete the module, wiring, and tests, and keep this
   file as the receipt (a measured revert is DONE, not BLOCKED).
5. Regenerate `docs/IndicatorDictionary.md` and run both suites.
