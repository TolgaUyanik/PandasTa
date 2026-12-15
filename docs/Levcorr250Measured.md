# LEVCORR-250 -- measured numbers

Issue #499. Module: `pandas_ta/statistics/levcorr_250.py` (`levcorr_250`). Column: `LEVCORR_250`.
All numbers below come from `python docs/measure_levcorr_250.py` and
`python docs/measure_levcorr_250_cpu.py`, run in this worktree.

## Parameters (Section A)

`W = 250` (returns), `TAUS = (1, 2, 3, 4, 5)`. Matches the issue's own `W = 250`, `tau = 1..5`.

## Gate A -- correctness (Section B)

Source kind "math": no Pine line, no TA-Lib C function. Checked against an independent,
module-free Python loop (`_loop` in `tests/test_levcorr_250.py` / `independent_loop` in
`docs/measure_levcorr_250.py`) that re-implements the issue's own formula with a plain Python loop
over lags and `np.corrcoef` per pair, no prefix sums, no batched arithmetic.

On three 500-bar frames (a gaussian walk, the same walk tick-rounded to 0.05, and a student-t(3)
walk):

* NaN masks equal between the module and the loop: **True**, all three frames.
* max|difference| where both are non-NaN: **1.444e-16** (walk), **6.939e-17** (tick-rounded),
  **6.939e-17** (student-t) -- floating-point noise from summation order (prefix sums vs.
  `np.corrcoef`'s own reduction), not a defect; `tests/test_levcorr_250.py` uses a 1e-9 tolerance
  for this reason.

## Gate B -- causality (Section C)

Future-perturbation sweep on a 1200-bar walk: spike bar `j` alone (x5) for 20 offsets
(`j = 300, 345, .., 1155`), checking every bar before `j`.

* Real module: **leaked at 0 of 20 offsets**, at a 1e-9 tolerance. Worst measured |difference| on
  any bar before any `j`: **0.000e+00**.
* Mutant (the write index shifted one bar earlier, `full[W:]` -> `full[W-1:-1]`, rebuilt
  independently in `docs/measure_levcorr_250.py`'s own `_mutant()`, not imported from the test
  module): **live=True** (differs from the real module on an unperturbed walk) and **leaked at 20
  of 20 swept offsets**, worst|diff| **9.088e-02**.

### A bug found and fixed while building this, not a residual defect

The first implementation computed each lag's sums from plain `numpy.cumsum` prefix sums of `r`,
`r^2` and `r^4`. That is wrong in the presence of a non-finite return: `numpy.cumsum` propagates a
single `NaN` to every later cumulative entry, so a window-sum difference `cr[hi] - cr[lo]` with
both `hi` and `lo` PAST the bad point stays `NaN - NaN = NaN` forever, instead of cancelling back
to the correct finite sum once the bad return exits the window. Measured directly: a single bad
close at position 400 of a 1200-bar frame poisoned **800** downstream bars (`[400, 1199]`) instead
of the expected 251. Fixed by summing `np.where(bad, 0.0, r)` ("safe" arrays, as `hill_250` does
for its sliding windows) and separately tracking a prefix sum of the bad-return count per range, so
a window is forced to `NaN` only while it actually contains the bad return -- re-measured below
(Section H) at exactly 251.

## Gate D -- scale-free (Section D)

1200-bar walk, ticks rounded to 0.05.

| scale | NaN masks equal | bit-identical | max\|diff\| |
|---|---|---|---|
| x8 | True | **True** | 0.000e+00 |
| x64 | True | **True** | 0.000e+00 |
| x10 | True | False | 4.372e-16 |
| x3.7 | True | False | 3.747e-16 |

In exact arithmetic, rescaling price by ANY positive constant leaves every log return unchanged
(`ln(k*a/k*b) = ln(a/b)`), so `LEVCORR_250` is scale-free in the mathematics regardless of `k`. In
floating point, x8/x64 are exact float multiplies (powers of two), so the ratio -- and the
correlations built from it -- are bit-identical; x10/x3.7 are not exact at the multiply step, so
each return picks up independent last-bit rounding noise, measured here at under 5e-16.
`tests/test_levcorr_250.py` pins both bands at a 1e-9 tolerance (loose enough to absorb Gate A's
summation-order noise too), not bit-exact.

## Gate C -- reachability (Section E, synthetic; real-data counts are the launcher's Gate E run)

1200-bar frames (walk, tick-rounded walk, student-t walk): `LEVCORR_250` fires on **950 of 1200**
bars in every frame (`1200 - 250 = 950`, i.e. every bar from the first eligible one fires on these
synthetic frames -- the hand-built constant-return case below shows the NaN branch itself does
fire on constructed data).

## rho against the issue's three named comparators (Section F, synthetic proxy)

2000-bar walk, Spearman rank correlation, `OSAP_RETSKEW_21` / `IEASYM_260_2.0` / `TS_MEDSKEW_20`:

| vs OSAP_RETSKEW_21 | vs IEASYM_260_2.0 | vs TS_MEDSKEW_20 |
|---|---|---|
| -0.0740 (n=1750) | -0.3270 (n=1740) | -0.1140 (n=1750) |

⚠ This is a synthetic-walk proxy, not Gate E. The launcher's Gate E run (89 BIST frames, 687
comparators) is the number that decides ship or revert; this table only shows the column is not
trivially restating any of the three named comparators on a single synthetic frame.

## Hand-built edge cases (Section G)

* **Constant-return window**: `close = 100 * 1.02^k`, so every one of the 250 returns is identical
  (`r = ln(1.02) ≈ 0.0198` throughout; `tests/test_levcorr_250.py` pins the same case with a
  different constant, `r = 0.001`): the standard deviation of `r_t` is 0 for every lag, so every
  `L(tau)` is NaN, and the (plain, not `nanmean`) mean of the five is **NaN** -- matches the issue's
  own rule.
* An alternating-zero-return window (every other return forced to exactly 0) was also measured:
  `LEVCORR_250` came back **-0.0388** (finite, not NaN) on that construction -- the zero-return
  positions did not drive any single lag's full sd to exactly 0 on that particular window, so this
  is reported as a measured data point, not a second NaN case.

## Bad close (Section H)

1200-bar walk, one bad close (`nan`, `0.0`, or `-1.0`) planted at position 400. For all three bad
values: exactly **251** close indices go from a value to NaN, spanning **[400, 650]** -- i.e.
`close[400 - 250 .. 400]` through `close[400 .. 400 + 250]`, matching "a bad close spoils the two
returns touching it, which together sit inside `W + 1` windows" (the same count `hill_250`
documents for its own bad-close case, and the count this module's first, buggy implementation
failed to produce -- see the Gate B section above).

## Flat window (Section I)

A 300-bar constant close (every return exactly 0, so every tau's sd is exactly 0): the column is
NaN on **every** bar.

## Gate E

Launcher's run (`is499-levcorr_250-a45fc9d0`, 89 BIST frames, 687 comparators, 398849 pooled bars;
376599 of those non-NaN, all 376599 non-zero; `pandas_ta_src_sha1`
`43039fe2c4c832fe175be8dc9e5de01c363d6c0f`):

| column | max\|rho\| | against | n | per-frame max median\|rho\| | verdict |
|---|---|---|---|---|---|
| `LEVCORR_250` | 0.2403 | `Ret_252d_pct` (manifest) | 376421 | 0.3053 | SHIP |

0.2403 < 0.76 ship line (band table in `CLAUDE.md`'s Gate E row): ships, no column removed.
Ledger row recorded: `python docs/gate_e_ledger.py record <run dir> --measured 2026-12-07`.

## Gate F

Commands run in this worktree:

```
python -m pytest -q tests/test_levcorr_250.py tests/test_readme_counts.py tests/test_altport2_ports.py \
  tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Re-run at HEAD (after the Gate E ledger row for `levcorr_250` was recorded in 35fe0bb): 1 failed
(`test_every_indicator_that_needs_a_row_has_one`, naming `['ovlp']` only -- a pre-existing,
unrelated owed row -- expected, not a finding), 2303 passed, 7 skipped.

```
python docs/measure_levcorr_250_cpu.py
```
(`NPY_DISABLE_CPU_FEATURES = 'AVX512F AVX512_SKX AVX2 FMA3'`, confirmed those four off; `SSSE3`,
`SSE41`, `POPCNT`, `SSE42`, `AVX`, `F16C`, `AVX512CD`, `AVX512_CLX`, `AVX512_CNL`, `AVX512_ICL`
still enabled on this machine.) Result: 16 passed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).
