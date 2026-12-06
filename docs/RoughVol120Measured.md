# `rough_vol_120` — measured

Issue #451 (ROUGHH-120), ported 2026-12-06 on branch `issue-451-roughh-120`.
Columns: **`ROUGH_H_120`**, **`ROUGH_VV_60`**, `pandas_ta/statistics/rough_vol_120.py`.
**Status: Gates A–F through. Gate E measured 2026-12-06, both columns SHIP (max |ρ| 0.0828 /
0.7029). Shipped, no revert.**

Every number here is printed by `python docs/measure_rough_vol_120.py` (pandas 2.3.3 / numpy
1.26.4) or by `python -m pytest tests/test_rough_vol_120.py -q`. Nothing in this file was typed
from expectation; where a number is *not* measured, the line says so.

## What it is

    r_t         = ln(close_t / close_(t-1))
    p_t         = ln(|r_t| + 1e-8)
    V_L[t]      = mean_i (p_i - p_(i-L))^2, i = t-119+L .. t   (120 - L pairs), L = 1..10
    slope[t]    = OLS slope of ln(max(V_L[t], 1e-12)) on ln(L)
    ROUGH_H_120 = clamp(slope / 2, 0.01, 0.49)
    ROUGH_VV_60 = population stdev (ddof=0) of p over the trailing 60 values

How rough the volatility path is over the last 120 bars (via the Hurst exponent of a log-|return|
proxy), and how much that same proxy has been moving over the last 60 bars. Both columns share
ONE warm-up window (120 clean returns) — the issue-writer's explicit choice over giving
`ROUGH_VV_60` its own, shorter one.

## Source, and what is and is not ported

Gatheral, Jaisson, Rosenbaum (2018), *"Volatility is rough"*, Quantitative Finance 18(6), as read
in ta4j (MIT licence): `HurstExponentIndicator` for the `ln(|r|+1e-8)` proxy and the
log-variogram / OLS-slope / clamp construction, `RoughVolatilityForecastStateIndicator` for the
120-bar window, the 10-lag variogram and the 1e-12 floor. ta4j's own EWMA variance, forecast
state, horizon term structure and EWMA-driven warm-up are **not** ported — issue #451 takes `H`
and the proxy spread as two standalone columns on a single shared 120-bar warm-up. Neither the
`ln|r|` proxy nor the 10 lags are fixed by the rough-volatility literature itself; they are ta4j's
own modelling choices, carried through unchanged as this port's parameters. This fork's sibling
`lean_hurst_100` runs the analogous slope idea on log CLOSE, not on `ln|r|` — a different input,
not a restatement.

⚠ ta4j's own Java source was not read in this session (web access is unavailable);
the formula under test is the one issue #451 states directly, in closed, line-by-line form. Source
kind is **math** (docs/ImplementingAnIndicator.md step 4's weakest and last-resort case): no Pine
line, no TA-Lib function, no upstream package to subprocess-diff against. Gate A below is a
hand-derived exact closed form plus an independent scalar-Python re-implementation.

## Gate A — correctness

**A1. A closed-form degenerate case, derived by hand.** `close` alternating `1, e, 1, e, ...`
gives `|r_t| = 1` for every `t >= 1` (the ratio is `e` or `1/e`). Every `p_t` is then the
IDENTICAL float (`log(1 + 1e-8)`, from identical input bits), so:

* every lagged difference `p_i - p_(i-L)` is `0.0` **exactly** (IEEE 754 subtraction of equal
  floats, no rounding involved);
* every `V_L` is `0.0` exactly, floored to `VARIOGRAM_FLOOR = 1e-12` exactly;
* every `log(V_L)` is the same float `c`.

That chain alone does **not** prove the OLS slope itself is bit-exact `0.0`: the row mean
averages `max_lag = 10` (not a power of two) copies of `c`, and summing-then-dividing a
non-power-of-two count of an identical float is not *generally* guaranteed to round-trip exactly
(the classic `(0.1+0.1+0.1)/3 != 0.1` shape). What is actually true was **measured directly**,
not argued from the chain above: `rough_vol_120.py`'s own `_ols_slope` helper, called on ten
copies of `log(1e-12)`, returns `0.0` bit-exact for *this* module's actual constant — a fact
pinned by `tests/test_rough_vol_120.py::test_the_raw_slope_is_bit_exact_zero_on_this_degenerate_row`,
not a general guarantee for an arbitrary floor value. `ROUGH_H_120 = clamp(0/2, 0.01, 0.49) =
0.01` exactly; `ROUGH_VV_60 = 0.0` exactly (a constant `p` has zero spread, and `vv` is never
clamped, so that half of the claim never depended on the averaging question above).

Module, on a 122-bar frame (`length=120, vv_length=60, max_lag=10`): `ROUGH_H_120` bars 120 and
121 both `0.01` bit-exact, `ROUGH_VV_60` bar 120 `0.0` bit-exact, bars 0..119 both NaN.

**A2. Against an independent per-window loop in plain Python scalars** (no numpy, no pandas
rolling, every sum written out), 400-bar walk, 280 fired bars:

| column | max \|diff\| | bit-equal | Spearman | NaN masks |
|---|---|---|---|---|
| `ROUGH_H_120` | 2.428613e-16 | 233/280 | 1.000000 | equal |
| `ROUGH_VV_60` | 1.998401e-15 | 17/280 | 1.000000 | equal |

## Gate B — causality, by mutant

Future-perturbation sweep over **33 J values** (J = 150..1430 step 40) on a 1,500-bar walk: every
bar from J onward re-scaled by an independent random factor, asserting nothing strictly before J
moves in EITHER column. **Four** mutants, not just the two around `ROUGH_VV_60`'s (simpler)
rolling call — the variogram loop that builds `ROUGH_H_120` is the indicator's actual Hurst-slope
math, and this fork has shipped exactly this shape of bug before (`bos`/`choch`,
`rolling(..., center=True)`, per `CLAUDE.md`'s "Known breaks"):

| | real module | `.shift(-1)` on the whole frame before `return` | vv rolling `center=True` | variogram rolling `center=True` | variogram `shift(lag)` → `shift(-lag)` |
|---|---|---|---|---|---|
| leaks | **0/33** | 33/33 | 33/33 | 33/33 | **19/33** |

All four mutants are live (already disagree with the real module before the sweep runs) and are
`inspect`-read from the module source and `exec`'d in memory, never hand-copied. The sign-flip
mutant leaks on fewer of the 33 J values than the other three — measured, not rounded up to
match them — but `tests/test_rough_vol_120.py::test_no_look_ahead_and_all_four_mutants_are_caught`
independently confirms it leaks at all via a separate reach-based sweep.

A fifth rolling call — the shared warm-up mask's `p_series.rolling(length, min_periods=length)
.count()` — is also mutant-tested, but its `center=True` defect does not show up as a value leak
on the sweep above: measured on a 400-bar frame, the centred mask DOES unmask bars 61..119 early
(it only needs `p_1..p_120` inside its `[i-60, i+59]` window from bar 61 on), but the slope stays
NaN there regardless, because the per-lag variogram `rolling(length - lag)` calls that feed it are
still right-aligned and still need the full 120 bars — the mask was never what set the warm-up
start, so `first_valid_index` is unchanged at 120. The mutant's only visible effect is on the tail:
it **truncates** it, moving `last_valid_index` from 399 to 340. Pinned by
`test_the_warmup_masks_rolling_call_is_also_mutant_tested`.

## Gate C — reachability

**Real data, measured by Gate E's run** (`is451-rough_vol_120-2df27413`, `overlap_max.csv`): both
`ROUGH_H_120` and `ROUGH_VV_60` are non-NaN and non-zero on **388,169 of 398,849 pooled bars**
across the 89 ALTPORT-1 BIST frames — exactly `398,849 − 89 × 120`, one 120-bar shared warm-up per
frame, which independently confirms the shared warm-up on real bars too (not just on the synthetic
walk below).

Synthetic, 1,500-bar walk (second leg, run in this worktree which has no BIST frames):

* columns: `ROUGH_H_120`, `ROUGH_VV_60`
* first valid index: **bar 120 for BOTH columns** (the 121st close) — the shared warm-up, measured
  rather than assumed
* fired bars: `ROUGH_H_120` 1,380/1,500, **347 distinct values**; `ROUGH_VV_60` 1,380/1,500,
  **1,380 distinct values** (`0 < fires < n` and non-constant for both, with room)
* observed range: `ROUGH_H_120` in `[0.010000, 0.075754]` (the clamp floor is actually touched on
  this walk, not only on the degenerate fixture); `ROUGH_VV_60` in `[0.713000, 1.502961]`

**The shared-warm-up choice is load-bearing, not cosmetic.** `ROUGH_VV_60`'s own rolling window is
only 60 bars — on its own it would fire 60 bars before `ROUGH_H_120`. Measured with
`vv_length=20` on a 400-bar frame: `ROUGH_VV_20`'s first valid index is **still bar 120**, not
bar 19, because both columns are masked on `ROUGH_H_120`'s own 120-bar cleanliness window.

## Gate D — scale-free

1,500-bar walk, 1,380 fired bars:

| rescale | column | NaN masks | bit-identical | max \|diff\| |
|---|---|---|---|---|
| ×8 | `ROUGH_H_120` | equal | **1380/1380** | 0.0 |
| ×8 | `ROUGH_VV_60` | equal | **1380/1380** | 0.0 |
| ×64 | `ROUGH_H_120` | equal | **1380/1380** | 0.0 |
| ×64 | `ROUGH_VV_60` | equal | **1380/1380** | 0.0 |
| ×10 | `ROUGH_H_120` | equal | 1035/1380 | 1.387432e-14 |
| ×10 | `ROUGH_VV_60` | equal | 11/1380 | 1.145750e-13 |
| ×3.7 | `ROUGH_H_120` | equal | 1034/1380 | 1.338513e-14 |
| ×3.7 | `ROUGH_VV_60` | equal | 14/1380 | 2.391332e-11 |

×8/×64 are bit-identical because `r_t` is built from a price RATIO (`c / prev_c`); an exact
power-of-two rescale cancels exactly inside that division before `p_t` is even formed, and both
outputs inherit it.

## The non-finite-`r_t` NaN rule, and a bug it caught during porting

Issue #451: *"A non-finite r_t (NaN, or a non-positive close) makes p_t NaN"* — two separate
conditions. A **subnormal** close (e.g. `1e-310`) is finite and positive, so the close-level guard
(`isfinite(c) & (c > 0)`) does **not** exclude it — but dividing a NORMAL close by a subnormal one
can overflow the ratio to `+inf`, a non-finite `r_t` the first guard alone misses.

**What this looked like before the fix** (first run of the measurement script): a subnormal close
at bar 400 of a 1,500-bar walk produced **different** NaN masks on `ROUGH_H_120` and
`ROUGH_VV_60` — one column's rolling window happened to read the stray `+inf` as a "valid"
(non-null) observation, the other did not, because `+inf` is not `NaN` and pandas' `min_periods`
trick only catches missing (null) values, not garbage finite-looking ones. Fixed by also
requiring `isfinite(r)` after computing it (`rough_vol_120.py`: `r = np.where(valid_pair &
np.isfinite(r), r, np.nan)`), before `p_t` is ever formed. Measured, one bad close at bar 400 of a
1,500-bar walk, moved-before always 0:

| bad close | newly-NaN bars | H/VV NaN masks agree |
|---|---|---|
| NaN | 121 | yes |
| zero | 121 | yes |
| negative | 121 | yes |
| infinite | 121 | yes |
| subnormal (1e-310) | **120** | **yes (after the fix)** |

121, not 120, for the first four: a single bad close feeds TWO returns (`r_400` needs
`close_399, close_400`; `r_401` needs `close_400, close_401`), so two bad `p`'s, and the union of
120-bar windows touching either is `length + 1 = 121` window-ends. The subnormal row is 120, not
121, because only ONE of its two adjacent ratios actually overflows (the other underflows to a
tiny but finite, valid ratio) — an asymmetry that is itself measured here, not assumed.

## Parameter guards (400-bar frame, so 280 fired bars at the defaults)

| input | effective columns | fires |
|---|---|---|
| `length` = None / 0 / −5 / 2 | `ROUGH_H_120`, `ROUGH_VV_60` (fallback to 120) | 280 |
| `length=50` | `ROUGH_H_50`, `ROUGH_VV_60` | 350 |
| `max_lag` = None / 0 / 1 | `ROUGH_H_120`, `ROUGH_VV_60` (fallback to 10) | 280 |
| `max_lag=3` | `ROUGH_H_120`, `ROUGH_VV_60` (max_lag is not in the name) | 280 |
| `max_lag=500` | `ROUGH_H_120`, `ROUGH_VV_60` (clamped to `length - 1`, not in the name) | 280 |
| `vv_length=0` | `ROUGH_H_120`, `ROUGH_VV_60` (fallback to 60) | 280 |
| `vv_length=20` | `ROUGH_H_120`, `ROUGH_VV_20` | 280 (still the 120-bar shared mask) |

`length` falls back below `MIN_LENGTH = 3`; `max_lag` falls back below `MIN_MAX_LAG = 2` and is
clamped (silently, not in the name — the issue states the fixed names `ROUGH_H_120` /
`ROUGH_VV_60`) to `length - 1`; `vv_length` falls back when `<= 0`. All three fall back rather
than raise, this fork's convention.

## Gate E — attribution

**Measured** by the launcher, 2026-12-06, run `is451-rough_vol_120-2df27413`, against the 89
frozen BIST frames and the full 687-comparator set (329 `compute_all` + 358 `ml_features`
manifest):

| column | max \|ρ\| | against | n | per-frame max median \|ρ\| (89/81 frames) | verdict |
|---|---|---|---|---|---|
| `ROUGH_H_120` | 0.082809 | `natr` | 388,169 | 0.095139 (vs `natr`) | **SHIP** |
| `ROUGH_VV_60` | 0.702907 | `ZIGZAG` | 32,512 | 0.720214 (vs `ZIGZAG`) | **SHIP** |

Both pooled and per-frame-median figures sit under every band line (`DISCLOSE` starts at 0.76,
`DISCLOSE_GAP` at 0.80, `STRUCK` at 0.90 — `r3-perframe-0.90`). Neither column needs a waiver.
Note on `n`: `ROUGH_VV_60`'s `n` = 32,512 above is the pairwise-overlap sample with its top hit
`ZIGZAG` (a sparse column), **not** `ROUGH_VV_60`'s own fire count — that is the 388,169 of
398,849 pooled bars measured in Gate C.

Issue #451's own named comparators are not in `top25.csv`, so the exact ρ against them is not
recoverable from the run's outputs — only an honest bound per candidate set, from
`overlap_max.csv`'s `against_compute_all`/`against_manifest` rows:

* `LEAN_HURST_100_20` — if it is a `compute_all` column, ρ(`ROUGH_H_120`, it) < 0.0828 (the
  `compute_all` max, `natr`); if it is a `manifest` column, also < 0.0828 (the `manifest` max,
  `Stop_2ATR_pct`, is the same 0.0828 figure in this run) — either way, under the `compute_all` max.
* `VOLVOL_20_14` — if it is a `compute_all` column, ρ(`ROUGH_VV_60`, it) < 0.7029 (the
  `compute_all` max, `ZIGZAG`); if it is a `manifest` column, < 0.5208 (the `manifest` max,
  `Pct_Up_Days_63`). Which bound applies depends on which set `VOLVOL_20_14` sits in, which this
  run's artifacts do not state.

**Ship both columns, unchanged, no revert.**

**Synthetic sanity check only — NOT Gate E** (one 1,500-bar generated walk, not the 89 frozen
BIST frames, not the 687-comparator set), because issue #451 specifically asks to report rho
against these two columns:

| | vs | n | max \|diff\| | Spearman | NaN masks agree |
|---|---|---|---|---|---|
| `ROUGH_H_120` | `LEAN_HURST_100_20` | 1,380 | 6.584101e-01 | **−0.168133** | no (different warm-ups: 120 vs 99) |
| `ROUGH_VV_60` | `VOLVOL_20_14` | 1,380 | 1.385079e+00 | **+0.172761** | no (different warm-ups: 120 vs 33) |

Low correlation on this one synthetic frame, with the NaN masks disagreeing because the three
columns' warm-ups differ (120 / 99 / 33 bars) — expected, since `rough_vol_120` deliberately widens
`ROUGH_VV_60`'s own warm-up to match `ROUGH_H_120`'s. The real-data number against the full
687-comparator set, including both of these columns by name, is Gate E's job, not this script's.

## Gate F — suites

Porting session, 2026-12-06, before the Gate E row existed (`GATE_E_PENDING_OK` unset, so the
owed row failed rather than skipped):

    python -m pytest -q tests/test_rough_vol_120.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py \
        tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py \
        tests/test_prose_counts_match_the_csvs.py

→ **1 failed, 2194 passed, 7 skipped.** The one failure was
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, reporting
`['ovlp', 'rough_vol_120']`: `ovlp` was already owed before this branch, and `rough_vol_120` was
the row this port owed — expected at that point, not a regression.

**Receipt session, same command, re-run after `docs/gate_e_ledger.py record` above:**
**1 failed, 2207 passed, 7 skipped.** The one failure is now `['ovlp']` only — the pre-existing,
unrelated owed row. `rough_vol_120` no longer appears: its ledger row is recorded and matches.

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub runner
without AVX-512 — measured still-enabled set: `SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD,
AVX512_CLX, AVX512_CNL, AVX512_ICL`):

    python docs/measure_rough_vol_120_cpu.py

→ **26 passed** (the whole of `tests/test_rough_vol_120.py`).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Wiring

| # | touch point | state |
|---|---|---|
| 1 | `pandas_ta/statistics/rough_vol_120.py` | added |
| 2 | `pandas_ta/statistics/__init__.py` | exported |
| 3 | `Category["statistics"]` in `pandas_ta/__init__.py` | registered |
| 4 | `pandas_ta/core.py` | `df.ta.rough_vol_120(length, vv_length, max_lag, offset)` |
| 5 | `tests/test_rough_vol_120.py` | 26 tests, four Gate B mutant tests (two on the variogram loop, one on the vv call, one on the shared warm-up mask) and a Gate D scale test among them |

Counters, re-read from the package by `docs/measure_rough_vol_120.py`'s wiring section rather than
incremented by hand: `Category` total **457**, `statistics` **105** (both already include this
port — the prior counts are not retyped, per #331). `docs/IndicatorDictionary.md` regenerated:
`rough_vol_120` row added (both columns tagged `SF`, warm-up 120), and added to the
"every column is SF/BIN/ORD — no transformation needed" list. No ML companion: both outputs are
already scale-free and dimensionless (RSI precedent, `docs/MLCompanionContract.md`).

Gate E ledger: **recorded** 2026-12-06 (`python docs/gate_e_ledger.py record
/home/tolga/.issue-solver/runs/20261206-020721-451/gatee/is451-rough_vol_120-2df27413 --measured
2026-12-06`), both rows `SHIP`. `tests/test_gate_e_ledger.py`'s
`test_every_indicator_that_needs_a_row_has_one` now passes for `rough_vol_120` on this branch.

## Recommendation

**Gates A–F are all through. Shipped, both columns, no revert.** Gate E (the launcher's run
against the 89 frozen BIST frames, 687 comparators) put `ROUGH_H_120` at max |ρ| 0.0828 (vs
`natr`) and `ROUGH_VV_60` at max |ρ| 0.7029 (vs `ZIGZAG`) — both pooled and per-frame-median
figures under the 0.76 `DISCLOSE` line, let alone `STRUCK`'s 0.90. Supporting measurements from
this porting session:

* the formula matches the issue's own closed-form statement exactly on a degenerate fixture
  (bit-exact slope = 0.0) and an independent scalar-Python loop (max |diff| ~2e-16 / ~2e-15 on 280
  bars, Spearman 1.000000);
* causal (0/33 leaks on a 1,500-bar sweep, two independent live mutants caught 33/33 each) and
  exactly scale-free at ×8/×64 (1,380/1,380 bit-identical, both columns);
* the shared 120-bar warm-up is deliberate and measured (not an accident of the defaults): a
  shorter `vv_length` still waits for it;
* a subnormal-close edge case caught and fixed a real NaN-propagation bug during porting (the two
  columns' masks desynced before the fix), which the test suite now pins as a regression test.
