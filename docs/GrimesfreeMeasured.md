# Grimes free bars — measured (`grimesfree`)

Issue #467 (GRIMESFREE), opened 2026-11-30, owner-written. Source: Adam Grimes, *The Art and
Science of Technical Analysis* (Wiley, 2012), ch. 3 "Using Indicators" and ch. 7, the Keltner
channel discussion and Table 7.1: a 20-period EMA ± 2.25x the average true range, and a "free bar"
is a bar whose low is above the upper band or whose high is below the lower band, so the whole bar
lies outside. Table 7.1 reports a mean of 3.4% free bars for 496 large-cap stocks. The channel
descends from Chester Keltner; the free-bar flag is Grimes's. The book gives no ATR length — 20,
the simple mean of true range, and the EMA seed are the issue-writer's own choices. The issue's own
words: "Nothing here tests predictive value. Existence, not evidence."

The issue's own formula, read literally in the module's docstring:

```
mid_t  = EMA(close, 20)_t
band_t = 2.25 * ATR(20)_t
free_t = +1 if low_t > mid_t + band_t; -1 if high_t < mid_t - band_t; else 0
```

**Status: ships to `Category`; Gates A-D and F cleared, Gate E owed again.** A review-fix round
(2026-12-04, round 2 of the pre-push gate) found the NaN rule was not actually implemented for a
NaN `close`: the module docstring asserted it, backed by two mechanisms this repo had already
measured to be false (`docs/ElderEnvelopeMeasured.md` on `ewm` holding through a gap; this port's
own `true_range` call relying on `skipna=True`, which drops the NaN gap term instead of rejecting
it). Fixed in code (`true_range`'s output is now masked by this module itself before the rolling
mean, and the output mask adds `close.isna()` directly) rather than only reworded, with a new test
(`test_a_nan_close_poisons_the_flag_for_the_full_atr_window`). This changed the file's sha1 (and
hence `module_sha1`), so the previously recorded ledger row (run `is467-grimesfree-a3c01de5`) is
stale and was deleted (`docs/gate_e_ledger.csv`), per this repo's own `docs/Svdent60Measured.md`
precedent for the same situation — Gate E is owed again until a receipt session re-runs it against
this tree. `pandas_ta/volatility/grimesfree.py` ships one column, `GRIMESFREE_20_2.25`,
in `{-1, 0, +1}`, scale-free. Tests: `tests/test_grimesfree.py` (12). Numbers:
`python docs/measure_grimesfree.py` and `python docs/measure_grimesfree_cpu.py`, run from the
repo root. Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-03, review-fix
round 1 re-measured 2026-12-04, review-fix round 2 (the NaN-close fix) re-measured 2026-12-04.

## Decisions

1. **`EMA(close, 20)` reuses this fork's own `pandas_ta.overlap.ema.ema`** at its own defaults
   (`adjust=False`, `sma=True`): alpha = `2/(length+1)`, seeded with the simple mean of the first
   `length` closes, first value at bar index `length - 1`. This is exactly the issue's own stated
   seeding rule, so no new EMA recursion was written. Imported from the submodule
   (`from pandas_ta.overlap.ema import ema`), not the package, per CLAUDE.md's "Known breaks"
   note on `aberration`/`zlma`/`ui` binding the submodule mid-bootstrap.
2. **`ATR(20)` is a NEW simple rolling mean of `true_range`, not this fork's `atr()`.** The issue
   is explicit: "It is not the fork's `atr`, whose smoothing differs." `atr()`'s default
   `mamode="rma"` is a pandas `ewm` smoothing; `grimesfree.py` instead calls
   `true_range(high, low, close).rolling(length, min_periods=length).mean()`, reusing this fork's
   own `true_range` (same package, relative import) but writing its own SMA step rather than
   reusing `atr()`.
3. **`true_range` (this fork's helper) is reused as-is, not re-derived**, because its formula
   (`max(|high-low|, |high-prev_close|, |prev_close-low|)`) is the textbook identity for the
   issue's own `TR_t = max(high_t, close_(t-1)) - min(low_t, close_(t-1))`: for `L <= H` and any
   `C`, both expressions collapse to the same value in every case (`L <= C <= H` gives `H-L`;
   `C > H` gives `C-L`; `C < L` gives `H-C`) — proved in the module docstring, not merely asserted.
   `true_range`'s own NaN-on-first-bar behaviour (no `close_(t-1)`) matches the issue's rule
   directly. One caveat, now disclosed in the module docstring too: `true_range`'s `high-low`
   term is `non_zero_range(high, low)` (`pandas_ta/utils/_core.py`), not a bare subtraction -- it
   adds `sys.float_info.epsilon` to EVERY bar's `high-low` the moment ANY bar in the series is
   flat (`high == low`). BIST daily frames have flat bars, so the Gate E run almost certainly
   carried that `+2.2e-16` per TR. The identity above is exact only up to that epsilon, which is
   below the ULP of `band` at any realistic price (argued from float64 ULP math, not separately
   measured with a flat-bar fixture) -- but it is not bit-exact as a blanket claim.
4. **Both comparisons are strict**, exactly as the issue states (`>`/`<`, never `>=`/`<=`). Pinned
   by `tests/test_grimesfree.py::test_strict_comparisons_a_tie_at_the_band_is_zero_not_a_flag`,
   which finds the SELF-CONSISTENT tie point by iteration (bar `t`'s own `low` feeds bar `t`'s own
   `ATR`, so the boundary moves when `low[t]` moves — a plain "set low to the unperturbed upper
   band" construction is wrong, discovered when the first draft of this test failed; see "A test
   bug caught during the port" below).
5. **Column name always encodes both parameters**, `GRIMESFREE_{length}_{scalar}` — not
   conditional on a default, unlike `ddays`'s `loss`. This follows the majority in-repo pattern
   (`kc`'s `KCU{mamode}_{length}_{scalar}`, `bbands`'s `BBU_{length}_{std}`) rather than `fve`'s/
   `ddays`'s "append only when non-default" pattern, and matches the issue's own literal
   `Output: GRIMESFREE_20_2.25`, which already states both numbers at the default. Pinned by
   `tests/test_grimesfree.py::test_naming_encodes_both_parameters`.
6. **Category: volatility.** The issue states it directly ("Category: volatility").
7. **NaN rule needed an explicit mask, not just `min_periods`.** Round 1 claimed
   `rolling(length, min_periods=length)` on `true_range` alone enforced "no NaN among the trailing
   `length` TRs", and that `EMA`'s own `ewm` recursion poisoned forward from a NaN close — both
   false, and the second review round found it: `true_range`'s `concat(...).abs().max(axis=1)` is
   `skipna=True` by default, so a NaN `prev_close` drops the two gap terms and returns the finite
   `non_zero_range(high, low)` term, meaning `min_periods` never sees a NaN TR to reject; and
   pandas' `ewm(adjust=False)` HOLDS the last weighted average through a missing observation and
   catches up rather than propagating NaN forward (`docs/ElderEnvelopeMeasured.md:35,44`, measured
   against `pd.Series([1,2,3,nan,5,6]).ewm(span=3, adjust=False).mean()`). Fixed in code: `grimesfree.py`
   now masks `true_range`'s output itself (`tr.where(high.notna() & low.notna() &
   close.shift(1).notna())`) before the rolling mean, so a NaN close DOES poison `ATR` forward
   through its `length`-bar window; and the output mask is `mid.isna() | atr.isna() |
   close.isna()`, adding the current-bar close directly since `ATR`'s window does not reach it yet.
   Net effect, measured by the new test: a NaN close at bar `t` NaNs bars `t` through `t + length`
   inclusive (`length + 1` bars — the bar itself via `close.isna()`, plus `length` more via the
   `ATR` window), bar `t + length + 1` finite again. One exception, inherited from `ema()` rather
   than written here: a NaN inside the first `length` closes is skipped by `ema`'s SMA seed
   (`close[0:length].mean()`, pandas default `skipna=True`, `pandas_ta/overlap/ema.py:22`) rather
   than propagated, so the seed is a mean over fewer closes; the first flag bar is still NaN via
   the ATR window either way, so this does not move where the column starts, only what the seed
   averaged.

## A test bug caught during the port

The first draft of the strict-comparison test computed `upper_t` from the UNPERTURBED frame, then
set `low[t] = upper_t` expecting a tie. It failed: `assert above_out.iloc[t] == 1.0` got `0.0`
instead. The reason is structural, not a typo — `low[t]` is itself one of the twenty `true_range`
inputs inside bar `t`'s own `ATR` window (the issue's `ATR(20)_t` includes bar `t`), so writing a
new `low[t]` changes `ATR[t]`, which changes `band[t]`, which moves `upper_t` out from under the
value just written. Fixed by iterating the self-consistent fixed point
(`low[t] -> mid[t] + scalar*ATR(low[t])[t]`, a contraction of rate `scalar/length = 2.25/20 =
0.1125 < 1`, converges in a handful of steps) before checking either side of the true boundary.
`docs/measure_grimesfree.py`'s Gate A/B/C/D numbers below never depended on this test and are
unaffected by the fix.

## Gate A — correctness

`python docs/measure_grimesfree.py A` — the weakest of the four Gate A kinds (book/paper source, no
reference implementation to diff against), disclosed per `docs/ImplementingAnIndicator.md`:

- **Independent per-bar Python loop** (plain `for` loops, no `rolling`/`ewm`), at the shipped
  default (`length=20`, `scalar=2.25`), on a 60-bar synthetic OHLC frame (seed 3): bars 20, 25, 40
  and 59 all match the module exactly (`0.0` at every one on this fixture), and a full-series
  comparison (every bar, both the NaN mask and the values) **matches exactly: `True`**.
- The same hand-rolled loop is also `tests/test_grimesfree.py::test_gate_a_matches_a_hand_rolled_loop`,
  run as part of the named CI subset, not only as a one-off script.

## Gate B — causality

`python docs/measure_grimesfree.py B`: **real module leaks 0 bars; mutant leaks 1 bar** (swept at
cuts 100, 125, ..., 575 on a 600-bar synthetic OHLC frame; `high`, `low` and `close` all scaled by
1.37 from the cut onward).

- **The real module never reads the future, swept across 20 cuts.** At each cut, bars `>= cut` are
  rescaled; the module's output before the cut must stay bit-identical. It does, at every cut.
- **The mutant** (`.shift(-1)` inserted on the named result, reading one bar into the future) is
  live and leaked at the one checkpoint `_reach` is sensitive to on this fixture (the helper returns
  the LARGEST leaked distance across all swept cuts, which is 1 bar here — a `.shift(-1)` mutant can
  never leak more than 1 bar by construction, so `>= 1` is the correct and only attainable positive
  reading).

## Gate C — reachability

`python docs/measure_grimesfree.py C`, synthetic only (no real-data cache in this worktree):

- **600-bar frame (seed 0):** fires on **580 of 600 bars** (the 20-bar warm-up), both signs
  reached: **+1 on 48 bars, -1 on 49 bars, 0 on 483 bars**.
- **10 independent 600-bar seeds (100-109):** every seed fires on all 580 non-warm-up bars; +1
  counts range 14-118, -1 counts range 25-75 across the ten seeds — neither sign is a fluke of one
  particular random walk.
- **Real-data reachability:** from the launcher's Gate E run (`is467-grimesfree-a3c01de5`) --
  24,100 of the 397,069 real-data bars with a defined `GRIMESFREE_20_2.25` are non-zero (6.07%),
  out of 398,849 pooled bars, so both-sign firing is not a synthetic artefact. Against Grimes's
  own Table 7.1 mean of 3.4% free bars for 496 US large-cap stocks, 6.07% on 89 BIST frames is
  about 1.8x Table 7.1's figure; different market, different universe size, not a claim either
  number is wrong. This run predates the review-fix round 2 NaN-close fix (see Gate E below): the
  pooled NaN count on that run was 1,780 of 398,849 (= exactly 89 x 20, the per-frame warm-up and
  nothing more), so none of the 89 frames carried a mid-series NaN close for the new masking code
  to act on, and the counts above cannot move from this fix. A fresh Gate E run is still owed on
  the current tree to confirm that bit-for-bit, the same way round 1's docstring-only edit was.

## Gate D — scale-free

`python docs/measure_grimesfree.py D`, on the 600-bar seed-0 frame, 580 co-finite bars, `high`,
`low` and `close` all scaled together by the same factor:

| k | NaN masks equal | identical bars | max abs diff |
|---|---|---|---|
| 8.0 | True | 580 of 580 | 0.0 |
| 64.0 | True | 580 of 580 | 0.0 |
| 10.0 | True | 580 of 580 | 0.0 |
| 3.7 | True | 580 of 580 | 0.0 |

**Identical at every tested factor on this fixture, including the non-dyadic x10/x3.7.** This
follows from the formula: `EMA` is a linear combination of `close`, `true_range(k*high, k*low,
k*close) = k*true_range(high, low, close)` exactly (every term inside its `max`/`min` is a
difference of two `k`-scaled prices), so `mid` and `band` both scale by `k` and `low_t > mid_t +
band_t` is equivalent to `k*low_t > k*mid_t + k*band_t` for any `k > 0` — a property of the
formula, not of this one fixture. `tests/test_grimesfree.py` asserts bit-identical equality
(`assert_series_equal`-style via `_same`) at x8/x64, and a bounded-mismatch check (`<= 2` differing
bars, NaN masks equal) at x10/x3.7, which on this fixture measures **0 of 580 differing** — the
test's `<= 2` bound is a tolerance for a different fixture landing on a float64-rounding channel
boundary, not a claim that this one does.

Non-vacuity: 580 of 600 bars fire (Gate C above), both `-1` and `+1` reached, confirmed by
`set(out.dropna().unique()) == {-1.0, 0.0, 1.0}`.

### CPU-feature variant

`python docs/measure_grimesfree_cpu.py native` vs. `python docs/measure_grimesfree_cpu.py disable`
(`NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` — the four features this machine has,
confirmed with `python docs/measure_grimesfree_cpu.py features`, all `True`; stands in for a GitHub
runner without AVX-512, not necessarily this machine's full dispatchable set):

| | native | disabled |
|---|---|---|
| Gate C fires | 580 / 600 | 580 / 600 |
| Gate C +1 / -1 | 48 / 49 | 48 / 49 |
| x8.0 max\|diff\| | 0.000e+00 | 0.000e+00 |
| x64.0 max\|diff\| | 0.000e+00 | 0.000e+00 |
| x10.0 max\|diff\| | 0.000e+00 | 0.000e+00 |
| x3.7 max\|diff\| | 0.000e+00 | 0.000e+00 |

Identical in every column between the two kernel configurations.
`python docs/measure_grimesfree_cpu.py disable pytest` (the module's own test file, under the
disabled kernels): **12 passed**.

## Gate E — attribution

**Owed again, 2026-12-04 (round 2).** Two runs have been recorded and then invalidated, both for
the same reason (`module_sha1` pinning, not a computed-output change): a round-1 docstring-only
edit invalidated `is467-grimesfree-282a5b2d`, re-run as `is467-grimesfree-a3c01de5` (89 frames, 687
comparators: 329 `compute_all` + 358 `ml_features` manifest; pooled n 397,069 of 398,849; measured
against `pandas_ta_src_sha1` `1fbc6c08f01fac7e4c6cba0d1dc7fcf1841d5d04`) with the same numbers:

| column | max \|rho\| (pooled) | against | n | per-frame max median \|rho\| | verdict |
|---|---|---|---|---|---|
| `GRIMESFREE_20_2.25` | 0.4551 | `ATR_Bars_Above` (manifest) | 397,069 | 0.4546 (89 frames, 0 of 89 ≥ 0.90) | **SHIP** |

Both the pooled figure and the per-frame max median sit well under the SHIP line (< 0.76); no band
threshold (DISCLOSE 0.76-0.80, DISCLOSE_GAP 0.80-0.90, STRUCK ≥ 0.90) is crossed. Round 2's
NaN-close fix (Decision 7) then moved `module_sha1` again, invalidating `is467-grimesfree-a3c01de5`
in turn; that row is deleted from `docs/gate_e_ledger.csv` in this commit, per the
`docs/Svdent60Measured.md` precedent for the identical situation (a code fix landing after a Gate E
run, not merely a docstring edit). Gate C above argues the 89 BIST frames carry no mid-series NaN
close for the fix to act on (pooled NaN count there was exactly 89 x 20, pure warm-up), so the
pooled/per-frame numbers are expected to reproduce unchanged — but that is an argument, not a
re-run, and a receipt session records the actual next run here once the launcher provides it.

## Gate F — suites

This session's own command (per the issue-solver rules, never the whole suite):

```
python -m pytest -q tests/test_grimesfree.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py \
    tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Measured 2026-12-03 (first run, before the Gate E ledger row): **2,014 passed, 7 skipped, 1
failed**, the one failure being `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
— expected at that point, since the owed row for `grimesfree` (new to `Category`, no ledger row
yet) had not landed. Re-measured after recording the ledger row (same command): **2,022 passed, 7
skipped, 0 failed**. `tests/test_grimesfree.py` alone: **11 passed**.

**Review-fix round 1, 2026-12-04** (same command, after the module docstring edit and the ledger
row deletion described in Gate E above): **2,014 passed, 7 skipped, 1 failed** — the same
expected failure, `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, same
counts as the pre-ledger-row measurement, confirming the row's absence is the only thing moved.
`tests/test_grimesfree.py` alone: **11 passed** (unaffected — the module's computed output did
not change, only its docstring). The launcher then re-ran Gate E on that tree (`is467-grimesfree-a3c01de5`)
and the ledger row was recorded again; same command, re-measured on the post-record tree: **2,022
passed, 7 skipped, 0 failed** — the named subset was fully green at that point, matching the HEAD
commit (`6da1218`) this round's pre-push review ran against.

**Review-fix round 2, 2026-12-04** (same command, after the Decision 7 NaN-close fix above moved
`module_sha1` and the ledger row was deleted again): **2,015 passed, 7 skipped, 1 failed** — one
more pass than round 1's pre-record count because this round added
`test_a_nan_close_poisons_the_flag_for_the_full_atr_window`; the one failure is again the expected
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, owed until the next Gate E
run records a row against this tree. `tests/test_grimesfree.py` alone: **12 passed**.

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub runner
without AVX-512): `python docs/measure_grimesfree_cpu.py disable pytest` — **12 passed**
(`tests/test_grimesfree.py` only; the ledger/readme/wiring modules above are not CPU-sensitive and
are not re-run under this flag), re-confirmed on the round 2 tree.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Counters touched

None retyped by hand (#331): the README, `docs/MLCompanionContract.md` and
`docs/IndicatorDictionary.md` carry no indicator totals, per-category counts, or ML-form counts
anywhere in this repo any more; `tests/test_readme_counts.py`, `tests/test_ml_companions.py` and
`tests/test_altport2_ports.py` fail if one comes back. `docs/IndicatorDictionary.md` was
regenerated once (`python docs/gen_indicator_dictionary.py`): it added one `grimesfree` row (inputs
`H/L/C`, params `length=None, scalar=None`, output `GRIMESFREE_20_2.25` BIN, warm-up 20) and one
shortlist line under the all-`SF`/`BIN`/`ORD` section; nothing else moved. `Category["volatility"]`
now has `grimesfree`, placed alphabetically between `garman_klass` and `har_park`.

## Open

1. **Gate E is owed again.** The round 2 NaN-close fix moved `module_sha1`, so
   `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` fails locally until
   a receipt session records a fresh ledger row against this tree — expected, not a regression (see
   Gate E above). The whole suites (both repos) remain the launcher's to run in clean worktrees.
