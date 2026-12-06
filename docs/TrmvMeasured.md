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

**Status: Gates A–D cleared. Gate E pending, run by issue-solver after this session.**
`trmv` is in `Category`, so any `df.ta.strategy()` sweep in the parent repo picks it up.

Shipped: `pandas_ta/volume/trmv.py`, one column `TRMV_<n>_<p>_<m>` (default
`TRMV_10_20_60`), signed, scale-free. Tests: `tests/test_trmv.py` (16). Numbers:
`python docs/measure_trmv.py`. Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2.
Measured 2026-12-06.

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
| E Attribution | **pending** | run by issue-solver after this session (`gate_e_overlap.py`); also report ρ against `TTR_SNR_20` per the issue |
| F Suites | this repo only, listed modules (below) | — |

## NaN propagation, measured

Blanking one `volume` bar (index 500 of the 1,200-bar seed-7 walk) adds exactly 60
(`= m`) extra NaN `TRMV` bars over the unblanked run (59 baseline NaNs, 119 after): the
60-bar `VOL_M` window is the widest of the three, and every window of it that touches
index 500 spans `TRMV` indices 500 through 559 inclusive — 60 bars.
`tests/test_trmv.py::test_nan_input_inside_any_window_gives_nan` pins this exactly, bar
by bar, over the whole series.

## Proxy overlap (NOT Gate E)

The issue asks for ρ against `TTR_SNR_20`; the real measurement is a Gate E deliverable
(89 BIST frames, the full comparator set) and is pending. As a non-authoritative check on
the same 1,200-bar synthetic GBM walk (seed 7) used above:

| comparator | pooled n | Spearman ρ |
|---|---|---|
| `TTR_SNR_20` | 1,141 | -0.2340 |

Well inside CLAUDE.md's SHIP band (< 0.76) on this one synthetic walk. This is not Gate E
and decides nothing; it only says the column is not an obvious restatement of
`TTR_SNR_20` on the one series checked here.

## Gate E

Pending, run by issue-solver after this session. The ledger row
(`docs/gate_e_ledger.csv`) is recorded by a later receipt session once the run exists:
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` fails until
then, which is expected (CLAUDE.md, "Owed, not failed, on the way to `dev`").

## Gate F

Commands run this session, in this worktree:

```
python -m pytest -q tests/test_trmv.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result: 1 failed (`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
— expected: `trmv` has no ledger row yet, recorded by a later receipt session after Gate E
runs), 2,212 passed, 7 skipped.

Also run under numpy's CPU dispatch restricted to the GitHub-runner-equivalent set
(`AVX512F AVX512_SKX AVX2 FMA3` disabled, confirmed disabled by the wrapper before the
test run — this machine's dispatchable set after the restriction is `SSSE3 SSE41 POPCNT
SSE42 AVX F16C AVX512CD AVX512_CLX AVX512_CNL AVX512_ICL`), via `python
docs/measure_trmv_cpu.py`: 16 of 16 `tests/test_trmv.py` tests pass.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

1. Run Gate E (`gate_e_overlap.py build` then `run --module pandas_ta.volume.trmv --name
   trmv`), record the ledger row, and apply CLAUDE.md's bands. Include the real ρ against
   `TTR_SNR_20` the issue asks for.
2. On STRUCK, revert the module, export, `Category` entry, accessor and tests, and keep
   this file as the receipt (a measured revert closes the issue as well as a ship).
3. On SHIP/DISCLOSE/DISCLOSE_GAP, regenerate `docs/indicators/trmv.md`
   (`docs/gen_indicator_pages.py`, owner-only: it reads the parent repo).
