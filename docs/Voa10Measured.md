# Varadi volatility of acceleration — measured (`voa_10`)

Issue #670 (VOA-10). Source: David Varadi, CSS Analytics, "A New (Better?) Measure of Risk and
Uncertainty: The Volatility of Acceleration" (2014-11-28) and "Volatility of Acceleration Part Two"
(2014-12-01); the measure is the blog author's own. The post's printed formula has a typo in its
last term, so the prose definition is followed. The Forecast VOA extension is out of scope. The
issue's own words: "Nothing here tests predictive value. Existence, not evidence."

```
r_k   = ln(close_k / close_(k-1));  a_k = |r_k - r_(k-1)|
VOA_t = (1/10) * sum_(k = t-9..t) a_k
```

**Status: ships to `Category` (volatility); Gates A-D cleared here; Gates E and F owed.** One column,
`VOA_10`, >= 0, log-return units, not annualised. `pandas_ta/volatility/voa_10.py`; tests
`tests/test_voa_10.py` (20); numbers: `python docs/measure_voa_10.py` from the repo root.
Environment: Python 3.11.18, pandas 2.3.3, numpy 1.26.4. Synthetic tick-rounded frames only, no
real-data cache here.

## Decisions

1. The return is `ln(close / close.shift(1))` on a price ratio (not `diff(log(close))`), so a
   power-of-two rescale is bit-identical; the difference-of-logs spelling matches on 106 (x8) and
   104 (x64) of 1,489 bars.
2. The mean is pandas' `rolling(length, min_periods=length).mean()`, O(1) per bar as the issue
   states.
3. A close that is NaN, zero, negative or infinite has no return: the 12 windows it reaches
   (`length + 2`) are NaN, 0 earlier bars move.

## Measurements

```
Gate A  weakest kind: blog definition, no reference implementation; the oracle is an
        independent loop written from the issue's formula.
        loop (math.log, math.fsum) vs module, 3 frames x 1,500 bars (ties 166 / 50 / 1,134)
        NaN-mask mismatches 0; 1,489 compared each; max|diff| 3.5e-18 / 6.9e-18 / 1.4e-17; first bar 11
Gate B  closes x1.37 from a cut onward: real module leaks 0 bars; mutant (shift(-1)) leaks 1
Gate C  4 frames x 1,500 bars: fires 1,489 of 1,500, all > 0; median 0.0111-0.0115,
        max 0.0206-0.0267, min 0.0025-0.0041
Gate D  x8 / x64: identical 1,489 of 1,489, max|diff| 0; x10: identical 190, max|diff| 1.8e-16;
        x3.7: identical 231, max|diff| 1.6e-16; NaN masks equal on all four
NaN     bad close at bar 40 of 80 (NaN, 0, -3, inf): NaN on bars 40..51 (12), 0 earlier moved
```

## Overlap (synthetic, NOT Gate E)

`python docs/measure_voa_10.py overlap`: 14 seeded GARCH-t tick-rounded OHLCV frames x 1,500 bars
(0.13%-17.13% tied closes), per-frame Spearman of `VOA_10` against each output column of the other
`Category` indicators at default parameters. 474 tried, 466 compared (808 columns).

| Column | median rho | range | n |
|---|---|---|---|
| `NATR_14` (highest) | 0.7435 | 0.6676..0.8066 | 20,818 |
| `HARPARK_1_5_22_500` | 0.7049 | 0.6346..0.8149 | 14,014 |
| `MEDABSDIFF_20` (asked for by the issue) | 0.6397 | 0.5551..0.7420 | 20,720 |
| `LEAN_TDD_20` | 0.5893 | 0.5332..0.6703 | 20,720 |
| `MAXK_21_5` | 0.5881 | 0.4802..0.7079 | 20,706 |
| `TS_CID_CE_20` (asked for by the issue) | 0.3157 | 0.1205..0.4187 | 20,720 |

Thirteen hand-picked volatility-type indicators at `length=10`, top 3 and the second named one:
`NATR_10` 0.7592 (n 20,846), `ROLL_10` 0.7380 (n 12,968), `MEDABSDIFF_10` 0.7131 (n 20,846),
`TS_CID_CE_10` 0.3419 (n 20,846).

No comparator in this synthetic sweep reached a median |rho| of 0.85. Not compared: `covariance`,
`long_run`, `short_run`, `trend_return`, `tsignals`, `xsignals` (they need inputs beyond OHLCV),
`td_seq`, `tod_profile` (no non-constant column on these frames). `natr` sits close to the 0.76
DISCLOSE line, so Gate E on the real frames decides.

## Owed

- Gate E: not run here (private engine); no row in `docs/gate_e_ledger.csv`, the owner records it.
- Gate F: neither this repo's full suite nor the private repo's has been run for this port.
