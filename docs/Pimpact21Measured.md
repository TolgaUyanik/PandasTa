# Kyle & Hasbrouck lambda t-values on bars — measured (`pimpact_21`)

Price impact per unit of signed trading on bars: the rolling t-value of Kyle's lambda (AFML
19.4.1) and of Hasbrouck's lambda (AFML 19.4.3), each fit twice — once with the tick-rule sign,
once with the bar's own open/close sign, since an OHLCV bar carries no trade sign of its own.
PandasTa issue #438 (PIMPACT-21).

**Status: Gates A-E cleared (all four columns SHIP), wired, tested. Gate F: this repo's named
test modules only (below); both repos' whole suites run by the launcher.**

Shipped: `pandas_ta/volume/pimpact_21.py`, four columns `KYLET_TICK_{length}`,
`KYLET_BAR_{length}`, `HASBT_TICK_{length}`, `HASBT_BAR_{length}` (default `length=21`),
t-statistic units, scale-free. Tests: `tests/test_pimpact_21.py` (27). Numbers:
`python docs/measure_pimpact_21_scratch.py` and `python docs/measure_pimpact_21_cpu.py`.
Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-05.

## Formula

    dp_t = close_t - close_(t-1)
    r_t  = ln(close_t) - ln(close_(t-1))
    b_tick_t = sign(close_t - close_(t-1)); b_tick_t = b_tick_(t-1) where that is 0;
               0 before the first non-zero change
    b_bar_t  = sign(close_t - open_t); 0 where close_t == open_t (no carry-forward)
    For each (y, x) pair over the trailing `length` bars, OLS through the origin:
        lambda_hat = sum(x*y) / sum(x^2)
        se^2       = (sum((y - lambda_hat*x)^2) / (length - 1)) / sum(x^2)
        column     = lambda_hat / se
    Kyle:      y = dp, x = b*volume            ->  KYLET_TICK (b=b_tick), KYLET_BAR (b=b_bar)
    Hasbrouck: y = r,  x = b*sqrt(close*volume) -> HASBT_TICK (b=b_tick), HASBT_BAR (b=b_bar)
    NaN until `length + 1` closes exist, when sum(x^2) = 0, or when the residual sum is not
    strictly positive.

Source: Lopez de Prado, *Advances in Financial Machine Learning* (Wiley 2018), 19.4.1 (Kyle)
and 19.4.3 (Hasbrouck); Kyle (1985), Hasbrouck (2009). The book estimates both for trades, with
the trade's own sign; on an OHLCV bar there is no trade sign, so the issue's own 2026-11-29
decision ships both the tick-rule sign and the bar's own direction as separate columns rather
than picking one. `length=21` is the owner's choice (the fork's `amihud` default, issue #10
LIQ). OLS (closed form, no intercept) is the issue-writer's choice; the book estimates
Hasbrouck's lambda with a Gibbs sampler instead.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library call this worktree can
import. Reference: an independent, unoptimized per-window Python loop
(`tests/test_pimpact_21.py::_naive_t_stat`/`_naive_pimpact` and
`docs/measure_pimpact_21_scratch.py::naive_t_stat`/`naive_pimpact`) building `sum(x*y)`,
`sum(x^2)` and the residual sum directly from Python lists — a different code path from the
shipped implementation (`_rolling_t_stat`), which reads three rolling sums off pandas
`.rolling(length).sum()`.

| check | result |
|---|---|
| 3 bars (50, 150, 1100) x 4 columns vs the loop oracle, `length=21` | max abs diff 3.55e-15 |
| 3-bar hand-derived example (close 100→102→101, volume 1000/2000/1500, `length=2`): KYLET_TICK by arithmetic alone (sum(xy)=5500, sum(x^2)=6.25e6, lambda_hat=8.8e-4, rss=0.16, se=1.6e-4) | module returns 5.5 exactly (`rel=1e-9`) |
| flat window (close == open constant, no volume-sign variation, `length=10`) | excluded; whole output all-NaN |
| tick sign carried forward through a zero change (100→101→101→99: diff +,0,−) | bar 2's window keeps the carried `+1`, not `0` — a non-degenerate fit (`sum(x^2) > 0`) |

## Gate B — causality

Future-perturbation sweep over close/open/volume together, 12 cut points (100..375 step 25, all
past the 21-bar warm-up), on a 400-bar synthetic frame
(`tests/test_pimpact_21.py::test_real_module_never_reads_the_future`): the real module leaks at
**0 of 12** cuts, across all 4 columns.

A mutant shifts the whole result DataFrame one bar ahead (`df.name = f"PIMPACT_{length}"` ->
`df = df.shift(-1)` inserted before it; source read and `exec`'d in memory, never a hand copy):
proved live (differs from the real module on the same input) and caught (leaks at >= 1 cut).

## Gate C — reachability (synthetic; real-data count from Gate E)

Measured on a 1,200-bar synthetic walk (seed 3, tick-rounded close, σ=1.5%/bar; open offset from
close by an independent random sign and magnitude; volume ~ U[1000, 10000)), default `length=21`:

| column | non-NaN (of 1,200) | distinct | range |
|---|---|---|---|
| `KYLET_TICK_21` | 1,179 | 1,179 | [2.4983, 8.5131] |
| `KYLET_BAR_21` | 1,179 | 1,179 | [-4.5610, 4.2549] |
| `HASBT_TICK_21` | 1,179 | 1,179 | [3.4329, 9.0090] |
| `HASBT_BAR_21` | 1,179 | 1,179 | [-3.8780, 4.2854] |

1,179 = 1,200 - 21 (the `length`-bar warm-up). Not constant, any of the four.

Real data (89 frozen BIST frames, Gate E's run, `overlap_max.csv`): `KYLET_TICK_21` non-NaN on
391,439 pooled bars, `HASBT_TICK_21` on 396,971 — both non-zero on every one of those bars.
`KYLET_BAR_21` and `HASBT_BAR_21` are non-NaN on 349,612 bars each but non-zero on only 347,856
(1,756 bars where the column value is exactly 0; the harness does not say why — a window where
`sum(x*y) = 0` while `sum(x^2) > 0` is one way that happens, not verified here). 1 degenerate
comparator for each of the four columns: `squeeze_SQZ_NO` (constant on the pooled bars), per
`degenerate.csv`.

## Gate D — scale-free

Measured on the 1,200-bar synthetic walk, price axis (close and open scaled together) and
volume axis (volume scaled alone):

| column | x8 | x64 | x10 | x3.7 |
|---|---|---|---|---|
| `KYLET_TICK_21` | 0.0 (both axes) | 0.0 (both axes) | 5.51e-14 / 7.99e-15 | 4.44e-14 / 6.22e-15 |
| `KYLET_BAR_21` | 0.0 (both axes) | 0.0 (both axes) | 1.93e-14 / 2.67e-15 | 1.78e-14 / 2.67e-15 |
| `HASBT_TICK_21` | 1.07e-14 (both axes) | 0.0 (both axes) | 7.02e-14 / 1.07e-14 | 6.84e-14 / 8.88e-15 |
| `HASBT_BAR_21` | 3.11e-15 (both axes) | 0.0 (both axes) | 2.38e-14 / 2.67e-15 | 2.75e-14 / 1.78e-15 |

(x10/x3.7 cells read "price axis / volume axis".)

The Kyle columns (`x = b * volume`, never through a `sqrt`) are bit-identical at **every**
power-of-two factor on both axes, measured 0.0 — `dp`/`r` scale by exactly `k` under price
scaling (an exact IEEE754 power-of-two multiply), and the OLS ratio algebra cancels that `k`
exactly in the t-value (the same device `sdfc_100` documents for its own ratio-before-log ratio).
The Hasbrouck columns (`x = b * sqrt(close * volume)`) are bit-identical only at a
**perfect-square** power of two: `sqrt(64 * X) = 8 * sqrt(X)` exactly, since `64 = 8^2` splits
its exponent cleanly, but `sqrt(8 * X) = sqrt(8) * sqrt(X)` does not (`sqrt(8)` is irrational,
so 8 = 2^3, an odd power of two, is not a clean IEEE754 exponent shift) — measured max|diff|
1.07e-14 at x8, six orders of magnitude tighter than the 1e-7 tolerance used at x10/x3.7. This is
a genuine, measured property of `sqrt`, not a bug: CLAUDE.md's gate table calls x8/x64
"bit-identical" as a rule of thumb, and `tests/test_pimpact_21.py` pins the Kyle columns to that
literally while pinning the Hasbrouck columns to the tighter-than-tolerance bound their formula
actually supports (`< 1e-12`), documented with the reason rather than asserted blind.

`0 < fires < n` and not constant: see Gate C (1,179 of 1,200 fire, all distinct, all four columns).

## Mechanical sign note (the issue's own observation)

Measured on a 2,000-bar synthetic walk (seed 11), `length=21`:

| column | min | max |
|---|---|---|
| `KYLET_TICK_21` | 2.148992 | — |
| `HASBT_TICK_21` | 2.762834 | — |
| `KYLET_BAR_21` | -2.975632 | 4.306919 |
| `HASBT_BAR_21` | -3.075278 | 4.897479 |

`KYLET_TICK`/`HASBT_TICK` never go negative (n=1,979 each): with the tick sign, `b_t` is built
from the sign of `dp_t` itself (or carried forward from a bar where it was), so every product
`x_t*y_t` in `sum(x*y)` is `>= 0`, which forces `lambda_hat >= 0` and hence the t-value `>= 0`
whenever `se > 0` — see the module source for the full argument. `KYLET_BAR`/`HASBT_BAR` take
both signs (n=1,979 each), since the bar sign is built from `close_t - open_t`, unrelated to
`dp_t`'s own sign. Nothing here tests predictive value: existence, not evidence.

## rho against `AMIHUD_21` (the issue's own flagged comparison; synthetic, NOT Gate E)

The issue asks Gate E to also report rho against `AMIHUD_21` (issue #10 LIQ). As a synthetic
sanity check only — Gate E's own run against the full comparator set on 89 BIST frames decides
ship/revert — on the same 1,200-bar walk, Spearman rho, pairwise co-finite `n`:

| column | vs `AMIHUD_21` |
|---|---|
| `KYLET_TICK_21` | -0.4001 (n=1,179) |
| `KYLET_BAR_21` | -0.0797 (n=1,179) |
| `HASBT_TICK_21` | -0.2605 (n=1,179) |
| `HASBT_BAR_21` | -0.1012 (n=1,179) |

Max |rho| observed here is 0.4001, well under CLAUDE.md's 0.76 ship line. Not a ship/revert
signal on its own.

## Cost

1,200-bar synthetic walk, default `length=21`: measured 0.0048s per call (all four columns).
Each column reads a closed-form single-regressor OLS off three `.rolling(length).sum()` calls —
no per-window Python loop, unlike `sdfc_100`'s per-break-point search (there is only one
"break point" here: none).

## CPU variant (CI runner without AVX-512)

`python docs/measure_pimpact_21_cpu.py` queries `numpy.core._multiarray_umath.__cpu_features__`
(this machine: `AVX512F`, `AVX512_SKX`, `AVX2`, `FMA3` all `True`), sets
`NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` before numpy is imported in a
subprocess, and runs `tests/test_pimpact_21.py` there: **27 passed**, exit code 0. Gate A's
loop-oracle comparison already tolerates a last-bit difference (`atol=1e-8`, never bit
equality); the Hasbrouck x8 scale-free test already asserts a measured tolerance (`< 1e-12`),
not bit equality, so neither is expected to be CPU-fragile.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent per-window loop, max abs diff 3.55e-15 (3 bars x 4 cols); hand-derived 3-bar example exact; flat window and carried-sign edge both correct |
| B Causality | pass | real module 0/12 cuts leak, 4 columns; write-index mutant live and caught |
| C Reachability | pass | synthetic: 1,179/1,200 fire, all distinct, all 4 columns; real (89 BIST frames): non-NaN on 349,612-396,971 pooled bars, non-zero on 100% of those (tick columns) / 99.50% (bar columns) |
| D Scale-free | pass | Kyle columns bit-identical at every power of two; Hasbrouck columns bit-identical at x64, max|diff| 1.07e-14 at x8 (sqrt of a non-perfect-square factor); x10/x3.7 max abs diff <= 7.02e-14 |
| E Attribution | pass — all 4 columns SHIP | max \|rho\| 0.2113-0.3902, all < 0.76; see table below |
| F Suites | this repo's named modules only (below) | — |

## Gate E

Launcher's run, 89 frozen BIST frames, `n_comparators=687` (compute_all 329 + manifest 358),
output `is438-pimpact_21-4fbb865c`, `pandas_ta_src_sha1 6d4ddbe8…`, canary bit-equal on 4 frames
(AKBNK, BIENY, AGHOL, SASA). Recorded into `docs/gate_e_ledger.csv` 2026-12-05.

| column | max \|rho\| | against | n | per-frame median \|rho\| (n frames) | per-frame max median \|rho\| | against (per-frame max) | % frames >= 0.90 | verdict |
|---|---|---|---|---|---|---|---|---|
| `KYLET_TICK_21` | 0.2497 | `HWC_LOWER` (compute_all) | 391,439 | 0.2524 (89) | 0.2530 | `HWC_MID` | 0.0% | SHIP |
| `KYLET_BAR_21` | 0.3902 | `ZIGZAG` (compute_all) | 29,768 | 0.4266 (85) | 0.4266 | `ZIGZAG` | 0.0% | SHIP |
| `HASBT_TICK_21` | 0.2113 | `Ret_21d_pct` (manifest) | 396,971 | 0.2048 (89) | 0.2069 | `PVT_Slope_norm_Pctl` | 0.0% | SHIP |
| `HASBT_BAR_21` | 0.3888 | `ZIGZAG` (compute_all) | 29,768 | 0.4296 (85) | 0.4296 | `ZIGZAG` | 0.0% | SHIP |

All four pooled and per-frame-median \|rho\| sit well under the 0.76 SHIP line (CLAUDE.md's
Gate E row); none reaches the 0.90 STRUCK band on any frame. `n` drops to 29,768 for the two
`_BAR` columns because their top match, `ZIGZAG`, is itself NaN on most bars (it fires only at
swing points) and only 85 of the 89 frames contribute a per-frame median — the other 4 frames
have no co-finite bars against `ZIGZAG` there. None of the four columns' top-25 real-data
matches (`top25.csv`) name `AMIHUD_21`, and this run's output carries only each column's
top-25 strongest comparators, not the full 687-wide pairwise table, so the real-data rho against
`AMIHUD_21` specifically is not measured here — only the synthetic sanity figure in the section
above (max \|rho\| 0.4001, same sign pattern: negative, strongest for the tick-sign columns).
Whether `AMIHUD_21` is even in the 687-wide compute_all/manifest comparator set is unknown from
this session (that manifest lives in the private Backtesting repo, not here); the full pairwise
cell, if wanted, has to come from the launcher's harness output, not from this receipt.

**Verdict: SHIP all four columns.** No revert.

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_pimpact_21.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Re-run after recording the Gate E ledger row and adding the full-window Gate A test: 1 failed,
2,186 passed, 7 skipped. The one
failure is `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, now
naming only `['ovlp']` (pre-existing, unrelated to this port, owed its own row) —
`pimpact_21` no longer appears, confirming its ledger row (`docs/gate_e_ledger.csv`,
`measured 2026-12-05`) is in place.

`python docs/measure_pimpact_21_cpu.py` (the CPU-feature variant of the same module): 27 passed,
0 failed.

`python docs/gen_indicator_dictionary.py docs/IndicatorDictionary.md` was re-run to produce the
`pimpact_21` row: warm-up 21 and the four `SF` columns, matching Gate D.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

1. Launcher ran Gate E — done (see above). All four columns SHIP; ledger row recorded
   2026-12-05.
2. Launcher runs both repos' whole suites in clean worktrees — the only step left.
