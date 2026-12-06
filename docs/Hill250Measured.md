# HILL-250 -- measured numbers

Issue #497. Module: `pandas_ta/statistics/hill_250.py` (`hill_250`). Columns: `HILL_250_UP`,
`HILL_250_LO`, `HILL_250_ABS`, `HILL_250_ASYM`. All numbers below come from
`python docs/measure_hill_250.py` and `python docs/measure_hill_250_cpu.py`, run in this worktree.

## Parameters (Section A)

`round_half_up(0.05 * 250) = 13` (`K`), `round_half_up(0.10 * 250) = 25` (`K_ABS`), `W = 250`.
Matches the issue's own stated `k = 13`, `k_abs = 25`.

## Gate A -- correctness (Section B)

Source kind "math": no Pine line, no TA-Lib C function. Checked against an independent,
module-free Python loop (`_loop` in `tests/test_hill_250.py` and `docs/measure_hill_250.py`) that
re-implements the issue's own formula with plain Python/`numpy` scalar calls, no
`sliding_window_view`, no batched sort.

On three 500-bar frames (a gaussian walk, the same walk tick-rounded to 0.05, and a student-t(3)
walk), for every one of `HILL_250_UP`, `HILL_250_LO`, `HILL_250_ABS`:

* NaN masks equal between the module and the loop: **True**, all nine comparisons.
* max|difference| where both are non-NaN: **0.000e+00**, all nine comparisons (250 non-NaN bars
  compared each time).

## Gate B -- causality (Section C)

Future-perturbation sweep on a 1200-bar walk: spike bar `j` alone (x5) for 20 offsets
(`j = 300, 345, .., 1155`), checking every bar before `j` on all four columns.

* Real module: **leaked at 0 of 20 offsets**, at a 1e-9 tolerance. Worst measured |difference| on
  any bar before any `j`: **4.441e-16** -- see "A measured floating-point caveat" below; this is
  not a leak, it is why the comparison uses a tolerance at all.
* Mutant (the `HILL_250_UP` window-to-bar write shifted one bar earlier, mirroring `burst_250`'s
  mutant, rebuilt independently in `docs/measure_hill_250.py`'s own `_mutant()` rather than
  imported from the test module): **live=True** (differs from the real module on an unperturbed
  walk) and **leaked at 20 of 20 swept offsets**, worst|diff| **3.024e-01** -- printed directly by
  `python docs/measure_hill_250.py`'s Section C, not merely asserted `> 0` by
  `tests/test_hill_250.py::test_mutant_is_caught`.

### A measured floating-point caveat, not a defect

While building this module's tests, repeated calls to `hill_250` on the *exact same* `pandas.Series`
object sometimes returned a value differing from a previous call by about 1 ULP (max|diff|
4.44e-16 on `HILL_250_UP` near 0.2, at close index 255 of a 1200-bar walk). Isolated down to a
plain-numpy reproduction with no pandas involved (`docs/measure_hill_250.py` debug history in this
file's first commit): `np.log(sorted_window[:, :13]).mean(axis=1)`, called twice on bit-identical
input, is not always bit-reproducible -- which SIMD code path numpy's vectorised mean takes for a
given call's freshly-allocated temporary arrays can differ based on their memory alignment, which
in turn depends on the process's allocation history, not on the data. Confirmed NOT to be a
causality bug: a manual, non-batched recomputation of the same window agrees with the "later call"
value, and every call AFTER the first in a given process agrees with every other later call
bit-for-bit (`tests/test_hill_250.py` and `docs/measure_hill_250.py` both call `hill_250` once on
throwaway data before measuring anything, to avoid measuring this instead of the module -- see
`_warm_up`). Section H confirms 0 mismatches in 30 repeat calls after warm-up.

This is the same class of thing the task's own CPU-variant note warns about ("float results differ
in the last bits by CPU"), except it can happen within one process depending on allocator state,
not only across CPUs. Every numeric comparison in `tests/test_hill_250.py` (Gate A, causality,
scale-free) uses a 1e-9 tolerance because of this -- nine orders of magnitude looser than the
measured ~1e-15/1e-16 noise, so it cannot hide a real defect of the kind these tests are for.

## Gate D -- scale-free (Section D)

1200-bar walk, ticks rounded to 0.05, `_warm_up()` called first.

| scale | column | NaN masks equal | bit-identical | max\|diff\| |
|---|---|---|---|---|
| x8 | UP/LO/ABS/ASYM | True | **True** | 0.000e+00 |
| x64 | UP/LO/ABS/ASYM | True | **True** | 0.000e+00 |
| x10 | UP/LO/ABS/ASYM | True | False | 6.661e-15 to 1.465e-14 |
| x3.7 | UP/LO/ABS/ASYM | True | False | 5.773e-15 to 1.243e-14 |

In exact arithmetic, rescaling price by ANY positive constant leaves every log return unchanged
(`ln(k*a/k*b) = ln(a/b)`), so xi is scale-free in the mathematics regardless of `k`. In floating
point, x8/x64 are exact float multiplies (powers of two), so the ratio -- and everything built from
it -- is bit-identical; x10/x3.7 are not exact at the multiply step, so each return picks up
independent last-bit rounding noise, measured here at 1.5e-14 or less. `tests/test_hill_250.py`
pins both bands at a 1e-9 / 2e-13 tolerance respectively (loose enough to absorb the Gate B
caveat above too), not bit-exact, per that caveat.

## Gate C -- reachability (Section E, synthetic; real-data counts are the launcher's Gate E run)

1200-bar frames (walk, tick-rounded walk, student-t walk): all four columns fire on **950 of 1200**
bars in every frame (`1200 - 250 = 950`, i.e. every bar from the first eligible one fires on these
synthetic frames -- none of the NaN branches beyond the warm-up triggered on these particular
walks; the hand-built tie/short-tail cases below show the branches themselves do fire on
constructed data).

## rho against the issue's three named comparators (Section F, synthetic proxy)

2000-bar walk, Spearman rank correlation, `TS_KURT_60` / `TS_MEDSKEW_20` / `IEASYM_260_2.0`:

| column | vs TS_KURT_60 | vs TS_MEDSKEW_20 | vs IEASYM_260_2.0 |
|---|---|---|---|
| HILL_250_UP | 0.4201 | -0.1383 | 0.2980 |
| HILL_250_LO | 0.0950 | -0.1382 | -0.3440 |
| HILL_250_ABS | 0.2238 | -0.1101 | -0.0877 |
| HILL_250_ASYM | 0.3130 | -0.0502 | 0.5196 |

⚠ This is a synthetic-walk proxy, not Gate E. The launcher's Gate E run (89 BIST frames, 687
comparators) is the number that decides ship or revert; this table only shows the columns are not
trivially restating the three named comparators on a single synthetic frame.

## Hand-built edge cases (Section G)

* **Tie at the rank-13/14 threshold** (upper tail): 12 large positive deviations, then two more
  deviations tied exactly at 0.015 (ranks 13 and 14): `HILL_250_UP` on that window is **NaN**, per
  the issue's own "s_k == s_(k+1)" rule.
* **Fewer than k + 1 = 14 tail values**: a 250-return window with only 5 positive and 5 negative
  movers (the rest exactly 0, so excluded from both tails): both `HILL_250_UP` and `HILL_250_LO`
  are **NaN**.

## Bad close (Section I)

1200-bar walk, one bad close (`nan`, `0.0`, or `-1.0`) planted at position 400. For all three bad
values: exactly **251** close indices go from a value to NaN, spanning **[400, 650]** -- i.e.
`close[400 - 250 .. 400]` through `close[400 .. 400 + 250]`, matching "a bad close spoils the two
returns touching it, which together sit inside `W + 1` windows" (the same count this fork's other
250-window modules, e.g. `burst_250`, document for their own bad-close case).

## Flat window (Section J)

A 300-bar constant close (all returns exactly 0, so every deviation is exactly 0, so neither tail
ever has a single member): **every** column is NaN on **every** bar.

## Gate E

Run `is497-hill_250-919b22c8`, 89 BIST frames, 687 comparators (329 `compute_all` + 358 manifest),
recorded into `docs/gate_e_ledger.csv` (measured 2026-12-06):

| column | max\|rho\| | against | n | per-frame max median\|rho\| | verdict |
|---|---|---|---|---|---|
| `HILL_250_UP` | 0.2691 | `ZIGZAG` | 30502 | 0.2518 | SHIP |
| `HILL_250_LO` | 0.2153 | `ZIGZAG` | 30426 | 0.2277 | SHIP |
| `HILL_250_ABS` | 0.2868 | `ZIGZAG` | 30475 | 0.2918 | SHIP |
| `HILL_250_ASYM` | 0.0948 | `Dist_from_Low_252_pct` | 362233 | 0.1439 | SHIP |

All four pooled and per-frame-max-median values sit under the 0.76 SHIP line (`r3-perframe-0.90`
bands); none reach DISCLOSE, DISCLOSE_GAP or STRUCK. All four columns ship as built, unchanged
from the Gate A-D sections above, no column removed, no waiver needed.

## Gate F

Commands run in this worktree:

```
python -m pytest -q tests/test_hill_250.py tests/test_readme_counts.py tests/test_altport2_ports.py \
  tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Re-run after the Gate E ledger row above was recorded: 1 failed
(`test_every_indicator_that_needs_a_row_has_one`, now only the pre-existing unrelated `ovlp` row,
still owed -- expected, not a finding), 2289 passed, 7 skipped.

```
python docs/measure_hill_250_cpu.py
```
(`NPY_DISABLE_CPU_FEATURES = 'AVX512F AVX512_SKX AVX2 FMA3'`, confirmed those four off; `SSSE3`,
`SSE41`, `POPCNT`, `SSE42`, `AVX`, `F16C`, `AVX512CD`, `AVX512_CLX`, `AVX512_CNL`, `AVX512_ICL`
still enabled on this machine.) Result: 18 passed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).
