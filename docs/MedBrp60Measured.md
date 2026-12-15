# MEDBRP-60 -- measured numbers

Issue #500. Module: `pandas_ta/statistics/medbrp_60.py` (`medbrp_60`). Column: `MEDBRP_60`.
All numbers below come from `python docs/measure_medbrp_60.py` and
`python docs/measure_medbrp_60_cpu.py`, run in this worktree.

## Parameters (Section A)

`N = 60` (closes), `F = 0.10`. Matches the issue's own `window (N) = 60 closes`, `f = 0.10`.

## Gate A -- correctness (Section B)

Source kind "math": no Pine line, no TA-Lib C function. Checked against an independent,
module-free Python loop (`_loop` in `tests/test_medbrp_60.py` / `independent_loop` in
`docs/measure_medbrp_60.py`) that re-implements the issue's own formula with plain Python
(`math.log`, `sorted()` for the median, a Python `sum()` for the count) -- no `np.median`, no
`sliding_window_view`, no vectorised comparisons.

On three 500-bar frames (a gaussian walk, the same walk tick-rounded to 0.05, and a student-t(3)
walk):

* NaN masks equal between the module and the loop: **True**, all three frames.
* max|difference| where both are non-NaN: **0.000e+00** on all three (n = 441 =
  500 - 59 each) -- the two median methods (`np.median` on a `sliding_window_view` vs. a Python
  `sorted()` list) and the two counting methods (a vectorised `<` comparison vs. a Python
  generator `sum`) agree exactly on every measured window.

## Gate B -- causality (Section C)

Future-perturbation sweep on a 600-bar walk: spike bar `j` alone (x5) for 13 offsets
(`j = 150, 185, .., 570`), checking every bar before `j`.

* Real module: **leaked at 0 of 13 offsets**, at a 1e-9 tolerance. Worst measured |difference| on
  any bar before any `j`: **0.000e+00**.
* Mutant (the write index shifted one bar earlier, `full[N-1:]` -> `full[N-2:-1]`, rebuilt
  independently in `docs/measure_medbrp_60.py`'s own `_mutant()`, not imported from the test
  module): **live=True** (differs from the real module on an unperturbed walk) and **leaked at 13
  of 13 swept offsets**, worst|diff| **8.333e-01**.

## Gate D -- scale-free (Section D)

600-bar walk, ticks rounded to 0.05.

| scale | NaN masks equal | bit-identical | max\|diff\| |
|---|---|---|---|
| x8 | True | **True** | 0.000e+00 |
| x64 | True | **True** | 0.000e+00 |
| x10 | True | **True** | 0.000e+00 |
| x3.7 | True | **True** | 0.000e+00 |

`MEDBRP_60` depends on price only through DIFFERENCES of `ln(close)` -- the median `m`, the band
half-width `h = F * (max(x) - min(x))`, and every `|x_i - m|` comparison are all differences of
log-closes -- so it is invariant under any positive rescale of price in exact arithmetic
(`ln(k*a) - ln(k*b) = ln(a) - ln(b)`). Measured here, this cancellation turned out BIT-IDENTICAL
at all four tested scales (not only the power-of-two x8/x64 that are exact float multiplies),
unlike `levcorr_250`'s log-RATIO form, which is bit-identical at x8/x64 and only within ~5e-16 at
x10/x3.7. `tests/test_medbrp_60.py` pins the measured shape directly: exact equality
(`base[m] == scaled[m]`) at x8/x64, and `tol=1e-9` at x10/x3.7, rather than one loose tolerance
covering all four.

## Gate C -- reachability (Section E, synthetic; real-data counts below are the Gate E run)

600-bar frames (walk, tick-rounded walk, student-t walk): `MEDBRP_60` fires on **541 of 600**
bars in every frame (`600 - 59 = 541`, i.e. every bar from the first eligible one fires on these
synthetic frames). On real data (89 BIST frames, the Gate E run below): 398849 pooled bars,
393598 non-NaN, 393350 of those non-zero.

## rho against the issue's three named comparators (Section F, synthetic proxy)

2000-bar walk, Spearman rank correlation, with `high = close * 1.002`, `low = close * 0.998` (a
synthetic non-degenerate OHLC proxy band, since `medbrp_60` itself needs only `close`):

| vs NM_PRICE_DENSITY_10 | vs C22MODE10_100 | vs TTR_SNR_20 |
|---|---|---|
| -0.0695 (n=1941) | -0.2154 (n=1900) | 0.0639 (n=1941) |

⚠ This whole table is a synthetic-walk proxy, not Gate E. The launcher's Gate E run (89 BIST
frames, 687 comparators) is the number that decides ship or revert; this table only shows the
column is not trivially restating any of the three named comparators on a single synthetic frame.

## Hand-built edge cases (Section G)

* **Straight-line ladder**: `close = e^x`, `x = 0, 1, .., 59` exactly. Median `m = 29.5`
  (average of the two middle sorted values, 29 and 30), `h = 0.10 * (59 - 0) = 5.9`. The integers
  strictly within 5.9 of 29.5 are 24..35 inclusive -- 12 of 60 -- so `MEDBRP_60` comes back
  **exactly 0.2** (not merely "about"), matching the issue's "a window moving in a straight line
  gives about 0.2" to the decimal, by construction rather than by chance.
* **Flat window**: a 120-bar constant close (every `x_i` identical, so `max(x) = min(x)`,
  `h = 0`): the column is NaN on **every** bar (measured: `True`).

## Bad close (Section H)

400-bar walk, one bad close (`nan`, `0.0`, or `-1.0`) planted at position 150. For all three bad
values: exactly **60** close indices go from a value to NaN, spanning **[150, 209]** -- i.e. every
window `end in [150, 150 + 59]` holds close index 150, which is exactly `N = 60` windows (unlike
`levcorr_250`'s `W + 1`, because this column reads one close per window position directly, not a
return spanning two closes).

## Gate E

Run `is500-medbrp_60-82c71734`, 89 BIST frames, 687 comparators, recorded in `docs/gate_e_ledger.csv`
2026-12-07.

| column | max\|rho\| | against | n | perframe max median \|rho\| | verdict |
|---|---|---|---|---|---|
| MEDBRP_60 | 0.1480 | CHOP | 393495 | 0.1522 | SHIP |

Pooled \|rho\| 0.1480 and the per-frame max median \|rho\| 0.1522 (0 of 89 frames at or above 0.90)
are both well under the 0.76 SHIP line in `CLAUDE.md`'s Gate E row -- `MEDBRP_60` ships. 1 of the
687 comparators was degenerate on this run (not `MEDBRP_60`, measured in the run's own
`n_degenerate` field). Fire counts on this run (Gate C above): 398849 pooled bars, 393598
non-NaN, 393350 of those non-zero.

**Owed, not yet applied (round-1 review, 2026-12-07):** `pandas_ta/statistics/medbrp_60.py:99-101`
still reads "roughly 2 of the 60 points" where the correct count is 12 (6 either side of the
median) -- a real docstring bug, held back only because this run's `module_sha1` in
`docs/gate_e_ledger.csv` is pinned to the file's current bytes; editing the file now would strand
the SHIP row as stale with no way for this session to re-run Gate E and re-record it. Line 55's
`valid = np.isfinite(m) & (h > 0.0)` carries an equally harmless dead `isfinite(m)` clause for the
same reason. Both must land in the same future commit that re-runs Gate E and re-records this row
-- do not fix one without the other, and do not fix either without a fresh ledger row.

## Gate F

Commands run in this worktree:

```
python -m pytest -q tests/test_medbrp_60.py tests/test_readme_counts.py tests/test_altport2_ports.py \
  tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result (rerun after the round-1 review fixes below): 1 failed
(`test_every_indicator_that_needs_a_row_has_one`, naming `['ovlp']` -- a pre-existing, unrelated
owed row, not this port's -- expected, not a finding), 2311 passed, 7 skipped.

```
python docs/measure_medbrp_60_cpu.py
```
(`NPY_DISABLE_CPU_FEATURES = 'AVX512F AVX512_SKX AVX2 FMA3'`, confirmed those four off; `SSSE3`,
`SSE41`, `POPCNT`, `SSE42`, `AVX`, `F16C`, `AVX512CD`, `AVX512_CLX`, `AVX512_CNL`, `AVX512_ICL`
still enabled on this machine.) Result: 16 passed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).
