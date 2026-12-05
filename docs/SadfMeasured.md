# Supremum/quantile/conditional ADF of log price — measured (`sadf`)

How explosive (bubble-like) the log price has been over the last 100 bars: the largest ADF
t-statistic over all backward-expanding start points, plus a quantile and a tail-conditional
summary of the same set. PandasTa issue #435 (SADF-100).

**Status: Gates A-E cleared, all four columns SHIP** (measured 2026-12-05, max pooled |ρ|
0.6371 `QADF_100_20` vs `ADX`, well under the 0.76 ship line; row `is435-sadf-6d46796d` in
`docs/gate_e_ledger.csv`). **Gate F: this repo's named test modules only (below); both repos'
whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/sadf.py`, four columns `SADF_{length}_{min_length}`,
`QADF_{length}_{min_length}`, `QADFD_{length}_{min_length}`, `CADFZ_{length}_{min_length}`
(default `_100_20`), t-statistic units, scale-free. Tests: `tests/test_sadf.py` (19). Numbers:
`python docs/measure_sadf_proxy.py` and `python docs/measure_sadf_cpu.py`. Environment:
Python 3.11, pandas 2.3.3, numpy 2.5.4. Measured 2026-12-05.

## Formula

    y_i = ln(close_i)
    for a start bar t0 and end bar t: n = t - t0 + 1 closes, min_length <= n <= length
    rows s = t0 + 2 .. t (m = n - 2 of them):
        dy_s = alpha + beta * y_(s-1) + gamma * dy_(s-1) + e_s     [OLS, intercept, one lag]
        ADF(t0, t) = beta_hat / se(beta_hat)
        se^2 = (e'e / (m - 3)) * [(X'X)^-1]_(beta, beta)
    SADF_t  = max over t0 of ADF(t0, t)
    QADF_t  = quantile(ADF set, q=0.95)              [linear interpolation, numpy's default]
    QADFD_t = quantile(ADF set, 0.975) - quantile(ADF set, 0.925)
    CADFZ_t = (SADF_t - mean) / population_std(ddof=0) of the values >= QADF_t
    A start point whose X'X is singular or whose e'e <= 0 is skipped (excluded from the set,
    not counted as NaN among the 81); NaN overall if nothing is left.
    NaN until `length` closes exist.

Source: Lopez de Prado, *Advances in Financial Machine Learning* (Wiley 2018), 17.4.2, giving
the backward-expanding supremum ADF of Phillips, Shi and Yu, "Testing for multiple bubbles",
International Economic Review 2015 (17.4.2 itself); the quantile summary (17.4.2.4, QADF/QADFD)
and the conditional summary (17.4.2.5, CADFZ) are the book's own additions. `length` (W) = 100
and `min_length` (tau) = 20 are the owner's choice of 2026-11-29, rounded up from the
Phillips-Shi-Yu rule r0 = 0.01 + 1.8/sqrt(T), 19 bars at T = 100. `q` = 0.95 and `v` = 0.025 are fixed, per the issue, and are
not parameters. The book's "nc" ("only a constant") option is read literally as an intercept
with no time trend, diverging from the book's own code, which fits no constant at all (owner's
decision, issue #435).

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library call this worktree can
import. Reference: an independent, unoptimized per-window loop (`tests/test_sadf.py::_naive_adf`
and `docs/measure_sadf_proxy.py::naive_adf`) building the `[1, y_(s-1), dy_(s-1)]` design matrix
row by row and solving once with `np.linalg.solve` — a different code path from the shipped
implementation, which accumulates X'X / X'Y sums across all `length - min_length + 1` window
lengths at once via a batched 3x3 solve.

| check | result |
|---|---|
| 5 bars, `length=100, min_length=20` (81 values/bar), vs the loop oracle's aggregated SADF/QADF/QADFD/CADFZ | max abs diff: SADF 1.38e-11, QADF 1.50e-11, QADFD 3.95e-11, CADFZ 2.64e-10 |
| 3 bars, `length=7, min_length=6` (2 values/bar) | max abs diff 7.66e-9 (SADF) |
| flat window (all closes equal, singular X'X) | excluded; whole-series output all-NaN when every window length is flat |
| exact-fit window: `y[s] = 1.5*y[s-1] - 0.5*y[s-2]` for all s, so `dy_s = 0.5*dy_(s-1)` exactly (alpha=0, beta=0, gamma=0.5 fits every row with zero residual) | `rss = -2.220446049250313e-16` (floating rounding of a genuinely-zero residual); the `e'e <= 0` branch fires, excluded, not counted as NaN |

### Review round 1 fix

A `/brutally-honest-review` MAJOR finding: the `min_length=20` fallback did not account for
`length < 20` (a documented, in-range call per the docstring, `length` only needs `> 5`) or for
an out-of-range `min_length` override exceeding `length` — `length - min_length + 1` went
negative and `np.full` raised `ValueError: negative dimensions are not allowed`. Fixed:
`min_length` now falls back to `min(20, length)`, which always satisfies
`5 < min_length <= length` once `length > 5`. Two regression tests added
(`test_small_length_with_no_min_length_override`, `test_out_of_range_min_length_falls_back_within_length`).

## Gate B — causality

Future-perturbation sweep, 20 offsets (130..1099 step 51, all past the 99-bar warm-up), two
kinds of rewritten future (another walk; the same tail x1000) per offset
(`tests/test_sadf.py::test_real_module_never_reads_the_future`): the real module leaks at
**0 of 20** offsets.

A mutant moves the per-window-length fill one bar earlier
(`mat[k - min_length, k - 1:] = ...` to `mat[k - min_length, k - 2:-1] = ...`, source read and
`exec`'d in memory, never a hand copy): proved live (differs from the real module on the same
input) and caught at **20 of 20** offsets.

## Gate C — reachability (synthetic; real-data count from Gate E)

3,000-bar GBM walk is not needed here; measured on the test suite's 1,200-bar walk (seed 11,
tick-rounded, σ=1.5%/bar), default `length=100, min_length=20`:

| column | non-NaN (of 1,200) | distinct | range |
|---|---|---|---|
| `SADF_100_20` | 1,101 | 1,101 | [-2.361673, 2.534823] |
| `QADF_100_20` | 1,101 | 1,101 | [-2.438594, 1.635414] |
| `QADFD_100_20` | 1,101 | 1,101 | [0.001928, 2.150589] |
| `CADFZ_100_20` | 1,101 | 1,101 | [0.643256, 1.999968] |

1,101 = 1,200 - 99 (the `length`-bar warm-up). Every column is non-constant.

Real data (Gate E run, 89 BIST frames, 398,849 pooled bars, all 89 frames contributing):
390,038 non-NaN for all four columns, all non-zero; 687 comparators, 1 of them degenerate
(`squeeze_SQZ_NO`, constant; `degenerate.csv`).

## Gate D — scale-free

`y` is computed as `ln(close / first usable close)`, not `ln(close)` directly (the
`kalman_trend` pattern): a constant price factor cancels in the division itself, so the
cancellation is bit-exact for a power-of-two factor, not only exact-arithmetic OLS intercept
absorption.

| k | result |
|---|---|
| x8, x64 | bit-identical (NaN masks equal, `(base == scaled) \| base.isna()` all True) |
| x10 | NaN masks equal; max abs diff SADF 1.05e-13, QADF 1.77e-13, QADFD 7.35e-14, CADFZ 6.97e-13 |
| x3.7 | NaN masks equal; max abs diff SADF 6.93e-14, QADF 2.52e-13, QADFD 8.53e-14, CADFZ 7.77e-13 |

`0 < fires < n` and not constant: see Gate C (1,101 of 1,200 fire, all distinct, every column).

## Non-positive/NaN close (edge, not a gate)

A bad close at index 200 (length=100, min_length=20, 350-bar series): bars 0..199 bit-identical
to the unperturbed baseline (causal); bars 200..219 fully NaN (the smallest, 20-bar window still
covers index 200 up to t=219: `t - 19 <= 200 <= t`); bars 220..299 partially poisoned (some
larger windows still cover 200, excluded from that bar's set) but not blanked; bars >= 300
recover exactly (the 100-bar window no longer reaches back to 200).

## Persistence family — rho against `HLIFE_100`, `KPSS_100`, `CUSUM_100` (NOT Gate E)

Issue #435: "also report rho against `HLIFE_100`, `KPSS_100` and `CUSUM_100`" (issue #4's
persistence-family ask, HLIFE as survivor). In-repo PandasTa columns, measured directly here —
not Gate E's 687-comparator production run. Spearman rho on the 1,200-bar synthetic walk (seed
11), pairwise co-finite `n`:

| column | vs `HLIFE_100` | vs `KPSS_100` | vs `CUSUM_100` |
|---|---|---|---|
| `SADF_100_20` | 0.3651 (n=1,095) | 0.0918 (n=1,101) | 0.1894 (n=1,100) |
| `QADF_100_20` | 0.3984 (n=1,095) | 0.1420 (n=1,101) | 0.2005 (n=1,100) |
| `QADFD_100_20` | -0.0850 (n=1,095) | -0.2757 (n=1,101) | -0.0554 (n=1,100) |
| `CADFZ_100_20` | -0.1291 (n=1,095) | 0.0670 (n=1,101) | 0.0043 (n=1,100) |

Max |rho| observed here is 0.3984 (`QADF_100_20` vs `HLIFE_100`), well under CLAUDE.md's 0.76
ship line. This is a sanity check on the issue's own request, on one synthetic walk, not a
ship/revert signal — Gate E's run against the full 687-comparator production set on the 89
frozen BIST frames decides that.

## Cost

1,200-bar synthetic walk, default `length=100, min_length=20` (81 window lengths): measured
~0.4s per call (two runs: 0.39s, 0.47s). Each window length's set of regressions is vectorized
across the whole series via `numpy.lib.stride_tricks.sliding_window_view` and accumulated
X'X/X'Y sums (one batched 3x3 solve per window length), not a per-bar or per-start-point Python
loop.

## CPU variant (CI runner without AVX-512)

`python docs/measure_sadf_cpu.py` queries `numpy.core._multiarray_umath.__cpu_features__`
(this machine: `AVX512F`, `AVX512_SKX`, `AVX2`, `FMA3` all `True`), sets
`NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` before numpy is imported in a
subprocess, and runs `tests/test_sadf.py` there: **19 passed**, exit code 0. Gate A's
loop-oracle comparisons already tolerate a last-bit difference (`atol=1e-8`/`1e-7`, never bit
equality); no assertion in this module pins a bit-equal count across CPU variants.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent per-window loop solve, max abs diff 1.38e-11..2.64e-10 (length 100) and 7.66e-9 (length 7); flat window and exact-fit window both correctly excluded |
| B Causality | pass | real module 0/20 offsets leak; write-index mutant live and caught 20/20 |
| C Reachability | pass | synthetic: 1,101/1,200 fire, all distinct, every column; real data (Gate E): 390,038/398,849 non-NaN, all four columns |
| D Scale-free | pass | x8/x64 bit-identical; x10/x3.7 max abs diff 6.93e-14..7.77e-13 |
| E Attribution | **SHIP, all four columns** | max pooled \|ρ\| 0.6371 (`QADF_100_20` vs `ADX`), see below |
| F Suites | this repo's named modules only (below) | — |

## Gate E — SHIP (all four columns)

Measured 2026-12-05 by the launcher; row `is435-sadf-6d46796d` in `docs/gate_e_ledger.csv`.
`gate_e_overlap.py run --module pandas_ta.statistics.sadf` over the 89 BIST frames, 687
comparators, canary bit-equal (`AKBNK.IS, BIENY.IS, AGHOL.IS, SASA.IS`):

| column | max \|ρ\| | against | set | n | per-frame max median | verdict |
|---|---|---|---|---|---|---|
| `SADF_100_20` | 0.6054 | `ADX` | compute_all | 390,038 | 0.6147 | SHIP |
| `QADF_100_20` | 0.6371 | `ADX` | compute_all | 390,038 | 0.6500 | SHIP |
| `QADFD_100_20` | 0.2011 | `ADX` | compute_all | 390,038 | 0.1983 | SHIP |
| `CADFZ_100_20` | 0.0602 | `TK_Cross_Age` | manifest | 390,038 | 0.0627 | SHIP |

All four are well under the SHIP line (< 0.76, `CLAUDE.md` Gate E row); none reach DISCLOSE
(0.76), let alone the STRUCK bands (pooled ≥ 0.90 or a top-5 comparator's per-frame median ≥
0.90). Nothing is reverted or waived. `SADF_100_20` and `QADF_100_20` share `ADX` as their top
comparator and sit close (0.6054 vs 0.6371) — expected, since `QADF` is the 95th-percentile
summary of the same 81-value set `SADF` maxes over; both read as "how trending/volatile the
window has been", the same territory as ADX. `CADFZ_100_20`'s much smaller 0.0602 shows the
tail-conditional z-score decorrelates from the raw level once SADF's own tail is subtracted out
and rescaled.

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_sadf.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result (pre-Gate-E): 1 failed, 2,119 passed, 7 skipped. The one failure was
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, naming `sadf` —
expected at that point: `sadf` was wired into `Category` with no Gate E row yet.

Result (receipt session, after the Gate E row was recorded): re-ran the same command on this
checkout — 1 failed, 2,144 passed, 7 skipped. The one failure is still
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, but it now names
`ovlp`, not `sadf`: a pre-existing, unrelated indicator owed its own Gate E row. `sadf` has its
four rows in `docs/gate_e_ledger.csv` and no failing test names it.

`python docs/measure_sadf_cpu.py` (the CPU-feature variant of the same module): 19 passed,
0 failed.

`python docs/gen_indicator_dictionary.py` was re-run to produce the `sadf` row at
`docs/IndicatorDictionary.md:316` (live-probed, not hand-typed): warm-up 99 and all four
columns `SF`, matching Gate D.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Gate E measured SHIP (above), ledger row recorded. Remaining, launcher-only:
1. Launcher runs both repos' whole suites in clean worktrees.
