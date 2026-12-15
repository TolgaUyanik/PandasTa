# Anderson-Darling normality statistic of log returns — measured (`adnorm_100`)

How far the last 100 daily log returns are from a normal distribution, weighting the whole
empirical CDF, so tails, skew and bimodality all raise it (near 0 = normal-looking). From a
screen of astronomy light-curve feature libraries (2026-11-30). PandasTa issue #489.

**Status: Gates A–D pass. Gate E: SHIP (max|ρ| 0.3481 vs `mcgd`, n
389,949 — below the 0.76 ship line). Gate F: this repo's named test modules only (below);
both repos' whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/adnorm_100.py`, one column `ADNORM_{length}` (default
`ADNORM_100`), `>= 0` up to floating rounding at the clip boundary. Tests:
`tests/test_adnorm_100.py` (19). Numbers: `python docs/measure_adnorm_100.py` and
`python docs/measure_adnorm_100_cpu.py`. Environment: Python 3.11.2, pandas 2.3.3, numpy
1.26.4. Measured 2026-12-05.

## Formula

    r[t]  = LN(close[t] / close[t-1])
    z     = (r - mean(r)) / sd(r)                       over the trailing 100 returns, sd ddof=1
    y     = SORT(z) ascending
    Phi_i = CLIP(NORMAL_CDF(y[i]), 1e-12, 1 - 1e-12)
    S     = SUM_i[ (2i+1)*LN(Phi_i) + (2*(N-i)-1)*LN(1 - Phi_i) ],  i = 0..N-1
    ADNORM = (1 + 4/N - 25/N^2) * (-N - S/N)

Source: Anderson, T. W., & Darling, D. A. (1952), "Asymptotic Theory of Certain 'Goodness of
Fit' Criteria Based on Stochastic Processes", Annals of Mathematical Statistics 23(2): 193-212
(metadata confirmed in Crossref). Read as `AndersonDarling` in feets (MIT,
`ext_anderson_darling.py`, prints the statistic with the same small-sample factor and cites no
source for it) and `anderson_darling` in cesium (BSD-3-Clause, calling a standard statistics
routine); neither library's code was read or copied, per Gate A's instruction to start from the
formula in the issue body. FATS (Nun et al. 2015, arXiv:1506.00010) lists the feature as the
Anderson-Darling test, citing Kim et al. (2008). A later 1954 Anderson-Darling paper was not
confirmed and is not cited, per the issue.

Departures from the issue's wording, all the issue-writer's choice: input is log returns over a
fixed 100-return window; the normal CDF is clipped to `[1e-12, 1 - 1e-12]` before the logs; NaN
for zero spread.

## scipy is a dev-only dependency: no `scipy.special.ndtr` in shipped code

The issue's cost note names `scipy.special.ndtr` for the normal CDF. `setup.py` lists `scipy`
only under `extras_require["dev"]` — `install_requires` is `["pandas", "numpy"]` — and
CLAUDE.md states the same rule for `talib`: a dev-only dependency must never be imported by
shipped code, because the parent repo (the sole consumer) installs this package without the
`dev` extra. `Phi(x) = 0.5*(1 + erf(x/sqrt(2)))`, so `math.erf` (stdlib, libm-backed) replaces
`ndtr`; `np.frompyfunc` applies it elementwise over the whole chunked window matrix in one
dispatch — there is no per-bar or per-window Python loop, only this one elementwise call, the
same shape as using any other numpy ufunc. Measured cost below.

## A genuinely strong Gate A oracle exists despite the "math" source kind

Gate A's four source kinds rank "paper or book" (a hand fixture) as the weakest, because no code
oracle exists to check against. One does here, found by index algebra rather than assumed:
`scipy.stats.anderson(x, dist="norm")` computes the exact same weighted-log-CDF sum internally
(`scipy/stats/_morestats.py`, read via `inspect.getsource`), with one documented difference —
that function's `.statistic` is the RAW `-N - sum(...)`, and it divides the CRITICAL VALUES by
the small-sample factor instead of multiplying the statistic by it:

    critical = around(_Avals_norm / (1.0 + 4.0/N - 25.0/N/N), 3)   # scipy
    A2 = -N - np.sum((2*i - 1.0) / N * (logcdf + logsf[::-1]), axis=0)   # no factor applied here

feets (and this issue) multiply the STATISTIC by the factor instead — an algebraically different
place to apply the same correction. `tests/test_adnorm_100.py::test_matches_scipy_stats_anderson`
therefore compares `adnorm_100` against `scipy.stats.anderson(window, dist="norm").statistic *
(1 + 4/N - 25/N^2)`, found this discrepancy during the port (first draft compared the two
statistics directly and failed by exactly `0.0375 * ref`, i.e. the factor, at `length=100`), and
is the test that caught it. `scipy` is still a dev-only dependency, so that test skips in an
environment without it (`pytest.importorskip`); the Python-loop oracle below is unconditional.

## Gate A — correctness

| check | result |
|---|---|
| vs an independent per-window Python loop (`math.erf`, plain sort, no module code, no scipy), two 600-bar walks | max\|diff\| 1.327e-13, 1.180e-13; NaN masks equal |
| vs `scipy.stats.anderson(window, dist="norm").statistic * small_sample_factor`, lengths 20 and 100, every window of a 500-bar walk | max\|diff\| 1.210e-14 (length 20), 4.424e-14 (length 100) |
| one hand-built 4-point window, standardised and summed in the test independently of the module and the loop | exact to 1e-9 |

`python docs/measure_adnorm_100.py` reproduces the loop and scipy numbers above.

## Gate B — causality

Future-perturbation sweep over 16 offsets (`tests/test_adnorm_100.py::test_real_module_never_reads_the_future`):
0 of 16 leak. A mutant that moves the window-to-bar write index one bar earlier (`lo = N + start`
→ `lo = N - 1 + start`, source read and `exec`'d in memory, never a hand copy) is proved live and
caught at 16 of 16 offsets.

## Gate C — reachability

89 frozen ALTPORT-1 BIST frames, 398,849 pooled bars: 389,949 non-NaN and 389,949 non-zero
(`overlap_max.csv` of run `is489-adnorm_100-9ecb4250`, the same numbers recorded in
`docs/gate_e_ledger.csv`) — 8,900 blanks = 89 frames × the 100-bar warm-up, so the column fires
on every real bar with a full window.

1,500-bar synthetic GBM walk (seed 11, σ=2%/bar), default `length=100`: 1,400 finite (100-bar
warm-up), all 1,400 distinct, range [0.1620, 1.2217] — the distinct-value/range evidence the
real-data counts above don't give on their own.

## Gate D — scale-free

* x8 / x64 (power-of-two price rescale): bit-identical. `ln((c*k)/(p*k))` reduces to the same
  float as `ln(c/p)` because multiplying a double by a power of two is an exact operation (no
  mantissa rounding), so the ratio — and then the log — sees the same bits.
* x10 / x3.7: within tolerance, NaN masks matching. Measured on a 1,500-bar walk: max\|diff\|
  4.430e-14 under both rescales — tighter than the 1e-9 the test asserts, because the log-ratio
  loses very little precision even off a power of two.
* `0 < fires < n` and more than one distinct value: 1,400 of 1,500 bars fire, all 1,400 distinct
  (same run as Gate C).

## Rho against the issue's three named comparators (NOT Gate E)

The issue asks to "also report rho against `TS_KURT_60`, `OSAP_RETSKEW_21` and `TS_MEDSKEW_20`".
These are all in-repo PandasTa columns (not engine features), so this is measured directly here
rather than deferred to the private Gate E harness. Three synthetic 1,500-bar GBM walks
(`python docs/measure_adnorm_100.py`), n=1,400 per pair:

| comparator | window | seed 1 | seed 2 | seed 3 |
|---|---|---|---|---|
| `TS_KURT_60` | 60 returns | 0.0773 | 0.1080 | −0.3846 |
| `OSAP_RETSKEW_21` | 21 returns | −0.1433 | −0.0344 | −0.0979 |
| `TS_MEDSKEW_20` | 20 returns | −0.0916 | −0.0077 | −0.1517 |

Max\|ρ\| observed here is 0.3846 (seed 3, `TS_KURT_60`) — well under CLAUDE.md's 0.76 ship line
— but these three comparators use much shorter windows (20/21/60 vs 100 returns) on pure GBM
synthetic walks, so this is a sanity check on the issue's own request, not Gate E and not a
ship/revert signal: Gate E's real decision is the launcher's run against the full 687-comparator
production set on the 89 frozen BIST frames.

## Gate E — attribution (launcher run, 2026-12-05)

Spearman ρ of `ADNORM_100` against the engine's 687-comparator set (329 `compute_all` ∪ 358
`ml_features` manifest), over the 89 frozen ALTPORT-1 BIST frames. Run dir:
`is489-adnorm_100-9ecb4250`.

| metric | value |
|---|---|
| pooled max\|ρ\| | 0.3481, vs `mcgd` (n=389,949) |
| per-frame max median \|ρ\| | 0.2870, vs `BB_Lower` (89 frames) |
| % of frames with \|ρ\| ≥ 0.90 | 0.0% |
| verdict | **SHIP** (< 0.76 pooled and < 0.90 per-frame median — both bands clear) |

Recorded in `docs/gate_e_ledger.csv` via `python docs/gate_e_ledger.py record <run dir>
--measured 2026-12-05`. Column ships as-is; no revert needed.

## Cost

5,000-bar synthetic walk, default `length=100`, best of 5: 52.9 ms. The `np.frompyfunc(math.erf)`
elementwise CDF is the one step that is not a true C-speed numpy ufunc (no `scipy.special.ndtr`
available to shipped code); it is still fast enough here that this was not a design constraint
worth trading accuracy for.

## CPU variant (CI runner without AVX-512)

`python docs/measure_adnorm_100_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2
FMA3` before numpy is imported, asserts the four features are actually off, and runs
`tests/test_adnorm_100.py` in that process: 19 passed. No test pins bit-equal counts or exact
Spearman values — the x10/x3.7 Gate D check and the Gate A oracle comparisons are tolerance-based
(1e-9), and the x8/x64 check is bit-equality but between runs that both feed the SAME kernels an
input scaled by an exact power of two.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind, with a scipy cross-check despite that classification) | independent Python loop 1.33e-13; `scipy.stats.anderson`*factor 4.42e-14; hand-built 4-point window exact to 1e-9 |
| B Causality | pass | 16/16 offsets clean; write-index mutant caught 16/16 |
| C Reachability | pass | real: 389,949/398,849 non-NaN & non-zero, 89 BIST frames, gap = 89×100-bar warm-up; synthetic: 1,400/1,500 bars fire, range [0.1620, 1.2217] |
| D Scale-free | pass | x8/x64 bit-identical; x10/x3.7 max\|diff\| 4.43e-14; 1,400 distinct values |
| E Attribution | SHIP | max\|ρ\| 0.3481 vs `mcgd` (pooled, n=389,949); per-frame max median \|ρ\| 0.2870 vs `BB_Lower` (89 frames, 0.0% of frames ≥0.90) |
| F Suites | this repo's named modules only (below) | — |

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_adnorm_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

First run (before the Gate E row existed): 1 failed, 2095 passed, 7 skipped, on
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` for a missing
`adnorm_100` row — expected, cleared once this receipt session recorded the row with
`docs/gate_e_ledger.py record` (see Gate E above).

Re-run after recording: 1 failed, 2102 passed, 7 skipped. The remaining failure is the same
test, now for `ovlp` — an unrelated indicator from issue #514 (candles, already on `dev` before
this branch) with no Gate E ledger row of its own; not caused by this port and out of this
session's file scope.

`python docs/measure_adnorm_100_cpu.py` (the CPU-feature variant of the same module): 19 passed,
0 failed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Gate E landed SHIP (above); `ADNORM_100` ships as-is, no revert. Still open, owner-only:

1. Regenerate `docs/indicators/adnorm_100.md` with `docs/gen_indicator_pages.py` (reads the
   parent repo).
2. Both repos' whole suites, run by the launcher in clean worktrees.
