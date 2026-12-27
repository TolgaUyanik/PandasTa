# Zero-Crossing Period — measured (`zcperiod`)

Dekalog, Dekalog Blog, "Zero Crossing Frequency/Period Measuring Function" (2014-09-17; functions
`iq_zc_period_indicator_v1` and `_v1_1`) and "Inputs For Zero Crossing Function" (2014-09-19;
function `cycle_extractor`), C++ for Octave. Issue #672 (ZCPERIOD-A7). © Dekalog, no open licence:
the mathematics is restated in `pandas_ta/cycles/zcperiod.py` with attribution and no code is
copied. The source code was not read for this port; the definition is the issue's restatement of it
(Gate A is against that restatement).

**Status: Gates B–D cleared on synthetic frames. Gate A cleared against the issue's restatement
only; comparison with the Dekalog source is owed. Gate E: SHIP on both columns
(2026-12-27, see Gate E).** Nothing here tests predictive value: existence, not evidence.

Shipped: `pandas_ta/cycles/zcperiod.py`, two columns `ZCPERIOD_HALF_A7` and `ZCPERIOD_QTR_A7`
(suffix = alpha in hundredths; a non-default warm-up or period bounds are appended). Tests:
`tests/test_zcperiod.py` (37). Numbers: `python docs/measure_zcperiod.py [--sweep]`
(synthetic frames: 14 tick-rounded OHLCV frames of 1,500 bars, ticks 0.01 / 0.05 / 0.1,
Student-t(4) returns with volatility regimes, 924 zero-change closes).

## What it computes (the issue's definition)

Highpass `c` of the close (`alpha = 0.07`), quadrature `q = c_t - c_(t-1)`; from bar 50 the sign of
each; a crossing is a sign change, found by linear interpolation `t* = (t-1) + y_(t-1)/(y_(t-1) - y_t)`;
one crossing handled per bar (I up, I down, Q up, Q down). HALF = `2 * (t* - previous t* of the same
signal)`, QTR = `4 * (t* - previous t* of either)`; held between crossings; NaN until the first value;
clipped to [2, 100]. The clip, the NaN warm-up and the raw-close input are the issue-writer's choices,
not the source's.

## Gate A — correctness

Independent reference written as an event list (crossings first, periods derived after, forward
filled), not the module's one-pass state machine: NaN masks equal and **max|diff| = 0** on all 28
columns (14 frames × 2), over 11,728 handled crossings.
Sine anchors, `close = 100 + sin(2πt/p)`, value × number of bars over bars 500..999:

| p | HALF | QTR | QTR with no highpass (I = the sine itself) |
|---|---|---|---|
| 10 | 10.0000 × 500 | 8.0000 × 300, 12.0000 × 200 | 8.0000 × 310, 12.0000 × 190 |
| 20 | 20.0000 × 500 | 17.9942 × 300, 22.0058 × 200 | 18.0000 × 265, 22.0000 × 235 |
| 40 | 40.0000 × 500 | 38.0000 × 275, 42.0000 × 225 | 38.0000 × 257, 42.0000 × 243 |

QTR alternates between about p − 2 and p + 2. The one-bar difference leads its signal by
90° − 180°/p instead of 90°, so the two gaps are p/4 − 1/2 and p/4 + 1/2 bars. The last column shows
the highpass is not the cause.

The zero-sign rule at bar 49 is tested on a close held flat for its first 50 bars: the module equals
the reference, and removing the guard on either signal makes it differ.
Four correctness mutants named by the issue are live and differ from the reference: `* 2` dropped,
`* 4` dropped, crossing time = current bar (no interpolation), crossing time = previous bar.

## Gate B — causality

Future-perturbation over 208 offsets: real module 0 leaks. Mutants exec'd in memory are live and
caught at: `input_lookahead` (`close.shift(-1)`) 177 of 208, `write_half` (`half[t-1] = h`) 169,
`write_qtr` 167. Not 208 of 208 because the output is held between crossings (a value written a
bar early differs only when a crossing falls on the next bar).

## Gate C — reachability (14 frames)

| column | first valid bar | valid / total | distinct values per frame | range | at 2 | at 100 |
|---|---|---|---|---|---|---|
| `ZCPERIOD_HALF_A7` | 51..57 | 20,259 / 21,000 | 643..696 | [2, 100] | 3,889 | 12 |
| `ZCPERIOD_QTR_A7` | 51..55 | 20,265 / 21,000 | 735..787 | [2, 52.074] | 1,745 | 0 |

⚠ Measured by this port on these synthetic frames: HALF sits on the floor of 2 bars on 19% of its
valid bars, and the pooled median period is 3.979 bars (HALF) and 6.188 (QTR). Separately, the
source's author reports the function is "a bit more erratic" on real prices than on clean sine waves.

## Gate D — scale-free

x8 and x64: bit-identical. x10: max|diff| 8.19e-12; x3.7: 6.37e-12; NaN masks equal in all four.
Both columns are non-constant (`0 < fires < n`, > 100 distinct values).

## Overlap on synthetic frames (NOT Gate E)

Per-frame Spearman, first 100 bars dropped, against the other 474 `Category` accessors at their
defaults. All ran on the 14 frames; 806 of the 843 returned columns were compared. The other 37 were
too sparse or constant (under 300 shared rows, one value, or under 8 usable frames), including all
of `td_seq`, `tod_profile`, `xsignals` and `zigzag`.
Highest per-frame median |ρ|: HALF 0.1502 (`G191_146_61_2_20_60_2`, n = 19,320), QTR 0.1566
(`NM_PRICE_DENSITY_10`, n = 19,600). Named comparators: `HT_DCPERIOD` HALF 0.0224 / QTR 0.0357
(n = 19,600 each, the issue's requested ρ); `TFZEROCROSS_20` −0.1383 / −0.1456;
`LEAN_MOMERSION_20` 0.1353 / 0.1542; `FIRSTZEROAC_100` −0.0139 / 0.0051. HALF vs QTR: 0.7005
(range 0.6723–0.7531 over the 14 frames). The comparator maxima are under the 0.85
equivalence line of `docs/EquivalentStrategies.md`, so it is not listed there.

## Gate E — SHIP

**Measured 2026-12-27 (run `zcperiod`, row in `docs/gate_e_ledger.csv`).**
`gate_e_overlap.py run --module pandas_ta.cycles.zcperiod --name zcperiod`, importing `dev`'s `pandas_ta` tree
(`pandas_ta_src_sha1` `206442d…`), canary bit-equal, 89 BIST daily frames, 403,745 pooled bars, 687
comparators (data stamp `ddf1942…`, the 2026-12-15 cache build):

| column | max \|ρ\| | against (set) | n | per-frame max median | verdict |
|---|---|---|---|---|---|
| `ZCPERIOD_HALF_A7` | **0.1620** | `MACD_Cross_Age` (manifest) | 398,996 | 0.1601 (`MACD_Cross_Age`) | **SHIP** |
| `ZCPERIOD_QTR_A7` | **0.1070** | `chop` (compute_all) | 398,803 | 0.1052 (`chop`) | **SHIP** |

Real-data clip shares, same 89 frames: HALF sits on the floor of 2 on 77,755 of 398,996 bars (19.5%) and on the
ceiling of 100 on 108; QTR on the floor on 34,115 of 399,025 (8.5%) and on the ceiling on 1. Medians
3.94 and 6.08 bars. One comparator, `squeeze_SQZ_NO`, was constant and left out of the max.

## Left owed

Gate A line by line against the Dekalog source itself; whether alpha = 0.07 suits daily bars.
