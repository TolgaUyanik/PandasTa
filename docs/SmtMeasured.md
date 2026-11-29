# Sub/Super-Martingale explosiveness tests — measured (`smt`)

Lopez de Prado, *Advances in Financial Machine Learning* (Wiley 2018), section 17.4.3:
the largest normalised t-ratio of a trend's curvature/growth coefficient over every
start point of a trailing window, for four trend shapes. Issue #436 (2026-11-29), owner's
parameters `length=100, min_length=20, phi=0.5`. Same family as SADF-100 (filed the same
day, separate issue).

**Status: Gates A–E cleared (all four columns SHIP).** `smt` is in `Category`, so any
`df.ta.strategy()` sweep in the parent repo picks it up.

Shipped: `pandas_ta/statistics/smt.py`, four columns `SMT_POLY1_100_20`,
`SMT_POLY2_100_20`, `SMT_EXP_100_20`, `SMT_POW_100_20`. Tests: `tests/test_smt.py` (14).
Numbers: `python docs/measure_smt_proxy.py`. Environment: Python 3.11.2, pandas 2.3.3,
numpy 1.26.4. Measured 2026-11-29.

## The formula, as implemented

For end bar t and start bar t0, n = t - t0 + 1, 20 <= n <= 100 (81 start points at the
defaults), s = 1..n is the bar's position inside the window:

    Poly1:  close_s = a + g*s + b*s^2            (k=3)
    Poly2:  ln(close_s) = a + g*s + b*s^2         (k=3)
    Exp:    ln(close_s) = c + b*s                 (k=2)
    Power:  ln(close_s) = c + b*ln(s)             (k=2)

    se(b_hat)^2 = (e'e / (n - k)) * [(X'X)^-1]_(b,b)
    stat(t0, t) = |b_hat| / (se(b_hat) * (t - t0)^phi)
    SMT_<SHAPE> = max over t0 of stat(t0, t)

`t - t0 == n - 1` for every window of length n, so `(t - t0)^phi` is the single scalar
`(n - 1)**phi`, not a per-window computation. `s` never depends on price, only on n, so
`(X'X)^-1` is built and inverted once per window length and reused by every bar; a window
then needs one `X'y` (one matmul against the sliding windows of that length) and one
`y'y`, from which `beta` and `e'e` follow by the normal equations — exact, per the issue's
"any exact method is fine", not a rolling-update approximation.

## A numerical pitfall Gate A caught before it shipped

The first build used raw `s = 1..n` in the design matrix. At `n = 30`, comparing against
an independent `numpy.linalg.lstsq` oracle (`tests/test_smt.py`'s Gate A fixture) the two
methods disagreed by ~7 orders of magnitude (1.68e6 vs 1.30e13, a factor of 7.7e6) on
`SMT_POLY1`: `s^2`
reaching into the thousands next to a column of 1s makes the EXPLICIT `(X'X)^-1` this
module needs (one inverse per window length, reused by every bar — the whole point of the
design) too ill-conditioned to trust.

Fix: centre `s` on its window mean for Poly1/Poly2/Exp (`sc = s - (n+1)/2`), which is a
no-op on `b` and `se(b)` — an affine shift of a regressor only reparametrises the
LOWER-order coefficients of a polynomial (or a linear model's intercept), never the
top-degree one, because the fit, the residuals and `(X'X)^-1`'s entry for `b` are
unchanged by an affine reparametrisation. `tests/test_smt.py::test_centering_s_does_not_move_the_top_degree_coefficient`
checks the `b` side directly (via `lstsq`, which is stable on both the raw and centred
basis for the fitted coefficient); the `se` side rests on the textbook fact, not a second
numeric re-derivation on the same ill-conditioned raw basis that caused the problem.
Power keeps raw `s` (via `ln(s)`, already well-scaled: `ln(100) ≈ 4.6`).

## A second pitfall, caught by review before merge

A Fletcher review (round 1) found that the module's public, validated parameter range
(`min_length` down to 3) reaches a second degenerate case the original `e'e <= 0` skip
test did not reliably catch: at `n == k` (reachable for Poly1/Poly2, k=3, with
`min_length == 3`), the fit is an exact interpolation and e'e is analytically 0, but the
floating-point subtraction computing it (`yty - (beta*moments).sum(...)`) can round to a
tiny POSITIVE value instead of exactly 0 or negative, which slips past `sse > 0`. `n - k`
is then 0, `sse / (n - k)` is `+inf`, `se_b` is `inf`, and `stat = |beta| / inf` silently
evaluates to `0.0` — a finite, non-NaN value — instead of the NaN the issue specifies, and
that spurious `0.0` could win the running max. Unreachable at the shipped defaults
(`min_length=20` keeps `n - k >= 17` always), but reachable through the module's own
parameter validation, and untested.

Fix: `_stat_for_n` now masks `n <= k` structurally, before any of that arithmetic runs, so
the skip no longer depends on which way a near-zero float rounds.
`tests/test_smt.py::test_n_equal_k_is_skipped_not_a_spurious_zero` pins it: at
`length=min_length=3`, `SMT_POLY1_3_3`/`SMT_POLY2_3_3` (k=3, n==k) are all-NaN, while
`SMT_EXP_3_3`/`SMT_POW_3_3` (k=2, n=3 > k, a real one-residual fit) produce real values —
proving the fix is the `n <= k` structural case, not an over-broad mask that kills every
small window. The same review round also added a negative-`phi` validation test and an
accessor test with non-default `length`/`min_length`/`phi`/`offset` together (the all-default
accessor test could not have caught a keyword swapped in `core.py`, the `supertrend`
failure mode CLAUDE.md names).

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (book formula; no reference implementation exists to diff against — the weakest of the four source kinds, per `docs/ImplementingAnIndicator.md`) | `test_against_a_hand_fixture_single_window`: at `min_length == length` there is exactly one start point, and the module's output for all four shapes matches an independently written `numpy.linalg.lstsq` oracle to `rtol=1e-9` on a 30-bar random-walk window. `test_against_a_hand_fixture_multi_window`: at `length=30, min_length=20` (11 start points) on a 60-bar walk, the same `lstsq` oracle loops every window length — each with its own `(n-1)**phi` normaliser — and takes the max itself, matching the module at three end bars to `rtol=1e-9`; this is the fixture that exercises the sup over t0 and the per-window normaliser the single-window fixture cannot |
| B Causality | pass | `_reach` (perturb only bars >= cut, by ×1.37) measures **0** bars of look-ahead for the real module and >= 1 for the shift(-1) mutant on the test's 600-bar walk (seed 0, `tests/test_smt.py`), and 0 on the proxy's 1,200-bar walk (seed 11, `docs/measure_smt_proxy.py`) |
| C Reachability | pass | Real data (Gate E's 89 frozen BIST frames, `overlap_max.csv`): all four columns 390,038 non-NaN and 390,038 non-zero (0 exact zeros) of 398,849 pooled bars, i.e. `0 < fires < n` holds for every shipped column (`SMT_POLY1`'s `n` of 390,023 two rows below is the paired sample size against `EFFICIENCY_RATIO`, not its own fire count — its own fire count is 390,038 like the other three). Synthetic sanity check, 1,200-bar GBM walk (seed 11): all four columns finite 1,101 times (first valid bar 99, the 100th close), 1,101 distinct values each, 0 constant. Ranges: `POLY1` [0.4536, 3.5726], `POLY2` [0.4563, 3.8968], `EXP` [0.4765, 6.0591], `POW` [0.5165, 3.2385] — all non-negative, as the issue states. |
| D Scale-free | pass | ×8 / ×64: bit-identical, max \|diff\| `0.000e+00` on all four columns (Poly1 scales its coefficient and SE together; the log specs ratio against an anchor that scales the same way, per `trend_scan`'s device, so the shift lands only on the intercept both ignore). ×10 / ×3.7: max relative diff 6.1e-12 to 7.2e-12, two orders inside the `rtol=1e-9` the test asserts (a factor of 139 at worst). 0 < 1,101 fires < 1,200 bars |
| E Attribution | **pass — all four SHIP** | see below |
| F Suites | this repo only (parent repo is issue-solver's / launcher's) | see below |

## Gate F

Commands run, this session:

```
python -m pytest -q tests/test_smt.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result at the time (before the ledger row existed): 1 failed, 1790 passed, 7
skipped, the one failure being
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` —
expected. Re-run after the ledger row was recorded (commit 31f3d3f): 1816
passed, 7 skipped, 0 failed. Re-run again after review round 2 added the
Gate A multi-window fixture (`test_against_a_hand_fixture_multi_window`):
1817 passed, 7 skipped, 0 failed — `test_gate_e_ledger.py` still passes
(the new test does not touch `pandas_ta/statistics/smt.py`'s bytes, so the
recorded module sha1 is untouched).

```
python docs/measure_smt_cpu.py
```
Runs `tests/test_smt.py` with `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`
(this machine's set; numpy's dispatchable features still enabled after that:
`SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX, AVX512_CNL, AVX512_ICL`).
Result: 14 passed (rerun after review round 2 added the Gate A multi-window fixture).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Gate E — measured 2026-11-29

Run `is436-smt-6f83079c`, `../Backtesting` harness, 89 frozen BIST frames, 687 comparators
(329 `compute_all` ∪ 358 `ml_features` manifest). `pandas_ta_src_sha1 0e7be3e1d`, candidate
module sha1 `6308477bf`. Canary (`AKBNK.IS, BIENY.IS, AGHOL.IS, SASA.IS`): bit-equal.
Environment: `pandas 2.3.3 numpy 1.26.4`.

| column | max \|ρ\| | against | n | per-frame max median \|ρ\| | against (per-frame) | frames ≥ 0.90 | verdict |
|---|---|---|---|---|---|---|---|
| `SMT_POLY1_100_20` | 0.3330 | `EFFICIENCY_RATIO` (compute_all) | 390,023 | 0.3330 | `mad_pct` | 0/89 | SHIP |
| `SMT_POLY2_100_20` | 0.3248 | `mad_pct` (manifest) | 390,038 | 0.3257 | `mad_pct` | 0/89 | SHIP |
| `SMT_EXP_100_20` | 0.6202 | `ADX` (compute_all) | 390,038 | 0.6317 | `ADX` | 0/89 | SHIP |
| `SMT_POW_100_20` | 0.3771 | `ICHI_TK_CROSS_AGE` (compute_all) | 390,038 | 0.3735 | `ICHI_TK_CROSS_AGE` | 0/89 | SHIP |

CLAUDE.md bands (`r3-perframe-0.90`): STRUCK at pooled ≥ 0.90 or a top-5 comparator's
per-frame median ≥ 0.90; DISCLOSE_GAP 0.80–0.90; DISCLOSE 0.76–0.80; SHIP < 0.76. All four
columns land at 0.32–0.62 pooled and per-frame, well under the 0.76 SHIP line — nothing
struck, nothing disclosed, all four ship as built. Ledger row recorded:
`python docs/gate_e_ledger.py record <run dir> --measured 2026-11-29`.

## Proxy correlation (NOT Gate E, superseded by the real run above)

Spearman ρ on one synthetic GBM walk (σ = 0.02, seed 1, 1,200 bars), against a few
already-shipped scale-free statistics columns:

| comparator | `SMT_POLY1` | `SMT_POLY2` | `SMT_EXP` | `SMT_POW` |
|---|---|---|---|---|
| `TSCAN_T_5-10-20-40-60` | 0.0332 | 0.0480 | −0.3747 | −0.2878 |
| `STABILITY_100` | 0.4442 | 0.4602 | 0.1455 | 0.0808 |
| `KPSS_100` | 0.3044 | 0.3121 | 0.1244 | 0.2432 |

This was a sanity check against three comparators already in this package, run before
Gate E was available; the real Gate E run above is the authoritative measurement.

## Whole-suite gate (launcher, round 1)

Clean worktrees, base `b89f26aaf20f` vs HEAD `00c2f43e73e9` (the commit this review
round followed): PandasTa `python -m pytest -q` 17331 passed / 1 failed / 0 errors /
93 skipped at base, 17370 passed / 1 failed / 0 errors / 93 skipped at HEAD (same
pre-existing failure both sides, 39 new tests passing, 0 regressions). Backtesting
`python -m pytest -q tests/` (PYTHONPATH = PandasTa) bit-identical at base and HEAD:
2211 passed / 32 failed / 4 errors / 17 skipped, 0 regressions. Gate F closed for
that round; this round's own whole-suite numbers are the launcher's to measure next.
