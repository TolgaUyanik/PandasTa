# Adaptive Stochastic, Efficiency-Ratio look-back -- measured and reverted (`astoch_er`)

> **Status: REVERTED on Gate E -- STRUCK.** The launcher's Gate E run,
> slug `is441-astoch_er-d9c2c06c`, measured commit `c8fcef4`:
> `ASTOCH_10_2_30_3` max |ρ| **0.9143322056797174** vs `Stoch_K`
> (`compute_all`), n = **396,043**; per-frame max median |ρ|
> **0.9151036122820705** vs `smi_SMI_5_20_5` over **89** frames
> (**76.40449438202246%** of its frames >= 0.90); `Stoch_K`'s own
> per-frame median is **0.9147818230509429** with
> **95.50561797752809%** of frames >= 0.90. Both the pooled and
> per-frame legs of `r3-perframe-0.90` clear the 0.90 line on their own,
> so the verdict is **STRUCK** either way -- this is not a borderline
> case. The module, its
> export, its `Category` entry, its accessor and its tests are gone; the
> two measurement scripts (`docs/measure_astoch_er_proxy.py`,
> `docs/measure_astoch_er_cpu.py`) are gone too since both import the
> deleted module and cannot run -- the same choice the `g191_055` and
> `dickson_ma` measured reverts made. `docs/IndicatorDictionary.md` is
> regenerated (`python docs/gen_indicator_dictionary.py`) and no longer
> lists `astoch_er`. This file and the `docs/gate_e_ledger.csv` row are the
> receipt; issue #441's "Done when" counts a measured revert as a close,
> exactly as well as a ship.

Perry Kaufman, *Trading Systems and Methods* (5th ed., Wiley 2013), ch. 17, "Making
Momentum Calculations Adaptive": a stochastic %K whose look-back is set each bar by
Kaufman's efficiency ratio (the same ER as KAMA), shortening in efficient (trending)
stretches and lengthening in noisy ones. Issue #441 (2026-11-29), owner's parameters
`er_length=10, fast=2, slow=30, smooth=3`. The book gives the fast/slow ends as "the
same as KAMA"; ER = 0 on a flat 10-bar path is the issue writer's choice, not stated
in the book.

Built and measured at `c8fcef4`, now deleted: `pandas_ta/momentum/astoch_er.py`
(module, one column `ASTOCH_10_2_30_3`), `tests/test_astoch_er.py` (14 tests, all
passing at `c8fcef4`), `docs/measure_astoch_er_proxy.py` and
`docs/measure_astoch_er_cpu.py` (the Gates A-D and CPU-variant measurement scripts).
Read any of them with `git show c8fcef4:<path>`. Environment: Python 3.11.2, pandas
2.3.3, numpy 1.26.4. Gates A-D and the port measured 2026-11-30; Gate E and the
revert measured 2026-11-30.

## The formula, as it was implemented

    ER_t = ABS(close_t - close_(t-10)) / SUM(ABS(close.diff(1)), 10)
         = 0  when the denominator is 0           (issue writer's choice; the
                                                     book does not say)
    per_t = int(30 - 28 * ER_t), truncated toward zero
          in [2, 30] in exact arithmetic, by the triangle inequality
          |sum of signed diffs| <= sum of their absolutes
    HH_t  = highest high of the last per_t bars (bar t included)
    LL_t  = lowest low of the last per_t bars (bar t included)
    raw_t = 100 * (close_t - LL_t) / (HH_t - LL_t), NaN when HH_t == LL_t
    ASTOCH_10_2_30_3 = SMA(raw, 3), NaN if any of the 3 bars is NaN
    NaN until 30 bars and 10 close changes both exist

## Gates, as they stood before the revert

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (book formula; no reference implementation exists to diff against -- the weakest of the four source kinds, per `docs/ImplementingAnIndicator.md`) | `test_against_a_hand_fixture`: an independent bar-by-bar Python LOOP over the issue's own pseudocode, on a 70-bar synthetic walk (seed 7) with a 16-bar FLAT plateau forcing the ER denominator to exactly 0 at several bars, matched the module to `rtol=1e-9`. Two further bar-level checks confirmed by hand that a pure-uptrend 10-bar window drives `per_t` to `fast` (2) and a long flat run drives it to `slow` (30) |
| B Causality | pass | `_reach` (perturb only bars >= cut, by x1.37, on high/low/close together) measured **0** bars of look-ahead for the real module and >= 1 for a mutant whose output was shifted one bar into the future, on a 600-bar walk (seed 0) |
| C Reachability | pass on synthetic (600-bar walk, seed 0: first valid bar 31, 569 of 600 bars non-NaN, 569 distinct values, 0 at exactly 0 or 100); real data, from this Gate E run: 396,043 of 398,849 pooled bars non-NaN (2,806 NaN, unattributed here), 395,825 of those non-zero, i.e. 218 bars read exactly 0.0 (`non_nan - non_zero`); the harness does not report bars at exactly 100, so the 100 rail is unmeasured on real data |
| D Scale-free | pass | x8/x64: bit-identical, max \|diff\| `0.000e+00`. x10/x3.7: max abs diff `1.705e-13` / `2.132e-13` (float64 noise floor, inside the `rtol=1e-9` the test asserted). `0 < 569 < 600` fired on the synthetic walk, bounded to `[1.5487, 97.8606]` within `[0, 100]` |
| E Attribution | **STRUCK** -- see below | `docs/gate_e_ledger.csv` row `astoch_er` |
| F Suites | this repo only (parent repo is issue-solver's / launcher's) | see below |

## Gate E: attribution -- STRUCK (the launcher's run, 2026-11-30)

Run slug `is441-astoch_er-d9c2c06c`: `gate_e_overlap.py run --module
pandas_ta.momentum.astoch_er --name astoch_er`, function `astoch_er` at its defaults
(`kwargs {}`). The code measured is commit `c8fcef4`, pinned by
`pandas_ta_src_sha1` `9b780529d7200c7230bf39ab7a73276a05406a69` and
`candidate_source_sha1` `232362880d0c9d8ef45130ec5fd002b31befa093` (canary
`AKBNK.IS, BIENY.IS, AGHOL.IS, SASA.IS bit-equal`). Every number below is read
from the launcher's copy of `overlap_max.csv`, `top25.csv`, `perframe.csv`,
`degenerate.csv` and `meta.json` under its run folder's
`gatee/is441-astoch_er-d9c2c06c/`.

| | measured |
|---|---|
| column | `ASTOCH_10_2_30_3` |
| max \|ρ\| (pooled) | **0.9143322056797174** vs `Stoch_K`, `compute_all` set |
| n (pooled) | 396,043 |
| max \|ρ\| within compute_all | 0.9143322056797174 vs `Stoch_K`, n 396,043 |
| max \|ρ\| within manifest | 0.912188559213584 vs `Range_Pos_20`, n 396,043 |
| comparators | 687, **1** degenerate (`squeeze_SQZ_NO`, constant) |
| non-NaN / pooled bars | 396,043 / 398,849 |
| non-zero of non-NaN | 395,825 |
| per-frame median \|ρ\|, pooled top comparator (`Stoch_K`) | 0.9147818230509429, over 89 frames |
| per-frame % of frames >= 0.90, `Stoch_K` | 95.50561797752809% |
| top-5-comparator per-frame max median \|ρ\| | **0.9151036122820705** vs `smi_SMI_5_20_5` |
| verdict, schema `r3-perframe-0.90` | **STRUCK** |
| verdict, pooled only | STRUCK |

`top25.csv`'s top 5 by pooled \|ρ\| (`compute_all`/`manifest`, n 396,043 each):
`Stoch_K` 0.9143322056797174, `Range_Pos_20` 0.912188559213584, `Stoch_D`
0.9117806289071633, `smi_SMI_5_20_5` 0.9094749266011364, `ICHI_PRICE_VS_KIJUN`
0.9030409614013957. `perframe.csv`'s per-frame medians for the same five, over
89 frames: `Stoch_K` 0.9147818230509429 (95.50561797752809% of frames >= 0.90),
`Range_Pos_20` 0.9114806551271212 (95.50561797752809%), `Stoch_D`
0.9108562077622849 (93.25842696629213%), `smi_SMI_5_20_5` 0.9151036122820705
(76.40449438202246%), `ICHI_PRICE_VS_KIJUN` 0.9041389020848514
(76.40449438202246%). `degenerate.csv` lists one comparator, `squeeze_SQZ_NO`
(manifest, n 396,043, reason `constant`).

**Why STRUCK.** Unlike a borderline disclosure case, both legs of the band
independently clear the 0.90 line: the pooled maximum (0.9143) already sits over it
against `Stoch_K`, the plain stochastic this indicator generalizes, and the top-5
comparator by per-frame median, `smi_SMI_5_20_5`, sits at 0.9151 (76.4% of its 89
frames >= 0.90). `Stoch_K` alone clears the per-frame bar even harder, at 95.5% of
the 89 frames >= 0.90. `ASTOCH_10_2_30_3` is,
on real BIST data, a near-restatement of the plain stochastic family (and, per the
manifest column, of a position-in-range feature) rather than a distinct signal --
expected in hindsight (Kaufman's own framing is "adaptive *stochastic*"), but not
something Gates A-D on synthetic data could show.

Since `ASTOCH_10_2_30_3` was the port's only column, nothing is left to ship: the
whole port reverts.

## Gate F

Commands run, before the revert (`c8fcef4`, Gate E still owed):

```
python -m pytest -q tests/test_astoch_er.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 1 failed, 1825 passed, 7 skipped -- the one failure being
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`,
expected until the ledger row existed.

Commands run, this (receipt) session, after recording the ledger row and reverting:

```
python -m pytest -q tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
(`tests/test_astoch_er.py` is gone with the module, so it is not in this run.)

Result: 1813 passed, 7 skipped -- `test_every_indicator_that_needs_a_row_has_one` now
green, since `astoch_er` is out of `Category` and the STRUCK ledger row sits outside
that test's live set.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Not measured

- **Other seeds / other walk parameters** for the pre-revert synthetic proxy
  correlation table (superseded by the real Gate E run above, which is what decided
  the verdict).
- **Comparators outside the 687-column Gate E set.** Not every indicator in the fork
  is in `compute_all` or the `ml_features` manifest.
- **The 2,806 NaN bars, the 218 bars at exactly 0.0, and the (unmeasured) count at
  exactly 100.** Not attributed to a cause (short history vs. a flat `HH == LL`
  window) here.
