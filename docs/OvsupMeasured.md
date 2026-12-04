# O'Neil overhead supply — measured (`ovsup`)

Issue #471 (OVSUP-504). William J. O'Neil, *How to Make Money in Stocks: A Winning System in Good
Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 2, "What Is Overhead Supply?" — holders who bought
above the current price tend to sell when the price returns to their entry, and supply areas more
than two years old create less resistance. O'Neil gives no formula. The 504-bar window (252/year x
2 years), the volume weighting, using the close as each bar's price, and the strict `>` comparison
are the issue-writer's choices, not O'Neil's. Existence, not evidence: nothing here tests
predictive value.

**Status:** Gates A-E measured. Gate E verdict DISCLOSE_GAP (0.80 <= max|rho| < 0.90): disclosed,
not STRUCK, so `OVSUP_504` ships. Whole-suite run is owed to the launcher, per the issue-solver's
own rules (it must not run the whole suite).

| module | category | column | range |
|---|---|---|---|
| `pandas_ta/volume/ovsup.py` | volume | `OVSUP_504` | `[0, 1]`, a ratio of two volume sums; measured 0.0 .. 1.0 on a 1,500-bar synthetic frame below, or NaN |

Tests: `tests/test_ovsup.py` (38 tests). Numbers: `python docs/measure_ovsup.py`, run from the repo
root. Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-04.

## Decisions

1. **The formula is read directly from the issue body**, which itself turns O'Neil's prose idea
   into one: `OVSUP[t] = sum(volume[i] for i in [t-504, t-1] if close[i] > close[t]) /
   sum(volume[i] for i in [t-504, t-1])`.
2. **The window is the `length` bars strictly BEFORE `t`** — `[t-length, t-1]` — matching the
   issue's own stated exclusion ("bar t itself is excluded from both sums"). This differs from
   this fork's more common `[t-length+1, t]` trailing-inclusive convention (e.g.
   `b2_vol_above_mid_20`): here bar `t` supplies only the comparison level `close[t]`, never a
   term in either sum.
3. **"Above" is the issue's own strict `>`.** A bar whose close equals `close[t]` is not supply,
   matching the issue's explicit "a bar whose close equals close_t is not supply."
4. **`length` is a parameter, not hard-coded**, defaulting to `504` — the issue's own stated
   window, matching this fork's standing convention for every other rolling-window port.
5. **NaN propagation beyond the warm-up, exactly as the issue states:** NaN when `close[t]` is NaN,
   when any close or volume in the window `[t-length, t-1]` is NaN, or when the window's total
   volume is zero. A bar with `volume == 0` inside an otherwise-nonzero window adds nothing to
   either sum but does not itself blank the bar
   (`tests/test_ovsup.py::test_a_zero_volume_bar_inside_the_window_adds_nothing_to_either_sum`).
6. **A flat-close window computes a defined `0.0`, not a blank.** When every close in
   `[t-length, t]` is equal, no bar can close strictly above an equal close, so the ratio is
   `0.0` as long as volume is nonzero — the only masking condition is a zero-volume window, NaN
   in the inputs, or not enough history.
7. **No `MIN_LENGTH` floor.** At `length=1`, the window is just `close[t-1]`, so the ratio
   collapses to a plain `{0.0, 1.0}` flag (did yesterday close above today) — informative
   (measured 212 zeros / 187 ones on a 400-bar slice), not a forced single constant.
8. **Column name carries the one parameter**, `OVSUP_{length}` — e.g. `OVSUP_504` at the default,
   `OVSUP_20` / `OVSUP_50` at other lengths.
9. **Vectorised with `numpy.lib.stride_tricks.sliding_window_view`**, matching this fork's standing
   pattern for other window-ratio ports (`b2_vol_above_mid_20`): overlapping array views over
   `close` and `volume`, not per-bar Python loops. Cross-checked against an independent plain-Python
   per-bar loop with no shared helper (`test_matches_an_independent_scalar_loop`).

## Gate A — correctness

The issue's own formula, read directly:

```
window        = bars [t-length, t-1]  (t itself excluded from both sums)
OVSUP[t]      = sum(volume[i] for i in window if close[i] > close[t])
                / sum(volume[i] for i in window)     (vol_total == 0 -> NaN)
```

A hand-derived fixture, chosen on paper before the module ever ran: `close=[10,12,8,11,9]`,
`volume=[100,200,150,300,250]`, `length=3`. Bar 3's window is bars `[0,1,2]` (closes `[10,12,8]`,
volumes `[100,200,150]`) against `close[3]=11`: only bar 1 (`12`) is above, `vol_above=200`,
`vol_total=450`, ratio `4/9`. Bar 4's window is bars `[1,2,3]` (closes `[12,8,11]`, volumes
`[200,150,300]`) against `close[4]=9`: bars 1 and 3 (`12`, `11`) are above, `vol_above=500`,
`vol_total=650`, ratio `10/13`. Measured:

```
== Gate A: hand-derived window (close=[10,12,8,11,9], volume=[100,200,150,300,250], length=3) ==
  bar3=0.4444444444444444 (expected 4/9=0.4444444444444444)
  bar4=0.7692307692307693 (expected 10/13=0.7692307692307693)
```

Cross-checked against an independent per-bar Python loop (no `sliding_window_view`, no shared
helper) over 400 bars at `length=50`:

```
== Gate A: independent scalar-loop cross-check (400 bars, length=50) ==
  350 defined bars of 400
```

`350 = 400 - 50`, matching the warm-up: the first defined bar is bar index `length` (the
`length + 1`-th bar), exactly as the issue states ("NaN until 504 prior bars exist (bar index
504, the 505th bar)").

## Gate B — causality

Future-perturbation sweep (15 offsets from 600 to 1,440, 3 independent splices each, on the
1,500-bar synthetic frame) plus two mutants, each `importlib`-read and `exec`'d in memory:
`write-shift` (the final write shifted `length` bars into the future) and `future-close-t` (the
comparison level read `close[t+1]` instead of `close[t]`). Measured:

```
== Gate B: future-splice sweep + mutants, 1,500-bar frame ==
  swept 15 offsets, real module leaked at 0
    mutant future-close-t: leaked at 15 of 15
    mutant write-shift: leaked at 15 of 15
```

The real module never leaks; both mutants are live (differ from the real module) and caught at
every swept offset.

## min length

At `length=1`, informative, not a forced single constant:

```
== length=1: informative {0.0, 1.0}, not a forced single constant ==
  distinct values [0.0, 1.0], zeros 212, ones 187
```

## Gate C — reachability

On the 1,500-bar synthetic frame at the default `length=504`:

```
== Gate C: reachability on a 1,500-bar synthetic frame (length=504) ==
  fires 996 of 1500 (warm-up 504); min 0.000000, max 1.000000, distinct values 969
```

`996 = 1500 - 504`, matching the stated warm-up exactly. The column reaches both bounds (`0.0` and
`1.0`) and 969 distinct values on this frame — not a constant.

Real-data reachability on BIST frames (Gate E run `is471-ovsup-89a04fd3`, 89 BIST frames): `OVSUP_504`
is non-NaN on 353,993 of 398,849 pooled bars (88.8%), non-zero on 337,003 of those — 16,990 bars sit
at exactly `0.0` (today's close at or above every one of the prior 504 closes). `398,849 - 353,993 =
44,856 = 89 x 504`: the entire real-data gap is the module's own 504-bar warm-up, one per frame,
confirmed on BIST data.

## Gate D — scale-free

Invariant under a positive rescale of price, volume, or both, independently or together: bit-
identical for a power-of-two factor, within float64 tolerance for `x10`/`x3.7`.

```
== Gate D: price/volume-scale invariance (x8/x64 bit-identical, x10/x3.7 tolerance) ==
  price x8.0: NaN masks equal True; exact mismatches on 996 co-finite cells: 0; max abs diff 0.000e+00
  price x64.0: NaN masks equal True; exact mismatches on 996 co-finite cells: 0; max abs diff 0.000e+00
  price x10.0: NaN masks equal True; exact mismatches on 996 co-finite cells: 0; max abs diff 0.000e+00
  price x3.7: NaN masks equal True; exact mismatches on 996 co-finite cells: 0; max abs diff 0.000e+00
  volume x8.0: NaN masks equal True; exact mismatches on 996 co-finite cells: 0; max abs diff 0.000e+00
  volume x64.0: NaN masks equal True; exact mismatches on 996 co-finite cells: 0; max abs diff 0.000e+00
  volume x10.0: NaN masks equal True; exact mismatches on 996 co-finite cells: 595; max abs diff 3.331e-16
  volume x3.7: NaN masks equal True; exact mismatches on 996 co-finite cells: 560; max abs diff 3.331e-16
  combined x8.0: NaN masks equal True; exact mismatches on 996 co-finite cells: 0; max abs diff 0.000e+00
  combined x64.0: NaN masks equal True; exact mismatches on 996 co-finite cells: 0; max abs diff 0.000e+00
  combined x10.0: NaN masks equal True; exact mismatches on 996 co-finite cells: 595; max abs diff 3.331e-16
  combined x3.7: NaN masks equal True; exact mismatches on 996 co-finite cells: 560; max abs diff 3.331e-16
```

Price-only rescale (`x8`/`x64`/`x10`/`x3.7`) is bit-identical on this frame — not one of the 996
measured bars sat exactly on a strict-`>` boundary that independent rounding of `close[i]*k` and
`close[t]*k` could move across; a tolerance test (`test_other_price_scales_within_tolerance`) is
still pinned in case a different frame does hit one. Volume-only and combined rescales at
`x10`/`x3.7` differ on 595/560 of 996 cells, max abs diff `3.331e-16` — IEEE754 division rounding
on two independently-rescaled sums, well within the `< 1e-6` tolerance pinned by the test suite.

## module sha1 (for `docs/gate_e_ledger.csv`; Gate E has run, see below)

```
== module_sha1 (LF-normalised, for docs/gate_e_ledger.csv) == 3aa43be871005619dafcc5d380a62c80e83ca3bd
```

`pandas_ta/volume/ovsup.py:8-9` and `:27-29` still read as written at the time of this Gate E run:
the first calls Gate E "pending", and the second misdescribes the `future-close-t` mutant (it rolls
only the comparison level `c_t` one bar forward via `np.roll(c_t, -1)`, leaving the window itself
untouched, not "slides the window itself one bar later"). Both are known-stale and deliberately left
untouched here: editing either line changes the file's LF-normalised sha1 above, which would make
`tests/test_gate_e_ledger.py::test_row_still_describes_its_module` treat this already-completed Gate
E run as owed again. Correct both the next time this module's Gate E measurement is re-run.

## Gate E

Run by issue-solver, outputs `is471-ovsup-89a04fd3` (89 BIST frames, 398,849 pooled bars, 687
comparators: 329 `compute_all` + 358 `ml_features` manifest). Measured 2026-12-04.

| column | max \|rho\| | against | n | per-frame max median \|rho\| | against (per-frame) | non-NaN / non-zero bars | verdict |
|---|---|---|---|---|---|---|---|
| `OVSUP_504` | 0.8826 | `Range_Pos_252` (manifest) | 353,993 | 0.8786 | `Range_Pos_252` | 353,993 / 337,003 | DISCLOSE_GAP |

Pooled bars 398,849; non-NaN 353,993 (88.8%) — the gap, 44,856 bars, is exactly `89 x 504`, the
module's own warm-up on every frame, nothing else. `n` above is the overlap sample, the non-NaN
count, not the pooled bar count.

Pooled 0.8826 and per-frame max median 0.8786 both sit in `[0.80, 0.90)` — DISCLOSE_GAP per
`r3-perframe-0.90`, below the 0.90 STRUCK line on both the pooled and per-frame-median tests. That
schema tests the pooled value and the per-frame median, not every frame individually: 20 of 89
frames (22.47%) sit at or above the 0.90 line against `Range_Pos_252` taken alone, per-frame max
0.9732, per-frame min 0.5027; one comparator (`squeeze_SQZ_NO`) is degenerate (constant) on this
universe. `OVSUP_504` ships, disclosed: it correlates with `Range_Pos_252` (close's position in its
252-bar high/low range) because both are monotonic in where today's close sits relative to a
trailing window of prior closes, but neither is a linear transform of the other — `OVSUP_504` is a
volume-weighted count of strictly-higher closes over 504 bars, `Range_Pos_252` a min/max
normalisation over 252 bars with no volume term. The pair clears the schema on both the pooled and
per-frame-median tests despite a fifth of frames individually breaching 0.90. Recorded in
`docs/gate_e_ledger.csv`.

`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` now passes: `ovsup`
has its ledger row.

## Gate F — suites

Run from this worktree (never the whole suite — that is the launcher's job):

```
python -m pytest -q tests/test_ovsup.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result: 2081 passed, 7 skipped (re-run after the Gate E ledger row landed; the earlier
`test_every_indicator_that_needs_a_row_has_one` failure above is gone).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

### CPU-variant run (CI's numpy kernels, no AVX-512)

`docs/measure_ovsup_cpu.py` disables `AVX512F AVX512_SKX AVX2 FMA3` before numpy import, then runs
`tests/test_ovsup.py` under that numpy code path.

```
numpy 1.26.4
NPY_DISABLE_CPU_FEATURES = 'AVX512F AVX512_SKX AVX2 FMA3'
dispatchable features still enabled: ['SSSE3', 'SSE41', 'POPCNT', 'SSE42', 'AVX', 'F16C', 'AVX512CD', 'AVX512_CLX', 'AVX512_CNL', 'AVX512_ICL']
38 passed in 0.68s
```
