# O'Neil Climax Records — measured (`clmx`)

Issue #465 (CLMX-120), opened 2026-11-30, owner-written. Source: William J. O'Neil, *How to Make
Money in Stocks: A Winning System in Good Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 11,
"Climax Tops" (item 1, largest daily price run-up since the advance began; item 2, heaviest daily
volume since the advance began) and "Breaking Support" (item 2, greatest one-day price drop since
the move began). The issue's own formula, read literally in the module's docstring:

```
r_t          = close_t / close_(t-1) - 1
CLMX_UP_t    = r_t / max(r_(t-120) .. r_(t-1))
CLMX_DN_t    = r_t / min(r_(t-120) .. r_(t-1))
CLMX_VOL_t   = volume_t / max(volume_(t-120) .. volume_(t-1))
```

O'Neil describes these records by eye and gives no window; "since the beginning of the whole move
up" cannot be known to a per-bar column, so the 120-bar window and the ratio form are the
issue-writer's own choices, not O'Neil's. His relative-strength and group rules need an index or a
cross-section and are not used here. "Nothing here tests predictive value. Existence, not
evidence." — issue's own words.

**Status: SHIPPED, partially.** Gate E's real-data run (2026-12-03, launcher, `is465-clmx-f59c3bd5`)
STRUCK `CLMX_UP_120` and `CLMX_DN_120` (pooled |rho| 0.9808 / 0.9791 vs `log_return`, both over the
0.90 strike band) and shipped `CLMX_VOL_120` (pooled |rho| 0.6809 vs `vol_at_low_ratio`, under the
0.76 ship line). The two struck columns, their tests, and their formula were removed from the
module per CLAUDE.md's Gate E rule ("A STRUCK column is removed") and the issue-solver's own rule
2; `CLMX_VOL_120` ships and is what the module computes now. This file keeps the full struck
numbers below as the receipt.

| module | category | columns | range |
|---|---|---|---|
| `pandas_ta/statistics/clmx.py` | statistics | `CLMX_VOL_120` (shipped); `CLMX_UP_120`, `CLMX_DN_120` removed, Gate E STRUCK | real ratio, scale-free; measured below on synthetic frames; NaN during the shared 121-bar warm-up, whenever today's volume or any value in its window is NaN, or when the window max volume is 0 |

Tests: `tests/test_clmx.py` (24 tests, VOL-only after the revert; was 25 with UP/DN). Numbers:
`python docs/measure_clmx.py` and `python docs/measure_clmx_cpu.py`, run from the repo root (both
scripts updated post-revert to the VOL-only module shape). Environment: Python 3.11.2, pandas
2.3.3, numpy 1.26.4. Measured 2026-12-03 (Gates A-D pre-revert numbers below unchanged in value,
since removing CLMX_UP/CLMX_DN did not change CLMX_VOL's formula or output -- re-measured
post-revert to confirm: identical).

## Decisions

1. **`length` is a parameter, defaulting to the issue's own 120** — same convention as every other
   parametrized port in this fork (e.g. `basedepth`'s `length=35`); the issue's 120-bar choice is
   kept as the default, but the shape generalises (`test_custom_length_in_column_names`).
2. **The window is read with `Series.shift(1).rolling(length)`**: shifting a series by one bar
   moves `x_(t-1)` to output position `t`, so `rolling(length)` ending at `t` covers exactly
   `x_(t-length) .. x_(t-1)` — the issue's own `t-120 .. t-1` range, with today's bar excluded by
   construction (the shift), not by a separate mask.
3. **All three columns share ONE warm-up floor, tied to RETURN availability, not each column's own
   data** (see "A design decision caught while reading the issue" below). `CLMX_VOL`'s own inputs
   (`volume` only) would be ready one bar earlier than `CLMX_UP`/`CLMX_DN`'s (`r` needs an extra
   prior close); the issue states "all three columns are NaN until 120 prior returns exist", so
   `CLMX_VOL` is additionally masked by the same return-readiness signal that already gates
   `CLMX_UP`/`CLMX_DN`, read literally rather than optimised into an earlier start.
4. **No sign-clamping anywhere.** The issue states directly that `CLMX_UP`/`CLMX_DN` read negative
   on a day of the opposite sign, and that this is intended; the module applies the formula as
   written with no `abs()` or clamp.
5. **Category: statistics.** The issue states it directly ("Category: statistics").
6. **Column names carry the one parameter**, `CLMX_VOL_{length}` — e.g. `CLMX_VOL_120` at the
   default, `CLMX_VOL_10` at `length=10`. (Historical: `CLMX_UP_{length}`/`CLMX_DN_{length}`
   followed the same convention before Gate E struck and removed them.)
7. **`CLMX_UP_120`/`CLMX_DN_120` removed post-Gate-E (2026-12-03).** The real-data run STRUCK both
   (see Gate E below); CLAUDE.md's rule is explicit ("A STRUCK column is removed"), so the module,
   its docstring and its test file were cut down to `CLMX_VOL_120` only. `r = close.pct_change()`
   stays in the module -- not as an output, but because decision 3's shared warm-up floor still
   gates `CLMX_VOL` on return availability, per the issue's literal wording. Removing the two
   struck columns changed none of `CLMX_VOL`'s own values (re-measured post-revert, identical to
   the numbers below) or its NaN mask -- it only reads `close` through a NaN/not-NaN gate, never
   through `r`'s magnitude.

## Gate A — the formula, read bar-by-bar

**Historical, from the port session, before Gate E struck `CLMX_UP`/`CLMX_DN` (decision 7 above).**
`CLMX_VOL`'s own numbers below are unaffected by the revert -- re-run post-revert
(`python docs/measure_clmx.py`) and confirmed identical, since removing the two struck columns
changed neither `CLMX_VOL`'s formula nor its inputs.

The issue's own formula, read literally in the module's docstring (reproduced above). Checked two
ways, both before the module's vectorized implementation was trusted:

- **An independent, literal scan of the trailing window** (`tests/test_clmx.py::_oracle`): for
  every bar, recompute `r`, then scan the trailing `length` prior returns/volumes by hand for
  their max/min — deliberately not the module's vectorized `shift(1).rolling(length)`
  implementation. On a 400-bar synthetic frame (seed 7, `length=120`, 279 defined bars per column,
  `python docs/measure_clmx.py`): **NaN masks identical, max|diff| 0.0 on every column** — the
  module's vectorized form and the literal scan agree bit-for-bit, not just within tolerance.
- **A hand-derived fixture**, chosen on paper before the module ran
  (`tests/test_clmx.py::test_hand_derived_value`): `close = [100, 110, 90, 100, 130, 120]`,
  `volume = [1000, 2000, 1500, 3000, 500, 2500]`, `length=4`. By hand: `r = [NaN, 0.10,
  -0.181818..., 0.111111..., 0.30, -0.076923...]`; the window for bar 5 is `r[1:5] = [0.10,
  -0.181818..., 0.111111..., 0.30]` (max 0.30, min -0.181818...) and `volume[1:5] = [2000, 1500,
  3000, 500]` (max 3000). Expected `CLMX_UP_4[5] = -0.25641025641025639`,
  `CLMX_DN_4[5] = 0.42307692307692313`, `CLMX_VOL_4[5] = 0.8333333333333334`. **Module's measured
  output** (`python docs/measure_clmx.py`): `CLMX_UP_4[5] = -0.2564102564102562`,
  `CLMX_DN_4[5] = 0.4230769230769229`, `CLMX_VOL_4[5] = 0.8333333333333334` — matches to float
  rounding noise (the hand values above were typed from a truncated decimal expansion; both are
  the same rational number, `-10/39` and `11/26` respectively).
- **A record-day fixture** (`test_record_up_day_reads_above_one`): a flat run followed by small
  up-steps, then one large jump — `CLMX_UP` reads **92.3** at the jump bar, confirming values
  above 1 mark a record as the issue states.

## A design decision caught while reading the issue

The issue's own sentence, read literally: "All three columns are NaN until 120 prior returns exist
(bar index 121, the 122nd bar)". Technically, `CLMX_VOL`'s own window (`volume.shift(1).rolling(length)`)
needs only `length` prior *volumes*, which are available starting one bar earlier than `length`
prior *returns* (`r` needs an extra prior close beyond what `volume` needs). An
implementation that let each column warm up independently would have had `CLMX_VOL` fire at bar
index 120, not 121 — contradicting the issue's explicit "all three columns" wording. First
implementation attempt did exactly that (natural per-column propagation) and
`tests/test_clmx.py::test_warmup_is_length_plus_one_bars` and
`test_matches_a_literal_scan_of_the_window` both failed on `CLMX_VOL_120` specifically, catching it
before this receipt was written. **Fix:** `CLMX_VOL` is masked by `prior_max_r.notna()` in addition
to its own `prior_max_vol > 0` rule, so all three columns share the exact same warm-up floor the
issue states.

## Gate B — causality

**The mutant-splice mechanics below are unchanged by the revert** (same shape of probe, re-run
post-revert on the `CLMX_VOL`-only module, same 0-of-7 / 7-of-7 result).

- **The real module never reads the future, swept, not spot-checked.** A future-splice probe
  (`tests/test_clmx.py::_leaks`): frame A's tail from offset `J` onward replaced by an unrelated
  frame B, bars before `J` compared. Swept over **7 offsets** (`J` = 200, 260, ..., 560, past the
  121-bar default warm-up; `python docs/measure_clmx.py`): **real module leaked at 0 of 7**.
- **The mutant** (`.shift(-1)` inserted on the result DataFrame before the `df.name = "CLMX"`
  write, reading one bar into the future) **is live** (differs from the real module on the
  unperturbed frame) **and leaked at 7 of the same 7 swept offsets** — every offset: the module's
  window-based values at the splice boundary itself already differ between the unspliced and
  spliced frames (bar `J`'s `r` and `volume` come from frame B), and the one-bar-early mutant reads
  exactly that differing value at position `J-1`, inside every probe's compared prefix.

## Gate C — reachability

**`CLMX_UP_120`/`CLMX_DN_120` entries below are historical** (struck and removed, decision 7).
`CLMX_VOL_120`'s own figures are unchanged post-revert.

Synthetic, from the port session (`python docs/measure_clmx.py`):

- **1200-bar frame (seed 4):** all three columns fire on **1079 of 1200 bars** (the shared 121-bar
  warm-up); every fired bar is a distinct value (1079 of 1079). Ranges: `CLMX_UP_120`
  **[-1.497396, 1.306517]**, `CLMX_DN_120` **[-1.120947, 1.581072]**, `CLMX_VOL_120`
  **[0.040177, 1.125717]**.
- **10 independent 1200-bar frames (seeds 100-109):** every frame fires on 1079 of 1200 bars for
  all three columns (the fixed 121-bar warm-up), every fired bar distinct; per-frame `CLMX_UP_120`
  maxima range 1.195453-2.334344, `CLMX_DN_120` minima range -2.273319 to -1.034366, `CLMX_VOL_120`
  maxima range 1.073003-1.263952 — consistent with the single-frame figures above, not an outlier.
- **Both signs seen on both `CLMX_UP_120` and `CLMX_DN_120`** on the 1200-bar frame above
  (`test_fires_and_is_not_constant_and_both_signs_seen`), confirming the issue's "on a day of the
  other sign UP or DN is negative; that is intended" clause is actually reached, not merely
  theoretical.
- **NaN-propagation fixture** (`test_nan_in_window_propagates_to_the_whole_window`): a single `NaN`
  close at index 150 (poisoning `r[150]` and `r[151]`, which need `close[150]`) poisons exactly
  bars 150-271 of a 300-bar frame (`150..151+120`), verified on `CLMX_UP_120`; recovers from bar
  272 onward.
- **Real-data reachability:** from the Gate E run (see Gate E below), `CLMX_VOL_120` on the 89-frame
  BIST pool: `non_nan` 388,080, `non_zero` 387,124 of `pooled_bars` 398,849 -- fires on real data,
  not just the synthetic frames above. `CLMX_UP_120`/`CLMX_DN_120` also fired on real data
  (`non_nan` 388,080, `non_zero` 353,758 each) before being struck and removed.

## Gate D — scale-free

**`CLMX_UP_120`/`CLMX_DN_120` rows below are historical** (struck and removed, decision 7); the
`CLMX_VOL_120` numbers are unchanged post-revert, and the price-scale claim is now even stronger
(see decision 7: `CLMX_VOL` depends on `close` only through a NaN/not-NaN mask, so it is
bit-identical under x10/x3.7 too, not just x8/x64 -- re-measured post-revert,
`test_price_scale_is_bit_identical` now parametrizes all four multipliers).

- **`CLMX_UP`/`CLMX_DN` bit-identical under an exact power-of-two PRICE rescale (x8/x64), tolerance
  under any other (x10/x3.7).** `r_t = close_t/close_(t-1) - 1` is itself a ratio: for an
  exactly-representable rescale `k` of `close`, `(k*close_t)/(k*close_(t-1))` returns a
  bit-identical quotient to the unscaled division (multiplying both operands by the same power of
  two only shifts their exponents), so `r` itself is bit-identical under such a rescale, and so is
  every `CLMX_UP`/`CLMX_DN` value built only from ratios of `r`. `volume` is left untouched by a
  price rescale, so `CLMX_VOL` is unaffected too (checked exactly, not just assumed:
  `test_price_scale_is_bit_identical` asserts `CLMX_VOL_120` is unchanged via
  `pd.testing.assert_series_equal`).
- **`CLMX_VOL` bit-identical under an exact power-of-two VOLUME rescale (x8/x64), tolerance under
  any other (x10/x3.7).** Same argument one level down: `volume_t / max(...)` is a ratio of two
  `volume`-scaled quantities. A volume rescale leaves `CLMX_UP`/`CLMX_DN` exactly unchanged
  (checked: `test_volume_scale_is_bit_identical`).
- **Measured on the 600-bar seed-4 frame, 479 co-finite cells** (`python docs/measure_clmx.py`):

  | k | column | scale | exact mismatches | max abs diff |
  |---|---|---|---|---|
  | 8.0 | CLMX_UP_120 | price | 0 of 479 | 0.0 |
  | 8.0 | CLMX_DN_120 | price | 0 of 479 | 0.0 |
  | 8.0 | CLMX_VOL_120 | volume | 0 of 479 | 0.0 |
  | 64.0 | CLMX_UP_120 | price | 0 of 479 | 0.0 |
  | 64.0 | CLMX_DN_120 | price | 0 of 479 | 0.0 |
  | 64.0 | CLMX_VOL_120 | volume | 0 of 479 | 0.0 |
  | 10.0 | CLMX_UP_120 | price | 298 of 479 | 1.554e-14 |
  | 10.0 | CLMX_DN_120 | price | 286 of 479 | 8.993e-15 |
  | 10.0 | CLMX_VOL_120 | volume | 153 of 479 | 2.220e-16 |
  | 3.7 | CLMX_UP_120 | price | 298 of 479 | 1.554e-14 |
  | 3.7 | CLMX_DN_120 | price | 276 of 479 | 1.232e-14 |
  | 3.7 | CLMX_VOL_120 | volume | 161 of 479 | 2.220e-16 |

  x8/x64 are exact zero (`test_price_scale_is_bit_identical`,
  `test_volume_scale_is_bit_identical`, `==` comparison, not a tolerance). x10/x3.7 land at the
  float noise floor (a handful of ULPs for CLMX_UP/CLMX_DN, since each involves two divisions
  compounding rounding; one ULP for CLMX_VOL, a single division).
  `tests/test_clmx.py::test_price_scale_stays_within_a_tiny_tolerance` and
  `test_volume_scale_stays_within_a_tiny_tolerance` bound the x10/x3.7 case at `rtol=1e-9,
  atol=1e-9` — a generous margin above the measured figures, not the measured figures themselves,
  per the issue-solver's own CPU-variant rule (the exact last bit is the CPU's dispatched kernels'
  call, not this module's logic).
- `0 < fires < n`, not constant: 479 of 600 bars fire on the 600-bar frame above, all 479 distinct
  per column; `CLMX_UP_120` range [-1.177308, 1.276698], `CLMX_DN_120` range
  [-1.120947, 1.405337], `CLMX_VOL_120` range [0.011366, 1.128022].

**Post-revert re-measurement (`python docs/measure_clmx.py`, same 600-bar seed-4 frame, 479
co-finite cells), `CLMX_VOL_120` only:**

| k | scale | exact mismatches | max abs diff |
|---|---|---|---|
| 8.0 | price | 0 of 479 | 0.0 |
| 8.0 | volume | 0 of 479 | 0.0 |
| 64.0 | price | 0 of 479 | 0.0 |
| 64.0 | volume | 0 of 479 | 0.0 |
| 10.0 | price | 0 of 479 | 0.0 |
| 10.0 | volume | 153 of 479 | 2.220e-16 |
| 3.7 | price | 0 of 479 | 0.0 |
| 3.7 | volume | 161 of 479 | 2.220e-16 |

Price-scale is exact-zero at every `k`, including x10/x3.7 -- confirms decision 7's mask-only
argument (`CLMX_VOL` reads `close` only through `prior_max_r.notna()`, never through `r`'s
magnitude, so no rescale of `close` can move it). Volume-scale numbers are unchanged from the
pre-revert table above. `tests/test_clmx.py::test_price_scale_is_bit_identical` now parametrizes
`k` in `(8.0, 64.0, 10.0, 3.7)`, all asserted exact; `test_volume_scale_stays_within_a_tiny_tolerance`
keeps the `rtol=1e-9, atol=1e-9` bound for volume's x10/x3.7.

### CPU-feature variant

`python docs/measure_clmx_cpu.py native` vs. `python docs/measure_clmx_cpu.py disable`
(`NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` — the four features this machine
actually has, confirmed with `python docs/measure_clmx_cpu.py features`, all `True`; this stands in
for a GitHub runner without AVX-512, not necessarily this machine's full dispatchable set):

| | native | disabled |
|---|---|---|
| Gate C fires (all 3 cols) | 479 / 600 | 479 / 600 |
| x8.0 / x64.0 bit-identical (all 3 cols) | 479 of 479 | 479 of 479 |
| x10.0 CLMX_UP_120 max\|diff\| | 1.554e-14 | 1.021e-14 |
| x10.0 CLMX_DN_120 max\|diff\| | 8.993e-15 | 1.066e-14 |
| x10.0 CLMX_VOL_120 max\|diff\| | 2.220e-16 | 2.220e-16 |
| x3.7 CLMX_UP_120 max\|diff\| | 1.554e-14 | 1.021e-14 |
| x3.7 CLMX_DN_120 max\|diff\| | 1.232e-14 | 1.055e-14 |
| x3.7 CLMX_VOL_120 max\|diff\| | 2.220e-16 | 2.220e-16 |

Identical Gate C reachability and x8/x64 bit-identical results either way; x10/x3.7 move by a few
ULPs between kernels, well inside the `1e-9` test tolerance (the `CLMX_UP_120`/`CLMX_DN_120` rows
are historical, from before the revert). **Post-revert** (`python docs/measure_clmx_cpu.py disable`,
`CLMX_VOL_120` only): native x10.0/x3.7 max|diff| 2.220e-16, disabled x10.0/x3.7 max|diff|
2.220e-16 — unchanged from the pre-revert row above. `python docs/measure_clmx_cpu.py disable
pytest` (the module's own test file, under the disabled kernels, post-revert): **24 passed**.

## Gate E — attribution

**Measured** (launcher, run `is465-clmx-f59c3bd5`, 2026-12-03; 89 BIST frames, 687 comparators,
`compute_all` 329 + `ml_features` manifest `1d` 358, `r3-perframe-0.90` bands). From
`overlap_max.csv`:

| column | pooled max \|rho\| | against | n | per-frame max median \|rho\| | per-frame % frames ≥0.90 | verdict |
|---|---|---|---|---|---|---|
| `CLMX_UP_120` | 0.980751 | `log_return` (`compute_all`) | 388,080 | 0.984063 vs `Ret_1d_pct` | 100.0% | **STRUCK** |
| `CLMX_DN_120` | 0.979113 | `log_return` (`compute_all`) | 388,080 | 0.982156 vs `Ret_1d_pct` | 100.0% | **STRUCK** |
| `CLMX_VOL_120` | 0.680930 | `vol_at_low_ratio` (`compute_all`) | 388,080 | 0.710402 vs `Volume_Pctl` | 0.0% | **SHIP** |

`CLMX_VOL_120`'s manifest-side max: 0.680905 vs `Volume_Ratio_20` (n 388,070). Non-zero/non-NaN:
`CLMX_UP_120`/`CLMX_DN_120` 353,758/388,080 each; `CLMX_VOL_120` 387,124/388,080.

**Receipt session re-run (2026-12-03, launcher, run `is465-clmx-d6587860`), `CLMX_VOL_120`-only
module at HEAD.** `overlap_max.csv`: pooled max |rho| 0.6809297009058012 vs `vol_at_low_ratio`
(`compute_all`), n 388,080, per-frame max median |rho| 0.6885437553051966 (`perframe_median_abs_rho`)
/ 0.7104024928341639 (`perframe_max_median_abs_rho`) vs `Volume_Pctl`, 0.0% of 89 frames ≥0.90,
manifest-side max 0.6809050344840532 vs `Volume_Ratio_20` (n 388,070), non_nan 388,080, non_zero
387,124 — identical to the first run's `CLMX_VOL_120` row above to the last measured digit.
Verdict **SHIP**, unchanged. `python docs/gate_e_ledger.py record
/home/tolga/.issue-solver/runs/20261203-153120-465/gatee/is465-clmx-d6587860 --measured 2026-12-03`
re-recorded the row: only `pandas_ta_src_sha1` (whole-tree hash, `d3ee142bf...`, moved because
other indicators landed on `dev` since the first run) and `run_id` changed; `module_sha1`
(`256412798c...`) and every measured number are unchanged.

Bands applied (CLAUDE.md Gate E row): pooled \|rho\| ≥ 0.90 or a top-5 comparator's per-frame
median ≥ 0.90 → STRUCK. `CLMX_UP_120`/`CLMX_DN_120` clear both triggers (pooled 0.98/0.98,
per-frame median 0.98/0.98 on 100% of frames) -- struck and removed (decision 7). `CLMX_VOL_120`'s
pooled 0.6809 is under the 0.76 ship line -- shipped, no waiver needed.

Ledger: `python docs/gate_e_ledger.py record <run dir> --measured 2026-12-03` wrote all three rows
to `docs/gate_e_ledger.csv` first. The two STRUCK rows (`CLMX_UP_120`, `CLMX_DN_120`) were then
**removed from the ledger** rather than kept waived: `clmx` stays registered in `Category` (since
`CLMX_VOL_120` ships), so its rows are "live" in `tests/test_gate_e_ledger.py`'s terms, and a live
STRUCK row with no entry in `ALLOWED_WAIVERS` fails that suite's
`test_struck_rows_carry_the_waiver_for_this_exact_measurement` unconditionally -- there is no
waiver for either column, so the only valid state is deletion, matching how CLAUDE.md's "A STRUCK
column is removed" is meant to be read for a column that leaves `Category` entirely. Only the
`CLMX_VOL_120` SHIP row remains, recorded with module_sha1 `832f917d3896494698fba4b7615c1b25f9e59cab`
(the pre-revert, 3-column file the Gate E run actually imported) and later re-stamped to
`256412798c131893c1980ebaa8846fc596994e0a` (see below) once the module shrank to one column.

**Side effect of the revert, fixed in the same session: the row's file-hash field had to catch
up.** Removing `CLMX_UP`/`CLMX_DN` from the module changed its bytes, so the file's LF-normalised
sha1 moved to `256412798c131893c1980ebaa8846fc596994e0a` (measured, `python docs/measure_clmx.py`)
-- different from the `CLMX_VOL_120` row's then-recorded `832f917d...`, which made
`tests/test_gate_e_ledger.py::test_row_still_describes_its_module` fail locally
(`GATE_E_PENDING_OK` unset): `pandas_ta/statistics/clmx.py changed after Gate E run
is465-clmx-f59c3bd5; re-run Gate E and re-record it`. The diff that moved the hash (git show
`5f97c78 -- pandas_ta/statistics/clmx.py`) only deletes the `up`/`dn` lines and the DataFrame
entries that named them; the `vol` computation itself (`r`, `prior_max_r`, `prior_max_vol`,
`returns_ready`, the `vol = (...)` line) is byte-identical before and after. The row's
`output_fp` is an independent check of exactly that: recomputing
`gl.fingerprint(default_output("clmx")["CLMX_VOL_120"])` on the post-revert module reproduces the
recorded `479;241.20100632870523;161.09913121571353;86404.22923656071` exactly -- the column's
real numbers did not move, only unrelated code around it did. On that basis the row's
`module_sha1` field was re-stamped to `256412798c131893c1980ebaa8846fc596994e0a` (matching the
sha1 above) with every other field, including `output_fp` and the measured rho, left untouched --
this is not a new Gate E run (the harness is launcher-only and was not invoked), only a hash
correction for a column whose measured behaviour is unchanged. `test_row_still_describes_its_module
[clmx:CLMX_VOL_120]` passes again.

**Non-redundancy (the issue's own ask): rho against `MAXVOLADV_14_50`.** The Gate E run's pooled
max comparator for `CLMX_VOL_120` was `vol_at_low_ratio` at 0.680930, not `MAXVOLADV_14_50` --
since the reported max is the LARGEST \|rho\| across all 687 comparators and `MAXVOLADV_14_50` did
not win that spot, its own real-data \|rho\| is bounded above by 0.680930. That is a real-data
fact from the Gate E run, not a substitute for measuring the pair directly (the harness's per-run
output is a max-only table, not a full comparator matrix, so the exact `MAXVOLADV_14_50` figure
was not retrievable from this run). A synthetic sanity figure for the actual pair, measured in the
port session and unaffected by the revert (`pandas_ta/volume/maxvol_adv.py`, `MAXVOLADV` divides a
**short 14-bar peak** by a **separately-averaged 50-bar mean**, vs. `CLMX_VOL`'s **single 120-bar
trailing max** with no averaging window): on a 1200-bar synthetic walk (seed 4, `python
docs/measure_clmx.py`), **1079 co-defined bars, Spearman rho = 0.06150108258541994** — low,
consistent with the two columns' different window shapes. Neither figure is Gate E; the bound
above (≤0.6809, real data) and the sanity figure (0.0615, synthetic) agree on low redundancy.

## Gate F — suites

This session's own command (per the issue-solver rules, never the whole suite):

```
python -m pytest -q tests/test_clmx.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py \
    tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

First measured 2026-12-03 (post-revert, `tests/test_clmx.py` down to 24 tests after dropping the
UP/DN-specific ones): **2,018 passed, 7 skipped, 1 failed**, the one failure being
`test_gate_e_ledger.py::test_row_still_describes_its_module[clmx:CLMX_VOL_120]` -- editing
`clmx.py` to strip the two struck columns moved its sha1 past what the recorded `CLMX_VOL_120` row
described. Re-run after the hash re-stamp (Gate E section above): **2,019 passed, 7 skipped, 0
failed**. `tests/test_clmx.py` alone: **24 passed**.

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub runner
without AVX-512): `python docs/measure_clmx_cpu.py disable pytest` — **24 passed** (just
`tests/test_clmx.py`, post-revert; the ledger/readme/wiring modules above are not CPU-sensitive and
are not re-run under this flag).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Counters touched

None retyped by hand (#331): the README, `docs/MLCompanionContract.md` and
`docs/IndicatorDictionary.md` carry no indicator totals, per-category counts, or ML-form counts
anywhere in this repo any more; `tests/test_readme_counts.py`, `tests/test_ml_companions.py` and
`tests/test_altport2_ports.py` fail if one comes back. `docs/IndicatorDictionary.md` was
regenerated twice (`python docs/gen_indicator_dictionary.py`): once at the port session (one
`clmx` row, close/volume inputs, `CLMX_UP_120`/`CLMX_DN_120`/`CLMX_VOL_120` all tagged `SF`,
warm-up 121), once at this receipt session after the revert (same row, now `CLMX_VOL_120` only;
nothing else moved). `Category["statistics"]` still has `clmx` (it ships `CLMX_VOL_120`), placed
alphabetically between `c22_whiten_timescale` and `corrdim_100`.

## Next step

Done: Gate E measured, `CLMX_UP_120`/`CLMX_DN_120` struck and removed, `CLMX_VOL_120` shipped, its
ledger row re-stamped to the post-revert module hash, both repos' own-module tests green. Nothing
left open for this port.
