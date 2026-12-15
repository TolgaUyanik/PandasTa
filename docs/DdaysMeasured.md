# O'Neil Distribution Days — measured (`ddays`)

Issue #466 (DDAYS-25), opened 2026-11-30, owner-written. Source: William J. O'Neil, *How to Make
Money in Stocks: A Winning System in Good Times and Bad* (4th ed., McGraw-Hill, 2009), ch. 9, "How
You Can Learn to Identify Stock Market Tops": an index day counts as a distribution day when the
index falls by more than 0.2% on volume above the prior day's, and the book's rule is about five or
six such days over any four- or five-week period. O'Neil states this for the market indexes; his
market-direction rules otherwise need an index and are not used here. Applying it to the bars of
ONE STOCK, counting over 25 bars (five weeks) instead of a calendar span, and exposing the 0.2%
loss as a parameter are the issue-writer's own choices, not O'Neil's. The issue's own words:
"Nothing here tests predictive value. Existence, not evidence."

The issue's own formula, read literally in the module's docstring:

```
dday_t  = 1 if (close_t / close_(t-1) - 1) < -loss and volume_t > volume_(t-1) else 0
DDAYS_t = mean(dday_(t-24) .. dday_t)
```

**Status: SHIPPED to `Category`; all gates A-F cleared, Gate E verdict SHIP.**
`pandas_ta/volume/ddays.py` ships one column, `DDAYS_25`, in `[0, 1]`, scale-free. Tests:
`tests/test_ddays.py` (29). Numbers: `python docs/measure_ddays.py` and
`python docs/measure_ddays_cpu.py`, run from the repo root; Gate E numbers from the launcher's
run `is466-ddays-af51bae8` (private engine, 89 BIST frames). Environment: Python 3.11.2, pandas
2.3.3, numpy 1.26.4. Measured 2026-12-03.

## Decisions

1. **The column name is `DDAYS_{length}` at the default `loss` (0.002, matching the issue's own
   literal `Output: DDAYS_25`), and `DDAYS_{length}_{loss}` at any other `loss`.** An earlier draft
   of this port encoded only `length`, reasoning that the issue's stated `Output: DDAYS_25` names
   just that one parameter. A review caught that this collides silently: two different `loss`
   thresholds would both render as `DDAYS_25`, directly against CLAUDE.md's own stated rule
   ("Naming is API. Column names encode parameters") and this fork's own in-repo precedent,
   `pandas_ta/volume/fve.py`'s `cutoff` (`FVE_{length}` at its own default, `FVE_{length}_{cutoff}`
   otherwise). Fixed to follow that exact pattern:
   `result.name = f"DDAYS_{length}" if loss == 0.002 else f"DDAYS_{length}_{loss}"`. At the shipped
   default this still matches the issue's literal output name
   (`tests/test_ddays.py::test_default_loss_keeps_the_issues_literal_output_name`); any other
   `loss` gets its own distinct column
   (`tests/test_ddays.py::test_non_default_loss_is_appended_so_two_thresholds_never_collide`).
2. **`loss` is a parameter, defaulting to the issue's own 0.002** (0.2%), matching `length`'s default
   of 25 — both parametrized the same way every other tunable port in this fork is (e.g.
   `clmx`'s `length=120`, `expand3_3pct`'s `pct=3.0`).
3. **Both comparisons are strict**, exactly as the issue states: `ret_t < -loss` (not `<=`) and
   `volume_t > volume_(t-1)` (not `>=`). A fall of exactly `loss` or an equal volume is NOT a
   distribution day. Pinned by `tests/test_ddays.py::test_strict_comparisons_at_the_boundary` and
   `::test_equal_volume_blocks_a_dday_even_with_a_big_drop`.
4. **`ret_t` is computed with `Series.pct_change(fill_method=None)`, not the bare `pct_change()`.**
   pandas' legacy default (`fill_method="pad"`) forward-fills a NaN close before dividing, which
   would silently manufacture a 0%-return bar out of missing data and violate the issue's own NaN
   rule ("dday_t is NaN ... whenever close_t [or] close_(t-1) ... is NaN"). This was caught by a
   `FutureWarning` during the first test run, not by code review alone, and fixed before any
   number below was measured (see "A bug caught during the port" below).
5. **`DDAYS_t`'s "NaN while any of the 25 is NaN" rule is implemented by `rolling(length,
   min_periods=length).mean()`, with no separate NaN-scan.** `min_periods` counts only NON-NULL
   observations in the window; a single NaN inside an otherwise-full `length`-bar window drops the
   valid count below `length`, so the window is NaN automatically -- the issue's literal rule IS
   what `min_periods=length` already does to a series that itself carries NaNs, not an extra check
   layered on top.
6. **Category: volume.** The issue states it directly ("Category: volume").
7. **Column name carries `length` always, and `loss` whenever it is non-default** (decision 1):
   `DDAYS_25` at the shipped default, `DDAYS_10` at `length=10, loss=0.002`,
   `DDAYS_25_0.001` at `length=25, loss=0.001`.
8. **`loss=0.0` is honored, not silently replaced by the default.** The original guard
   (`loss is not None and loss > 0`) treated `0.0` as falsy and substituted `0.002` — a review
   caught that `loss=0` is a valid, meaningful threshold (count every down-on-higher-volume bar,
   however small the decline), and this fork's own `fve.py` handles the analogous `cutoff`
   parameter with `>= 0`, not `> 0`. Fixed to match: `loss is not None and loss >= 0`. Pinned by
   `tests/test_ddays.py::test_loss_zero_is_honored_not_silently_replaced_by_the_default`.

## A bug caught during the port

The first implementation used the bare `close.pct_change()`. Running `tests/test_ddays.py` for the
first time printed:

```
FutureWarning: The default fill_method='pad' in Series.pct_change is deprecated and will be removed
in a future version. Either fill in any non-leading NA values prior to calling pct_change or specify
'fill_method=None' to not fill NA values.
```

and `test_a_nan_close_poisons_exactly_the_bars_that_read_it` failed outright: `newly_nan == []`
instead of the expected 26-bar span. The forward-fill silently replaced the planted NaN close with
the prior bar's close before computing the ratio, producing a defined (and wrong) `ret` at exactly
the bar the issue says must be NaN. Fixed by `close.pct_change(fill_method=None)`; the test then
passed with the full expected span. `docs/measure_ddays.py`'s Gate A/C/D numbers below are all
measured AFTER this fix — the NaN-handling bug never contaminated a reported number.

## Gate A — correctness

`python docs/measure_ddays.py A`:

- **Independent per-bar numpy loop** (not the module's own `.pct_change()`/`.diff()`/`.rolling()`
  calls), at the shipped default (`length=25`, `loss=0.002`), on a 400-bar synthetic frame (seed 3
  for `close`, seed 23 for `volume`): bars 100, 250, 399 all match the module to the full printed
  precision (`0.24`, `0.28`, `0.24` at every one).
- **Hand-derived 8-bar fixture** (`close = [100, 110, 100, 98, 130, 97, 110, 108]`,
  `volume = [1000, 1500, 1200, 2000, 500, 2500, 400, 900]`, `length=4`): by hand, `ret = [NaN, 0.10,
  -0.0909..., -0.02, 0.3265..., -0.2538..., 0.1340..., -0.0182...]`,
  `vol_diff = [NaN, 500, -300, 800, -1500, 2000, -2100, 500]`, giving
  `dday = [NaN, 0, 0, 1, 0, 1, 0, 1]`. The rolling window ending at bar `t` covers `[t-3, t]`; bar 3's
  window `[NaN, 0, 0, 1]` has only 3 non-null values (short of the 4 `min_periods` needs) so bar 3
  is NaN despite its own `dday` being defined. **Module's measured output**
  (`python docs/measure_ddays.py A`): `DDAYS_4 = [nan, nan, nan, nan, 0.25, 0.5, 0.5, 0.5]` — matches
  the hand derivation exactly (bar 4: mean of `[0,0,1,0]` = 0.25; bars 5-7: mean of four values each
  containing two 1s = 0.5).

## Gate B — causality

`python docs/measure_ddays.py B`: **real module leaked at 0 of 34; mutant leaked at 34 of 34.**

- **The real module never reads the future, swept, not spot-checked.** 34 offsets (50, 75, ...,
  875, past the 26-bar warm-up). At each offset `j`, ONE bar (`j`) is forced, deterministically, to
  flip `dday[j]` to the opposite of its natural value (a large same-direction price move plus a
  matching/non-matching volume change), rather than splicing the frame's whole tail against an
  unrelated random series: `dday` is binary, so a whole-tail splice collides on its 0/1 value
  roughly half the time by chance (measured during test-writing: the deterministic-flip approach
  replaced an earlier whole-tail-splice draft that caught the Gate B mutant at only 20 of 34
  offsets — a collision artifact of comparing two independent coin flips, not a weak mutant;
  switching to a forced, known flip at the probed bar removed the randomness from the catch rate).
- **The mutant** (`.shift(-1)` inserted on the raw rolling-mean result before the `result.name =`
  write, reading one bar into the future) **is live** (differs from the real module on the
  unperturbed frame) **and leaked at all 34 of the same 34 swept offsets**: the mutant's output at
  position `j-1` reads the rolling window ending at `j`, which contains the deterministically
  flipped `dday[j]` — guaranteed to differ from the un-flipped value the real module (and the
  mutant on the base frame) computed there.

## Gate C — reachability

`python docs/measure_ddays.py C`, synthetic only (no real-data cache in this worktree):

- **900-bar frame (seed 11 close, seed 97 volume):** fires on **875 of 900 bars** (the 25-bar
  warm-up), **12 distinct values**, range **[0.04, 0.48]**, mean 0.213577. Neither extreme (exactly
  0.0 or exactly 1.0) is reached on this frame — `0` distinct-count of each.
- **10 independent 900-bar seeds (100-109):** every seed fires on 875 of 900 bars; distinct-value
  counts range 9-12; per-seed minima all 0.04-0.08, maxima 0.36-0.48 — consistent with the
  single-frame figures, not an outlier.
- **Both literal extremes ARE reachable, pinned on a dedicated 2-bar fixture** at `length=1`
  (`close=[100,90]`, a 10% drop; `volume=[1000,2000]`, strictly higher): `DDAYS_1` reads exactly
  `1.0` at bar 1 (`tests/test_ddays.py::test_both_extremes_are_reachable`); `0.0` is already pinned
  by `test_strict_comparisons_at_the_boundary` and
  `test_equal_volume_blocks_a_dday_even_with_a_big_drop`. Neither of the two random 900-bar walks
  above happens to land on either extreme at `length=25` -- that is a property of those particular
  random walks, not of the column's own range.
- **Real-data reachability:** from the launcher's Gate E run (see Gate E below) — 391,459 of
  396,624 real-data bars with a defined `DDAYS_25` (98.7%) are non-zero, out of 398,849 pooled
  bars total, so `DDAYS_25` is not a near-constant zero column on the 89 BIST frames.

## Gate D — scale-free

`python docs/measure_ddays.py D`, on the 900-bar seed-11/seed-97 frame, 875 co-finite bars:

| k | scale | NaN masks equal | exact mismatches | max abs diff |
|---|---|---|---|---|
| 8.0 | price | True | 0 of 875 | 0.0 |
| 64.0 | price | True | 0 of 875 | 0.0 |
| 10.0 | price | True | 0 of 875 | 0.0 |
| 3.7 | price | True | 0 of 875 | 0.0 |
| 8.0 | volume | True | 0 of 875 | 0.0 |
| 64.0 | volume | True | 0 of 875 | 0.0 |
| 10.0 | volume | True | 0 of 875 | 0.0 |
| 3.7 | volume | True | 0 of 875 | 0.0 |

**Bit-identical at EVERY tested factor, including the non-dyadic x10/x3.7 — not merely within
tolerance.** This is stronger than the usual "x8/x64 exact, x10/x3.7 tolerance" shape most ports in
this fork measure, and it follows from the formula rather than from luck: `dday` reads `close` only
through the sign of `ret_t - (-loss)` where `ret_t = close_t/close_(t-1) - 1` is itself a ratio (the
rescale factor `k` cancels exactly for ANY `k > 0`, in exact arithmetic, and the measured run found
no float64 rounding case where it did not), and reads `volume` only through the SIGN of
`volume_t - volume_(t-1)`, unaffected by multiplying both sides by the same positive `k`.
`tests/test_ddays.py` asserts `pd.testing.assert_series_equal` (bit-identical) at x8/x64 for price
and volume; `np.testing.assert_allclose(rtol=0, atol=1e-9)` at x10/x3.7 — 8 parametrized tests. The
measured x10/x3.7 max|diff| was 0.0 (table above), stronger than the test's tolerance demands.

Non-vacuity: 875 of 900 bars fire (Gate C above), 12 distinct values, both strictly inside `[0, 1]`
confirmed by `((out >= 0.0) & (out <= 1.0)).all()`.

### CPU-feature variant

`python docs/measure_ddays_cpu.py native` vs. `python docs/measure_ddays_cpu.py disable`
(`NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` — the four features this machine has,
confirmed with `python docs/measure_ddays_cpu.py features`, all `True`; stands in for a GitHub
runner without AVX-512, not necessarily this machine's full dispatchable set):

| | native | disabled |
|---|---|---|
| Gate C fires | 875 / 900 | 875 / 900 |
| Gate C distinct | 12 | 12 |
| x8.0 price max\|diff\| | 0.000e+00 | 0.000e+00 |
| x8.0 volume max\|diff\| | 0.000e+00 | 0.000e+00 |
| x64.0 price max\|diff\| | 0.000e+00 | 0.000e+00 |
| x64.0 volume max\|diff\| | 0.000e+00 | 0.000e+00 |
| x10.0 price max\|diff\| | 0.000e+00 | 0.000e+00 |
| x10.0 volume max\|diff\| | 0.000e+00 | 0.000e+00 |
| x3.7 price max\|diff\| | 0.000e+00 | 0.000e+00 |
| x3.7 volume max\|diff\| | 0.000e+00 | 0.000e+00 |

Identical in every column between the two kernel configurations — consistent with the exact
scale-free argument above (no float-kernel-dependent rounding to begin with, since every step is a
sign comparison or an exact ratio cancellation). `python docs/measure_ddays_cpu.py disable pytest`
(the module's own test file, under the disabled kernels): **29 passed.**

## Gate E — attribution

**Measured 2026-12-03** (run `is466-ddays-af51bae8`, launcher's Gate E harness, 89 frozen BIST
frames, 687 comparators = `compute_all` 329 ∪ `ml_features` manifest `1d` 358, 398,849 pooled bars,
`DDAYS_25` defined on 396,624 of them, 396,614 co-defined against the max comparator):

- **Pooled max |ρ|: 0.5979386053393249**, against `OBV_Slope_norm` (manifest), n=396,614, sign
  negative (ρ = −0.5979386053393249).
- **Per-frame: median |ρ| 0.5954661876301561** against the same `OBV_Slope_norm`, over 89 frames,
  **0.0% of frames ≥ 0.90**. This is also the harness's "max per-frame median" comparator.
- **Top `compute_all` comparator:** `WAVETREND`, pooled |ρ| 0.5555077224461301, n=396,624.
- **Verdict: SHIP** (both the pooled-only and the full per-frame-aware verdict columns read
  `SHIP`), under CLAUDE.md's bands: pooled max 0.5979 and per-frame max-median 0.5955 are both
  below the 0.76 SHIP ceiling, nowhere near DISCLOSE (0.76-0.80) let alone STRUCK (≥0.90 pooled or
  per-frame-median).
- **Degenerate comparators excluded:** 1 of 687 (`squeeze_SQZ_NO`, constant on this universe) —
  harness-reported, not this module's own output.
- **Non-vacuity on real data:** `non_nan` 396,624 of `pooled_bars` 398,849 (99.44%) — the 2,225
  blank bars are exactly 89 × 25 warm-up; `non_zero` 391,459 of those (98.7%) — `DDAYS_25` is not a
  near-constant zero column on real BIST data.

**The issue's own named comparators, `G191_040_26` and `VSUMD_20`:** the harness's `top25.csv`
lists only the 25 strongest of the 687 comparators by pooled |ρ|, and neither name appears in it
— the weakest listed entry is `WT2` at 0.5193429212880956 (n=396,624). The harness's per-run output
is max-only, so membership in the 687-comparator set cannot be confirmed from it either. If the set
contains them, their real-data |ρ| is **≤ 0.5193429212880956 for both**, since neither won a
top-25 slot; an absent name is equally consistent with "weaker than `WT2`" and "never compared", so
this is a conditional bound, not a measured value. The pre-existing synthetic-only check (`python
docs/measure_ddays.py E0`, 1200-bar frame, seed 4 close / seed 14 volume) gives a rough prior —
`G191_040_26` ρ=−0.663759 (n=1174), `VSUMD_20` ρ=0.052151 (n=1175) — but is not a substitute for the
real-data bound above; both numbers are kept for context only.

## Gate F — suites

This session's own command (per the issue-solver rules, never the whole suite):

```
python -m pytest -q tests/test_ddays.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py \
    tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

First measured 2026-12-03 (after the review-round fixes below, before the ledger row landed):
**2,024 passed, 7 skipped, 1 failed**, the one failure being
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` — expected at that point,
per the issue-solver's own rules: `GATE_E_PENDING_OK` is unset locally, so the owed row for `ddays`
(new to `Category`, no ledger row yet) failed here instead of skipping, exactly as CI with
`GATE_E_PENDING_OK=1` would skip it under "Gate E owed". Re-run at HEAD after the ledger row was
recorded (commit `32eaf34`, Gate E section above): **2,032 passed, 7 skipped, 0 failed**.
`tests/test_ddays.py` alone: **29 passed** (26 at the port session's first green run, +3 added in
the review round below).

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub runner
without AVX-512): `python docs/measure_ddays_cpu.py disable pytest` — **29 passed**
(`tests/test_ddays.py` only; the ledger/readme/wiring modules above are not CPU-sensitive and are
not re-run under this flag).

## Review round 1 (Fletcher, `/brutally-honest-review`)

A fresh reviewer subagent found 4 MAJOR findings, none Gate-E-pending noise:

1. The module docstring (then at `ddays.py:58`) cited a test, `test_a_single_nan_blanks_the_whole_window`,
   that does not exist anywhere in the file — the real tests covering that NaN rule are
   `test_a_nan_close_poisons_exactly_the_bars_that_read_it` and
   `test_a_nan_volume_poisons_exactly_the_bars_that_read_it`. **Fixed:** the docstring now cites the
   real names.
2. `test_fires_and_is_not_constant_and_both_extremes_reached` claimed in its own name that 0.0 and
   1.0 are both reached, but its body never checked that, and the receipt's own Gate C numbers
   directly contradicted the name (0 occurrences of either extreme on the measured 900-bar frame).
   **Fixed:** renamed to `test_fires_and_is_not_constant` (matching what it actually asserts) and
   added `test_both_extremes_are_reachable`, a dedicated `length=1` fixture that pins 1.0 directly
   (0.0 was already pinned elsewhere) — see the added Gate C note above.
3. `loss = float(loss) if loss is not None and loss > 0 else 0.002` silently discarded a
   user-supplied `loss=0.0` (a valid threshold) and substituted the default, with the sibling port
   `fve.py` handling its own analogous `cutoff` parameter correctly with `>= 0`. **Fixed:** the
   guard now reads `loss is not None and loss >= 0`; pinned by
   `test_loss_zero_is_honored_not_silently_replaced_by_the_default` (decision 8 above).
4. The column name encoded only `length`, which collides silently across different `loss` values
   (`DDAYS_25` at `loss=0.0001` and at `loss=0.05` would be indistinguishable) — against
   CLAUDE.md's own "Naming is API" rule and this fork's `fve.py` precedent for exactly this
   situation. **Fixed:** the name now follows `fve.py`'s pattern (decision 1 above).

All four fixes applied in this session, re-verified against the full named test command (above):
2,024 passed (+3 over the pre-review 2,021, matching the 3 new/renamed tests), 0 new failures.

## Review round 2 (Fletcher, pre-push gate, HEAD `32eaf34`)

A fresh reviewer found 2 MAJOR and 2 MINOR findings, all in this receipt, none in the code or tests:

1. **MAJOR** — Gate C and Gate E both divided `non_nan` (396,624) by itself and called the result
   "pooled bars", asserting 100% real-data definedness; `meta.json`'s actual `pooled_bars` is
   398,849, so the true figure is 99.44%, and the 2,225-bar gap is exactly 89 frames × 25 warm-up
   bars — the module's own warm-up, confirmed on real BIST data. **Fixed:** Gate C and Gate E now
   state `pooled_bars` (398,849) and `non_nan` (396,624) as distinct numbers, with the 99.44% figure
   and the 89 × 25 warm-up cross-check spelled out.
2. **MAJOR** — Gate F reported a live 1-failed result from before the ledger row was recorded, while
   the same commit (`32eaf34`) had already recorded it, and the "Closed" section two screens below
   said so. **Fixed:** re-ran the named command at HEAD; Gate F now records both the pre-ledger
   failure (with its cause) and the post-ledger re-run — **2,032 passed, 7 skipped, 0 failed**.
3. **MINOR** — Gate D's prose claimed all 8 scale tests use `assert_series_equal`; 4 of the 8
   (`x10.0`/`x3.7`) use `np.testing.assert_allclose(rtol=0, atol=1e-9)`. **Fixed:** the sentence now
   names both assertion styles and which factors use which.
4. **MINOR** — the issue's named comparators (`G191_040_26`, `VSUMD_20`) were bounded with a strict
   `<` against the top-25 floor, and the bound was stated unconditionally even though nothing in
   `gatee/` confirms either name is inside the 687-comparator set. **Fixed:** the bound is now `≤`
   and explicitly conditional on set membership, which the harness's max-only output cannot confirm.

All four fixes applied in this session; re-verified against the full named test command (above):
**2,032 passed, 7 skipped, 0 failed**, 0 new failures.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Counters touched

None retyped by hand (#331): the README, `docs/MLCompanionContract.md` and
`docs/IndicatorDictionary.md` carry no indicator totals, per-category counts, or ML-form counts
anywhere in this repo any more; `tests/test_readme_counts.py`, `tests/test_ml_companions.py` and
`tests/test_altport2_ports.py` fail if one comes back. `docs/IndicatorDictionary.md` was
regenerated once (`python docs/gen_indicator_dictionary.py`): it added one `ddays` row (inputs
`C/V`, params `length=None, loss=None`, output `DDAYS_25 SF`, warm-up 25) and one shortlist line
under the all-`SF`/`BIN`/`ORD` section; nothing else moved. `Category["volume"]` now has `ddays`,
placed alphabetically between `cmf` and `demand`.

## Closed

1. Launcher ran Gate E (run `is466-ddays-af51bae8`, private engine, 89 BIST frames, 687
   comparators) and the ledger row for `ddays:DDAYS_25` is recorded in `docs/gate_e_ledger.csv`
   (`--measured 2026-12-03`).
2. Verdict SHIP (above the issue's DISCLOSE/STRUCK bands) — nothing to revert, `DDAYS_25` ships
   as-is.
3. This repo's named test subset is green (below); the whole suites and the private repo's are
   the launcher's to run.
