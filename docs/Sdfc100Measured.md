# Chow-type Dickey-Fuller sup test for a switch to an explosive path — measured (`sdfc_100`)

The strongest evidence, inside the last 100 bars, that the log price switched from a random walk
to an explosive path at some bar: the largest Chow-type Dickey-Fuller t-statistic over the trimmed
set of break points. PandasTa issue #437 (SDFC-100).

**Status: Gates A-E cleared (SHIP), wired, tested. Gate F: this repo's named test modules only
(below); both repos' whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/sdfc_100.py`, one column `SDFC_{length}_{int(round(trim*100))}` (default
`SDFC_100_15`), t-statistic units, scale-free. Tests: `tests/test_sdfc_100.py` (19). Numbers:
`python docs/measure_sdfc_100_scratch.py` and `python docs/measure_sdfc_100_cpu.py`.
Environment: Python 3.11, pandas 2.3.3, numpy 2.5.4. Measured 2026-12-05.

## Formula

    x_i = ln(close_i) - ln(close_1),                 i = 1..length (anchored at the window's own first close)
    dx_i = x_i - x_(i-1),                             i = 2..length
    for k in ceil(trim * length) .. floor((1 - trim) * length):
        z_i(k) = x_(i-1) if i >= k else 0             [D_i(k) = 1 if i >= k else 0]
        delta_hat_k = sum(z(k) * dx) / sum(z(k)**2)
        se(delta_hat_k)**2 = (sum((dx - delta_hat_k * z(k))**2) / (length - 2)) / sum(z(k)**2)
        DFC_k = delta_hat_k / se(delta_hat_k)
    SDFC = max over k of DFC_k (signed, not |DFC_k|)
    A k whose sum(z^2) is 0 or whose residual sum is not strictly positive is skipped (excluded
    from the set, not counted as NaN among the 71); NaN overall if nothing is left.
    NaN until `length` closes exist.

Source: Lopez de Prado, *Advances in Financial Machine Learning* (Wiley 2018), 17.4.1: a
Chow-type Dickey-Fuller test for a random walk up to an unknown break followed by an explosive
path, scored by the sup of the break-point t-statistics. `length` (W) = 100 and `trim` = 0.15 are
the owner's choice of 2026-11-29 (the book gives no window and no trimming value). The book prints
the alternative as delta > 1; the explosive alternative used here is delta > 0, and SDFC is kept
signed (not the max of |DFC_k|) so a negative sup reads as "no explosive evidence", not evidence
of contraction. The book's regression has no intercept, so the level origin matters:
`x_i = ln(close_i) - ln(close_1)`, anchored at each window's OWN first close (issue-writer's
choice, made so the column is scale-free).

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library call this worktree can
import. Reference: an independent, unoptimized per-break-point loop
(`tests/test_sdfc_100.py::_naive_dfc` and `docs/measure_sdfc_100_scratch.py::naive_dfc`) building
`z` and `dx` directly and summing once — a different code path from the shipped implementation
(`_sdfc_core`), which reads `sum(z^2)` and `sum(z*dx)` off cumulative suffix sums built once per
window.

| check | result |
|---|---|
| 3 bars, `length=100, trim=0.15` (71 break points/bar), vs the loop oracle's signed max | max abs diff 4.44e-16 |
| flat window (all closes equal, sum(z^2) = 0 for every k) | excluded; whole-series output all-NaN |
| sum(z^2) = 0 at one break point WITHOUT a globally flat window (length=20, k=10: active range 8..18 pinned to 0; pre-break bars 0..7 wiggle; the window's very last close, position 19, moves — it is a dx endpoint, never itself a regressor) | `total_dx2` strictly positive (not flat); still excluded — `delta_hat = 0/0` is NaN, `NaN * 0 = NaN` poisons the residual-sum shortcut regardless |
| near-exact-fit break point: hand-built `x` row (`_sdfc_core` called directly, bypassing the module's own anchor-at-0 so the regressor can start nonzero), flat run at 1.0 then `x[m+1] = x[m]*1.1` exactly | direct-sum rss = +3.0988e-31 (tiny, not exactly 0); the suffix-sum path `_sdfc_core` uses gives a value that is <= 0 there — the `rss > 0` branch fires, excluded, not counted as NaN |

Round 1 review fix: the first draft of this module's docstring claimed "sum(z^2) = 0" and "zero
residual sum" are the SAME event for this anchored model — true only in one direction (an exact
fit over the whole window forces global flatness, hence sum(z^2) = 0), not the converse. The row
above is the counter-example a Fletcher review named: sum(z^2) = 0 only pins the ACTIVE regressor
range to 0, so a window can satisfy it while moving elsewhere and NOT be flat. The single
`rss > 0` check still excludes it correctly, but through NaN propagation (0/0, then NaN * 0),
not because flatness and zero-residual coincide. The module docstring, the test module's
docstring, and this file are corrected to state only the proven direction and the real
mechanism; `tests/test_sdfc_100.py::test_sum_z2_zero_without_a_globally_flat_window_is_still_excluded`
is the fixture the original claim was missing.

## Gate B — causality

Future-perturbation sweep, 20 offsets (130..1099 step 51, all past the 99-bar warm-up), two kinds
of rewritten future (another walk; the same tail x1000) per offset
(`tests/test_sdfc_100.py::test_real_module_never_reads_the_future`): the real module leaks at
**0 of 20** offsets.

A mutant moves the window's write one bar earlier (`values[length - 1:] = sdfc_core` to
`values[length - 2:-1] = sdfc_core`, source read and `exec`'d in memory, never a hand copy):
proved live (differs from the real module on the same input) and caught at **20 of 20** offsets.

## Gate C — reachability

Measured on the test suite's 1,200-bar walk (seed 11, tick-rounded, σ=1.5%/bar), default
`length=100, trim=0.15`:

| column | non-NaN (of 1,200) | distinct | range |
|---|---|---|---|
| `SDFC_100_15` | 1,101 | 1,101 | [-1.896020, 2.387193] |

1,101 = 1,200 - 99 (the `length`-bar warm-up). Not constant.

Real data (Gate E run, 89 BIST frames, 398,849 pooled bars): 390,038 non-NaN, all 390,038
non-zero, for `SDFC_100_15` (`gatee/is437-sdfc_100-ddcd8df1/overlap_max.csv`); 687 comparators,
1 degenerate (`squeeze_SQZ_NO`, constant).

## Gate D — scale-free

`x` is computed as `ln(win / win[:, 0])` — the ratio taken before the log, not a difference of
two logs — so `(close_i * k) / (close_1 * k)` is the identical float division as
`close_i / close_1` for a power-of-two `k`, making the cancellation bit-exact in floating point,
not only exact-arithmetic OLS regressor invariance.

| k | result |
|---|---|
| x8, x64 | bit-identical (NaN masks equal, `(base == scaled) \| base.isna()` all True) |
| x10 | NaN masks equal; max abs diff 1.82e-14 |
| x3.7 | NaN masks equal; max abs diff 1.91e-14 |

`0 < fires < n` and not constant: see Gate C (1,101 of 1,200 fire, all distinct).

## Non-positive/NaN close (edge, not a gate)

A bad close at index 200 (length=100, trim=0.15, 350-bar series): bars 0..199 bit-identical to
the unperturbed baseline (causal); bars 200..299 fully NaN (the single 100-bar window keeps
covering index 200 through end bar 299: `t - 99 <= 200 <= t`); bars >= 300 recover exactly (the
100-bar window no longer reaches back to 200). Unlike `sadf` (multiple window lengths, so a bad
close only partially poisons a range of bars), `sdfc_100` has one fixed window length, so recovery
is a hard step at `200 + length`, not a gradual one.

## Persistence family — rho against `HLIFE_100`, `KPSS_100`, `CUSUM_100` (NOT Gate E, NOT asked by the issue)

Issue #435 (SADF-100) asked for this comparison; issue #437 does not. Measured anyway, for the
same sanity-check reason, on the 1,200-bar synthetic walk (seed 11), Spearman rho, pairwise
co-finite `n`:

| column | vs `HLIFE_100` | vs `KPSS_100` | vs `CUSUM_100` |
|---|---|---|---|
| `SDFC_100_15` | 0.4807 (n=1,095) | -0.0907 (n=1,101) | 0.1759 (n=1,100) |

Max |rho| observed here is 0.4807, well under CLAUDE.md's 0.76 ship line. This is a sanity check
on one synthetic walk, not a ship/revert signal — Gate E's run against the full 687-comparator
production set on the 89 frozen BIST frames decides that.

## Cost

1,200-bar synthetic walk, default `length=100, trim=0.15` (71 break points): measured 0.0042s per
call. Each break point reads a closed-form single-regressor OLS off two cumulative suffix sums
(`sum(z^2)`, `sum(z*dx)`) built once per window via `numpy.lib.stride_tricks.sliding_window_view`
and `numpy.cumsum`, not a per-bar or per-break-point Python loop.

## CPU variant (CI runner without AVX-512)

`python docs/measure_sdfc_100_cpu.py` queries `numpy.core._multiarray_umath.__cpu_features__`
(this machine: `AVX512F`, `AVX512_SKX`, `AVX2`, `FMA3` all `True`), sets
`NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` before numpy is imported in a
subprocess, and runs `tests/test_sdfc_100.py` there: **19 passed**, exit code 0. Gate A's
loop-oracle comparison already tolerates a last-bit difference (`atol=1e-8`, never bit equality);
no assertion in this module pins a bit-equal count across CPU variants.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent per-break-point loop, max abs diff 4.44e-16 (length 100); flat window and near-exact-fit break point both correctly excluded |
| B Causality | pass | real module 0/20 offsets leak; write-index mutant live and caught 20/20 |
| C Reachability | pass | synthetic: 1,101/1,200 fire, all distinct; real data (Gate E): 390,038/398,849 non-NaN, all non-zero |
| D Scale-free | pass | x8/x64 bit-identical; x10/x3.7 max abs diff 1.82e-14..1.91e-14 |
| E Attribution | **SHIP** | pooled max \|rho\| 0.3883 vs `Dist_to_AVWAP_Low_pct` (n=390,019); per-frame max median \|rho\| 0.3993, same comparator, 89 frames, 0.0% of frames >= 0.90 |
| F Suites | this repo's named modules only (below) | — |

## Gate E

Run by the launcher 2026-12-05 against the 89 frozen BIST frames, 687 comparators
(329 `compute_all` + 358 `ml_features` manifest), outputs under
`gatee/is437-sdfc_100-ddcd8df1/` (canary: AKBNK.IS, BIENY.IS, AGHOL.IS, SASA.IS bit-equal).

| column | max \|rho\| | against | n | per-frame max median \|rho\| | per-frame comparator | % frames >= 0.90 | verdict |
|---|---|---|---|---|---|---|---|
| `SDFC_100_15` | 0.3883 | `Dist_to_AVWAP_Low_pct` | 390,019 | 0.3993 | `Dist_to_AVWAP_Low_pct` | 0.0% | SHIP |

Pooled max against `compute_all` alone: 0.3488 vs `ADX` (n=390,038). 1 degenerate comparator
excluded of 687. Both bands (pooled < 0.76, per-frame median < 0.90) clear by a wide margin:
SHIP, no revert. Ledger row recorded: `python docs/gate_e_ledger.py record
/home/tolga/.issue-solver/runs/20261205-195851-437/gatee/is437-sdfc_100-ddcd8df1 --measured
2026-12-05` -> `docs/gate_e_ledger.csv`.

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_sdfc_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Re-run after the Gate E ledger row was recorded: 1 failed, 2,152 passed, 7 skipped. The one
failure is `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, naming
only `['ovlp']` now — `sdfc_100` has its row; `ovlp` is a pre-existing, unrelated indicator
also owed its own row.

`python docs/measure_sdfc_100_cpu.py` (the CPU-feature variant of the same module): 19 passed,
0 failed.

`python docs/gen_indicator_dictionary.py docs/IndicatorDictionary.md` was re-run to produce the
`sdfc_100` row: warm-up 99 and the one column `SF`, matching Gate D.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

1. Gate E done: SHIP, ledger row recorded. Done.
2. Launcher runs both repos' whole suites in clean worktrees.
