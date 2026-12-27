# VSHK — measured (issue #671)

`vshk` (`VSHK_11_63`): half-life-11 EWMA volatility of log returns over its own 63-bar simple mean, minus 1.
Source: Macrosynergy, "FX trades after volatility shocks" (2022-12-10). Module `pandas_ta/volatility/vshk.py`,
tests `tests/test_vshk.py`, reproduce with `python docs/measure_vshk.py`
(Python 3.11.18, pandas 2.3.3, numpy 1.26.4).

Existence, not evidence: nothing here tests predictive value. The post's 1/3 "shock" threshold is a trading rule and
is not part of the column.

## Gate A — correctness

A plain double loop over the issue's formula (`w_k = (1-a)^k`, weighted mean, reliability-weights variance,
`sqrt(252)`, NaN before 22 returns and where the variance is 0, 63-bar simple mean including today), with no `ewm`
and no `rolling`, on 150-bar synthetic closes, seeds 0-4, 66 defined bars each: NaN masks equal on every seed,
max |diff| 2.0e-15 over all five. First defined bar index 84 (85-bar warm-up). A blog post is the weakest Gate A
kind: there is no reference implementation to diff against.

Zero variance is NaN, read as an un-annualised std of at most 1e-12, because float64 leaves a residue near 1e-16 where
the true variance is 0. With closes 0..59 flat the first defined bar is 122 (84 without the floor). On a
constant-growth close, `100 * 1.001**t`, 0 of 400 bars are defined (316 bars of rounding noise without the floor).
Side effect: a real std at or below 1e-12 is also read as 0.

Departures from the post, all the issue-writer's choices and all in the issue body: log returns; pandas'
bias-corrected `ewm(halflife=11).std()`; a simple 63-value mean; 22 returns of warm-up. The return is computed as
`log(close / close.shift(1))` rather than `log(close).diff()` so a power-of-two rescale is exact.

## Gate B — causality

Future-perturbation sweep on a 600-bar fixture (closes rescaled and tilted from each cut onward): the real module
leaks 0 bars; the mutant (`.shift(-1)` before the final name write, `exec`'d from the module's source) leaks 1.

## Gate C — reachability (synthetic only)

600-bar closes with 50-bar volatility regimes, 516 defined bars per seed:

| seed | > +1/3 | < -1/3 | min | max |
|---|---|---|---|---|
| 0 | 54 | 81 | -0.4608 | 2.5486 |
| 1 | 135 | 170 | -0.6290 | 2.3122 |
| 2 | 159 | 132 | -0.5910 | 1.1363 |
| 3 | 95 | 139 | -0.6050 | 2.3338 |
| 4 | 65 | 93 | -0.5338 | 0.6859 |
| 5 | 116 | 162 | -0.5706 | 1.5799 |

Real-data tail counts are not measured; Gate E below gives the non-NaN count.

## Gate D — scale-free

Seed 0, 516 defined bars: x8 and x64 are bit-identical (516 of 516, max |diff| 0, NaN masks equal). x10 and x3.7:
NaN masks equal, max |diff| 9.99e-15 and 8.66e-15 (28 and 37 of 516 bit-equal; the rest differ in the last digits).

## Overlap screen, synthetic (not Gate E)

`python docs/measure_vshk.py overlap`: the 474 other `Category` indicators at default parameters (843 columns) against
`VSHK_11_63` on 14 synthetic tick-rounded OHLCV frames (1,500 bars each, ticks 0.01/0.05/0.1, GARCH and
volatility-regime returns, 922 zero-change closes, first 100 common bars dropped). Spearman rho per frame, median over
frames. 58 columns gave no usable rho on at least one frame.

| column | median | min | max | rows/frame |
|---|---|---|---|---|
| `j_damiani` `J_DAMIANI_13_40` | 0.7647 | 0.6528 | 0.8327 | 1316 |
| `wavepm` `WAVEPM_14_100` | 0.7450 | 0.6030 | 0.8439 | 1288 |
| `rd_std_ratio_20_60` `RD_STD_RATIO_20_60_20_60` | 0.7025 | 0.4826 | 0.7872 | 1316 |
| `natr` `NATR_14` | 0.6878 | 0.4860 | 0.7816 | 1316 |
| `garman_klass` `GKVOL_20` | 0.6474 | 0.4207 | 0.7558 | 1316 |
| `volvol` `VOLVOL_20_14` (asked for by the issue) | 0.5188 | 0.3109 | 0.6308 | 1316 |
| `shockvr` `SHOCKVR_60_30` (asked for by the issue) | 0.4326 | 0.2955 | 0.4971 | 1310 |
| not shipped: std(log return, 30) / its 63-bar mean | 0.9563 | 0.9167 | 0.9769 | 1308 |
| not shipped: std(log return, 20) / its 63-bar mean | 0.9336 | 0.9013 | 0.9435 | 1316 |

Read against the Gate E bands, the highest shipped median, 0.7647, would sit in DISCLOSE (0.76-0.80), under the
STRUCK line at 0.90. That is a synthetic reading, not a verdict: the verdict is Gate E below (SHIP). A later port of
either unshipped form would restate this column.

## Gate E — SHIP

**Measured 2026-12-27 (run `vshk`, row in `docs/gate_e_ledger.csv`).**
`gate_e_overlap.py run --module pandas_ta.volatility.vshk --name vshk`, importing `dev`'s `pandas_ta` tree
(`pandas_ta_src_sha1` `206442d…`), canary bit-equal, 89 BIST daily frames, 403,745 pooled bars, 687
comparators (data stamp `ddf1942…`, the 2026-12-15 cache build):

| column | max \|ρ\| | against (set) | n | per-frame max median | verdict |
|---|---|---|---|---|---|
| `VSHK_11_63` | **0.6849** | `natr_Pctl` (manifest) | 396,269 | 0.6948 (`natr_Pctl`) | **SHIP** |

compute_all's own max is 0.6839 (`natr_percentile`). `VSHK_11_63` is non-NaN and non-zero on 396,269 bars. One
comparator, `squeeze_SQZ_NO`, was constant on those rows and left out of the max.
