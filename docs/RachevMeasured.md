# Rachev ratio — measured (`rachev`)

The mean of the best `alpha`-fraction of a rolling window's simple returns divided by the
size (absolute value) of the mean of the worst `beta`-fraction, at `length=252`,
`alpha=beta=0.05` (12 observations per tail). Issue #472 (RACHEV-252). Source: Stoyanov,
Rachev and Fabozzi (2005), as cited by Quantpedia's "Avoid Equity Bear Markets with a Market
Timing Strategy - Part 1" (not looked up independently — Crossref was rate-limited when the
issue was written). That post uses `alpha = beta = 0.5` on 200 days and reports a 0.987
correlation between that signal and `RSI(200)`; this port instead ships the issue's own
`alpha = beta = 0.05` on 252 bars to get a real tail ratio.

**Status: Gates A, B, D cleared on this machine. Gate C synthetic only (real-data counts
owed). Gate E: pending, run by issue-solver after this session.** `rachev` is in `Category`,
so any `df.ta.strategy()` sweep in the parent repo picks it up once this merges; per
CLAUDE.md's "Owed, not failed" rule, `ci.yml`/`gate-e-guard.yml` treat the missing ledger row
as owed (not failed) on the way to `dev`.

Shipped: `pandas_ta/statistics/rachev.py`, one column `RACHEV_{length}_{alpha}_{beta}`
(default `RACHEV_252_0.05_0.05`), dimensionless. Tests: `tests/test_rachev.py` (13).
Every number below is printed by `python docs/measure_rachev.py`, except the suite counts in
Gate F and the ledger row, which is recorded once the launcher's Gate E run lands.
Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2. Measured 2026-12-04.

## Reading the formula

```
r_t  = close_t / close_(t-1) - 1                      (simple return, risk-free rate 0)
n_a  = max(1, floor(alpha * length)),  n_b = max(1, floor(beta * length))
RR_t = mean(n_a largest of r_(t-L+1..t)) / abs(mean(n_b smallest of r_(t-L+1..t)))
```

At the defaults, `n_a = n_b = max(1, floor(0.05 * 252)) = 12`. The module sorts the window's
252 returns and averages the top 12 and bottom 12; it is NaN until 253 closes exist, NaN on
any window holding a missing return (a close that is `NaN`, zero, negative, or non-finite —
no return in or out of it is defined), and NaN whenever the window's lower-tail mean is `>=
0` (the ratio's denominator is not a loss, so the ratio has no meaning there — this module
returns `NaN` rather than a sign flip or a near-infinite number from a vanishing
denominator).

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source, no Pine/TA-Lib oracle) | `test_matches_an_independent_sort_based_loop`: a plain Python/numpy `sorted(...)[:n]`/`[-n:]` loop over raw closes, not pandas' `.rolling`, agrees with the module to `rtol=1e-12` on every fired bar of a 400-bar walk. Two hand-built windows pin the tail split and the non-losing-lower-tail NaN rule by hand (`test_hand_built_window`, `test_hand_built_window_with_a_real_loss`). |
| B Causality | pass | `importlib`-read, `exec`'d-in-memory mutant with its final write shifted one bar ahead (`_mutant`); the real module reaches 0 bars back on any of 13 cuts (`range(260, 580, 25)`) across a 600-bar walk, the mutant at least 1. |
| C Reachability | synthetic only | 1,500-bar GBM walk (seed 11, σ=0.02): 1,248 of 1,500 bars fire (first fired bar 252, as required by "needs 253 closes"), 228 distinct values, range [0.844469, 1.321794], 801 of 1,248 fired bars read RR > 1 (heavier right tail). **Real-data counts owed.** |
| D Scale-free | pass | ×8/×64 bit-identical with matching NaN masks (both legs of the return ratio rescale by the same power of two, so the quotient of means is unchanged to the last bit); ×10/×3.7 within 1.78e-15 / 2.44e-15 with matching NaN masks; `test_produces_values_and_is_not_constant` pins `0 < fires < n` and `nunique() > 1`. |
| E Attribution | **pending, run by issue-solver after this session** | `../Backtesting/Backtesting/scripts/analysis/gate_e_overlap.py` against the engine's `compute_all` ∪ `ml_features` manifest (687 comparators) over the 89 frozen BIST frames. Not run here: the harness is private and this session does not have it. |
| F Suites | this repo only | see below |

## Proxy correlation (NOT Gate E) — the issue's three named comparators, plus RSI

Spearman ρ of `RACHEV_252_0.05_0.05` against `IEASYM_260_2.0`, `TS_Q05_60`, `TS_KURT_60` (the
three comparators issue #472 names) and `RSI_14`, on one synthetic 1,500-bar GBM walk (seed
11, σ=0.02):

| comparator | ρ | n |
|---|---|---|
| `IEASYM_260_2.0` | 0.5567 | 1,240 |
| `TS_Q05_60` | 0.1156 | 1,248 |
| `TS_KURT_60` | 0.1632 | 1,248 |
| `RSI_14` | 0.2260 | 1,248 |

This is a single synthetic frame, not the 89-frame real-data Gate E run — the figures above
do not decide ship or revert; the launcher's Gate E run does. None of the three named
comparators reads above 0.56 here, so nothing on this proxy signals a near-duplicate, but a
proxy correlation on one GBM walk is weak evidence either way (see `TsQ0560Measured.md` and
`PfeMeasured.md` for the same caveat on their own proxies).

## Sanity check of the issue's RSI(200) claim

Quantpedia's post reports ρ ≈ 0.987 between its `RR(0.5, 0.5)` signal (200 days) and its
`RSI(200)` signal, which is why the issue picks `alpha = beta = 0.05` instead — to avoid an
RSI twin. On the same synthetic walk, `RACHEV_200_0.5_0.5` (wide tails, matching Quantpedia's
own parameters) against `RSI_200`:

```
rho(RACHEV_200_0.5_0.5, RSI_200) = 0.8250  (n=1300)
```

Lower than Quantpedia's reported 0.987 — expected, since this is one synthetic GBM walk
against their own (unpublished, real-market) backtest, not a replication — but the direction
agrees with their claim (wide tails correlate strongly with a long RSI), which is the
qualitative check this module's shape can support. At the shipped `alpha = beta = 0.05`, the
proxy correlations above (all ≤ 0.23 against `RSI_14`) are far from that, consistent with
the issue's premise that 0.05 reads a real tail statistic rather than an RSI restatement.

## Performance

`n=400,000` bars, best of three runs, `tracemalloc` peak:

```
11,609–11,663 ms, peak 19.2 MB
```

⚠ Wall-clock moves between runs and machines; the PEAK is the more stable claim. The cost is
dominated by `rolling(length).apply(..., raw=True)`, which calls a Python function (a sort
plus two slice means) once per bar rather than using a vectorized/Cython rolling primitive —
unlike `ts_q05_60`/`ts_kurt_60`, which reuse pandas' compiled `rolling.quantile`/`rolling.kurt`.
No published pandas primitive computes a rolling top-k/bottom-k mean, so this is the
straightforward spelling; a bottleneck-only concern (the correctness and causality numbers
above are unaffected), surfaced here rather than optimized away.

## Gate F — commands run and results

```
python -m pytest -q tests/test_rachev.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
2056 passed, 1 failed, 7 skipped. The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected per
this session's rules until the launcher's Gate E run and a later receipt session record
`rachev`'s ledger row — not a defect in this port.

```
python docs/measure_rachev_cpu.py
```
13 passed, with `NPY_DISABLE_CPU_FEATURES = 'AVX512F AVX512_SKX AVX2 FMA3'` confirmed
disabled (dispatchable features still enabled: `SSSE3, SSE41, POPCNT, SSE42, AVX, F16C,
AVX512CD, AVX512_CLX, AVX512_CNL, AVX512_ICL` — none of the four target features).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

1. The launcher runs Gate E (`gate_e_overlap.py`) and records the result.
2. A receipt session records the ledger row (`python docs/gate_e_ledger.py record <run dir>
   --measured YYYY-MM-DD`) and fills in the real max |ρ|, its comparator and its sample size
   above, replacing the "pending" status.
3. On SHIP/DISCLOSE/DISCLOSE_GAP, regenerate `docs/IndicatorDictionary.md` if the Gate E run
   changed anything observable (it should not) and leave the module as is.
4. On STRUCK with no waiver, delete the module, its wiring, its tests and this file's
   "Shipped" claim, and keep this file as the receipt of a measured revert.
