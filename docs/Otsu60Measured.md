# Otsu two-level split of 60 log closes — measured (`otsu_60`)

How cleanly the last 60 log closes fall into a low group and a high group (a step or a two-level
range) versus one even spread. From a screen of astronomy light-curve feature libraries
(2026-11-30), applied here to prices. PandasTa issue #502, OTSU-60.

**Status: Gates A-E measured below, all three columns SHIP. Gate F: this repo's named test
modules only (below); both repos' whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/otsu_60.py`, three columns `OTSU_ETA2_{length}`,
`OTSU_GAP_{length}`, `OTSU_LOWSHARE_{length}` (default `OTSU_ETA2_60`, `OTSU_GAP_60`,
`OTSU_LOWSHARE_60`), all dimensionless and scale-free. Tests: `tests/test_otsu_60.py` (18).
Numbers: `python docs/measure_otsu_60.py` and `python docs/measure_otsu_60_cpu.py`. Environment:
Python 3.11, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-07.

## Formula

    x_t                = ln(close_t), the last N = 60 closes
    s_1 <= .. <= s_N   = x sorted ascending
    for k = 1 .. N-1 with s_k < s_(k+1):
        B_k = (k * (N - k) / N**2) * (mean(s_(k+1)..s_N) - mean(s_1..s_k))**2
    k*                 = argmax B_k, smallest k on a tie
    OTSU_ETA2_60       = B_k* / population_variance(x)   (ddof=0)
    OTSU_GAP_60        = (mean_hi - mean_lo at k*) / population_sd(x)
    OTSU_LOWSHARE_60   = k* / N

Source: Otsu, N. (1979), "A Threshold Selection Method from Gray-Level Histograms", IEEE
Transactions on Systems, Man, and Cybernetics 9(1): 62-66 (metadata confirmed in Crossref, DOI
10.1109/TSMC.1979.4310076) — picks the single threshold that maximises the between-class
variance. Read as `OtsuSplit` in the feets library (MIT, github.com/quatrope/feets,
`ext_otsu_split.py`), whose docstring describes the split, returns the lowest threshold on ties,
and cites the same paper. **feets is not installed in this worktree and web access is
unavailable**, so this module is built from the formula restated in the issue body directly, and
is not a read of feets' own code — its existence and licence are cited per the issue's own words
("Library code... existence, not evidence"), nothing more.

Departures from feets, all the issue-writer's choice: the library's outputs are raw magnitude
units, the three scale-free forms here are not; the exact sorted-split search (no histogram
bins); a fixed 60-close window; the three outputs; the rule that a split cannot separate two
equal values; NaN for a flat window.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library this worktree can read.
`tests/test_otsu_60.py::test_matches_an_independent_loop_oracle` checks the module against an
independent, module-free Python loop (`_oracle`, straight from the issue's formula: no
`sliding_window_view`, no `np.sort`/`np.cumsum`) at lengths 3, 5, 10, 60 over a 300-bar walk.
`python docs/measure_otsu_60.py` section C:

| length=60, n=300 walk | nan masks match | n compared | max\|diff\| |
|---|---|---|---|
| `OTSU_ETA2_60` | yes | 241 | 5.43e-14 |
| `OTSU_GAP_60` | yes | 241 | 6.93e-14 |
| `OTSU_LOWSHARE_60` | yes | 241 | 0.0 (exact: `k*/N` with small integers) |

**Tie-break fixture** (`tests/test_otsu_60.py::test_tie_break_takes_the_smallest_k`): for N=3
there are exactly two candidates, k=1 and k=2=N-1, and an arithmetic progression of three values
(`ln(close) = -1, 0, 1`) is symmetric under reflection, so `B_1 == B_2` exactly — a genuine tie.
Hand-computed: `B_1 = B_2 = (1*2/9) * 1.5**2 = 0.5`, `var_pop(-1,0,1) = 2/3`, so
`OTSU_ETA2_3 = 0.75`, `OTSU_GAP_3 = 1.5 / sqrt(2/3) = 1.8371173070873832`,
`OTSU_LOWSHARE_3 = 1/3` (the smaller tied k, not 2/3). Module output
(`python docs/measure_otsu_60.py` section C): `OTSU_LOWSHARE_3=0.3333333333333333`,
`OTSU_ETA2_3=0.7499999999999998`, `OTSU_GAP_3=1.8371173070873832` — matches to float64 rounding.

## Gate B — causality

Future-perturbation sweep (`_reach`, splice `close.iloc[cut:] *= 1.37` at `cut` = 100, 125, ...
and look for any moved bar before `cut`, across all three columns): **0 of 3 frames leak** (a
600-bar walk, a tick-rounded walk, an AR(1) path at phi=0.5 — `python docs/measure_otsu_60.py`
section D).

Mutant: the module's source is read with `inspect.getsource`, its final
`df.name = f"OTSU_{length}"` write is preceded by `df = df.shift(-1)`, and the edited source is
`exec`'d in memory (never a hand copy) — a real one-bar-ahead implementation. Measured, it
disagrees with the real module on **542 of 600 bars** (`OTSU_ETA2_60`, `OTSU_GAP_60`) and
**384 of 600 bars** (`OTSU_LOWSHARE_60`) on the same 600-bar walk (not pinned exactly in the test
itself — this fork's CPU-variant rule says not to pin a moved-bar count — `tests/test_otsu_60.py`
asserts only `>= 1`).

## Gate C — reachability (synthetic; real data is owner-only)

No real-data frame is available in this worktree (the BIST cache lives in the private repo), so
this section is the floor test plus five synthetic 1,500-bar frames, `python docs/measure_otsu_60.py`
section F:

| frame | `OTSU_ETA2_60` fires | min | median | max |
|---|---|---|---|---|
| GBM walk (sigma=2%/bar) | 1,441 / 1,500 | 0.541982 | 0.728664 | 0.899491 |
| tick-rounded walk | 1,441 / 1,500 | 0.542068 | 0.728724 | 0.899470 |
| AR(1), phi=+0.8 (persistent) | 1,441 / 1,500 | 0.516331 | 0.775437 | 0.925067 |
| AR(1), phi=-0.8 (anti-persistent) | 1,441 / 1,500 | 0.556756 | 0.692041 | 0.829089 |
| 50/50 step (two levels, +10%, +-0.1 noise) | 1,441 / 1,500 | 0.548030 | 0.653377 | 0.999605 |

All five fire on every bar once the 60-close window is full (1,500 - 59 = 1,441) and `OTSU_ETA2_60`
takes 1,441 distinct values on every frame (the floor test,
`tests/test_otsu_60.py` has no single `nunique` assertion per column but
`test_gap_is_strictly_positive_and_eta2_is_bounded` and the wiring test together exercise all
three). `OTSU_LOWSHARE_60`'s distinct count is lower (40-59) because it is a ratio of small
integers (`k*/60`), expected and not a defect.

The issue's own worked example — "a window moving in a straight line gives OTSU_ETA2_60 about
0.75 and OTSU_LOWSHARE_60 about 0.5" — is reproduced directly on a low-noise drift (1,500 bars,
sigma=0.05%, drift=0.1%/bar): **median OTSU_ETA2_60 = 0.7534, median OTSU_LOWSHARE_60 = 0.5000**.

NaN rules, each exact and pinned by `tests/test_otsu_60.py`:
* first fired bar is `length - 1` = 59 (`python docs/measure_otsu_60.py` section F: "first fired
  bar: 59"; `test_nan_until_length_closes`).
* a perfectly flat 120-bar window: 0 of 120 bars fire (`test_flat_window_is_nan`) — the issue's
  own "no k qualifies, var_pop = 0" rule, no epsilon floor.
* one bad close (NaN, 0, or a negative value) at bar 100 of a 200-bar, `length=10` frame empties
  exactly the 10 windows that cover it (`test_a_bad_close_poisons_exactly_length_windows`).
* on a clean 600-bar walk, planting one negative close at bar 300 drops `OTSU_ETA2_60`'s fired
  count from 541 to 481 — a loss of exactly **60** (`length`), measured in
  `python docs/measure_otsu_60.py` section F.

## Gate D — scale-free, bit-identical at x8/x64, measured tolerance at x10/x3.7

`x = ln(close / anchor)`, `anchor` the series' own first finite positive close — the device
`eta_60` and `trend_scan` already ship. `B_k`, the group means and both variances are built only
from DIFFERENCES of `x`, invariant to any additive shift in real arithmetic; the ratio-before-log
form additionally makes `x` itself bit-identical under a power-of-two rescale (`(f*c)/(f*anchor)`
cancels the rescale exactly before `log` runs, unlike `log(f*c)` vs `log(c) + log(f)`, which round
differently per `c`). Measured on a 1,500-bar walk and a tick-rounded frame
(`python docs/measure_otsu_60.py` section E):

| frame | factor | `OTSU_ETA2_60` | `OTSU_GAP_60` | `OTSU_LOWSHARE_60` |
|---|---|---|---|---|
| walk | x8 | bit-identical | bit-identical | bit-identical |
| walk | x64 | bit-identical | bit-identical | bit-identical |
| walk | x10 | max\|diff\| 1.38e-14 | max\|diff\| 1.71e-14 | 0.0 (exact) |
| walk | x3.7 | max\|diff\| 1.80e-14 | max\|diff\| 2.89e-14 | 0.0 (exact) |
| tick-rounded | x8 | bit-identical | bit-identical | bit-identical |
| tick-rounded | x64 | bit-identical | bit-identical | bit-identical |
| tick-rounded | x10 | max\|diff\| 1.03e-14 | max\|diff\| 1.47e-14 | 0.0 (exact) |
| tick-rounded | x3.7 | max\|diff\| 1.47e-14 | max\|diff\| 2.66e-14 | 0.0 (exact) |

All NaN masks match at every factor. x10/x3.7 carry ~1e-14 floating-point noise, far inside the
`rtol=1e-9` `tests/test_otsu_60.py::test_scale_free_within_tolerance_otherwise` uses.
`OTSU_LOWSHARE_60` is exact at every factor because it is `k* / length`, a ratio of small
integers unaffected by the log's rounding once `k*` itself is unchanged (confirmed empirically,
not merely argued).

## Gate E — attribution (launcher's run, ledger recorded)

Launcher's run `is502-otsu_60-61130728`, 89 frozen BIST frames, 687 comparators (`compute_all` ∪
`ml_features` manifest), `pandas_ta_src_sha1 423c2c40bb9cbf12861b702a7beb84ac9e6ecd6b`. Recorded
into `docs/gate_e_ledger.csv` via `python docs/gate_e_ledger.py record ... --measured 2026-12-07`.

| column | max\|rho\| | against | n | per-frame max median \|rho\| | verdict |
|---|---|---|---|---|---|
| `OTSU_ETA2_60` | 0.2846 | `ADX` | 393,598 | 0.2742 | SHIP |
| `OTSU_GAP_60` | 0.2206 | `ADX` | 393,598 | 0.2116 | SHIP |
| `OTSU_LOWSHARE_60` | 0.3385 | `SMA_20_Slope_pct_Pctl` | 391,462 | 0.3398 | SHIP |

All three well under the 0.76 ship line (CLAUDE.md Gate E row, `r3-perframe-0.90` band), pooled and
per-frame alike. All three columns ship.

## Rho against the issue's three named comparators (NOT Gate E)

The issue asks to "also report rho against `LEVELSHIFTSIZE_100`, `C22MODE10_100` and
`NM_PRICE_DENSITY_10`." All three are in-repo PandasTa columns, measured directly here rather
than deferred to the private Gate E harness. One 3,000-bar synthetic GBM walk (seed 0,
sigma=2%/bar), `python docs/measure_otsu_60.py` section H (`NM_PRICE_DENSITY_10`'s high/low were
built as `close * 1.002` / `close * 0.998`, since no real OHLC is available in this worktree):

| comparator | rho vs `OTSU_ETA2_60` | rho vs `OTSU_GAP_60` | rho vs `OTSU_LOWSHARE_60` | n |
|---|---|---|---|---|
| `LEVELSHIFTSIZE_100` | 0.2528 | 0.2756 | -0.0544 | 2,901 |
| `C22MODE10_100` | -0.1282 | -0.0805 | -0.0597 | 2,900 |
| `NM_PRICE_DENSITY_10` | 0.2008 | 0.0382 | 0.1014 | 2,941 |

Max\|rho\| observed here is 0.2756 (`OTSU_GAP_60` vs `LEVELSHIFTSIZE_100`), well under CLAUDE.md's
0.76 ship line on this one synthetic walk — plausible, since both read some form of "two-level
jump" in the window, but nowhere near redundant. This is a sanity check on the issue's own
request, measured on ONE synthetic frame, not Gate E and not a ship/revert signal: Gate E's real
decision is the launcher's run against the full 687-comparator production set on the 89 frozen
BIST frames, which may read differently on real price data.

## Cost

400,000-bar synthetic walk, default `length=60`: 616.4 ms, peak 44.3 MB (tracemalloc), 399,941 of
400,000 bars fire (`python docs/measure_otsu_60.py` section I). One sort plus cumulative sums per
chunk of windows (`numpy.lib.stride_tricks.sliding_window_view` + `np.sort` + `np.cumsum`,
chunked at `CHUNK_CELLS = 1 << 18` window cells to bound peak memory, the device
`level_shift_size`/`level_shift_idx` already use) — no per-bar Python loop. Slower than `eta_60`'s
two `rolling()` passes (30.5 ms on the same frame size), expected: a sort per window is
O(length log length) per bar versus `rolling`'s O(1)-amortised update, which is exactly the
issue's own stated cost budget ("O(N log N) per bar").

## CPU variant (CI runner without AVX-512)

`python docs/measure_otsu_60_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2 FMA3`
before numpy is imported (confirmed this machine has all four: `this CPU has: ['AVX2',
'AVX512F', 'AVX512_SKX', 'FMA3']`), then runs the full named test subset in that process: **1
failed (`test_every_indicator_that_needs_a_row_has_one`, naming `['ovlp']`, an unrelated
already-merged indicator — not `otsu_60`), 2341 passed, 7 skipped** — the identical result as the
unrestricted run below. `test_scale_free_bit_identical_at_powers_of_two`
passes bit-exact under the restricted CPU too, because the anchor device cancels the rescale
before any SIMD-width-dependent `log`/`sort` call runs.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent loop oracle matches to ~1e-13; hand tie-break fixture matches to float64 rounding |
| B Causality | pass | 0/3 frames leak; write-index mutant caught (542/384 of 600 bars) |
| C Reachability | pass (synthetic only; real data is owner-only) | 1,441/1,500 fires on five synthetic frames; straight-line drift reproduces the issue's own ~0.75/~0.5 worked example; NaN rules exact |
| D Scale-free | pass, bit-identical at x8/x64, measured tolerance at x10/x3.7 | 0 bars differ at x8/x64 on all three columns; max\|diff\| ~1.8e-14 at x10/x3.7 |
| E Attribution | pass, all three SHIP | max\|rho\| 0.2846 (`OTSU_ETA2_60` vs `ADX`), 0.2206 (`OTSU_GAP_60` vs `ADX`), 0.3385 (`OTSU_LOWSHARE_60` vs `SMA_20_Slope_pct_Pctl`), 89 frames, 687 comparators |
| F Suites | this repo's named modules only (below) | — |

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_otsu_60.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result (after Gate E was recorded for `otsu_60`): 1 failed, 2341 passed, 7 skipped. The one
failure is `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, naming
`['ovlp']` — a different, already-merged indicator (#514) owed its own Gate E row, unrelated to
this port. `otsu_60` no longer appears in that failure's missing list.

`python docs/measure_otsu_60_cpu.py` (the same subset, with `NPY_DISABLE_CPU_FEATURES=AVX512F
AVX512_SKX AVX2 FMA3`): identical result, 1 failed, 2341 passed, 7 skipped (same `['ovlp']`
failure).

`docs/gen_indicator_dictionary.py` was re-run to add `otsu_60`'s row (live-probed, not
hand-typed): it reports a 59-bar warm-up and `SF` (scale-free) on all three columns, matching
Gate D above; it is also listed in the "no transformation needed" table.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Gates A-E are measured, all three columns SHIP; Gate F is the named subset above (whole suites:
the launcher). Done when per the issue: shipped through Gates A-F.
