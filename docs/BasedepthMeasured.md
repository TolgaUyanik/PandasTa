# O'Neil Base Depth — measured (`basedepth`)

Issue #464 (BASEDEPTH-35), opened 2026-11-30, owner-written. Source: William J. O'Neil, *How
to Make Money in Stocks: A Winning System in Good Times and Bad* (4th ed., McGraw-Hill, 2009),
ch. 2 — the base-pattern depth measurement (cup with handle, flat base, square box). The
issue's own formula, read literally in the module's docstring:

```
BASEDEPTH_t = max over i <= j in t-34..t of (1 - low_j / high_i)
```

the window is the 35 bars ending at bar `t` (seven weeks); the peak bar `i` may equal the low
bar `j`; the 35-bar window, measuring on highs/lows, and allowing peak==low are the
issue-writer's choices, not O'Neil's own threshold language (the book's 12-15%/33% cup, 8-12%
handle, 10-15% flat/square-box depths and its 4-8-week duration guidance are explicit
use-time judgment calls, NOT part of this column; "nothing here tests predictive value;
existence, not evidence" — issue's own words).

**Status:** Gates A-E measured below (Gate E: SHIP, pooled max |ρ| 0.7592 vs `ui`). Whole-suite
run is owed to the launcher, per the issue-solver's own rules (it must not run the whole
suite). Shipped.

| module | category | column | range |
|---|---|---|---|
| `pandas_ta/performance/basedepth.py` | performance | `BASEDEPTH_35` | continuous, in [0, 1) on valid OHLC (0 <= low <= high per bar); measured 0.039995..0.274244 on a 600-bar synthetic frame below; NaN during warm-up, where a high or low in the window is not finite, where a high in the window is <= 0, or where a low in the window is negative |

Tests: `tests/test_basedepth.py` (22 tests). Numbers: `python docs/measure_basedepth.py` and
`python docs/measure_basedepth_cpu.py`, run from the repo root. Environment: Python 3.11.2,
pandas 2.3.3, numpy 1.26.4. Measured 2026-12-03.

## Decisions

1. **`length` is a parameter, defaulting to the issue's own 35** — same convention as every
   other parametrized port in this fork; the issue's 35-bar choice (seven weeks) is kept as
   the default, but the shape generalises (`test_custom_length_in_name`).
2. **Computed via the issue's own equivalent form**: a per-window running maximum of `high`
   from the window's OWN start (not a single global cummax), then the max over the window of
   `1 - low_j / that running maximum` — `np.maximum.accumulate` over the window axis of a
   `sliding_window_view`, exactly as the issue states it ("running maximum of high from the
   window start, then the maximum over j of 1 - low_j / that running maximum").
3. **Peak and low may be the same bar** — the running max at position `j` already includes
   `high_j` itself, so `i = j` is always a live candidate, pinned by
   `test_peak_and_low_may_be_the_same_bar`.
4. **NaN on a non-finite high/low anywhere in the window, a non-positive high anywhere in the
   window, OR a negative low anywhere in the window** — all four checked as a single
   `all`-reduced validity mask over the whole window. The fourth check is beyond the issue's
   stated three and was added in review round 1 (see "A bug caught in review" below): the
   running-max shortcut's optimality argument only holds for `low_j >= 0`.
5. **Category: performance.** The issue states it directly ("Category: performance"); it
   measures a drawdown-shaped quantity over a fixed trailing window, the same family as
   `drawdown`/`max_return` already in this category, not a regime oscillator (`momentum`) or a
   dispersion statistic (`volatility`).
6. **Column name carries the one parameter**, `BASEDEPTH_{length}` — e.g. `BASEDEPTH_35` at
   the default, `BASEDEPTH_10` at `length=10`.

## Gate A — the formula, read bar-by-bar

The issue's own formula and its equivalent form, both read literally in the module's
docstring:

```
peak_j = max(high_{window_start}, ..., high_j)
BASEDEPTH = max over j in window of (1 - low_j / peak_j)
```

Checked two ways, both before the module's vectorized implementation was trusted:

- **A hand-derived fixture**, chosen on paper before the module ran
  (`tests/test_basedepth.py::test_hand_derived_value`): `high = [10, 20, 12, 11]`, `low = [9,
  19, 6, 11]`, `length=4`. By hand: `j=0` peak=10, decline=0.10; `j=1` peak=20, decline=0.05;
  `j=2` peak=20, decline=`1-6/20=0.70` (the max); `j=3` peak=20, decline=0.45. Expected
  `bar3 = 0.700000`. **Module's measured output** (`python docs/measure_basedepth.py`):
  **`bar3 = 0.700000`** — matches exactly.
- **A second hand-derived fixture pinning peak==low on the same bar**
  (`test_peak_and_low_may_be_the_same_bar`): `high = [10, 10, 20, 10]`, `low = [9, 9, 2, 9]`,
  `length=4`. The biggest decline is bar 2's OWN range (high=20, low=2, `1-2/20=0.90`), not any
  cross-bar pair. Expected `bar3 = 0.900000`. **Measured: `bar3 = 0.900000`** — matches.
- **Cross-checked against an independent, literal double loop** built straight from the
  issue's `max over i <= j of 1 - low_j/high_i` formula (two nested Python `for` loops scanning
  every `(i, j)` pair, deliberately NOT the module's running-max shortcut) on a 150-bar
  synthetic OHLC walk (seed 7, `length=35`, 116 defined bars,
  `tests/test_basedepth.py::_oracle`): NaN masks identical, **max |diff| 0.0** (`python
  docs/measure_basedepth.py`) — the module's vectorized running-max form and the literal
  double loop agree bit-for-bit, not just within tolerance.

## A bug caught in review round 1

The Fletcher review flagged, and this receipt confirms, that the issue's own "equivalent
form" wording ("running maximum of high from the window start, then the maximum over j of
1 - low_j / that running maximum") silently assumes `low_j >= 0`. For `low_j < 0`,
`low_j/high_i` is negative, and INCREASING `high_i` pushes that ratio toward zero, which
DECREASES `1 - low_j/high_i` — the opposite of the optimality direction the running-max
shortcut relies on.

Counterexample, hand-built and checked against the literal double loop
(`tests/test_basedepth.py::test_negative_low_is_nan_not_the_wrong_number`,
`high=[100,10,10]`, `low=[-5,-5,-5]`, `length=3` — every bar satisfies `low <= high`):

- issue's literal formula, scanned over every `(i, j)` pair: best is at `i=1, j=1` (the
  SMALLEST high in range, not the largest), `1 - (-5)/10 = 1.5`.
- the unguarded running-max shortcut would pin `peak_j` at 100 (the running max of `high`)
  for every `j`, giving `1 - (-5)/100 = 1.05` — a silent wrong answer, and also outside the
  module's own stated `[0, 1)` output range on data that satisfies `low <= high` per bar.

**Fix:** the per-window validity mask now also requires `low_win >= 0`
(`pandas_ta/performance/basedepth.py`), so this domain reads NaN instead of a wrong number.
Real OHLC lows are never negative, so this is a domain guard, not a behaviour change on
valid data (confirmed above: all synthetic-frame Gate A/B/C/D numbers are unchanged by this
fix). Pinned by the new test; the module docstring's NaN-rules paragraph and `Returns:` line
were updated to state the real precondition, `0 <= low <= high per bar`.

## Gate B — causality

- **The real module never reads the future, swept, not spot-checked.** A single-bar extreme
  perturbation probe (`tests/test_basedepth.py::_leaks`): because `BASEDEPTH` is a MAX
  reduction over a window, a generic "swap in unrelated data from J onward" splice often does
  not move the window's argmax at all (the max can live elsewhere in the window), which would
  make a one-bar-ahead mutant statistically invisible rather than genuinely absent — so each
  probe forces the single bar at offset `J` to an unmissable extreme decline (`high *= 5`,
  `low *= 0.001`), guaranteeing it dominates every window containing it. Swept over **12
  offsets** (`J` = 100, 140, ..., 540, past the 34-bar default warm-up; `python
  docs/measure_basedepth.py`): **real module leaked at 0 of 12**.
- **The mutant (`Series(out, index=high.index)` followed by `.shift(-1)`, reading one bar into
  the future) is live** (differs from the real module on the unperturbed frame) **and leaked
  at 12 of the same 12 swept offsets** — every offset, because the forced extreme at bar `J`
  becomes the dominant value at output position `J`, and the shifted mutant reads exactly that
  value one bar early, at position `J-1`, which is inside every probe's compared prefix
  (`tests/test_basedepth.py::test_lookahead_mutant_is_caught`).
- A generic (non-extreme) single-bar-ahead mutant check was tried first and FAILED to catch
  the mutant reliably (5 of 12 offsets on one trial run): because the output is a max over 35
  candidate declines, perturbing just the one boundary bar with ordinary-magnitude random data
  often leaves the window's existing interior maximum unchanged, so the one-bar shift produces
  no visible difference most of the time. This is why the extreme-perturbation design above
  replaced it, not a weakening of the test.
- **A second, magnitude-blind probe pins the validity mask itself, not just the decline
  value.** The magnitude probe above cannot distinguish "reads no future bar" from "reads no
  future bar THAT CHANGES THE DECLINE": a bug confined to the NaN/`<=0`/`<0` validity check
  (e.g. an off-by-one between the slice checked for validity and the slice reduced into
  `decline`) would not necessarily move the output's VALUE, only whether it should be NaN —
  invisible to a probe that only rescales magnitude and never changes which bars are
  non-finite. `test_real_module_never_reads_a_future_nan_either` instead forces bar `J` to
  `NaN` (not merely rescaled) and sweeps the same 12 offsets: **0 of 12 leaks**.

## Gate C — reachability

Synthetic, from the port session:

- **600-bar frame (seed 4):** 566 of 600 bars fire (34-bar warm-up); values range
  **0.039995 to 0.274244** across **159 distinct values** — all in `[0, 1)` (valid OHLC: low
  <= high, so the `i=j` term alone is always >= 0).
- **10 independent 600-bar frames (seeds 100-109):** every frame fires on 566 of 600 bars (the
  fixed 34-bar warm-up); distinct-value counts range 122-184 and per-frame maxima range
  0.151395-0.231837 — consistent with the single-frame figures above, not an outlier.
- **NaN-propagation fixtures** (`test_nan_in_window_propagates_to_the_whole_window`,
  `test_non_positive_high_in_window_is_nan`): a single `NaN` or a single `<= 0` high at index
  `k` poisons exactly the 35 windows that contain it (`out.iloc[k : k + 35]`), verified on a
  100-bar frame.
- **Real-data reachability, measured on the launcher's Gate E run (`is464-basedepth-0135c3f8`):**
  395,823 non-NaN bars of 398,849 pooled across the 89 ALTPORT-1 frames, 395,823 of them
  non-zero; no `degenerate.csv` row for this column (the run's one degenerate row is the
  comparator `squeeze_SQZ_NO`, constant).

## Gate D — scale-free

- **Bit-identical under a power-of-two price rescale (x8/x64), tolerance under any other
  (x10/x3.7).** For an exactly-representable rescale by `k`: every sliced window element
  scales to exactly `k * value` (slicing performs no arithmetic); `np.maximum.accumulate`
  picks an existing, exactly `k`-scaled element (max never computes a new value); and
  IEEE-754 division of two operands both scaled by the identical exact power-of-two `k`,
  `(k*low_j)/(k*peak_j)`, returns a bit-identical quotient to the unscaled division
  (multiplying both operands by a power of two only shifts their exponents). The final
  `1 -` and `max(axis=1)` introduce no further rounding (subtraction from an exact literal,
  and `max` again picking an existing element). A non-power-of-two rescale (x10, x3.7) is not
  exact at the division step, so that stays a tiny-tolerance claim.
- **Measured on the 600-bar seed-4 frame, 566 co-finite cells**
  (`python docs/measure_basedepth.py`):

  | k | exact mismatches | max abs diff | max rel diff |
  |---|---|---|---|
  | 8.0 | 0 | 0.0 | 0.0 |
  | 64.0 | 0 | 0.0 | 0.0 |
  | 10.0 | 227 of 566 | 1.110e-16 | 2.776e-15 |
  | 3.7 | 211 of 566 | 2.220e-16 | 2.906e-15 |

  x8/x64 are exact zero (`test_price_scale_is_bit_identical`, `==` comparison, not a
  tolerance). x10/x3.7 land at the float noise floor (a handful of ULPs).
  `tests/test_basedepth.py::test_scale_stays_within_a_tiny_tolerance` bounds the x10/x3.7 case
  at `rtol=1e-9, atol=1e-9` — a generous margin above the measured figures, not the measured
  figures themselves, per the issue-solver's own CPU-variant rule (the exact last bit is the
  CPU's dispatched kernels' call, not this module's logic).
- `0 < fires < n`, not constant: 566 of 600 bars fire on the 600-bar frame above, 159 distinct
  values, min 0.039995 and max 0.274244 (never negative, never >= 1, on valid OHLC).

### CPU-feature variant

`python docs/measure_basedepth_cpu.py native` vs. `python docs/measure_basedepth_cpu.py
disable` (`NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` — the four features this
machine actually has, confirmed with `python docs/measure_basedepth_cpu.py features`, all
`True`; this stands in for a GitHub runner without AVX-512, not necessarily this machine's full
dispatchable set):

| | native | disabled |
|---|---|---|
| Gate C fires / distinct / range | 566 / 159 / [0.039995, 0.274244] | 566 / 159 / [0.039995, 0.274244] |
| x8.0 bit-identical | 566 of 566 | 566 of 566 |
| x64.0 bit-identical | 566 of 566 | 566 of 566 |
| x10.0 max\|diff\| | 1.110e-16 | 2.220e-16 |
| x3.7 max\|diff\| | 2.220e-16 | 2.220e-16 |

Identical Gate C reachability and x8/x64 bit-identical results either way; x10/x3.7 move by a
single ULP between kernels, well inside the `1e-9` test tolerance. `python
docs/measure_basedepth_cpu.py disable pytest` (the module's own test file, under the disabled
kernels, re-run after the review-round-1 fix below): **22 passed**.

## Gate E — attribution

**Measured 2026-12-03**, launcher's run `is464-basedepth-0135c3f8`
(`gate_e_overlap.py run --module pandas_ta.performance.basedepth --name basedepth`, 89 BIST
frames, 687 comparators, canary bit-equal on AKBNK/BIENY/AGHOL/SASA). From `overlap_max.csv`:

| column | max \|ρ\| | against | n | per-frame max median \|ρ\| | pct frames ≥0.90 | verdict |
|---|---|---|---|---|---|---|
| `BASEDEPTH_35` | 0.7592 | `ui` (`compute_all`) | 395,823 | 0.7506 (vs `ui`) | 0.0% (0/89) | **SHIP** |

Per-frame distribution against the same top comparator `ui` (`perframe.csv`): per-frame max
|ρ| up to **0.8186** on one frame, with **5.62% (5/89)** of frames at or above 0.80
(`pct_frames_ge_080`).

Pooled max |ρ| 0.7592 < 0.76 and the top-5 per-frame median 0.7506 < 0.90, so this clears the
`r3-perframe-0.90` SHIP band (CLAUDE.md Gate E row) outright — no DISCLOSE/DISCLOSE_GAP
language needed; the band reads the pooled figure and the top-5 per-frame median, not the
single-frame max, so the 5 of 89 frames at or above 0.80 do not change the verdict. Next four
comparators by pooled |ρ| (`top25.csv`): `dist_from_high_60`
(-0.7255), `natr`/`Stop_2ATR_pct` (0.6352, tied — same underlying ATR ratio), `Swing_Range_pct`
(0.6316). One degenerate comparator in the run (`degenerate.csv`, excluded from the ranking
above, not `BASEDEPTH_35` itself).

**`RD_DIP_DEPTH_10_25_10_25`, named in the issue, is NOT one of this run's 687 comparators** —
checked by grepping `perframe.csv` and `top25.csv` for that name: zero hits in both. The issue's
own harness (private, owner-only, `../Backtesting`) is unreachable from this worktree and this
session may not invoke it a second time, so that comparator was not measured by the real Gate E
run above. This is a gap against the issue's literal ask, not against the ship/revert gate: the
`r3-perframe-0.90` bands that decide SHIP vs. STRUCK run over the standard 687-comparator set,
which this column clears (pooled 0.7592 < 0.76 SHIP; per-frame max against the top comparator
`ui` 0.8186, 5.62% of frames >= 0.80, still short of the 0.90 line), independent of the one
named-but-absent comparator.

Both `BASEDEPTH` and `RD_DIP_DEPTH_10_25_10_25` are in-repo, so a synthetic-frame figure IS
reachable even though the real Gate E run is not, in the shape `ShockvrMeasured.md:186-195`
uses for the same situation:

- **1,200-bar synthetic frame (seed 4), 1,166 bars where both `BASEDEPTH_35` and
  `RD_DIP_DEPTH_10_25_10_25` are defined: Spearman rho = 0.18765098507566524**
  (`python docs/measure_basedepth.py`). Low on this synthetic walk, but this is a sanity figure
  on a GBM-style random walk, NOT Gate E and NOT a substitute for it — the real-data run above
  (against `ui`, not this comparator) is what decides SHIP/DISCLOSE/STRUCK.

`pandas_ta/performance/basedepth.py`'s own docstring still says the rho is reported "once the
Gate E run ... lands" — left that way on purpose: the module's sha1 (`a0653e569afc...`) is what
`docs/gate_e_ledger.csv` records against the launcher's run, and this receipt's own measurement
(`python docs/measure_basedepth.py`) confirms a one-byte docstring edit here moves that sha1 and
fails `tests/test_gate_e_ledger.py::test_row_still_describes_its_module[basedepth:BASEDEPTH_35]`
— the ledger's own invariant (CLAUDE.md: "a row's module sha1 ... moved after the run" is a
failure, not a warning) outranks tidying a now-stale docstring sentence. The number itself lives
here instead.

Module sha1 (LF-normalised, matches the ledger row): `a0653e569afc342e8213940aceae71a7b9d2c70e`.

**Non-redundancy, read ahead of the measurement.** `RD_DIP_DEPTH_10_25_10_25`
(`pandas_ta/momentum/rd_dip_depth_10_25.py`) divides `HHV(high,10) - close` by a SEPARATELY
averaged 25-bar mean-high-minus-mean-low; `BASEDEPTH` is the single largest decline from any
in-window peak to a later in-window low, expressed as a fraction of that peak's OWN level,
over a longer 35-bar window with no second normalisation window and no `close` input at all
(high/low only). The two share the shape "distance below a trailing high" but differ in both
the normalising denominator and the window structure (single peak-to-low pair chosen by a
running max vs. one global HHV against the current close).

## Gate F — suites

This session's own command (per the issue-solver rules, never the whole suite):

```
python -m pytest -q tests/test_basedepth.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py \
    tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

**2,009 passed, 7 skipped, 0 failed**, measured 2026-12-03 (re-run at this commit, after
`docs/gate_e_ledger.csv` recorded the `basedepth` row):
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` now passes.
`tests/test_basedepth.py` alone: 22 passed.

Historical, before the ledger row was recorded (earlier commit on this branch): 2,001 passed, 7
skipped, 1 failed — the one failure was this same ledger test, expected at that point per the
issue-solver's own rules.

A second, wider command — this same list plus `tests/test_impl_doc.py` (the shape
`docs/reviews/auto-2026-12-03-basedepth-35/00-manifest.md:70-73` used before the ledger row
existed) — gives **2,013 passed, 7 skipped, 0 failed** at this commit; the manifest's own
pre-ledger-row figure for that wider command was 2,005 passed, 7 skipped, 1 failed. The 4-test
gap between the two commands (2,009 vs. 2,013; 2,001 vs. 2,005) is `tests/test_impl_doc.py`
alone, present in the second command and absent from the first. The required command per the
issue-solver's rules is the first (eight modules, no `tests/test_impl_doc.py`); its 2,009
passed / 0 failed is the number this receipt stands on.

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub runner
without AVX-512): `python docs/measure_basedepth_cpu.py disable pytest` — **22 passed** (just
`tests/test_basedepth.py`; the ledger/readme/wiring modules above are not CPU-sensitive and are
not re-run under this flag).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Counters touched

None retyped by hand (#331): the README, `docs/MLCompanionContract.md` and
`docs/IndicatorDictionary.md` carry no indicator totals, per-category counts, or ML-form
counts anywhere in this repo any more; `tests/test_readme_counts.py`, `tests/test_ml_companions.py`
and `tests/test_altport2_ports.py` fail if one comes back. `docs/IndicatorDictionary.md` was
regenerated (`python docs/gen_indicator_dictionary.py`): it adds one `basedepth` row (H/L
inputs, `BASEDEPTH_35` tagged `SF`, warm-up 34) and one line in the `SF`-only indicator list;
nothing else moved. `Category["performance"]` gains `basedepth`, placed alphabetically first in that list (ahead
of `log_return`); `drawdown` is not in `Category` at all (dictionary marks it
*(standalone)*).

## Next step

Done. Gate E measured SHIP (pooled max |ρ| 0.7592, below the 0.76 SHIP ceiling), ledger row
recorded, port kept. Only remaining item is the launcher's whole-repo-suite run (Gate F) in
clean worktrees.
