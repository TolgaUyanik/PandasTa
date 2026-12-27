# OVLP: bar overlap fraction — measured (`ovlp`)

Issue #514, from the 2026-11-30 screen of MPL-2.0 TradingView library scripts. An
attended port (a human port, not the issue-solver). Nothing here tests predictive value:
existence, not evidence.

**Source:** bnhz11, Pine v6 library "BH_Lib" (file stem `WmzTjacw-BH-Lib`, published
2026-03-26), exported functions `overlapRange` and `overlapPct`,
https://www.tradingview.com/script/WmzTjacw-BH-Lib/, MPL-2.0. The module carries the
source's licence header (its line 1), the author line (its line 2) and the URL. The Pine
source is not committed: a local copy for checking Gate A goes to
`docs/pine/WmzTjacw-BH-Lib.pine`, which `.gitignore` (`docs/pine/*`) keeps out of the repo.

**Status:** Gates A, B and D done by the contributor on synthetic frames. Gate F is not green
locally (see Gate F). Gate E: **SHIP**, measured 2026-12-15 (see Gate E). Gate C on real data
and the private repo's suite are owed to the owner.

| module | category | column | range |
|---|---|---|---|
| `pandas_ta/candles/ovlp.py` | candles | `OVLP_1` | `[0, 1]` or NaN |

Tests: `tests/test_ovlp.py` (21 tests). Numbers: `python docs/measure_ovlp.py`, run from
the repo root, which reuses the test module's frames. Environment: Python 3.11.18,
pandas 2.3.3, numpy 1.26.4, macOS arm64. Measured 2026-12-04.

## Decisions

1. **Scale 0–1, not a percentage.** The source's `overlapPct` multiplies by 100; this
   port does not (issue #514's choice).
2. **A flat bar is NaN, not 0.** The source returns `0.0` when `fullRange() == 0`. Here 0
   means "no shared range", and a bar with no range has no fraction to report (issue
   #514's choice).
3. **A malformed bar with `high < low` is NaN too.** Not in the issue and not in the
   source, which gives -0.0 there when the prior bar has a value: the overlap clips to 0
   (L204) and L212 divides it by the negative range (read from the source, not run in
   Pine). The module's one guard, `bar_range.where(bar_range > 0)`, covers decisions 2
   and 3 together (pinned by `test_gate_a_malformed_bar_is_nan`). Contributor's choice,
   open to the owner.
4. **Column `OVLP_1`, no parameters**, as the issue fixes it. The comparison is always
   with the one prior bar.
5. **No loop.** `high.shift(1)` / `low.shift(1)`, then `np.minimum` / `np.maximum`,
   which propagate NaN, so the first bar is NaN without a separate mask. O(N).

## Gate A — correctness

Line by line against the Pine source (cited in the module docstring):

| source | Pine | module |
|---|---|---|
| L25–26 | `fullRange() => high - low` | `bar_range = high - low` |
| L203–204 | `overlapRange() => math.max(0, math.min(high[1], high) - math.max(low[1], low))` | `overlap = (np.minimum(high, prior_high) - np.maximum(low, prior_low)).clip(lower=0.0)` |
| L210–212 | `overlapPct() => fr = fullRange(); fr != 0 ? overlapRange() / fr * 100 : 0.0` | `overlap / bar_range.where(bar_range > 0)` (decisions 1–3) |

First bar: `high[1]` and `low[1]` are na in Pine. Read from Pine's na semantics, not run
in Pine, the source's value is na there unless the first bar is flat (then 0.0, L212;
decision 2); the module gives NaN.

Hand-built bars, prior bar `(H, L) = (10, 8)` (`python docs/measure_ovlp.py`, section
"Gate A: hand-built bars"; pinned by `test_gate_a_each_case_of_the_definition` and
`test_gate_a_flat_bar_is_nan_not_zero`):

| case | current bar (H, L) | OVLP | first bar |
|---|---|---|---|
| inside bar | (9.5, 8.5) | `1.0` | NaN |
| gap up | (12, 11) | `0.0` | NaN |
| gap down | (7, 6) | `0.0` | NaN |
| engulfing | (13, 6) | `0.2857142857142857` (= 2/7) | NaN |
| partial | (11, 9) | `0.5` (= 1/2) | NaN |
| touching at 10 | (12, 10) | `0.0` | NaN |
| flat | (9, 9) | NaN | NaN |

Independent spelling: a plain Python per-bar loop over floats (`_loop` in the test
module) is **bit-equal to the module, NaN masks included, on all three frames** (1,500
bars each): `tick-rounded`, `walk`, `walk-2` (section "module vs independent per-bar
loop"; `test_gate_a_bit_equal_to_an_independent_loop`).

## Gate B — causality

`_reach` multiplies every bar from a cut onwards by 1.37, at cuts 100, 125, …, and
reports how many bars before the cut moved. Two mutants, each the real module's source
edited and built by `exec` (`test_no_look_ahead_and_the_mutants_are_caught`; section
"Gate B"): the *result-shift* mutant inserts `result = result.shift(-1)` before the final
write; the *prior-bar* mutant turns `high.shift(1)` / `low.shift(1)` into `shift(-1)`, so
the "previous" bar is read from the next one.

| frame | real module reach | result-shift mutant reach | prior-bar mutant reach |
|---|---|---|---|
| tick-rounded | 0 | 1 | 1 |
| walk | 0 | 1 | 1 |
| walk-2 | 0 | 1 | 1 |

## Gate D — scale-free

High and low multiplied by the factor (`test_scale_free`; section "Gate D"):

| frame | fires / n | ×8, ×64 | ×10 max \|rel diff\| | ×3.7 max \|rel diff\| |
|---|---|---|---|---|
| tick-rounded | 1,494 / 1,500 | bit-identical | 0.000e+00 | 4.927e-14 |
| walk | 1,499 / 1,500 | bit-identical | 6.651e-13 | 2.351e-12 |
| walk-2 | 1,499 / 1,500 | bit-identical | 5.288e-12 | 3.579e-12 |

NaN masks are equal at ×10 and ×3.7 on all three frames. The test's bound is the
scaffold's `rtol=1e-9`; a bound of `1e-12` would fail on `walk-2`, whose ×10 difference
is 5.288e-12 (this machine; `python docs/measure_ovlp.py`, section "Gate D"). Max
\|abs diff\| at ×10 / ×3.7 is at most 3.664e-14.
Guess, not measured: the relative error is largest where the overlap is a small
difference of two close prices.

## Ties — for Gate E

Gate E's Spearman ranking has to handle many exact 0s (gaps, no shared range) and exact
1s (inside bars). On the synthetic frames (section "Range and ties";
`test_values_in_unit_interval_and_tie_counts`):

| frame | NaN | valued | exact 0 | exact 1 | distinct values |
|---|---|---|---|---|---|
| tick-rounded (prices on a 0.5 grid) | 6 | 1,494 | 104 (6.96%) | 398 (26.64%) | 49 |
| walk | 1 | 1,499 | 28 (1.87%) | 260 (17.34%) | 1,213 |
| walk-2 | 1 | 1,499 | 34 (2.27%) | 276 (18.41%) | 1,191 |

Every valued bar is in `[0, 1]` on all three frames. The share of both ties is
higher on the tick-rounded frame than on the two unrounded walks; the shares on real BIST
bars are not measured here (owner-only data).

## Nearest neighbours — synthetic, not Gate E

Spearman ρ of `OVLP_1` against the strict inside-bar flag `cdl_inside(asbool=True)` and
`RD_OUTSIDE_BAR`, on the bars where all three have a value (section "Nearest neighbours"):

| frame | bars | ρ vs CDL_INSIDE | ρ vs RD_OUTSIDE_BAR | OVLP==1 | strict inside | OVLP==1, not strict inside | strict inside, OVLP≠1 |
|---|---|---|---|---|---|---|---|
| tick-rounded | 1,494 | 0.4276 | -0.2972 | 398 | 149 | 249 | 0 |
| walk | 1,499 | 0.6575 | -0.2269 | 260 | 260 | 0 | 0 |
| walk-2 | 1,499 | 0.6734 | -0.2310 | 276 | 276 | 0 | 0 |

On the two unrounded walks, `OVLP_1 == 1` and the strict inside bar are the same bars. On
the tick-rounded frame every strict inside bar has `OVLP_1 == 1`, plus 249 bars that are
not strict inside bars, and all 249 have an equal high or an equal low with the prior bar
(same section, "OVLP==1 and not strict inside with equal high or low 249"; Pine's
`isIB()`, L167–171, counts such bars as inside bars; `cdl_inside` does not). These are
synthetic frames only; Gate E on real BIST bars decides redundancy.

## Gate C — reachability

Owner-only on real data. On synthetic frames the column fires on 1,494–1,499 of 1,500
bars and takes 49–1,213 distinct values (above).

## Gate E — attribution

Owner-only. The issue asks for ρ against `RD_OUTSIDE_BAR` and `GAPM_40_20` in addition to
the 687 comparators. Known risk (from the issue): OVLP may overlap with the fork's
inside-bar and outside-bar flags and gap columns; if Gate E strikes the column, it is reverted and this file
stays as the receipt.

**Measured 2026-12-15 (run `ovlp`, ledger row in `docs/gate_e_ledger.csv`): SHIP.**
`gate_e_overlap.py run --module pandas_ta.candles.ovlp --name ovlp`, importing the `pandas_ta`
tree of `dev` at `3c6565f` (`pandas_ta_src_sha1` `fc2c389…`), canary bit-equal:

| column | max \|ρ\| | against (set) | n | per-frame max median | compute_all max | verdict |
|---|---|---|---|---|---|---|
| `OVLP_1` | **0.6123** | `THERMO_pct_Pctl` (manifest) | 396,878 | 0.6152 (same, 89 frames) | 0.2761 vs `HIGHER_HIGH` | **SHIP** |

`RD_OUTSIDE_BAR` and `GAPM_40_20` are not in the run's `top25.csv`, whose 25th entry is
\|ρ\| 0.2011 (`Volume_Pctl`); whether both are among the 687 comparators was not checked.
⚠ **Data:** the daily cache was empty on the machine that ran this, so the 89 frames and
`XU100.IS` were re-downloaded from yfinance on 2026-12-15 and the comparator cache rebuilt
(89 frames ending 2026-12-15, 403,745 pooled bars, data stamp `ddf1942…`). Earlier ledger
rows used the 2026-09-30 build (398,849 bars), so this row's numbers are not bar-for-bar
comparable with theirs. `OVLP_1` is non-NaN on 401,961 of the 403,745 bars and non-zero on
364,514.

## Gate F — suites

This repo, full suite on commit 6dc14c4 (run by the round-1 review,
`docs/reviews/2026-12-04-ovlp-review-r1.md`, `python -m pytest -q` without
`GATE_E_PENDING_OK`): **33 failed, 18057 passed, 128 skipped.** 32 of the failures are the
baseline that a clean `dev` @ 78de823 checkout gives on this arm64 Mac (posted on #514
before any change); this branch touches none of those files. The 33rd is the owed Gate E
row for `ovlp`: a failure on a local run without `GATE_E_PENDING_OK=1` (observed:
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`), and a
"Gate E owed" skip when it is set, as CI does on the way to `dev` (CLAUDE.md, "Owed, not
failed"). CI on `dev` decides this repo's half of Gate F. The private repo's suite is
owner-only.
