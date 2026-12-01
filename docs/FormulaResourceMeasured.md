# #429 — lrsi, po, vwmacd, vfi re-sourced to their published formulas: measurements

Four modules cited a TradingView script whose licence was not verified (NOTICE, 2026-11-28).
#429 re-sourced each to the publication that defines it. Two had wrong maths, so their values
changed; one was then removed on its Gate E measurement.

| Module | Source now cited | Values | Outcome |
|---|---|---|---|
| `lrsi` | Ehlers, *Cybernetic Analysis for Stocks and Futures* (2004), checked against backtrader's `LaguerreRSI` | unchanged (docstring only) | kept |
| `vfi` | Katsanos, "Using Money Flow To Stay With The Trend", TASC June 2004 (MetaStock code) | **changed**: was constant 0 | kept, signature now `vfi(high, low, close, volume, ...)` |
| `vwmacd` | Dormeier, TASC February 2001, via secondary sources (LuxAlgo, Optuma) | **signal changed**: VWMA of the line, now a plain EMA; line unchanged | kept |
| `po` | Widner, "Signaling Change with Projection Bands", TASC July 1995 | rewritten (was `100 * (close - linreg) / epsilon`) | **removed**: Gate E STRUCK |

## Breaking changes

- `vfi` now needs `high` and `low` (Katsanos uses the typical price). The old
  `vfi(close, volume, ...)` call raises `TypeError` (measured for the 2- and 3-argument forms).
- `po` (`PO_14`) is gone: module, export, `Category` entry and accessor.
- `VWMACDs_*` and `VWMACDh_*` values changed; column names did not.
- A NaN bar inside the series (e.g. a missing volume) now gives NaN in `VFI_*` and in
  `VWMACDs_*`/`VWMACDh_*` wherever the raw value is NaN, instead of a capped volume or the
  EMA's last value (`test_a_nan_volume_bar_is_not_counted_and_not_carried`,
  `test_vwmacd_signal_is_nan_wherever_the_line_is`). After the gap the EMA is not
  re-seeded: pandas `ewm(adjust=False)` keeps the pre-gap value with its weight decayed over the
  gap, so the first value after it is not `(1 - a) * prev + a * x` (values after a gap are not
  pinned by a test).

## Gates A–D (tests, measured 2026-11-30)

`tests/test_vfi.py`, 12 tests:
- A: bar-by-bar against a scalar transcription of the MetaStock lines, at (130, 0.2, 2.5) and
  (40, 0.1, 1.5); the column takes >100 distinct values and both signs; zero volume gives NaN.
- B: future perturbation at 12 offsets moves nothing; the mutant (VAVE's one-bar lag turned into
  a lead) is live and caught at 10 of the 12 offsets (a lead hides when the perturbed bar does not
  change a sign or cap decision). The test asserts more than half.
- D: bit-identical under ×8/×64, within 1e-9 under ×10/×3.7, `0 < fires < n`.

`tests/test_vwmacd_lrsi.py`, 8 tests:
- vwmacd against an independent VWMA difference and a hand-written EMA recursion, at (12, 26, 9)
  and (5, 20, 4).
- lrsi against a scalar transcription of backtrader's `next()` at gamma 0.2, 0.5, 0.8.
- Neither reads the future; a NaN gap in the line leaves the signal NaN; accessors.

## Gate C and Gate E (89 frozen BIST frames, 687 comparators, measured 2026-11-30)

Run with the private harness (`gate_e_overlap.py run`), default parameters, canary bit-equal.
Pooled bars: 398,849. Module sha1 at the run: `vfi.py` `ec7c6178`, `vwmacd.py` `22b128fe`.
Both modules changed after the run, only to keep NaN gaps NaN (see Breaking changes); whether
that moves any value on the 89 frames is not re-measured.

| Column | non-NaN | non-zero | max \|ρ\| | against | n | per-frame median (top) | verdict |
|---|---|---|---|---|---|---|---|
| `VFI_130` | 375,620 | 375,620 | 0.651141 | `Ret_126d_pct` | 375,620 | 0.731742 | SHIP |
| `VWMACD_12_26_9` | 396,588 | 396,573 | 0.964761 | `apo` | 396,588 | 0.973228 | STRUCK |
| `VWMACDh_12_26_9` | 395,876 | 395,876 | 0.785590 | `PPO_Hist` | 395,876 | 0.829108 | DISCLOSE |
| `VWMACDs_12_26_9` | 395,912 | 395,912 | 0.860731 | `apo` | 395,912 | 0.899569 (`ppo_PPOs_12_26_9`) | DISCLOSE_GAP |
| `PO_14` (removed) | — | — | 0.901166 | `cfo` | 397,543 | 0.912965 | STRUCK |

- `VFI_130` was constant before #429; it now fires on every defined bar and ships.
- `VWMACD_12_26_9`'s STRUCK verdict is not new: #429 did not change the line. It is
  grandfathered (`docs/gate_e_grandfathered.json`) with its columns unchanged, so no ledger row is
  owed. It restates `apo` on volume-weighted averages.
- `VWMACDs` is disclosed at 0.86 against `apo`; its strongest per-frame median, 0.8996 against
  PPO's signal, sits just under the 0.90 strike line.
- `po` was removed on the owner's decision rather than waived: Widner's oscillator reads the close
  against regression bands, as `cfo` reads it against a regression forecast.

No ledger row is recorded: all three modules are grandfathered with unchanged columns, and the
runs measured a tree that still contained `po`. `po` stays listed in
`docs/gate_e_grandfathered.json`, which is frozen and sha1-pinned, as `halftrend` did after its
removal.

**Owner-owed:** re-run `gate_e_overlap.py` for `vfi` and `vwmacd` on the merged tree, to
confirm the NaN masking moved nothing on the 89 frames, and record their rows if wanted.
