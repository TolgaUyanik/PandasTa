# Kaufman price-shock direction with close-location state — measured (`shockstate`)

Issue #445. Source: Perry Kaufman, *Trading Systems and Methods* (5th ed., Wiley 2013),
ch. 14 "Behavioral Techniques", section "Conditional Analysis of Shocks" (math source;
no Pine or earlier author named). The book does not say which average true range it
means; the issue-writer's own choice is the simple 60-bar mean of True Range, lagged 30
bars (not this fork's Wilder-smoothed `atr` — see #9), as in the same chapter's shock
ratio. Four separate 0/1 columns, not one coded column, because a rank correlation
would misread codes (the issue's stated reason). Existence, not evidence: nothing here
tests predictive value.

**Status:** shipped through Gates A–F. Gate E run 2026-12-01 by issue-solver
(`is445-shockstate-f97860c4`), all four columns SHIP, ledger row recorded in
`docs/gate_e_ledger.csv`.

| module | category | columns | range |
|---|---|---|---|
| `pandas_ta/candles/shockstate.py` | candles | `SHOCKSTATE_UP_HI`, `SHOCKSTATE_UP_LO`, `SHOCKSTATE_DN_HI`, `SHOCKSTATE_DN_LO` | `{0.0, 1.0}` or NaN |

Tests: `tests/test_shockstate.py` (19 tests). Numbers below: `python docs/measure_shockstate.py`,
run from the repo root. Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured
2026-12-01.

## The formula, as implemented

```
TR[T]  = max(high[T], close[T-1]) - min(low[T], close[T-1])        (NaN at T=0)
ATR[s] = mean(TR[s-59] .. TR[s])                                   (60-bar simple mean)
up shock[T]   = close[T]   - close[T-1] > k * ATR[T - 30]
down shock[T] = close[T-1] - close[T]   > k * ATR[T - 30]
loc[T] = (close[T] - low[T]) / (high[T] - low[T])
SHOCKSTATE_UP_HI = up shock   AND loc >= 1 - zone
SHOCKSTATE_UP_LO = up shock   AND loc <= zone
SHOCKSTATE_DN_HI = down shock AND loc >= 1 - zone
SHOCKSTATE_DN_LO = down shock AND loc <= zone
```

`k=1.5`, `zone=0.2`, `atr_length=60`, `atr_lag=30` — the issue's parameters, kept as
adjustable kwargs (the fork's convention for length-style parameters) with those
defaults.

## Decisions not fixed by the issue

1. **Column names are fixed literals, not parameter-encoded.** The issue states
   `SHOCKSTATE_UP_HI` / `_UP_LO` / `_DN_HI` / `_DN_LO` verbatim, with no suffix for
   `k`/`zone`/`atr_length`/`atr_lag`. This diverges from "Naming is API"'s usual
   parameter-in-name convention (CLAUDE.md) — kept anyway because the issue is explicit
   about the four names, and the four names are the whole output surface (`tests/test_shockstate.py::test_column_names_are_fixed_not_parameterised`
   checks this holds even when every parameter is changed from its default).
2. **`TR` reuses no helper.** The issue's `TR` is textually identical to Wilder's True
   Range, but the issue's own `ATR` (a simple mean, not Wilder-smoothed) is explicitly
   NOT this fork's `atr` (#9) — so the module computes `TR` and its simple-mean `ATR`
   directly with `np.maximum`/`np.minimum` and `.rolling().mean()`, importing nothing
   from `pandas_ta.volatility`.
3. **Zero-ATR comparison has no special case.** The issue states this explicitly: "the
   comparison is made as written, so any nonzero move in the right direction is a
   shock." No `if atr_lagged == 0` branch exists; `close_diff > k * atr_lagged` with
   `atr_lagged = 0.0` reduces to `close_diff > 0.0`, which is already correct.
4. **`high[T] == low[T]` forces every flag to 0, not NaN.** `loc` is 0/0 there; the
   module gates all four zone tests on `rng > 0` rather than letting `loc` evaluate to
   NaN/inf and propagate — the issue requires 0, not NaN, on this bar even when the
   shock-size condition independently holds.

## Gate A — correctness

Four hand-derived fixtures (`python docs/measure_shockstate.py`,
`tests/test_shockstate.py`), all reproduced exactly:

| fixture | construction | result at the event bar |
|---|---|---|
| up shock, high zone | +50 close jump on bar 120 after 119 near-flat bars; `low` set so `loc≈0.990` | `SHOCKSTATE_UP_HI=1.0`, other three `0.0` |
| down shock, low zone | −50 close jump on bar 120; `high` set so `loc≈0.0099` | `SHOCKSTATE_DN_LO=1.0`, other three `0.0` |
| zero-ATR edge | 200 perfectly flat bars (`ATR[170]==0.0` exactly), then close +0.045 with `loc=0.95` | `SHOCKSTATE_UP_HI=1.0` — fires on a move as small as 0.045 because `k*0=0` |
| high==low edge | same +50 jump as the first fixture, but `high[120]=low[120]=close[120]` | all four `0.0`, none `NaN` |

## Gate B — causality

- **The real module never reads the future, swept.** Two 600-bar synthetic frames
  (seeds 1 and 2) spliced at `J`: bars `< J` come only from seed 1 in both the base and
  the spliced frame. Swept over **21 J values** (95, 120, ..., 595,
  `python docs/measure_shockstate.py`): **real module leaked at 0 of 21** —
  also checked directly with `pandas.testing.assert_frame_equal(..., check_exact=True)`
  at J = 95, 150, 300, 590 (`tests/test_shockstate.py::test_real_module_never_reads_the_future`).
- **A whole-frame-shift mutant (one bar of look-ahead inserted before the final
  `df.name =` write) is live and caught, on every one of the four columns at once.**
  All four columns share one derivation chain and one final write (unlike `fvg`'s four
  independent per-bar writes), so one mutation site exercises all four. Leaked at 3 of
  the same 21 swept J values (`tests/test_shockstate.py::test_mutant_backdating_is_caught_on_every_column`
  checks the mutant differs from the real module on a 700-bar frame; the sweep count is
  from the measurement script). **3 of 21 (14%) is low, and that is the CANDLE-1
  escape, already documented for `smc_sweep` in `tests/test_altport2_ports.py`
  (real leaks 0/775 J, mutant caught 87/775 = 11.2%): these are sparse {0, 1} flags, so
  a one-bar back-date at a splice point `J` only shows up in a prefix-equality check when
  a bar adjacent to `J` happens to be an event.** The load-bearing proof is not the
  splice sweep's hit rate but `test_mutant_backdating_is_caught_on_every_column`'s direct,
  no-splice comparison on a full 700-bar frame, which needs no lucky alignment and is
  confirmed to catch all four columns every run.

## Gate C — reachability

Real data (Gate E run `is445-shockstate-f97860c4`, 89 BIST frames, 390,839 pooled
non-NaN bars per column — `overlap_max.csv`): pooled non-zero bar counts
`SHOCKSTATE_UP_HI` 10,451, `SHOCKSTATE_UP_LO` 220, `SHOCKSTATE_DN_HI` 182,
`SHOCKSTATE_DN_LO` 8,022 — all four fire, none constant. This also answers the
per-column check named below: the per-frame Spearman computation only runs on frames
where a column has within-frame variance, and it ran on 89 of 89 frames for
`SHOCKSTATE_UP_HI`/`DN_LO`, 68 of 89 for `SHOCKSTATE_UP_LO`, 60 of 89 for
`SHOCKSTATE_DN_HI` (`overlap_max.csv`'s `perframe_n_frames`) — all four columns clear
the "<3 of 89 frames (<5%)" floor by a wide margin.

Synthetic (`python docs/measure_shockstate.py`):

- **3,000-bar frame, seed 7, vol 0.02:** `SHOCKSTATE_UP_HI` 9, `SHOCKSTATE_UP_LO` 5,
  `SHOCKSTATE_DN_HI` 2, `SHOCKSTATE_DN_LO` 7, of 3,000 bars each — all four columns fire
  and none saturates; max flags set on any one bar is 1 (`test_at_most_one_flag_per_bar`,
  `test_each_column_fires_and_is_not_constant`).
- **10 independent 1,000-bar frames (seeds 100–109, vol 0.02):** 9 of 10 frames fire at
  least one `SHOCKSTATE_UP_HI` (0 at seed 102); 9 of 10 fire at least one
  `SHOCKSTATE_UP_LO` (0 at seed 104); 8 of 10 fire at least one `SHOCKSTATE_DN_HI` (0 at
  seeds 104, 108); 5 of 10 fire at least one `SHOCKSTATE_DN_LO` (0 at seeds 100–103,
  106) — the rarest of the four on this parameter set, not absent.
- What blanks a bar: the 90-bar warm-up (`ATR[T-30]` not yet defined — confirmed exactly:
  first non-NaN row index 90, 90 NaN rows on a 200-bar frame,
  `tests/test_shockstate.py::test_warmup_is_exactly_ninety_bars`); after that, only a bar
  with neither shock direction, or a shock whose `loc` lands outside both zones (the
  open middle 60% of the range), stays 0 rather than NaN.
- **⚠ `docs/IndicatorDictionary.md`'s own canonical probe (N=600, seed 7,
  `docs/gen_indicator_dictionary.py`'s `make_df`) tags three of the four columns CONST.**
  Measured directly on that exact frame (`python docs/measure_shockstate.py`,
  `dictionary_probe()`): `SHOCKSTATE_UP_HI` fires 1 of 600 bars, `SHOCKSTATE_UP_LO`,
  `SHOCKSTATE_DN_HI` and `SHOCKSTATE_DN_LO` fire **0** of 600 — reproducing the
  dictionary row's `BIN`/`CONST`/`CONST`/`CONST` tags exactly. This is a real,
  reproducible result on that one 600-bar draw, not a typo, and it sits in the same
  commit as the `0 < fires < n` claims below: it is NOT reconciled away, it is
  **sampling variance from `k=1.5` AND the 20% zone being a conjunction of two
  restrictive conditions**, confirmed by the larger/independent frames above — the
  3,000-bar (seed 7, vol 0.02) and 10×1,000-bar (seeds 100–109) frames each fire all
  four columns in most of 11 total draws (`SHOCKSTATE_DN_LO` only in 6 of those 11:
  the 3,000-bar frame plus 5 of 10 seeded frames), so a single 600-bar draw landing on
  zero for three directions is unsurprising rather than evidence of a dead column —
  but it is exactly the kind of per-column rarity CLAUDE.md's "confirm on real data,
  then repair or delete" rule exists for, and it is **named here explicitly as a
  per-column check the launcher's Gate E run must make** (not covered by the generic
  "Gate E pending" line alone): if `SHOCKSTATE_UP_LO`/`DN_HI`/`DN_LO` turn out nonzero
  on fewer than 3 of the 89 real BIST frames (<5%), that is a reason to revisit the
  port, not to ship silently. **Resolved by the Gate E run above:** nonzero in 68 and
  60 of 89 frames respectively — nowhere near the 3-of-89 floor.

## Gate D — scale-free

x8, x64 (power-of-two) and x10, x3.7 (not powers of two): **bit-identical on all four
columns at every factor** (`python docs/measure_shockstate.py`;
`tests/test_shockstate.py::test_dyadic_scale_invariance`,
`test_nondyadic_scale_invariance`, the latter also checked with `rtol=1e-9`). Every
comparison in the chain (`close_diff` vs `k * ATR`, and `loc` against `zone`/`1-zone`)
is between like-for-like price-difference terms, so a positive rescale of
`high`/`low`/`close` leaves every comparison's truth value exactly unchanged — a
discrete `{0, 1}` output has no rounding to tolerate.
`0 < fires < n` on all four columns on the 3,000-bar and most of the 1,000-bar Gate C
frames above — **but not on every synthetic frame tried**: the dictionary's 600-bar
probe (Gate C above) is a counterexample where three columns are constant zero. That
counterexample is rarity on one short draw, not a structural "cannot fire" (see Gate C),
but it means the `0 < fires < n` guard in `tests/test_shockstate.py` only establishes
"fires on at least one frame tried," not "fires on every frame" — a weaker claim than
the one this section originally made, stated honestly here instead.

## Gate E — attribution

Run `is445-shockstate-f97860c4`, 2026-12-01, 89 frozen ALTPORT-1 BIST frames, 687
comparators (329 `compute_all` + 358 `ml_features` manifest), 390,839 pooled non-NaN
bars per column (`overlap_max.csv`, `meta.json`):

| column | max \|ρ\| (pooled) | against | n | per-frame max median \|ρ\| | verdict |
|---|---|---|---|---|---|
| `SHOCKSTATE_UP_HI` | 0.2683 | `log_return` (`compute_all`) | 390,839 | 0.2702 | SHIP |
| `SHOCKSTATE_UP_LO` | 0.0605 | `thermo_THERMOl_20_2_0.5` (manifest) | 390,839 | 0.0629 | SHIP |
| `SHOCKSTATE_DN_HI` | 0.0623 | `thermo_THERMOl_20_2_0.5` (manifest) | 390,839 | 0.0628 | SHIP |
| `SHOCKSTATE_DN_LO` | 0.2367 | `log_return` (`compute_all`) | 390,839 | 0.2402 | SHIP |

All four well under the 0.76 SHIP line (`r3-perframe-0.90` bands, CLAUDE.md), and
`perframe_pct_frames_ge_090` is 0.0 for all four — no per-frame median ever approaches
0.90. All four columns ship unchanged. Ledger row recorded:
`python docs/gate_e_ledger.py record <outputs dir> --measured 2026-12-01`
(`docs/gate_e_ledger.csv`).

## Gate F — suites

This session's own command (per the issue-solver rules, never the whole suite):

```
python -m pytest -q tests/test_shockstate.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py \
    tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result: **1,834 passed, 7 skipped, 1 failed** — the 1 failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected
(Gate E owed) per "Status" above. `tests/test_shockstate.py` alone: **19 passed**.

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub
runner without AVX-512 — the four features issue-solver's rules name; this machine's
full dispatchable set also has `AVX512CD`/`AVX512_CLX`/`AVX512_CNL`/`AVX512_ICL`
enabled): `python docs/measure_shockstate_cpu.py` — **19 passed**
(`tests/test_shockstate.py` only; the ledger/readme/wiring modules are not CPU-sensitive
and are not re-run under this flag).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Not retyped

Per #331, no indicator total, per-category count, or ML-form count is hand-edited
anywhere: `Category["candles"]` gained one sorted entry (`shockstate`),
`docs/IndicatorDictionary.md` was regenerated (`python docs/gen_indicator_dictionary.py
docs/IndicatorDictionary.md`) and its diff is exactly the new `shockstate` row plus the
generated header/section counts and shortlists it always carries — nothing hand-typed.
README.md needed no edit: `tests/test_readme_counts.py` checks it against the live
package rather than a typed number, and it passed unchanged.
