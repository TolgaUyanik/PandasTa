# MPDISC-250 -- measured numbers

Issue #501. Module: `pandas_ta/statistics/mpdisc_250.py` (`mpdisc_250`). Column: `MPDISC_250`.
All numbers below come from `python docs/measure_mpdisc_250.py` and
`python docs/measure_mpdisc_250_cpu.py`, run in this worktree.

## Parameters (Section A)

`W = 250` (closes), `M = 10` (query/candidate length), `N_CAND = 231` (`= W - 2*M + 1`),
`FLAT_EPS = 1e-8`. Matches the issue's own `window W = 250 closes`, `m = 10`, `231 candidates`.

## Gate A -- correctness (Section B)

Source kind "math": no Pine line, no TA-Lib C function. Checked against an independent,
module-free Python loop (`_loop` in `tests/test_mpdisc_250.py` / `independent_loop` in
`docs/measure_mpdisc_250.py`) that re-implements the issue's own formula with plain Python
(`math.log`/`math.sqrt`, nested `for` loops over bars and candidates) -- no
`sliding_window_view`, no `einsum`, no vectorised comparisons.

On three 500-bar frames (a gaussian walk, the same walk tick-rounded to 0.05, and a student-t(3)
walk):

* NaN masks equal between the module and the loop: **True**, all three frames.
* max|difference| where both are non-NaN: **2.043e-14 / 1.477e-14 / 1.321e-14** (n = 251 =
  500 - 249 each) -- a tiny float tolerance, not bit-identical, because the module computes each
  window's log values as `LN(close / the window's own first close)` (for Gate D below) while the
  loop computes `LN(close)` directly; the two are the same quantity up to the additive constant
  z-normalisation removes, so the residual gap is pure floating-point rounding, well under the
  1e-9 tolerance the test (`test_matches_an_independent_loop`) pins.

## Gate B -- causality (Section C)

Future-perturbation sweep on a 700-bar walk: spike bar `j` alone (x5) for 11 offsets
(`j = 260, 300, .., 660`), checking every bar before `j`.

* Real module: **leaked at 0 of 11 offsets**, at a 1e-9 tolerance. Worst measured |difference| on
  any bar before any `j`: **0.000e+00**.
* Mutant (the write index shifted one bar earlier, `full[W-1:]` -> `full[W-2:-1]`, rebuilt
  independently in `docs/measure_mpdisc_250.py`'s own `_mutant()`, not imported from the test
  module): **live=True** (differs from the real module on an unperturbed walk) and **leaked at 11
  of 11 swept offsets**, worst|diff| **2.095e-01**.

## Gate D -- scale-free (Section D)

600-bar walk, ticks rounded to 0.05.

| scale | NaN masks equal | bit-identical | max\|diff\| |
|---|---|---|---|
| x8 | True | **True** | 0.000e+00 |
| x64 | True | **True** | 0.000e+00 |
| x10 | True | False | 5.551e-15 |
| x3.7 | True | False | 5.773e-15 |

The module computes each window's values as `LN(close / the window's own first close)`, not a
shared `LN(close)` array (the `rd_quadfit_resid_20` / `level_shift_size` device): under a
power-of-two rescale both the numerator and the window's own first close scale by the same
exactly-representable factor, so the ratio -- and the whole window built from it -- comes back
BIT-IDENTICAL, not merely invariant in real-number arithmetic. An earlier version of this module
used a single shared `LN(close)` array and measured only ~1e-14 agreement at x8/x64 (not
bit-identical): `tests/test_mpdisc_250.py` pins the measured shape directly, exact equality
(`base[m] == scaled[m]`) at x8/x64, and `tol=1e-9` at x10/x3.7.

## Gate C -- reachability (Section E, synthetic; real-data counts are the launcher's Gate E run)

600-bar frames (walk, tick-rounded walk, student-t walk): `MPDISC_250` fires on **351 of 600**
bars in every frame (`600 - 249 = 351`, i.e. every bar from the first eligible one fires on these
synthetic frames), ranging **0.5578 to 0.9924**, all distinct (`nunique` 351 on every frame).

## rho against the issue's named comparator, RD_QUADFIT_RESID_20 (Section F, synthetic proxy)

2000-bar walk, Spearman rank correlation: **MPDISC_250 vs RD_QUADFIT_RESID_20 rho = 0.0070**
(n = 1751).

⚠ This is a single-synthetic-walk proxy, not Gate E. The launcher's Gate E run (89 BIST frames,
687 comparators) is the number that decides ship or revert; this number only shows the column is
not trivially restating `RD_QUADFIT_RESID_20` on one synthetic frame.

## Hand-built edge cases (Section G)

* **Exact motif**: a length-10 pattern is affine-transformed (`2x+1`) into the first candidate
  position of a 250-bar window and affine-transformed differently (`5x-3`) into the query (the
  last 10 bars); the rest of the window is independent noise. z-normalisation cancels any affine
  transform exactly, so the best match's correlation comes back **1.0** (measured: `1.0` exactly),
  not merely "close to it".
* **Flat window**: a 300-bar constant close (every `x_i` identical): the column is NaN on
  **every** bar (measured: `True`).
* **Flat query only**: the window's body is real noise but the last 10 bars are constant -- NaN
  on that bar regardless of the (real-shaped) candidates (measured: `nan`).

## Floating-point flatness guard (not in the issue, found while testing)

An EXACTLY constant window or subsequence has population sd EXACTLY 0 in real arithmetic, but
`ndarray.std()` computes it via an intermediate mean that need not round back to the exact input
value (10 and 250 are not powers of two), so a bit-identical-constant run measured **8.888e-16**
instead of 0 on a first version of this module that used plain `.std()` -- indistinguishable, under
the `FLAT_EPS * window_sd` ratio test, from a tiny amount of real shape (both numerator and
denominator carried the SAME rounding-noise order of magnitude), which made the flat-window test
come back MPDISC_250 = 1.0 on every bar instead of NaN. `ptp(window) == 0` (max == min, exact and
rounding-free) now overrides `.std()` to exactly 0 in that one case; `test_flat_window_is_nan_everywhere`
pins the fix.

## Bad close (Section H)

700-bar walk, one bad close (`nan`, `0.0`, or `-1.0`) planted at position 300 (chosen > `W - 1` so
the affected range does not overlap the warm-up NaN floor). For all three bad values: exactly
**250** close indices go from a value to NaN, spanning **[300, 549]** -- i.e. every window
`end in [300, 300 + 249]` holds close index 300, which is exactly `W = 250` windows.

## Gate E

Gate E: pending, run by issue-solver after this session.

## Gate F

Commands run in this worktree:

```
python -m pytest -q tests/test_mpdisc_250.py tests/test_readme_counts.py tests/test_altport2_ports.py \
  tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 1 failed (`test_every_indicator_that_needs_a_row_has_one`, naming
`['mpdisc_250', 'ovlp']` -- `ovlp` is a pre-existing, unrelated owed row; `mpdisc_250` is this
port's own Gate-E-owed row -- both expected, not a finding), 2314 passed, 7 skipped.

```
python docs/measure_mpdisc_250_cpu.py
```
(`NPY_DISABLE_CPU_FEATURES = 'AVX512F AVX512_SKX AVX2 FMA3'`, confirmed those four off; `SSSE3`,
`SSE41`, `POPCNT`, `SSE42`, `AVX`, `F16C`, `AVX512CD`, `AVX512_CLX`, `AVX512_CNL`, `AVX512_ICL`
still enabled on this machine.) Result: 18 passed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).
