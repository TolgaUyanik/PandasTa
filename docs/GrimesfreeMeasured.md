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

**Status: SHIPPED to `Category`; Gates A-D cleared; Gate E owed again.** A review-fix round
(2026-12-04) added two disclosure sentences to the module docstring (Decisions 3 and 7 below),
which changes the file's sha1 though not its computed output. Per this repo's `module_sha1`
pinning, that invalidates the previously-recorded ledger row, so the row was deleted
(`docs/gate_e_ledger.csv`) and Gate E reverts to "owed" until the launcher/owner re-runs and
re-records it — the prior measurement (max |rho| 0.4551 vs `ATR_Bars_Above`, verdict SHIP, run
`is467-grimesfree-282a5b2d`) is kept below for context and is not expected to change, since no
computed step moved. `pandas_ta/volatility/grimesfree.py` ships one column, `GRIMESFREE_20_2.25`,
in `{-1, 0, +1}`, scale-free. Tests: `tests/test_grimesfree.py` (11). Numbers:
`python docs/measure_grimesfree.py` and `python docs/measure_grimesfree_cpu.py`, run from the
repo root. Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-03, review-fix
round re-measured 2026-12-04.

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
7. **NaN rule implemented with no separate NaN-scan**, same approach as other recent ports:
   `rolling(length, min_periods=length)` on `true_range` already enforces "no NaN among the
   trailing `length` TRs" for `ATR`; the flag itself is set to NaN wherever `mid.isna() |
   atr.isna()`, which is exactly "NaN until both EMA and ATR exist, and while any input in either
   window is NaN" — `EMA`'s own NaN propagation (via `ema()`) is not re-derived. One exception,
   inherited from `ema()` rather than written here, now disclosed in the module docstring too: a
   NaN inside the first `length` closes is skipped by `ema`'s SMA seed
   (`close[0:length].mean()`, pandas default `skipna=True`, `pandas_ta/overlap/ema.py:22`) rather
   than propagated, so the seed is a mean over fewer closes. The first flag bar is still NaN via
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
- **Real-data reachability:** from the launcher's Gate E run (`is467-grimesfree-282a5b2d`) --
  24,100 of the 397,069 real-data bars with a defined `GRIMESFREE_20_2.25` are non-zero (6.07%),
  out of 398,849 pooled bars, so both-sign firing is not a synthetic artefact. Against Grimes's
  own Table 7.1 mean of 3.4% free bars for 496 US large-cap stocks, 6.07% on 89 BIST frames is
  about 1.8x Table 7.1's figure; different market, different universe size, not a claim either
  number is wrong.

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
disabled kernels): **11 passed**.

## Gate E — attribution

**Owed again as of 2026-12-04.** The numbers below are from the launcher's completed run
`is467-grimesfree-282a5b2d` (89 frames, 687 comparators: 329 `compute_all` + 358 `ml_features`
manifest; pooled n 397,069 of 398,849 pooled bars; measured 2026-12-03) and are kept for context,
not as a live ledger entry:

| column | max \|rho\| (pooled) | against | n | per-frame max median \|rho\| | verdict |
|---|---|---|---|---|---|
| `GRIMESFREE_20_2.25` | 0.4551 | `ATR_Bars_Above` (manifest) | 397,069 | 0.4546 (89 frames, 0 of 89 ≥ 0.90) | **SHIP** |

Both the pooled figure and the per-frame max median sit well under the SHIP line (< 0.76); no band
threshold (DISCLOSE 0.76-0.80, DISCLOSE_GAP 0.80-0.90, STRUCK ≥ 0.90) is crossed.

**Why it is owed again:** this review-fix round (2026-12-04) added two disclosure sentences to
`pandas_ta/volatility/grimesfree.py`'s docstring (the `non_zero_range` epsilon caveat and the
`ema` SMA-seed `skipna` exception, Decisions 3 and 7 above). The edit changes no computed step —
`git diff` touches only comment text inside the module docstring, no code path the function
executes — but it does change the file's sha1, and `docs/gate_e_ledger.py record` pins
`module_sha1` against the exact file it measured. `tests/test_gate_e_ledger.py::test_row_still_describes_its_module`
failed the moment this was verified (made the edit, ran the test, confirmed the failure, then
applied it for real), so the stale row was deleted from `docs/gate_e_ledger.csv` rather than left
to fail CI — the sanctioned path this repo already used for the same situation in
`docs/Svdent60Measured.md` ("Finding-fix session"). The launcher/owner re-runs
`python docs/gate_e_ledger.py record <outputs dir> --measured <date>` to re-record it; the SHIP
verdict and the numbers above are not expected to change, since the edit is docstring-only, but
that is a prediction, not a re-measurement, so the row stays absent until one actually happens.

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

**Review-fix round, 2026-12-04** (same command, after the module docstring edit and the ledger
row deletion described in Gate E above): **2,014 passed, 7 skipped, 1 failed** — the same
expected failure, `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, same
counts as the pre-ledger-row measurement, confirming the row's absence is the only thing moved.
`tests/test_grimesfree.py` alone: **11 passed** (unaffected — the module's computed output did
not change, only its docstring).

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub runner
without AVX-512): `python docs/measure_grimesfree_cpu.py disable pytest` — **11 passed**
(`tests/test_grimesfree.py` only; the ledger/readme/wiring modules above are not CPU-sensitive and
are not re-run under this flag). Re-confirmed after the 2026-12-04 edit: still **11 passed**.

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

1. **Gate E is owed again.** It was cleared (SHIP) and recorded once (2026-12-03), then the
   2026-12-04 docstring edit changed the module's sha1, invalidating that row; the row is deleted
   from `docs/gate_e_ledger.csv` and the launcher/owner needs to re-run and re-record it. The prior
   measured numbers are kept above for context and are not expected to move.
2. This repo's named test subset is green except for the one expected failure
   (`test_every_indicator_that_needs_a_row_has_one`, owed Gate E row — see item 1); the whole
   suites (both repos) remain the launcher's to run.
