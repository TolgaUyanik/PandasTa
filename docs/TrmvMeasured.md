# Kaufman True-Range-scaled Momentum-Volume — measured (`trmv`)

Issue #457. Perry Kaufman, *Trading Systems and Methods* (5th ed., Wiley 2013), ch. 9
"Momentum and Oscillators", sections "Adding Volume to Momentum" and "Scaling by a
Percentage or Volatility": multiply an n-bar price change by average volume, and in the
TRMV form divide the price change by average true range first. Kaufman names no earlier
author, gives no n, and only bounds the true-range averaging window to 20-65 days. n=10,
p=20, m=60, the true range average as a plain SIMPLE mean (not this fork's Wilder-style
`atr`, #9), and dividing by a longer 60-bar average volume (Kaufman multiplies by the raw,
not-comparable-across-tickers average volume) are the issue-writer's choices, not the
book's.

**Status: REVERTED on Gate E (2026-12-06). Gates A–D cleared; Gate E STRUCK its only
column, nothing left to ship.** `trmv` has been removed: the module
(`pandas_ta/volume/trmv.py`), its exports (`pandas_ta/volume/__init__.py`, `Category` in
`pandas_ta/__init__.py`, the `df.ta.trmv()` accessor in `pandas_ta/core.py`) and its tests
(`tests/test_trmv.py`, `docs/measure_trmv.py`, `docs/measure_trmv_cpu.py`). This file is
kept as the receipt. The ledger row (`docs/gate_e_ledger.csv`, run `is457-trmv-125b5b45`)
stays, STRUCK, no waiver, matching the `rsichg` (#462) and `macp2_10_30` (#442) reverts.

Was shipped (pre-revert): `pandas_ta/volume/trmv.py`, one column `TRMV_<n>_<p>_<m>`
(default `TRMV_10_20_60`), signed, scale-free. Tests: `tests/test_trmv.py` (16). Numbers
below from `python docs/measure_trmv.py`. Environment: pandas 2.3.3, numpy 1.26.4, Python
3.11.2. Measured 2026-12-06.

## The formula, as implemented

    TR_t      = max(high_t, close_(t-1)) - min(low_t, close_(t-1))   # NaN on bar 0
    ATR_SMA_t = SMA(TR, p)_t
    VOL_N_t   = SMA(volume, n)_t
    VOL_M_t   = SMA(volume, m)_t
    TRMV_t    = (close_t - close_(t-n)) / ATR_SMA_t * (VOL_N_t / VOL_M_t)

Matches the issue's formula exactly, with `n=10, p=20, m=60` as specified. `SMA(TR, p)`
and the two volume SMAs are plain `rolling(length).mean()`, whose default `min_periods`
equals the window length, so "a NaN input inside any window gives NaN" (the issue's own
rule) is pandas' ordinary rolling behaviour here, not extra code. `ATR_SMA == 0` and
`VOL_M == 0` are each guarded to NaN explicitly (`.where(x != 0)`) rather than left to
divide-by-zero, because for `n` outside `[1, min(p, m)]` that is not pandas' harmless
`0/0` — see "Gate D" below.

## Gate A — hand fixture (book/math source, the weakest of the four oracle kinds)

Kaufman's text gives the formula only; no running code exists to check this fork's
particular `n=10, p=20, m=60` choice against. Hand-computed, `n=1, p=2, m=2`, no wicks
(`high == low == close`, so `TR_t == |close_t - close_(t-1)|`), reproduced exactly by
`python docs/measure_trmv.py`:

    close  = [100, 103, 101, 108]
    volume = [1000, 2000, 1500, 3000]
    TR     = [NaN, 3, 2, 7]
    ATR_SMA(p=2) = [NaN, NaN, 2.5, 4.5]
    mom (n=1)    = [NaN, 3, -2, 7]
    VOL_N (n=1)  = volume itself
    VOL_M (p=2)  = [NaN, 1500, 1750, 2250]
    TRMV[2] = (-2/2.5) * (1500/1750) = (-4/5)*(6/7)  = -24/35 = -0.6857142857142857
    TRMV[3] = (7/4.5)  * (3000/2250) = (14/9)*(4/3)  =  56/27 =  2.074074074074074

`tests/test_trmv.py::test_hand_derived_value` pins the two valid bars; the independent
per-bar loop (`test_matches_an_independent_per_bar_loop`) checks the same arithmetic at
the defaults (`n=10, p=20, m=60`) on a 400-bar synthetic walk.

## Gate D — the zero-denominator guard, isolated from pandas' ordinary 0/0

At the defaults (`n=10 <= p=20 <= m=60`), the n-bar momentum window and the n-bar volume
window are both subsets of the wider ATR and `m`-bar volume windows ending at the same
bar, so a zero `ATR_SMA` or `VOL_M` always coincides with a zero numerator anyway — `0/0`,
which pandas already turns into NaN without help. The issue's explicit "NaN when
`SMA(TR,p)=0` or `SMA(volume,m)=0`" rule only does independent work when `n` falls outside
`[1, min(p, m)]`, so that is where it is tested, with a NONZERO numerator forced into a
zero denominator — a case that would otherwise be a real `+-inf`:

* `n=5, p=2, m=2`: closes ramp for 4 bars then hold flat for the last 2 (`ATR_SMA=0`
  there) while the 5-bar momentum (which reaches back into the ramp) is nonzero.
  `test_atr_zero_with_nonzero_momentum_is_nan_not_inf` pins `TRMV` NaN there, and that no
  output value is `+-inf`.
* `n=5, p=1, m=2`: volume holds at 0 for the last 2 bars (`VOL_M=0`) while the 5-bar
  average volume (which reaches back to nonzero volume) is nonzero.
  `test_volume_zero_with_nonzero_ratio_is_nan_not_inf` pins the same.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (hand fixture + independent per-bar loop; no running-code oracle exists for this fork's parameter choice — see above) | 4-bar hand fixture (`n=1,p=2,m=2`) matches to the last float digit; independent per-bar loop matches at the defaults to `rel=1e-9` on 4 spot bars of a 400-bar walk |
| B Causality | pass | 30-offset future-perturbation sweep (offsets 70..1085, clear of the 59-bar warm-up): real module 0 leaks; two look-ahead mutants (`tr` shifted ahead, `vol_n`'s window shifted ahead), each `importlib`-read and `exec`'d in memory, proven live, then caught at every offset |
| C Reachability | synthetic only | 1,200-bar synthetic walk (seed 7): 1,141 of 1,200 finite (59-bar warm-up = `m-1`), 1,141 distinct values, range [-8.4826, 6.6573], 473 positive / 667 negative / 1 exactly zero. **Real-data counts owed to Gate E.** |
| D Scale-free | pass, on both axes independently | price axis (high/low/close) and volume axis each: bit-identical at x8/x64 (measured max\|diff\| = 0.0 on both axes, both scales); x10/x3.7 within measured max\|diff\| 1.066e-14 (price) / 1.776e-15 (volume) at x10 and 1.421e-14 (price) / 3.553e-15 (volume) at x3.7 — all far inside the 1e-10 test tolerance; `0 < 1,141 fires < 1,200` and 1,141 distinct values, so a constant column cannot pass |
| E Attribution | **STRUCK** | pooled max \|ρ\| 0.9652 vs `mom_pct` (manifest, n=393,598); per-frame max median \|ρ\| 0.9685 vs `mom_pct`, ≥0.90 on 100% of 89 frames — both legs clear the 0.90 `r3-perframe-0.90` STRUCK line |
| F Suites | this repo only, listed modules (below) | — |

## NaN propagation, measured

Blanking one `volume` bar (index 500 of the 1,200-bar seed-7 walk) adds exactly 60
(`= m`) extra NaN `TRMV` bars over the unblanked run (59 baseline NaNs, 119 after): the
60-bar `VOL_M` window is the widest of the three, and every window of it that touches
index 500 spans `TRMV` indices 500 through 559 inclusive — 60 bars.
`tests/test_trmv.py::test_nan_input_inside_any_window_gives_nan` pins this exactly, bar
by bar, over the whole series.

## Proxy overlap (NOT Gate E)

The issue asks for ρ against `TTR_SNR_20`. The real Gate E measurement (below) does not
report that specific comparator (see "Gate E — measured, STRUCK"). As a non-authoritative
check on the same 1,200-bar synthetic GBM walk (seed 7) used above:

| comparator | pooled n | Spearman ρ |
|---|---|---|
| `TTR_SNR_20` | 1,141 | -0.2340 |

Well inside CLAUDE.md's SHIP band (< 0.76) on this one synthetic walk. This is not Gate E
and decides nothing; it only says the column is not an obvious restatement of
`TTR_SNR_20` on the one series checked here.

## Gate E — measured, STRUCK

Run `is457-trmv-125b5b45` (issue-solver, 2026-12-06), `pandas_ta_src_sha1`
`54489539fdddf66650cb8307a44fa22244985c70`, 89 BIST frames, 687 comparators (329
`compute_all` + 358 `ml_features` manifest), 393,598 pooled bars, canary bit-equal.
Recorded in `docs/gate_e_ledger.csv` (`python docs/gate_e_ledger.py record ... --measured
2026-12-06`).

| column | pooled max \|ρ\| | against | n | per-frame max median \|ρ\| | against (per-frame) | % of 89 frames ≥ 0.90 | verdict |
|---|---|---|---|---|---|---|---|
| `TRMV_10_20_60` | 0.9651661550180561 | `mom_pct` (manifest) | 393,598 | 0.9685123451102282 | `mom_pct` | 100.0% | **STRUCK** |

Against `compute_all` alone the pooled max is lower, 0.8914819003757111 vs
`ATR_POSITION` (n=393,598) — but the band (`r3-perframe-0.90`) is pooled-or-per-frame over
the full 687-comparator set, and both the pooled-manifest and the per-frame legs clear
0.90, so the column is STRUCK regardless.

The issue also asks for ρ against `TTR_SNR_20` specifically. It is not among this run's
top-25 comparators (`top25.csv`; the 25th-ranked |ρ| there is 0.8290), so its exact value
is not in the run's output and is not reported as a Gate E number here — no fabricated
figure. The non-authoritative synthetic-walk proxy below (-0.2340) is the only measured
number against that specific comparator, and it predates and is superseded by this real
Gate E STRUCK verdict on the overall column.

**Nothing is left to ship: `TRMV_10_20_60` is `trmv`'s only column, so the port is
reverted** (CLAUDE.md: "Deleting an over-correlated column you just built is the expected
outcome, not a failure"; the issue: "a measured revert closes this exactly as well as a
ship"). Module, wiring and tests removed; this file kept as the receipt.

## Gate F (post-revert: no `trmv` test module remains)

Command run this session, in this worktree, after the revert (there is no
`tests/test_trmv.py` any more to list):

```
python -m pytest -q tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result: 1 failed, 2,197 passed, 7 skipped. The failure,
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one: no Gate E
ledger row for ['ovlp']`, names `ovlp`, not `trmv`. `ovlp` is a different, already-merged
port (`feat(candles): port BH_Lib overlapPct as ovlp (#514)`, commit `6dc14c4`, several
commits back on this branch, predating this issue's work) with its own Gate E measurement
still owed on this tree; outside this issue's scope and not touched here.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Closed

Gate E STRUCK `trmv`'s only column (`TRMV_10_20_60`, pooled max \|ρ\| 0.9652 and
per-frame max median \|ρ\| 0.9685, both vs `mom_pct`, both over the 0.90
`r3-perframe-0.90` line). Nothing left to ship, so the port is reverted: module, exports,
`Category` entry, accessor and tests removed; `docs/gate_e_ledger.csv` keeps the STRUCK
row (run `is457-trmv-125b5b45`) as the record, unwaived, same pattern as `rsichg` (#462)
and `macp2_10_30` (#442). This file is the receipt. Per the issue: "a measured revert
closes this exactly as well as a ship."
