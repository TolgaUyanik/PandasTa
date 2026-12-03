# RSI Change Score — measured (`rsichg`)

Issue #462 (RSICHG-50). Source: the speaker's own illustrative screener construction, video
`KTXJdkhedaM` on the QuantInsti channel ("How to Build a Stock Screener in Python") — "I will
use change divided by two into the standard deviation." Not a published indicator; the
speaker turns RSI into a momentum score in `[-1, 1]` with a clip and does not state the
standard-deviation window or its `ddof`. This port's own choices (per the issue): drop the
clip (a monotone squash a rank-based check does not need), `N = 50`, `ddof = 1`.

**Status: Gates A, B, D cleared on synthetic data; Gate C is the synthetic floor (real-data
counts confirmed by the Gate E run); Gate E STRUCK (pooled \|ρ\| 0.9638 vs `log_return`) —
port REVERTED. This file is the receipt.**

Reverted: `pandas_ta/momentum/rsichg.py` (one column, `RSICHG_<rsi_length>_<stdev_length>`,
default `RSICHG_14_50`, dimensionless, unbounded), its wiring, `tests/test_rsichg.py` (16
tests) and `docs/measure_rsichg.py` / `docs/measure_rsichg_cpu.py` — removed in the commits
that close this issue (module/test/measure scripts in `e8b8905`, `Category`/`core.py`
accessor/`IndicatorDictionary.md` in `8bf2fe6`). Numbers below were measured on the code before
removal. Environment:
Python 3.11.2, numpy 1.26.4, pandas 2.3.3, Linux. Measured 2026-12-03.

## Formula

```
d_t      = RSI(close, 14)_t - RSI(close, 14)_(t-1)        # this fork's RSI, Wilder smoothing
RSICHG_t = d_t / (2 * STDEV(d, 50, ddof=1)_t)              # STDEV over d_(t-49) .. d_t, current bar included
                                                             # NaN when STDEV is 0
```

## Gate A — correctness (math source, the weakest of the four kinds)

There is no Pine/TA-Lib/library original to diff against — the issue's formula IS the
specification. `docs/measure_rsichg.py`'s `_oracle` is an independent bar-by-bar loop: its
own rebuild of pandas' `ewm(alpha=1/length, min_periods=length, adjust=True)` recurrence
(weighted sum / weight sum, both decayed every bar), its own positive/negative split, its own
one-bar diff, and `statistics.stdev` (`ddof=1`) over a plain Python sliding window — it never
calls the module, `pandas_ta.momentum.rsi`, or `pandas_ta.overlap.rma`.

§A1, three synthetic frames (`walk`: GBM σ=0.02; `trend`: GBM with positive drift; `grid`:
`walk` tick-rounded to 0.01), N=1200:

| frame | fired | NaN masks match | bit-equal | max \|abs\| | max rel |
|---|---|---|---|---|---|
| walk  | 1136/1200 | True | False | 4.718e-15 | 7.651e-13 |
| trend | 1136/1200 | True | False | 7.105e-15 | 9.785e-13 |
| grid  | 1136/1200 | True | False | 5.107e-15 | 1.000e+00 |

Not bit-equal because the oracle's `ewm` recurrence and pandas' own accumulate floating-point
rounding in a different order; the absolute gap is ~1e-14, the scale of one float64 ULP
propagated through two independent EMA recursions. `grid`'s max relative error of 1.0 is the
known cancellation failure mode of a relative-error metric near a zero crossing (this column
crosses zero by construction), not a real divergence — `tests/test_rsichg.py` therefore checks
relative error only where `|oracle value| >= 0.5`, and absolute error everywhere (< 1e-9).

## Gate B — causality

§B1: a blind suffix sweep (15 offsets across the last 300 bars, rescale factor 1.37) on the
real module, and on three source-exec mutants that each read one leg of the formula one bar
ahead:

| | caught of 15 (walk / trend / grid) |
|---|---|
| real module | 0 / 0 / 0 |
| `d`-lead mutant (`d.diff(1)` read one bar ahead) | 15 (live, walk) |
| `stdev`-lead mutant (`stdev` read one bar ahead) | 15 (live, walk) |
| `output`-lead mutant (final ratio read one bar ahead) | 15 (live, walk) |

`rsi`, `.diff(1)`, and `.rolling(...).std()` are each causal (trailing-only) by construction;
no mutation was needed inside `pandas_ta.momentum.rsi` itself — grepping this fork
(`grep -rl "from pandas_ta.momentum.rsi import rsi\|from \.rsi import rsi" pandas_ta`) finds six
other modules that already call it as a building block (`crsi`, `kalman_rsi`, `qqe`,
`rsi_divergence`, `stochrsi`, `trend/bdi4kewl`), so it is not re-audited here.

## The explicit zero-stdev guard

The issue specifies `RSICHG` is NaN when the standard deviation is 0 (otherwise a non-zero `d`
over a zero `stdev` is `+-inf`). §G1 looked for this naturally: a walk held exactly flat for
260 bars after a 120-bar warm-up (`_stretch_frame`). It does NOT reach `stdev == 0` in 380
bars — the positive and negative Wilder-smoothed legs of `rsi` both decay toward 0 on the flat
stretch, and in exact arithmetic their RATIO (= RSI) would stay perfectly constant, but the two
independent EMA recursions round differently bar to bar and drift apart by ~3e-08, so `d` is
exactly `0.0` on 126 of 260 flat bars but never for 50 consecutive ones.

`tests/test_rsichg.py::test_explicit_zero_stdev_is_nan_not_inf` exercises the guard directly
instead: it monkeypatches the module's `rsi` name (dependency injection — the function the
module calls, not a copy) to return a crafted series whose one-bar diff is a CONSTANT NONZERO
step over a full 50-bar window. A flat *value* plateau (round 1 of this port's self-review)
makes `d_t` itself exactly 0 there too, so `0/0` is already NaN with no guard needed — the test
would have passed with the guard line deleted. A constant nonzero *diff* instead reaches the
guard's actual failure mode: the test computes the UNGUARDED ratio (`d / (2*stdev)`) on the same
bars and asserts it is `+-inf`, then asserts the real module's guarded output is NaN there —
proving the guard is load-bearing, not merely untriggered.

## Gate C — reachability (synthetic + real)

§C1, N=1200 per frame:

| frame | fired | of | distinct | min | max |
|---|---|---|---|---|---|
| walk | 1136 | 1200 | 1136 | -1.4887 | 1.5800 |
| trend | 1136 | 1200 | 1136 | -2.1968 | 1.5144 |
| grid | 1136 | 1200 | 1136 | -1.6611 | 1.6010 |
| **POOLED** | 3408 | 3600 | 3408 | -2.1968 | 1.6010 |

The 64-bar warm-up (1200 - 1136) is exactly `rsi_length + stdev_length` (14 + 50), measured,
not assumed: RSI first fires at bar 14 (0-indexed, `min_periods=14`, bar 0 is `NaN` from
`close.diff(1)` and not an observation), its one-bar diff first fires at bar 15, and the 50-bar
rolling stdev needs 50 consecutive diffs, so its first full window ends at bar 64 — 64 NaN
bars (14 for `rsi`'s `min_periods` + 1 for the outer `diff` + 49 for the rolling tail).

Real data (this Gate E run, 89 BIST frames): `RSICHG_14_50` non-NaN on 393153 of 398849 pooled
bars, non-zero on 376619 — fires.

## Gate D — scale-free

§D1 (power-of-two, bit-identical) and §D2 (tolerance), three frames:

| | x8 | x64 | x10 (max abs / max rel) | x3.7 (max abs / max rel) |
|---|---|---|---|---|
| walk | bit-eq | bit-eq | 1.110e-14 / 1.577e-11 | 1.182e-14 / 6.308e-11 |
| trend | bit-eq | bit-eq | 1.799e-14 / 2.937e-12 | 1.976e-14 / 1.178e-12 |
| grid | bit-eq | bit-eq | 8.916e-15 / 4.000e+00 | 9.825e-15 / 2.500e+00 |

NaN masks match exactly in all 6 tolerance cells. `grid`'s inflated "max rel" (4.0 / 2.5) is
the same near-zero cancellation as Gate A's `grid` row, not a real scale dependence — the
worst ABSOLUTE error across all 6 cells is 1.976e-14. `rsichg` is scale-free by construction:
`rsi` is a ratio of two Wilder-smoothed legs that both scale by the same factor under a price
rescale (and are bit-identical under an exact power-of-two rescale), so a price-scale factor
cancels algebraically in the RSI itself, and `rsichg` divides one RSI quantity (`d`) by another
(`stdev`), so it cancels again.

§D3: `0 < fires < n` and more than one distinct value hold on all three frames (fired
1136/1200, 1136 distinct values, each > 1).

## Degenerate frames

- An all-flat close (no bar-to-bar change, ever): RSI is `0/0` = NaN on every bar past the
  first diff, so `rsichg` is **NaN on all 1200 bars**.
- A one-way ramp (`_rising`, constant positive step, `close.diff(1)` never negative or zero):
  re-measured directly against the pre-revert module logic (same `rsi`/`.diff`/`.rolling.std`
  calls `rsichg` used) because `x/x` does not apply here — `rsi = scalar * pos_avg /
  (pos_avg + neg_avg.abs())` is multiply-then-divide, not a literal `x/x`, and double rounding
  keeps it a hair off `100.0` on most bars. Measured: RSI is bit-exact `100.0` on 873 of the
  1136 fired bars and within ~1e-14 of it on the rest (last value `100.0`); `d` is therefore
  nonzero at the ULP scale almost everywhere past warm-up, the 50-bar rolling stdev never hits
  exactly `0.0` (checked on every non-NaN bar), and the zero-stdev guard never fires after
  bar 64 — so `rsichg` fires on all 1136/1200 non-warm-up bars. Same mechanism as the
  walk-then-flat frame above, at ~1e-14 drift instead of ~3e-08.

## Gate E — Attribution

Measured 2026-12-03 by the launcher's harness (`gate_e_overlap.py run --module
pandas_ta.momentum.rsichg --name rsichg`), 89 BIST frames, 687 comparators
(329 `compute_all` + 358 `ml_features` manifest), 398849 pooled bars, n = 393153 overlapping
non-NaN bars. Run dir:
`gatee/is462-rsichg-4b15deca`.

| column | max \|ρ\| (pooled) | against | n | per-frame max median \|ρ\| | against (per-frame) | verdict |
|---|---|---|---|---|---|---|
| `RSICHG_14_50` | 0.9638 | `log_return` (compute_all) | 393153 | 0.9666 | `log_return` | **STRUCK** |

Band applied (`r3-perframe-0.90`, CLAUDE.md): STRUCK if pooled \|ρ\| ≥ 0.90 or a top-5
comparator's per-frame median ≥ 0.90. Both hold here (0.9638 pooled, 0.9666 per-frame median,
100% of 89 frames ≥ 0.90) — `RSICHG_14_50` restates `log_return` (plain one-bar log return),
not a distinct feature. No waiver exists for this column (`ALLOWED_WAIVERS` only covers `pfe`
#23 and `kalman_trend`'s `KFT_VEL` #22).

**Outcome: ported column revoked.** The only shipped column (`RSICHG_14_50`) is STRUCK and the
port ships no other column, so there is nothing left to ship. Per the issue's Done when ("measured
and reverted... closes this exactly as well as a ship") and CLAUDE.md's Gate E row, the module,
its wiring and its tests are removed in this commit; this file is kept as the receipt.

## Gate F — Suites

Before the revert, `tests/test_rsichg.py` alone: 16 passed (including the Gate B mutant test
and the Gate D scale test). Re-run under numpy's reduced CPU dispatch (`python
docs/measure_rsichg_cpu.py`, which sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2
FMA3` before numpy is imported — confirmed still enabled on this machine before the override:
`AVX512F`, `AVX512_SKX`, `AVX2`, `FMA3` all present; after the override, none of the four are
in the still-enabled list): 16 passed. Both the test module and the CPU wrapper are removed
with the port.

After the revert (module, wiring and tests removed, Gate E ledger row recorded, this file kept
as the receipt), the wiring/regression modules the task rules name:

```
python -m pytest -q tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result: 1979 passed, 7 skipped, 0 failed — no `tests/test_rsichg.py` to list, since the revert
removed it.

Whole suites: run by issue-solver in clean worktrees (see the PR body).
