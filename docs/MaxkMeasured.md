# Mean of the k largest one-bar returns, MAX(k) — measured (`maxk`)

PandasTa issue #470. Source: Bali, Cakici and Whitelaw (2011), "Maxing out: Stocks as lotteries and
the cross-section of expected returns", *J. Financial Economics* 99 (journal and year as given in
this fork's `max_return` docstring; a Crossref lookup returned only the 2009 working-paper record,
so no page range is stated here), the MAX(k) variant: the average of the k largest one-bar returns
in a rolling window, so one outlier day no longer sets the value. `k=5` is the issue writer's choice,
from Alpha Architect's "Investor Attention and the Low Volatility Anomaly" (2018-05-24), describing a
Finance Research Letters study (Hsu and Chen, November 2017) that averages the five highest daily
returns in a month as an attention proxy. The multi-day variant was not re-read in the paper for this
port — named from this fork's own `max_return` docstring, which says MAX(k) is not ported. The
window of 21 bars and the simple (not log) return are copied from `max_return` for comparability.
The issue's own words: "Nothing here tests predictive value. Existence, not evidence."

**Status: Gates A–E measured, SHIP.**
`maxk` is wired into `Category["performance"]`.

Shipped: `pandas_ta/performance/maxk.py`, one column `MAXK_{length}_{k}` (default `MAXK_21_5`).
Tests: `tests/test_maxk.py` (20). Numbers: `python docs/measure_maxk.py` and
`python docs/measure_maxk_cpu.py`. Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4.
Measured 2026-12-04.

## Is it already shipped? (checked before porting, 2026-12-04)

`git grep -i -E "maxk|mean of the k largest|MAX\(k\)"` (excluding the untracked `docs/pine/` and
this port's own new files) finds only `max_return`'s own docstring, which already says "The paper's
MAX(k) variant, the mean of the k largest returns, is not ported" — confirming novelty and the
source of the name — and an unrelated `maxKeep` helper in `pandas_ta/trend/dtdb.py` (a
confirmed-swing eviction routine, nothing to do with returns). No prior MAX(k) column exists.

## Gate A — the formula, read literally from the issue body

    r_t      = close_t / close_(t-1) - 1
    MAXK_t   = (1/k) * sum of the k largest values among r_(t-L+1) .. r_t

`length=21` (`L`) and the simple-return convention are `max_return`'s own, copied for comparability
as the issue states; `k=5` is the issue's own stated parameter, shipped as a keyword argument with
that default (the fork's convention for a fixed-suffix port). Implementation: the same `close_t /
close_{t-1} - 1` one-bar-return array `max_return` builds (a price ratio, not `pct_change`, kept
bit-identical under price rescaling for the same reason `max_return`'s docstring gives), then a
rolling length-21 window, sorted descending with `-np.sort(-window)`, averaged over its first `k`
entries. `1 <= k <= length` is validated by raising `ValueError`; `length`'s own invalid-value
handling (falls back to 21) follows the `max_return`/house convention untouched by the issue's
"Validate" instruction, which names only `k`.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass | An independent per-bar Python loop (plain Python, sorts each window, averages the top `k`) matches the shipped column at `(length, k)` in `{(21,5), (21,1), (21,21), (5,3)}` on a 400-bar synthetic walk: NaN masks identical, max\|diff\| between 3.3e-17 and 1.1e-16 (float rounding only) — `python docs/measure_maxk.py`'s `gate_a()`. A hand-computed 5-bar window at `length=3, k=2` (closes 100, 110, 99, 99, 108.9 → returns 0.1, -0.1, 0, 0.1 → sorted-desc top-2 means 0.05, 0.05) is checked by hand in `tests/test_maxk.py::test_hand_computed`. **Test oracle, the issue's own:** `MAXK_21_1` equals `MAXRET_21` exactly (`Series.equals`, not merely close) at `length` 21 and 5, both on the 1,200-bar seed-11 walk (`tests/test_maxk.py::test_k_equals_1_reproduces_max_return_exactly`, confirmed again in `measure_maxk.py`). **`k = length`:** the column equals the plain rolling mean return, `close.pct_change().rolling(length, min_periods=length).mean()`, exactly (`test_k_equals_length_is_the_window_mean_return`). **Validation:** `k` outside `[1, length]` (0, -1, 22, 100 at `length=21`) raises `ValueError` (`test_invalid_k_raises`). |
| B Causality | pass | 31-offset future-perturbation sweep (bars from each offset onward rewritten to an unrelated walk, or the same walk ×1000), same harness as `test_max_return.py`: real module leaks at 0 of 31. Two one-bar look-ahead mutants (`importlib` source read, `exec`'d in memory — the return series read one bar ahead, and the final output shifted one bar early) are each live (differ from the real output) and caught at 31 of 31 (`python docs/measure_maxk.py`'s `causality_sweep()`; `tests/test_maxk.py::test_real_module_never_reads_the_future` / `::test_mutant_is_caught`). There is no recursive stage, so the taint reach is exactly the `length + 1`-close window, matching `max_return`. |
| C Reachability | pass (synthetic) / owed (real) | Synthetic: 1,200-bar seed-11 walk (`tests/test_max_return.py`'s own fixture, reused here): 1,179 of 1,200 bars fire (21-bar warm-up), 482 distinct values, range [0.007416, 0.031721]. First non-NaN bar index measured at exactly 21. Ten independent 900-bar seeds: 879 non-NaN of 900 on every seed, 347–369 distinct values each (`python docs/measure_maxk.py`'s `reachability()`). Real data: owed to the launcher's Gate E run. |
| D Scale-free | pass | Close ×8 and ×64: NaN masks identical, max\|diff\| = 0.0 (bit-identical) over 1,179 co-finite cells. Close ×10 and ×3.7: NaN masks identical, max\|diff\| 1.77e-16 / 1.35e-16 (well inside the house `1e-14` tolerance) — `python docs/measure_maxk.py`'s `scale_tolerance()`; `tests/test_maxk.py::test_price_scale_is_bit_identical` / `::test_price_scale_within_tolerance`. `0 < 1179 < 1200` fires, nunique 482 over 1,179 non-NaN bars (non-constant), per `test_column_is_not_constant`. Each one-bar return is a price ratio minus one (`max_return`'s own scale-free argument): a constant price factor cancels inside the ratio, and sorting/averaging a fixed-size set of such ratios introduces no further price dependence. |
| E Attribution | pass, SHIP | max \|rho\| 0.7070238572241629 vs `natr` (`compute_all`), n=396,980; per-frame max median \|rho\| 0.689676992309236 (also vs `natr`, 89 frames, 0% of frames ≥ 0.90). Below the 0.76 SHIP line. Run `is470-maxk-c54bf5b1`, recorded in `docs/gate_e_ledger.csv`, measured 2026-12-04. |
| F Suites | this repo only (per the porting rules, the launcher runs both whole suites) | See "Suite run" below. Whole suites: run by issue-solver in clean worktrees (see the PR body). |

The issue also asks to "report rho against `MAXRET_21`, `GKVOL_20`, `YZVOL_20` and `RSVOL_20`" —
none of the four is guaranteed to be in the 687-column `compute_all` ∪ `ml_features` set the
launcher's Gate E harness runs against (that set is frozen and this fork keeps adding columns), so
whether the launcher's run reports them on its own is not known at this point in the session.
Measured here as well, as the `hvbal`/Shockvr pattern does, on **synthetic** data only, as a sanity
figure, not a substitute for the real Gate E run:

- 1,200-bar synthetic close walk (seed 11, same frame as the Gate A/C/D runs above), with a
  synthetic OHLC built around it for the three volatility comparators (`high = max(open, close) *
  1.004`, `low = min(open, close) * 0.996`, `open = close` shifted one bar — satisfies each
  comparator's own OHLC-validity constraint by construction), 1,179 bars where `MAXK_21_5` is
  defined (`python docs/measure_maxk.py`'s `named_comparator_rho`, measured 2026-12-04):

  | comparator | n co-defined | Spearman rho |
  |---|---|---|
  | `MAXRET_21` | 1,179 | 0.7998175910205938 |
  | `GKVOL_20` | 1,179 | 0.6696112656653025 |
  | `YZVOL_20` | 1,179 | 0.6705471087639024 |
  | `RSVOL_20` | 1,179 | 0.6450605239506841 |

  `MAXK_21_5` and `MAXRET_21` share the same underlying one-bar-return series and the same 21-bar
  window — `MAXK_21_5` averages the top 5 of exactly the 21 returns `MAXRET_21` takes the max of —
  so the two are expected to move together; 0.80 on this synthetic walk is unsurprising and is not a
  Gate E verdict. The three volatility comparators (`GKVOL_20`, `YZVOL_20`, `RSVOL_20`) are
  range-based estimators over a *different* window length (20, not 21) built from a *synthetic*
  OHLC the issue's real data does not share (the real comparators have their own high/low spreads,
  not a fixed ±0.4% band around this walk) — their ~0.65–0.67 rho here reflects that MAX(k), like any
  volatility proxy, rises with the magnitude of the walk's own moves, not a shared primitive with the
  synthetic OHLC construction. None of these four numbers decides SHIP/DISCLOSE/STRUCK — only the
  real-data Gate E run against the frozen 687-comparator set does; that run is in the Gate E section
  below (SHIP).

## Gate E — the launcher's real-data run

Run `is470-maxk-c54bf5b1`, 89 frozen ALTPORT-1 BIST frames, 687-comparator set (`compute_all` ∪
`ml_features`), measured 2026-12-04:

| metric | value |
|---|---|
| pooled max \|rho\| | 0.7070238572241629, vs `natr` (`compute_all`), n=396,980 |
| per-frame max median \|rho\| | 0.689676992309236, vs `natr`, 89 frames, 0.0% of frames ≥ 0.90 |
| degenerate comparators | 1 |
| non-NaN / non-zero bars | 396,980 / 396,978 |
| verdict | **SHIP** (pooled and per-frame both below the 0.76 SHIP line; `r3-perframe-0.90` schema) |

`MAXK_21_5`'s top-25 real-data comparators (`top25.csv`) top out at `natr` (0.7070) and
`Stop_2ATR_pct` (0.7070, same value — both ATR-family distance/range measures), then
`dist_low_20` (0.6730), `Swing_Range_pct` (0.6694), `BB_BWidth` (0.6581); none of the four
issue-named comparators (`MAXRET_21`, `GKVOL_20`, `YZVOL_20`, `RSVOL_20`) appears in that top-25, so
their real-data rho against `MAXK_21_5` is not in this run's output — only the synthetic sanity
figures in the Gate E row's table above exist for those four.

## Not measured

- The four issue-named comparators (`MAXRET_21`, `GKVOL_20`, `YZVOL_20`, `RSVOL_20`) against
  `MAXK_21_5` on **real** BIST data: not in the launcher's top-25 output, and the full 687-row
  per-comparator CSV was not produced for this run — only the synthetic figures above exist.
- Any correlation involving `MAXK_21_5` on a universe other than the 89 frozen ALTPORT-1 BIST
  frames, or against a comparator set other than the frozen 687.

## Wiring

`maxk` added to `Category["performance"]` (sorted, one line). Accessor `df.ta.maxk(length=None,
k=None, offset=None)` forwards `close` under its own name and `k` under its own name — pinned by
`tests/test_maxk.py::test_accessor_forwards_k_under_its_own_name`, the `supertrend` failure mode a
plain `hasattr` check cannot see (a non-default `k` changes both the column name and the values).
`docs/IndicatorDictionary.md` regenerated with `python docs/gen_indicator_dictionary.py
docs/IndicatorDictionary.md`: diff is additive only (`git diff --numstat docs/IndicatorDictionary.md`
— 2 inserted lines, 0 deletions: the `maxk` row and its "Feed-ready shortlist" entry). No count
anywhere needed a bump (#331): README's headline, `docs/MLCompanionContract.md` and
`tests/test_altport2_ports.py`'s category-completeness check all read the package directly, not a
retyped number — confirmed green in the suite run below.

## Suite run

`python -m pytest -q tests/test_maxk.py tests/test_readme_counts.py tests/test_altport2_ports.py
tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py
tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py` — 2,055 passed, 7 skipped,
0 failed, measured 2026-12-04 (receipt session, after `docs/gate_e_ledger.csv` got its `maxk` row).
Whole suites: run by issue-solver in clean worktrees (see the PR body).

Re-run under `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` via `python
docs/measure_maxk_cpu.py`: 20 passed, measured 2026-12-04 — no CPU-variant finding; dispatchable
features still enabled: `SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX, AVX512_CNL,
AVX512_ICL`.

Gate E: SHIP, run `is470-maxk-c54bf5b1`, recorded in `docs/gate_e_ledger.csv`, measured 2026-12-04.
