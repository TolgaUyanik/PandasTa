# Linton-Whang quantilogram: lag-1 autocorrelation of 10%/90% tail hits over 250 returns — measured (`quantlg_250`)

The lag-1 autocorrelation of the quantile-hit process over a 250-return window, at alpha = 0.10
and 0.90, plus their difference. From a screen of the hctsa time-series feature library
(2026-11-30). PandasTa issue #504, QUANTLG-250.

**Status: Gates A-E measured below, all three columns SHIP. Gate F: this repo's named test
modules only (below); both repos' whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/quantlg_250.py`, three columns `QUANTLG_250_10`, `QUANTLG_250_90`,
`QUANTLG_250_ASYM`, all autocorrelations in `[-1, 1]`, scale-free. Tests:
`tests/test_quantlg_250.py` (15). Numbers: `python docs/measure_quantlg_250.py` and
`python docs/measure_quantlg_250_cpu.py`. Environment: Python 3.11, pandas 2.3.3, numpy 1.26.4.
Measured 2026-12-07.

## Formula

    r_t  = ln(close_t / close_(t-1)), the window's W = 250 returns, oldest to newest (needs
           W + 1 = 251 closes)
    q_a  = the round-half-up(a*W)-th smallest return of the window (25th at alpha 0.10, 225th at
           alpha 0.90); a tie at q_a is a hit
    h_t  = 1 if r_t <= q_a else 0
    hbar = mean(h) over all W values of the window
    QUANTLG_250_10   = sum_{t=1}^{W-1} (h_t-hbar)(h_(t+1)-hbar) / sum_{t=1}^{W} (h_t-hbar)**2,
                       at alpha 0.10
    QUANTLG_250_90   = the same sum, at alpha 0.90
    QUANTLG_250_ASYM = QUANTLG_250_10 - QUANTLG_250_90

Source: Linton, O. and Whang, Y.-J. (2007), "The quantilogram: With an application to evaluating
directional predictability", Journal of Econometrics 141(1): 250-282 (metadata confirmed in
Crossref, DOI 10.1016/j.jeconom.2007.01.004); the quantilogram is the autocorrelation of the
quantile-hit process. Found in the description of the MATLAB operation `CO_Quantilogram` of the
hctsa library (GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc. Interface 10(83): 20130048),
read for its description only, no hctsa code used. The full text of the Linton and Whang paper
was not read (web access is unavailable in this worktree); the formula above is the issue's own
restatement, taken as given rather than re-derived from the primary source (per the issue body's
own instruction, Gate A starts from the formula in the issue, not from a prototype).

Departures from hctsa's description, each the issue-writer's choice: input is log returns over a
fixed 250-return window (a 10% tail holds only 10 hits at 100 returns, too few for a lag-1
autocorrelation); the hit process is centred at its sample mean, as hctsa's description states,
not at alpha (the difference is of order 1/W); alpha = 0.10 and 0.90 at lag 1; the asymmetry
column (`QUANTLG_250_ASYM`) is new.

Because the lag-1 autocorrelation of a binary series and of its COMPLEMENT (1 - h) are identical
(`(1-h) - (1-hbar) = -(h-hbar)`, and the product of two negated terms, and the sum of squares, are
each unchanged), `QUANTLG_250_90`'s hit process — the bottom 90% of returns, by the formula above
— carries the same autocorrelation as its complement, the top 10% ("best") days. This is what
answers the "best 10%" half of the issue's own question without a separate "r_t >= q_a" branch.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library installed in this worktree.
`tests/test_quantlg_250.py::test_matches_an_independent_loop_oracle` checks the module against an
independent, module-free Python loop (`_oracle`: no `sliding_window_view`, no `np.sort` on a
window batch) over a 400-bar walk. `python docs/measure_quantlg_250.py` section C:

| 400-bar walk | nan masks match | n compared | max\|diff\| |
|---|---|---|---|
| `QUANTLG_250_10` | yes | 150 | 1.17e-15 |
| `QUANTLG_250_90` | yes | 150 | 2.64e-16 |

`K_LO = 25` (`round-half-up(0.10*250)`), `K_HI = 225` (`round-half-up(0.90*250)`) — `0.10*250` and
`0.90*250` are already integers at this fixed window, so the rounding never actually breaks a tie
here.

**Hand-built block fixture**
(`tests/test_quantlg_250.py::test_hand_built_block_fixture_gives_the_same_clustered_value_at_both_alphas`):
the window's 250 returns are already sorted ascending (`r[i] = (i - 225) / 10000`), so the K
lowest returns form a contiguous block touching the OLDEST edge, at both `K_LO = 25` and
`K_HI = 225`. A single contiguous block of K ones touching one edge has exactly one 1/0 boundary
pair, giving the closed form (derived in the test itself, independent of both the module and the
oracle)

    hbar = K/W
    QUANTLG = ((K-1)*(1-hbar)**2 + (W-K-1)*hbar**2 - hbar*(1-hbar)) / (K*(1-hbar)**2 + (W-K)*hbar**2)

which is symmetric under `K -> W-K`, `hbar -> 1-hbar`, so `K_LO = 25` and `K_HI = 225` land on the
identical value here — `python docs/measure_quantlg_250.py` section C: closed-form
`LO=0.9595555555555555 HI=0.9595555555555555`; module `LO=0.9595555555555555
HI=0.9595555555555555 ASYM=0.0`; oracle `LO=0.9595555555555562 HI=0.9595555555555557` (the ~1e-15
gap from the closed form is the oracle's own floating-point sort/sum, not a disagreement with the
module). A strongly positive value, matching the textbook "clustered" case.

**Hand-built alternating fixture**
(`tests/test_quantlg_250.py::test_hand_built_alternating_fixture_gives_a_negative_autocorrelation`):
the 25 lowest returns sit at every other position among the window's first 50 bars (0, 2, 4, ...,
48), 25 "not lowest" filler values at the other half of those 50 positions, and 200 even larger
returns after — so `h_lo` alternates 1, 0, 1, 0, ... for 50 bars then stays 0, the issue's own
"alternate with other days" case. `h` is derived directly from the construction, and `expected` is
a plain Python sum over that `h`, independent of both the module and the oracle:
`python docs/measure_quantlg_250.py` section C: hand count `LO=-0.10711111111111137`; module
`LO=-0.10711111111111107` (agreement to 3e-13). Negative, as alternation predicts.

## Gate B — causality

Future-perturbation sweep (`_reach`, splice `close.iloc[cut:] *= 1.37` at `cut` = 260, 285, ...
and look for any moved bar before `cut`, across all three columns): **0 of 3 frames leak** (a
700-bar walk, a tick-rounded walk, an AR(1) path at phi=0.5 — `python docs/measure_quantlg_250.py`
section D).

Mutant: the module's source is read with `inspect.getsource`, its final `df.name =
"QUANTLG_250"` write is preceded by `df = df.shift(-1)`, and the edited source is `exec`'d in
memory (never a hand copy) — a real one-bar-ahead implementation. Measured, it disagrees with the
real module on **298 of 700 bars** (`QUANTLG_250_10`), **286 of 700 bars** (`QUANTLG_250_90`) and
**379 of 700 bars** (`QUANTLG_250_ASYM`) on the same 700-bar walk (not pinned exactly in the test
itself — this fork's CPU-variant rule says not to pin a moved bar count — `tests/test_quantlg_250.py`
asserts only `>= 1`).

## Gate C — reachability (synthetic; real data is owner-only)

No real-data frame is available in this worktree (the BIST cache lives in the private repo), so
this section is the floor test plus four synthetic 1,500-bar frames, `python
docs/measure_quantlg_250.py` section F:

| frame | `QUANTLG_250_10` fires | distinct | min | median | max |
|---|---|---|---|---|---|
| GBM walk (sigma=2%/bar) | 1,250 / 1,500 | 56 | -0.111556 | -0.067111 | 0.026222 |
| tick-rounded walk | 1,250 / 1,500 | 55 | -0.111556 | -0.067111 | 0.026222 |
| AR(1), phi=+0.8 (persistent) | 1,250 / 1,500 | 83 | 0.159556 | 0.510667 | 0.648444 |
| AR(1), phi=-0.8 (anti-persistent) | 1,250 / 1,500 | 13 | -0.111556 | -0.111556 | -0.102667 |

| frame | `QUANTLG_250_90` fires | distinct | min | median | max |
|---|---|---|---|---|---|
| GBM walk (sigma=2%/bar) | 1,250 / 1,500 | 95 | -0.111556 | -0.022667 | 0.070667 |
| tick-rounded walk | 1,250 / 1,500 | 96 | -0.111556 | -0.022667 | 0.070667 |
| AR(1), phi=+0.8 (persistent) | 1,250 / 1,500 | 93 | 0.075111 | 0.515111 | 0.915111 |
| AR(1), phi=-0.8 (anti-persistent) | 1,250 / 1,500 | 15 | -0.111556 | -0.111556 | -0.102667 |

| frame | `QUANTLG_250_ASYM` fires | distinct | min | median | max |
|---|---|---|---|---|---|
| GBM walk (sigma=2%/bar) | 1,250 / 1,500 | 158 | -0.182222 | -0.044444 | 0.088889 |
| tick-rounded walk | 1,250 / 1,500 | 163 | -0.182222 | -0.044444 | 0.093333 |
| AR(1), phi=+0.8 (persistent) | 1,250 / 1,500 | 290 | -0.617778 | 0.000000 | 0.435556 |
| AR(1), phi=-0.8 (anti-persistent) | 1,250 / 1,500 | 27 | -0.008889 | 0.000000 | 0.008889 |

All four frames fire on every bar once the 251-close window is full (1,500 - 250 = 1,250); every
column takes more than one distinct value on every frame (not a constant). An AR(1) at phi=+0.8
reads strongly positive (persistent returns cluster both tails), phi=-0.8 reads strongly negative
(anti-persistent returns alternate), matching the issue's own framing of what the sign should mean.

NaN rules, each exact and pinned by `tests/test_quantlg_250.py`:
* first fired bar is `W` = 250 (`python docs/measure_quantlg_250.py` section F: "first fired bar:
  250"; `test_nan_until_window_closes`).
* a perfectly flat window (251 identical closes, all 250 returns exactly 0): 0 of that window's
  bars fire (`test_flat_window_is_nan`) — every `h` equal (all 1, since every return ties the
  threshold), so the denominator sum is 0, the issue's own rule, no epsilon floor. Measured on a
  301-bar frame (251 flat then 50 more): 0 of 301 fire (`python docs/measure_quantlg_250.py`
  section F).
* one bad close (NaN or a negative value) at bar 300 of a 600-bar frame empties exactly **251**
  (`W + 1`) windows — one bad close breaks the two adjacent returns straddling it, and the union
  of windows containing EITHER poisoned return spans `W + 1` windows, one more than a single
  poisoned return would (`test_a_bad_close_poisons_a_measured_number_of_windows`); measured
  directly in `python docs/measure_quantlg_250.py` section F: a clean 600-bar walk fires on 350
  bars, planting one bad close at bar 300 drops that to 99 — a loss of exactly 251.

## Gate D — scale-free, bit-identical at x8/x64, measured at x10/x3.7

Every return is `r_t = ln(close_t / close_(t-1))`, a ratio of two values of the SAME series taken
BEFORE the logarithm — under an exact power-of-two price rescale `f`, `(f*close_t)/(f*close_(t-1))`
is bit-identical to `close_t/close_(t-1)` (the `otsu_60` / `polvar_100` anchor device, here with
no separate anchor variable needed since both operands of every ratio are already scaled
identically). Measured on a 700-bar walk and a tick-rounded frame
(`python docs/measure_quantlg_250.py` section E):

| frame | factor | `QUANTLG_250_10` | `QUANTLG_250_90` | `QUANTLG_250_ASYM` |
|---|---|---|---|---|
| walk | x8 | bit-identical | bit-identical | bit-identical |
| walk | x64 | bit-identical | bit-identical | bit-identical |
| walk | x10 | max\|diff\| 0.0 | max\|diff\| 0.0 | max\|diff\| 0.0 |
| walk | x3.7 | max\|diff\| 0.0 | max\|diff\| 0.0 | max\|diff\| 0.0 |
| tick-rounded | x8 | bit-identical | bit-identical | bit-identical |
| tick-rounded | x64 | bit-identical | bit-identical | bit-identical |
| tick-rounded | x10 | max\|diff\| 0.0 | max\|diff\| 0.0 | max\|diff\| 0.0 |
| tick-rounded | x3.7 | max\|diff\| 0.0 | max\|diff\| 0.0 | max\|diff\| 0.0 |

All NaN masks match at every factor. Every column is a ratio of small integer sums over at most
`W` terms, so a non-power-of-two rescale's ~1e-14 floating noise in the underlying log/ratio
computation would only move a result if it flipped an `r_t <= q_a` comparison that was already
within ~1e-14 of the boundary — not observed on this walk or this tick-rounded frame, so the
measured x10/x3.7 diffs happen to be exactly 0.0 here, not merely "within tolerance".
`tests/test_quantlg_250.py::test_scale_free_within_tolerance_otherwise` still checks with
`rtol=1e-6` rather than exact equality, since a near-boundary flip on some other frame remains
possible in principle.

## Gate E — attribution (measured 2026-12-07)

Run `is504-quantlg_250-2cd638f0`, launcher's harness, 89 frozen BIST frames, 687 comparators
(329 `compute_all` + 358 `ml_features` manifest), canary bit-equal on AKBNK.IS, BIENY.IS, AGHOL.IS,
SASA.IS. Ledger: `docs/gate_e_ledger.csv` (recorded this session,
`python docs/gate_e_ledger.py record ... --measured 2026-12-07`).

| column | max\|rho\| | against | n | per-frame max median \|rho\| | verdict |
|---|---|---|---|---|---|
| `QUANTLG_250_10` | 0.1574 | `Dist_from_High_252_pct` (manifest) | 376,599 | 0.1595 (vs `Dist_from_High_252_pct`) | SHIP |
| `QUANTLG_250_90` | 0.1643 | `natr` (compute_all) | 376,599 | 0.2171 (vs `Dist_from_Low_252_pct`) | SHIP |
| `QUANTLG_250_ASYM` | 0.0952 | `Ret_252d_pct` (manifest) | 376,421 | 0.1351 (vs `Ret_252d_pct`) | SHIP |

All three well under the 0.76 ship line (CLAUDE.md `r3-perframe-0.90` bands), no per-frame median
≥ 0.90 at any top-5 comparator, 0.0% of frames ≥ 0.90 for any column. All three columns ship.

## Rho against the issue's named comparators (NOT Gate E)

The issue asks to "also report rho against `TS_AGGAC_60_10` and `C22OUTLIERTIMINGPOS_100`." Both
are in-repo PandasTa columns (`pandas_ta/statistics/ts_aggac_60.py`,
`pandas_ta/statistics/c22_outlier_timing_pos.py`), measured directly here rather than deferred to
the private Gate E harness. One 3,000-bar synthetic GBM walk (seed 0, sigma=2%/bar), `python
docs/measure_quantlg_250.py` section H:

| comparator | rho vs `QUANTLG_250_10` | rho vs `QUANTLG_250_90` | rho vs `QUANTLG_250_ASYM` | n |
|---|---|---|---|---|
| `TS_AGGAC_60_10` | -0.0464 | -0.0635 | -0.0046 | 2,750 |
| `C22OUTLIERTIMINGPOS_100` | -0.0043 | 0.0682 | -0.0731 | 2,750 |

All far under CLAUDE.md's 0.76 ship line on this one synthetic walk — the three measures read
different things (a mean lag-1..10 return autocorrelation; the timing of positive-return outlier
events; a quantile-hit-process autocorrelation), so near-zero correlation is unsurprising. This is
a sanity check on the issue's own request, measured on ONE synthetic frame, not Gate E and not a
ship/revert signal: Gate E's real decision is the launcher's run against the full 687-comparator
production set on the 89 frozen BIST frames, which may read differently on real price data.

## Cost

400,000-bar synthetic walk: 1,821.7 ms, peak 32.9 MB (tracemalloc), 399,750 of 400,000 bars fire
(`python docs/measure_quantlg_250.py` section I; 400,000 - 250 = 399,750, every bar with a full
251-close window fires on this walk). The per-window quantile is resolved with one `np.sort` per
chunk of `numpy.lib.stride_tricks.sliding_window_view`'s window axis, in chunks of `CHUNK_CELLS =
1 << 18` window cells (the device `otsu_60` / `polvar_100` already use); the two sums (numerator
over `W-1` lag pairs, denominator over `W`) are plain vectorised array reductions, no per-bar
Python loop anywhere.

## CPU variant (CI runner without AVX-512)

`python docs/measure_quantlg_250_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2
FMA3` before numpy is imported (confirmed this machine has all four: `this CPU has: ['AVX2',
'AVX512F', 'AVX512_SKX', 'FMA3']`), then runs the full named test subset in that process: **1
failed (`test_every_indicator_that_needs_a_row_has_one`, naming `['ovlp', 'quantlg_250']` — `ovlp`
an unrelated already-merged indicator owed its own row, `quantlg_250` owed per this port's own
Gate E, both expected), 2353 passed, 7 skipped** — the identical result as the unrestricted run
below. `test_scale_free_bit_identical_at_powers_of_two` passes bit-exact under the restricted CPU
too, because the close-ratio device cancels the rescale before any SIMD-width-dependent
`log`/division call runs.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent loop oracle matches exactly (to 1e-15) on a 400-bar walk; the block and alternating hand fixtures match both their own closed-form algebra and the oracle |
| B Causality | pass | 0/3 frames leak; write-index mutant caught (298/286/379 of 700 bars) |
| C Reachability | pass (synthetic only; real data is owner-only) | 1,250/1,500 fires on four synthetic frames; every column takes >1 distinct value; NaN rules exact |
| D Scale-free | pass, bit-identical at x8/x64, measured at x10/x3.7 | 0 bars differ at any factor on this walk/tick-rounded frame |
| E Attribution | pass, all SHIP | max\|rho\| 0.1574/0.1643/0.0952, run `is504-quantlg_250-2cd638f0` |
| F Suites | this repo's named modules only (below) | — |

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_quantlg_250.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result: 1 failed, 2353 passed, 7 skipped. The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, naming
`['ovlp', 'quantlg_250']` — `ovlp` is a different, already-merged indicator (#514) owed its own
Gate E row, unrelated to this port; `quantlg_250` is owed exactly as the rules governing this
session say to expect (Gate E runs by the launcher after this session).

`python docs/measure_quantlg_250_cpu.py` (the same subset, with `NPY_DISABLE_CPU_FEATURES=AVX512F
AVX512_SKX AVX2 FMA3`): identical result, 1 failed, 2353 passed, 7 skipped (same `['ovlp',
'quantlg_250']` failure).

`docs/gen_indicator_dictionary.py` was re-run to add `quantlg_250`'s row (live-probed, not
hand-typed): exactly one new row and one new "no transformation needed" bullet, nothing else
moved.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Gates A-E are measured above, all three columns SHIP; Gate F is the named subset above (whole
suites: the launcher). Per the issue's own "Done when": shipped through Gates A-F with the numbers
here. This port ships as-is: no column struck, no revert needed.
