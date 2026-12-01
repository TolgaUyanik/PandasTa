# Kaufman price-shock ratio (60, 30) — measured (`shockvr`)

Issue #446 (SHOCKVR-60), from a screen of trading books (2026-11-29). **Source:** Perry Kaufman,
*Trading Systems and Methods* (5th ed., Wiley 2013), ch. 14 "Behavioral Techniques", the
event-trading sections "Measuring an Event" and "Finding Recent Patterns" — a book, the weakest
of the four Gate A source kinds (`docs/ImplementingAnIndicator.md` step 4), so there is no
line-numbered original to diff against; Gate A below is a hand-derived fixture plus an
independent per-bar loop, both read straight from the issue body's own formula, never from the
module. No earlier author is named.

**What it measures:** how large today's true range is relative to a long-run average true range
measured `lag` bars earlier, so a recent shock cannot inflate the average it is compared
against. The book calls a ratio above 3.0 a likely shock in prose and uses a 2.0 threshold in
its own program; neither threshold ships (the issue is explicit: "The threshold flag is a
trading rule and is not shipped"). "Average true range" is the book's own plain mean of true
range over `length` bars, not this fork's Wilder-smoothed `atr` (issue #9) — the issue body
states the plain mean is the issue-writer's own choice, not the book's only possible reading.

**Status:** Gates A-F measured below. Gate E verdict: DISCLOSE_GAP (max |rho| 0.8224 vs
`Range_ATR`, below the 0.90 STRUCK line) — ships. Whole-suite run is owed to the launcher, per
the issue-solver's own rules (it must not run the whole suite).

| module | category | column | range |
|---|---|---|---|
| `pandas_ta/volatility/shockvr.py` | volatility | `SHOCKVR_60_30` | continuous, >= 0; measured 0.023587..3.380919 on a 1,200-bar synthetic frame below; NaN during the 90-bar warm-up or wherever a NaN sits inside either window; exactly 0 where the lagged average true range is exactly 0 |

Tests: `tests/test_shockvr.py` (24 tests). Numbers: `python docs/measure_shockvr.py`, run from
the repo root. Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-01.

**Review round 1 (`/brutally-honest-review`, Fletcher, Explore subagent, REVISE then fixed):**
the first cut masked true range to NaN only where `prev_close.isna()` -- correct for bar 0, but
`DataFrame.max/min(axis=1)` skip NaN by default, so a NaN confined to `high_t` alone (or
`low_t` alone), with every other input present, silently fell back to the other side of the
pick instead of giving NaN, contradicting the module's own shipped claim ("a NaN input inside
either window gives NaN, never 0"). Caught because the only NaN-propagation test injected the
NaN into `close`, never `high` or `low` alone. Fixed: the mask now also covers
`high.isna() | low.isna()`; two tests added
(`test_nan_in_high_alone_gives_nan_not_a_silent_fallback`,
`test_nan_in_low_alone_gives_nan_not_a_silent_fallback`), plus a third pinning the mask-call
ordering (`test_nan_tr_wins_over_a_coincident_zero_denominator`: a bar whose own TR is NaN and
whose lagged ATR window is simultaneously all-zero must read NaN, not 0.0 -- would catch the two
final `.mask()` calls being swapped). All numbers below were re-measured after the fix; none of
the random-synthetic-frame figures moved (the gap only bites a NaN confined to `high` or `low`
alone, not present in any of the random walks used below) — only the module sha1 and the test
count changed.

## Decisions

1. **Plain mean, not Wilder's `atr`.** The book says only "average true range"; the issue body
   is explicit this is the issue-writer's choice, since the fork's own `atr` smooths
   recursively (not Wilder's either — see issue #9) rather than taking a flat mean over a fixed
   window. `ATR_s = MEAN(TR, length)` here is `tr.rolling(length).mean()`, a simple arithmetic
   mean of the `length` most recent true-range values ending at `s`.
2. **`length` and `lag` are parameters, not hard-coded**, defaulting to the book's own n=60 and
   m=30 — same convention as every other parametrised port in this fork.
3. **TR is forced to NaN wherever any of its three inputs is NaN.**
   `pandas.DataFrame.max(axis=1)` / `.min(axis=1)` skip NaN by default, so `max(high_0,
   close_{-1})` with `close_{-1}` undefined (`close.shift(1)` is NaN at bar 0) silently falls
   back to `high_0` alone instead of producing NaN — found while deriving the exact 91-bar
   warm-up by hand (see Gate C below): without an explicit mask, the first true range is defined
   one bar too early and the whole chain warms up one bar sooner than the issue's own "NaN until
   ATR_(t-30) exists (91 bars)" states. The same skip-NaN behaviour bites `high_t` or `low_t`
   alone, not just bar 0's `prev_close` (review round 1 caught this — see above). Masked
   explicitly: `tr.mask(prev_close.isna() | high.isna() | low.isna(), np.nan)`.
4. **A NaN input inside either window gives NaN, never 0** — handled by masking the final ratio
   wherever today's own TR is NaN (`result.mask(tr.isna(), np.nan)`), applied *after* the
   zero-denominator rule below so a NaN numerator can never be overwritten by the 0 rule.
5. **A zero lagged average true range reads exactly 0**, the book's own program's rule and the
   only zero-denominator case handled that way (not NaN, not ±inf) —
   `tests/test_shockvr.py::test_zero_lagged_average_reads_zero_not_inf_or_nan`.
6. **Column name carries both parameters**, `SHOCKVR_{length}_{lag}` — e.g. `SHOCKVR_60_30` at
   defaults, `SHOCKVR_20_10` at `length=20, lag=10`.

## Gate A — correctness

The issue's own formula, read bar-by-bar in the module's docstring:

```
TR_t      = MAX(high_t, close_{t-1}) - MIN(low_t, close_{t-1})
ATR_s     = MEAN(TR_{s-n+1} .. TR_s)                       (n = length = 60)
SHOCKVR_t = TR_t / ATR_{t-m}                                (m = lag = 30, 0 if ATR_{t-m} == 0)
```

A hand-derived fixture, chosen on paper before the module ran
(`tests/test_shockvr.py::test_hand_derived_value`): flat `high=11/low=9/close=10` for 5 bars,
then a step to `high=21/low=9/close=20` for 3 more, at `length=2, lag=1`. The true-range series
(0-indexed) is `[nan, 2, 2, 2, 2, 12, 12, 12]`; `ATR(2)` at `s=5` is `mean(TR_4, TR_5) =
mean(2, 12) = 7`, so `SHOCKVR` at `t=6` (`s = t - lag = 5`) is `TR_6 / 7 = 12 / 7 =
1.7142857142857142`, matching to the bit (`python docs/measure_shockvr.py`).

Cross-checked against an independent per-bar Python loop built straight from the formula above
(plain `for` loops over true range and the window mean, not pandas `.rolling`/`.shift`, and not
read from the module) on a 300-bar synthetic OHLC random walk (`length=20, lag=10`, 270 defined
bars): NaN masks identical, **max |diff| 0.0** (`test_matches_an_independent_loop`, `python
docs/measure_shockvr.py`).

## Gate B — causality

- **The real module never reads the future, swept, not spot-checked.** Two 1,200-bar synthetic
  OHLC+close walks (seeds 1 and 2) spliced at `J`: bars `< J` come only from seed 1 in both the
  base and the spliced series, so if the module reads no later bar than `T` its output on
  `[0, J)` cannot move. Measured over **24 swept J values** (`J` = 150, 190, ..., 1070, past the
  90-bar default warm-up; `python docs/measure_shockvr.py`): **real module leaked at 0 of 24**.
- **The mutant** (the real module's source with one line appended —
  `result = result.shift(-1)` right after the final NaN mask — reading one bar into the future)
  **is live** (differs from the real module on the unperturbed frame) **and leaked at 24 of the
  same 24 swept J values** — every offset, since a one-bar shift of an almost-everywhere
  continuous ratio moves essentially every downstream bar
  (`tests/test_shockvr.py::test_lookahead_mutant_is_caught`).

## Gate C — reachability

Synthetic, from the port session, plus the real-data counts the launcher's Gate E run recorded
(`docs/gate_e_ledger.csv`, row `shockvr`):

- **1,200-bar frame (seed 4):** 1,110 of 1,200 bars fire (90-bar warm-up, matching the issue's
  own "NaN until ATR_(t-30) exists (91 bars)" — the 91st bar, 0-indexed bar 90, is the first to
  fire); values range **0.023587 to 3.380919** across **1,110 distinct values**, all `>= 0` (a
  ratio of two non-negative true ranges).
- **10 independent 1,200-bar frames (seeds 100-109):** every frame fires on the same 1,110 of
  1,200 bars (the fixed 90-bar warm-up) and reads 1,110 distinct values; every seed's range sits
  inside roughly [0.007, 4.82] — consistent with the single-frame figures above, not an outlier.
- **A zero lagged average reads exactly 0 by construction**
  (`test_zero_lagged_average_reads_zero_not_inf_or_nan`); not observed on the random synthetic
  frames above (a GBM-style walk's true range is never exactly constant for 60 bars), which is
  expected, not a defect.
- **Real-data reachability (89 BIST frames, launcher's Gate E run):** `non_nan` 390,839 of
  `pooled_bars` 398,849 — 8,010 NaN bars, exactly `89 frames x 90-bar warm-up`, independently
  confirming the warm-up above on real prices. `non_zero` 390,668, so 171 fired bars read exactly
  0.0. The pooled counts do not separate the two zero paths; a 60-bar all-zero-TR lagged window
  is far rarer on BIST daily bars than a single flat bar (`TR_t = 0`, a
  `high_t == low_t == close_{t-1}` tie), so these are almost certainly `TR_t = 0` ties rather than
  the zero-denominator rule — inferred from the counts, not measured per bar.

## Gate D — scale-free

- **Bit-identical under a power-of-two price rescale (x8/x64), tolerance under any other
  (x10/x3.7).** `TR_t = MAX(high_t, close_{t-1}) - MIN(low_t, close_{t-1})`: scaling `high`,
  `low` and `close` by an exact power-of-two `k` scales every operand of the max/min picks by
  that same exact factor (no rounding), so `TR' = k*TR` bit-for-bit. The rolling mean of `TR`
  terms (`ATR`) then scales by that same exact `k`, and the final division of two operands both
  scaled by the identical exact `k` returns a bit-identical quotient to the unscaled division. A
  non-power-of-two rescale (x10, x3.7): the selection is unchanged (positive scaling is
  monotone, so max/min never flip which operand wins, even on a tie), but the rescaled operands
  and the subtraction are only exact for a power-of-two `k` in float, so that stays a
  tiny-tolerance claim.
- **Measured on the 1,200-bar seed-4 frame, 1,110 co-finite cells**
  (`python docs/measure_shockvr.py`):

  | k | exact mismatches | max abs diff | max rel diff |
  |---|---|---|---|
  | 8.0 | 0 | 0.0 | 0.0 |
  | 64.0 | 0 | 0.0 | 0.0 |
  | 10.0 | 1080 of 1110 | 1.577e-14 | 1.195e-13 |
  | 3.7 | 1091 of 1110 | 1.332e-14 | 7.848e-14 |

  x8/x64 are exact zero (`test_price_scale_is_bit_identical`, `==` comparison, not a tolerance).
  x10/x3.7 land near the float noise floor.
  `tests/test_shockvr.py::test_scale_stays_within_a_tiny_tolerance` bounds the x10/x3.7 case at
  `rtol=1e-9, atol=1e-9` — a generous margin above the measured figures, not the measured
  figures themselves, per the issue-solver's own CPU-variant rule (the exact last bit is the
  CPU's dispatched kernels' call, not this module's logic).
- `0 < fires < n`, not constant: 1,110 of 1,200 bars fire on the 1,200-bar frame above, 1,110
  distinct values, min 0.023587 and max 3.380919.

## Gate E — attribution

Run by the launcher 2026-12-01 against the engine's `compute_all` ∪ `ml_features` manifest
(329 + 358 = 687 comparators) over the 89 frozen ALTPORT-1 BIST frames, pooled 398,849 bars,
390,839 of them co-defined with the top comparator (`Range_ATR`)
(launcher run `is446-shockvr-525ed8cb`, `overlap_max.csv`):

| column | max \|rho\| | against | n | per-frame max median \|rho\| | verdict |
|---|---|---|---|---|---|
| `SHOCKVR_60_30` | 0.8223852683052633 | `Range_ATR` (manifest) | 390,839 | 0.8230146810213966 (0 of 89 frames >= 0.90) | **DISCLOSE_GAP** |

Against `compute_all` alone the max is lower: 0.5097097802186806 vs `natr_percentile`. Neither
the pooled figure (0.8224) nor the top comparator's per-frame median (0.8230) clears the 0.90
STRUCK line in `CLAUDE.md`'s Gate E bands (`r3-perframe-0.90`), so this lands in the
0.80 <= rho < 0.90 **DISCLOSE_GAP** band, not STRUCK — the column ships, with this gap disclosed:
`SHOCKVR_60_30` substantially restates `Range_ATR` (a ratio of true range to average true range)
on BIST daily bars, so a model using both is double-weighting one signal to the extent of this
correlation. Recorded in `docs/gate_e_ledger.csv`
(`python docs/gate_e_ledger.py record <run dir> --measured 2026-12-01`).

The issue also asks to "report rho against `RD_RANGE_CONTRACTION_5_10_50`" — that comparator is
not in the 687-column `compute_all` ∪ `ml_features` set the launcher's harness ran against, so it
was measured here only on **synthetic** data, as a sanity figure, not a substitute for the real
Gate E run above:

- 1,200-bar synthetic frame (seed 4), 1,110 bars where both `SHOCKVR_60_30` and
  `RD_RANGE_CONTRACTION_5_10_50` are defined: **Spearman rho = 0.08152621028193527**
  (`python docs/measure_shockvr.py`). Low on this synthetic walk, but a GBM-style random walk is
  not the real market structure the engine's comparator set captures; the real-data run above
  (against `Range_ATR`, not this comparator) is the one that decides SHIP/DISCLOSE/STRUCK.
- Module sha1 (LF-normalised, `python docs/measure_shockvr.py`, post-fix):
  `7a3665af2e9779d8e1349419a1159cb4a9c2cb9d` — matches the launcher run's
  `candidate_source_sha1`.

## Gate F — suites

This session's own command (per the issue-solver rules, never the whole suite):

```
python -m pytest -q tests/test_shockvr.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py \
    tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

**1,847 passed, 7 skipped, 0 failed** (re-run at this commit, after `docs/gate_e_ledger.csv`
recorded the `shockvr` row): `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
now passes. 32 new tests over base -- 24 in `tests/test_shockvr.py`, 7 new row-parametrised
ledger checks, and `test_gate_e_ledger.py::test_every_new_indicator_has_gate_b_and_d_tests[shockvr]`,
new because `Category` gained the indicator. No test flips fail-to-pass relative to base. Within
this branch, 1,839 -> 1,847 passed is those 7 new ledger checks plus
`test_every_indicator_that_needs_a_row_has_one` returning to green now that the row exists.
`tests/test_shockvr.py` alone: 24 passed.

Historical, before the ledger row was recorded (earlier commit on this branch): 1,839 passed, 7
skipped, 1 failed — the one failure was this same ledger test, expected at that point per the
issue-solver's own rules.

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub runner
without AVX-512 — the four features issue-solver's rules name, not this machine's full
dispatchable set, which also has `AVX512CD`/`AVX512_CLX`/`AVX512_CNL`/`AVX512_ICL` enabled):
`python docs/measure_shockvr_cpu.py` — **24 passed** (just `tests/test_shockvr.py`; the
ledger/readme/wiring modules above are not CPU-sensitive and are not re-run under this flag).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Counters touched

No count is retyped in any shared file (#331: README, `docs/MLCompanionContract.md`, the
generated dictionary and the tests all carry none). `docs/IndicatorDictionary.md` was
regenerated (`python docs/gen_indicator_dictionary.py`): it adds one `shockvr` row under
`## volatility`, tagged `SF` (scale-free, confirmed by Gate D above), and lists `shockvr` under
its "every column is SF/BIN/ORD" index. `Category["volatility"]` places `shockvr` alphabetically
between `rvi` and `sk_fcb_width`.
