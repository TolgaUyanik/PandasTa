# Stetson J on (log return, log volume change) pairs — measured (`stetsonj_pv_20`)

Issue #506 (STETSONJ-PV-20). Stetson, P.B. (1996), "On the Automatic
Determination of Light-Curve Parameters for Cepheid Variables", *Publications
of the Astronomical Society of the Pacific* 108(728): 851-876 (Crossref DOI
10.1086/133808). Read as `StetsonJ` in feets (MIT, `ext_stetson.py`) and
`stetson_j` in cesium (BSD-3, `cesium/features/stetson.py`), both for two
simultaneous light-curve bands of one star. The issue reapplies it to one
price series' own two derived bands: the bar-to-bar log return of close and
the bar-to-bar change of log volume. "Existence, not evidence" (the issue's
own words) — nothing here tests whether this coincidence predicts anything.

**Status: Gates A-E cleared (SHIP), wired. Gate F: this session's targeted
suite is 1 failed / 2398 passed / 7 skipped, the one failure pre-existing
`ovlp` Gate E debt (unrelated to this issue); whole suites (both repos) are
the launcher's run, not this session's.**

Shipped: `pandas_ta/volume/stetsonj_pv_20.py`, one column `STETSONJ_PV_20`
(parameterised as `STETSONJ_PV_{length}`), bounded `[-1, 1]`, not clipped.
Tests: `tests/test_stetsonj_pv_20.py` (25). Numbers below:
`python docs/measure_stetsonj_pv_20.py`, run from the repo root. Environment:
Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-07.

## Gate A — the issue's own restated formula

    a_t = ln(close_t / close_(t-1));  b_t = ln(volume_t / volume_(t-1))
    d_a,k = sqrt(N/(N-1)) * (a_k - mean(a)) / sd(a)     (likewise d_b,k)
    P_k = d_a,k * d_b,k
    STETSONJ_PV_N = (1/N) * sum_k sign(P_k) * sqrt(|P_k|),  sign(0) = 0
    N = 20 pairs, mean/sd over the CURRENT N-pair window (sample sd, ddof=1).

Three departures are the issue's own explicit instruction, not a choice made
here: window sample standard deviation stands in for the libraries'
per-point measurement error (both series); the plain window mean replaces
the error-weighted mean (cesium's iterative robust mean is not used); and
the window is fixed at 20 pairs (kept as a `length` argument defaulting to
20, this fork's standing convention for a fixed-suffix port — see `pvcorr`,
`rd_corr_c_obv_20`).

**Hand-computed check** (`length=3`, `b_k = 2*a_k` exactly — a positive
affine rescale of a z-score leaves it unchanged, so `d_b,k == d_a,k`,
`P_k = d_a,k^2 >= 0`, and `J` reduces to `mean(|d_a,k|)`): with
`a = [-0.01, 0, 0.01]` (arithmetic, deviations `[-h,0,h]`, sample sd `== h`
exactly, `d_a = sqrt(3/2)*[-1,0,1]`), the module reads
`0.8164965809277263` against the hand-derived `2*sqrt(1.5)/3 =
0.8164965809277259` (diff 4.4e-16, float rounding).

**Independent-loop check**: a 400-bar synthetic walk, 20-pair window,
computed with a plain Python/NumPy per-window loop that never calls the
module's vectorised helpers. NaN masks match exactly; `max|diff| < 1e-9`
(measured well below that — see `tests/test_stetsonj_pv_20.py::test_matches_an_independent_loop`,
which asserts the bound rather than printing it).

## Causality (Gate B)

`a_t`/`b_t` read only bars `t` and `t-1`; the window reads pairs
`a_(t-19..t)`/`b_(t-19..t)`, i.e. raw bars `t-20..t`, and nothing later. The
window's own mean/sd (not a running or whole-series statistic) are computed
from that same window — the only reading consistent with the issue's "a
window of N=20 pairs needs 21 closes and 21 volumes".

Future-splice sweep (16 offsets, `range(60, 1100, 65)`, rewriting both
`close` and `volume` from the offset onward): the real module leaked at
**0 of 16**. Two `exec`'d in-memory mutants, each proven live first:
`backdated_write` (the final assignment written one bar early,
`out[length:] = j` → `out[length-1:-1] = j`) and `shifted_result` (the whole
result shifted one bar early via `.shift(-1)`) each leaked at **16 of 16**.

## Reachability (Gate C, synthetic only — real data is Gate E)

1,200-bar synthetic walk (seed 11, σ=0.02 log-return; volume `integers(100,
20000)`, seed 21), default `length=20`:

    fires 1180 of 1200 (warm-up 20); min -0.511137, max 0.441520, distinct values 1180
    positive 578, negative 602, exact zero 0
    bound check: max|J| = 0.511137026 (<= 1 + 1e-9)

A middle bad bar poisons the whole window it touches, not just the adjacent
pair (35-bar frame, `close.iloc[10] = 0.0`, `length=20`): NaN at bars
`0..30` (31 of 35 bars) — matching the issue's "any ... in the 21-bar span",
reached by ordinary NaN propagation through `numpy.mean`/`numpy.std` of an
array containing NaN (no `nanmean`/`nanstd` anywhere in the module), not a
second explicit span check.

## Scale-free (Gate D)

Both `a` and `b` are logs of a series' own ratio to itself one bar back, so
a positive rescale of `close` (or `volume`) cancels inside the ratio before
the log ever runs, and the rest of the pipeline (z-scoring, products, signed
square roots, the window mean) never reads `close`/`volume` again.

Price, volume, and both-together rescale of the 1,200-bar walk, on the
1,180 defined (co-finite) bars:

    price   x8:  0 mismatches, max|diff| 0          x64: 0 mismatches, max|diff| 0
    price  x10: 1170 mismatches, max|diff| 1.289e-14  x3.7: 1168 mismatches, max|diff| 1.358e-14
    volume  x8:  0 mismatches, max|diff| 0          x64: 0 mismatches, max|diff| 0
    volume x10:  0 mismatches, max|diff| 0           x3.7:  699 mismatches, max|diff| 1.665e-16
    both    x8:  0 mismatches, max|diff| 0          x64: 0 mismatches, max|diff| 0
    both   x10: 1170 mismatches, max|diff| 1.289e-14  x3.7: 1165 mismatches, max|diff| 1.361e-14

NaN masks equal in every row. `x8`/`x64` bit-identical in every axis (power
of two: the ratio inside each log is exact); `x10`/`x3.7` within tolerance,
as expected for a non-power-of-two rescale that rounds `close*k`/`volume*k`
independently before the pipeline runs on already-rounded inputs. `0 <
1,180 < 1,200` fires, 1,180 distinct values (`test_column_is_not_constant`).

## Bound

`sum_k d_a,k^2 == N` and `sum_k d_b,k^2 == N` by the `sqrt(N/(N-1))`
normalisation, so Cauchy-Schwarz bounds `sum_k |P_k| <= N` and the
triangle/Cauchy-Schwarz argument underlying Stetson's own index bounds
`|STETSONJ_PV_20| <= 1`. Measured maximum on the 1,200-bar walk:
`0.511137026`, well inside the bound; `test_bounded_on_minus_one_to_one`
checks `|J| <= 1 + 1e-9` on a separate 500-bar walk.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass | hand-computed proportional window (`length=3`): `0.8164965809277263` vs. `2*sqrt(1.5)/3 = 0.8164965809277259`; matches an independent per-window loop to < 1e-9 on 400 bars |
| B Causality | pass | 16-offset future-splice sweep: real module 0 leaks; two mutants (`backdated_write`, `shifted_result`) each proven live, then caught 16 of 16 |
| C Reachability | pass | synthetic 1,200-bar walk: 1,180 of 1,200 fire (warm-up 20), 1,180 distinct values, 578 positive / 602 negative / 0 exact zero, bounded `[-0.511, 0.442]`; real data (run `is506-stetsonj_pv_20-e60d9c0c`): 387,130 non-NaN and non-zero of 398,849 pooled bars, 89 frames |
| D Scale-free | pass | price/volume/both x8, x64 bit-identical (0 mismatches); x10, x3.7 within 1.4e-14, NaN masks equal in every axis; 0 < 1,180 fires < 1,200, 1,180 distinct values |
| E Attribution | **SHIP** | run `is506-stetsonj_pv_20-e60d9c0c`, measured 2026-12-07; see **Gate E (measured)** below |
| F Suites | this repo, targeted run only | see **Suite run** below; whole suites are the launcher's run |

## Gate E (measured)

Run `is506-stetsonj_pv_20-e60d9c0c`, 89 BIST frames, 687 comparators
(329 `compute_all` + 358 `ml_features` manifest), `pandas_ta_src_sha1`
`7dfc12dd9409a3a7b075294f8e8665495f3bd31d`, canary bit-equal on 4 frames.

| Column | max \|ρ\| | against | n | per-frame max median \|ρ\| | verdict |
|---|---|---|---|---|---|
| `STETSONJ_PV_20` | 0.6255235619980289 | `PVT_Slope_norm` (manifest) | 387045 | 0.6158861158328377 (vs. `PVT_Slope_norm`, 89 frames, 0.0% of frames ≥ 0.90) | **SHIP** |

Pooled-only verdict is also SHIP (`verdict_pooled_only` = SHIP in the run's
`overlap_max.csv`). 1 of 687 comparators was degenerate on this universe
(`squeeze_SQZ_NO`, constant) and excluded; 387,130 non-NaN, non-zero bars
pooled. `0.6255 < 0.76` (the SHIP line in CLAUDE.md's Gate E row): ships,
no revert.

The issue also asks to report ρ against `PVCORR_20`, `RD_CORR_C_OBV_20` and
`VPCI_5_20` by name. This run's comparator set is frozen at 687
(`n_comparators` reads 687 on all 292 rows of `docs/gate_e_ledger.csv`,
counted directly) — including on `pvcorr`'s own row (#18, recorded
2026-10-31), `vpci`'s (pr348, 2026-11-22) and `rd_corr_c_obv_20`'s (#168,
2026-11-25). If adding any of the three to `pandas_ta` had grown the
comparator set, a run recorded after its addition would show
`n_comparators` > 687; none does, so the set does not track new pandas_ta
ports and whether it contains these three specifically is unestablished.
Nothing in this run's `gatee/` output (`top25.csv`, `perframe.csv`,
`degenerate.csv`, `meta.json`) states either way. Absence
from `top25.csv`'s 25 rows or `perframe.csv`'s 5 rows is not evidence either
way for a column outside the top handful: it would be equally consistent
with "not a comparator at all" and with "a comparator scoring below the
25th-highest, 0.43215862327308074". **This session cannot measure ρ against
these three columns**: doing so needs the harness's private 89-frame BIST
cache (`../Backtesting`), which this session is barred from reading. The
requirement is owed to the launcher's Gate E run or a later receipt session,
not answered here.

## Non-redundancy, disclosed up front (not Gate E)

The issue names three comparators to report explicitly: `PVCORR_20` (rolling
Pearson of return vs. log-volume-change — the same two raw ingredients as
this column, but correlated directly rather than Stetson-weighted and
square-rooted), `RD_CORR_C_OBV_20` (price level vs. OBV level, a different
pair of series entirely) and `VPCI_5_20` (a volume-weighted-price ratio
chain, no log-return or log-volume-change term at all). `PVCORR_20` is the
closest by construction — same two underlying series, a correlation-shaped
combination — so it is the most interesting of the three to measure, and
(see **Gate E (measured)** above) also the one this run cannot speak to:
its own ledger row (`docs/gate_e_ledger.csv:178`, run `is18-pvcorr-24bedf24`,
recorded 2026-10-31) peaks at ρ 0.647491564221929 against the same `PVT_Slope_norm`
this column peaks at (0.6255) — the one direct number that would show
whether the two are redundant, and it is owed, not measured here.

## Wiring

`Category["volume"]` gains `stetsonj_pv_20`. The five touch points:
`pandas_ta/volume/stetsonj_pv_20.py` (module), `pandas_ta/volume/__init__.py`
(export), `pandas_ta/__init__.py` → `Category["volume"]` (discovery),
`pandas_ta/core.py` → `AnalysisIndicators.stetsonj_pv_20` (accessor, close
+ volume forwarded) and `tests/test_stetsonj_pv_20.py` (tests).
`docs/IndicatorDictionary.md` was regenerated (1,092 lines; the new row
probes as `STETSONJ_PV_20 SF`, inputs `C/V`, warm-up 20). `README.md` and
`docs/MLCompanionContract.md` carry no
indicator counts to bump (#331); `tests/test_readme_counts.py` and
`tests/test_ml_companions.py` pass unmodified. `tests/test_altport2_ports.py`
no longer pins a category total either (#331); unmodified and passing.

Module `sha1` (LF-normalised, as recorded in `docs/gate_e_ledger.csv`):
`0a12fcf05876f45fc884caf7b01c6c4e6f8de307`.

## Suite run (this repo, this session)

    python -m pytest -q tests/test_stetsonj_pv_20.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

**Re-run this receipt session (after the ledger record, 2026-12-07, and the
round-1 review fixes below): 1 failed, 2398 passed, 7 skipped.**
`stetsonj_pv_20` now has its ledger row
and is no longer in the failure. The one remaining failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
for `ovlp` (added to `Category` 2026-12-04, commit `6dc14c4`, unrelated to
this issue and outside this session's file scope) — pre-existing Gate E
debt, not introduced here.

Also run under numpy's `AVX512F AVX512_SKX AVX2 FMA3` dispatch disabled
(`python docs/measure_stetsonj_pv_20_cpu.py`, standing in for a GitHub
runner without AVX-512): **25 passed**, dispatchable features confirmed
disabled first (`SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD,
AVX512_CLX, AVX512_CNL, AVX512_ICL` remained enabled; none of the four
target features did).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Closed

Gate E ran (`is506-stetsonj_pv_20-e60d9c0c`, 2026-12-07): pooled max |ρ|
0.6255 against `PVT_Slope_norm`, well under the SHIP line (0.76). Ledger
row recorded (`docs/gate_e_ledger.csv`). The column ships as-is: no
revert. Gate F's whole-suite runs are the launcher's, in clean worktrees
(see the PR body).
