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

**Status: Gates A–E cleared (SHIP).**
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
NaN at `volume_t` blanks `diff_t` (this bar's `s`) and `diff_(t+1)` (the next bar's), so
`s_t` and `s_(t+1)` both go NaN. The rolling window has exactly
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
| C Reachability | pass (synthetic + real, from the Gate E run) | Synthetic: 1,200-bar volume walk (seed 11), 1,180 of 1,200 finite (warm-up 20 = `length`), 14 distinct values, range [-0.5, 0.8], 0 bars at exactly -1.0 or +1.0 on this walk. Real, from this Gate E run: 397,069 of 398,849 pooled bars non-NaN over the 89 BIST frames, 293,893 of those non-zero (`overlap_max.csv`: `non_nan`, `non_zero`) — the 103,176 exact zeros are the bars where the 20-sign window splits 10/10, expected for a mean of ±1 signs, and `0 < 397,069 < 398,849` holds |
| D Scale-free | pass, more strongly than the usual x8/x64 check | `s_t` is the SIGN of a volume difference, so it is invariant under any positive rescaling of volume representable without float64 overflow/underflow, not only a power of two: bit-identical measured at x8, x64, x10, x3.7 **and x1,000,000** (all exact, no tolerance needed; real volume series never approach the ~1e300 boundary where overflow/underflow could flip a sign or a tie); `0 < 1,180 fires < 1,200` and `nunique == 14 > 1`, so a constant column cannot pass |
| E Attribution | SHIP, max \|ρ\| 0.2657 | `VCNT_20` vs `Volume_Ratio_20_Pctl` (manifest), pooled n=392,787, 89 BIST frames; per-frame max median \|ρ\| 0.2701 (same comparator), 0.0% of frames ≥ 0.90 |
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

Run by issue-solver 2026-12-01: `pandas_ta.volume.vcnt_20`, 89 BIST frames, 687 comparators
(329 `compute_all` + 358 `ml_features` manifest), pooled n=392,787, canary
`AKBNK.IS, BIENY.IS, AGHOL.IS, SASA.IS bit-equal`. Outputs:
`gatee/is444-vcnt_20-cceb2c9f/overlap_max.csv`.

`VCNT_20`: pooled max |ρ| **0.2657** against `Volume_Ratio_20_Pctl` (manifest comparator set,
n=392,787); per-frame max median |ρ| **0.2701** against the same comparator, over 89 frames,
0.0% of frames at |ρ| ≥ 0.90. Under CLAUDE.md's bands (`r3-perframe-0.90`): pooled |ρ| 0.2657
< 0.76 and per-frame median 0.2701 < 0.90 → **SHIP**.

Ledger row recorded: `python docs/gate_e_ledger.py record <run dir> --measured 2026-12-01`
(`docs/gate_e_ledger.csv`).

## Gate F

Commands run this session, in this worktree:

```
python -m pytest -q tests/test_vcnt_20.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result: 1 failed (`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
— expected: `vcnt_20` has no ledger row yet, recorded by the receipt session after Gate E
runs), 1,831 passed, 7 skipped.

Superseded as of 7dc990b: the ledger row for `vcnt_20` is now recorded, so
`test_every_indicator_that_needs_a_row_has_one` passes at HEAD. Re-measured this session
on the same command: 1,839 passed, 7 skipped, 0 failed. The remaining whole-suite failure
in `tests.md` at both base and HEAD is pre-existing and unrelated.

Also run under numpy's CPU dispatch restricted to the GitHub-runner-equivalent set
(`AVX512F AVX512_SKX AVX2 FMA3` disabled, confirmed disabled by the wrapper before the test
run), via `python docs/measure_vcnt_20_cpu.py`: 16 of 16 `tests/test_vcnt_20.py` tests pass.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Closed

Gate E measured SHIP (0.2657 < 0.76); `vcnt_20` ships as-is, nothing reverted. Gate C's
real-data counts are filled above from the same Gate E run. Nothing left open.

A pre-push review round also flagged a dangling clause in `vcnt_20.py`'s docstring
("Scale-free by construction"). Left unfixed on purpose: editing that file changes its
sha1, and the ledger row recorded for this Gate E run (`is444-vcnt_20-cceb2c9f`) is keyed
to the current sha1 — `tests/test_gate_e_ledger.py::test_row_still_describes_its_module`
fails hard locally the moment the two diverge (confirmed by trying the edit and reverting
it). Fixing the docstring now would desync a true measurement from its module for a
cosmetic gain; it is left for the next session that re-runs Gate E.
