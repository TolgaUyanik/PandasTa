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

**Status:** Gates A-D measured below, wiring and tests done. Gate E: pending, run by issue-solver
after this session. Whole-suite run is owed to the launcher, per the issue-solver's own rules (it
must not run the whole suite).

| module | category | columns | range |
|---|---|---|---|
| `pandas_ta/statistics/clmx.py` | statistics | `CLMX_UP_120`, `CLMX_DN_120`, `CLMX_VOL_120` | real ratios, scale-free; measured below on synthetic frames; NaN during the shared 121-bar warm-up, whenever today's input or any value in the relevant window is NaN, when the window max of `r` is <= 0 (`CLMX_UP`), when the window min of `r` is >= 0 (`CLMX_DN`), or when the window max volume is 0 (`CLMX_VOL`) |

Tests: `tests/test_clmx.py` (25 tests). Numbers: `python docs/measure_clmx.py` and
`python docs/measure_clmx_cpu.py`, run from the repo root. Environment: Python 3.11.2, pandas
2.3.3, numpy 1.26.4. Measured 2026-12-03.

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
6. **Column names carry the one parameter**, `CLMX_UP_{length}`, `CLMX_DN_{length}`,
   `CLMX_VOL_{length}` — e.g. `CLMX_UP_120` at the default, `CLMX_UP_10` at `length=10`.

## Gate A — the formula, read bar-by-bar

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
- **Real-data reachability:** pending the launcher's Gate E run.

## Gate D — scale-free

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
ULPs between kernels, well inside the `1e-9` test tolerance. `python docs/measure_clmx_cpu.py
disable pytest` (the module's own test file, under the disabled kernels): **25 passed**.

## Gate E — attribution

**Pending, run by issue-solver after this session.** Per the issue-solver's own rules, this
worktree does not have access to the private Backtesting harness (`gate_e_overlap.py`); the
launcher runs Gate E after this port lands, and a later receipt session records the ledger row
(`docs/gate_e_ledger.py record ...`) and the real-data figures here.

**Non-redundancy sanity check (NOT Gate E, synthetic only).** The issue asks to also report rho
against `MAXVOLADV_14_50` (`pandas_ta/volume/maxvol_adv.py`) for the volume column: both measure
"volume against a trailing peak", but `MAXVOLADV` divides a **short (14-bar) peak** by a
**separately-averaged 50-bar mean** (two different windows, one a max and one a mean), while
`CLMX_VOL` divides today's volume by a **single 120-bar trailing max** with no second averaging
window and no `short`/`long` split. On a 1200-bar synthetic walk (seed 4, `python
docs/measure_clmx.py`), **1079 co-defined bars, Spearman rho = 0.06150108258541994** — low on this
synthetic walk, consistent with the two columns' different window shapes, but this is a sanity
figure on a GBM-style random walk, NOT Gate E and NOT a substitute for it; the real-data run (once
it lands) is what decides SHIP/DISCLOSE/STRUCK.

Module sha1 (LF-normalised, measured `python docs/measure_clmx.py`):
`832f917d3896494698fba4b7615c1b25f9e59cab`.

## Gate F — suites

This session's own command (per the issue-solver rules, never the whole suite):

```
python -m pytest -q tests/test_clmx.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py \
    tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

**2,012 passed, 7 skipped, 1 failed**, measured 2026-12-03: the one failure is
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected at this point per
the issue-solver's own rules (Gate E owed, no ledger row yet) — a later receipt session fills in
the measured Gate E numbers and records the row, after which this same command is expected to show
0 failed. `tests/test_clmx.py` alone: **25 passed**.

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub runner
without AVX-512): `python docs/measure_clmx_cpu.py disable pytest` — **25 passed** (just
`tests/test_clmx.py`; the ledger/readme/wiring modules above are not CPU-sensitive and are not
re-run under this flag).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Counters touched

None retyped by hand (#331): the README, `docs/MLCompanionContract.md` and
`docs/IndicatorDictionary.md` carry no indicator totals, per-category counts, or ML-form counts
anywhere in this repo any more; `tests/test_readme_counts.py`, `tests/test_ml_companions.py` and
`tests/test_altport2_ports.py` fail if one comes back. `docs/IndicatorDictionary.md` was
regenerated (`python docs/gen_indicator_dictionary.py`): it adds one `clmx` row (close/volume
inputs, `CLMX_UP_120`/`CLMX_DN_120`/`CLMX_VOL_120` all tagged `SF`, warm-up 121) and one line in
the `SF`-only indicator list; nothing else moved. `Category["statistics"]` gains `clmx`, placed
alphabetically between `c22_whiten_timescale` and `corrdim_100`.

## Next step

Wait for the launcher's Gate E run, then a receipt session records the ledger row and the
real-data figures here. Until then, `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
fails as expected, and this port is otherwise complete (Gates A-D measured, wiring and tests done).
