# Goh-Barabasi burstiness of 1.5-sigma-move gaps — measured (`burst_250`)

Whether big moves in the last 250 returns arrive at regular spacing (-1), like a Poisson process
(about 0) or in bursts (toward +1). From a screen of the hctsa time-series feature library
(2026-11-30). PandasTa issue #492.

**Status: Gates A-E cleared, SHIP. Gate F:
this repo's named test modules only (below); both repos' whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/burst_250.py`, one column `BURST_{length}` (default `BURST_250`),
dimensionless, in `[-1, 1]`. Tests: `tests/test_burst_250.py` (18). Numbers:
`python docs/measure_burst_250.py` and `python docs/measure_burst_250_cpu.py`. Environment:
Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-05.

## Formula

    r_t      = LN(close_t / close_(t-1)), t = 1 .. n-1
    window   = r_(T-W+1) .. r_T, W = 250 returns (251 closes)
    mu, sigma = mean, sample sd (ddof=1) of the window's returns
    event at t iff |r_t - mu| >= k * sigma, k = 1.5
    gaps     = differences in bar index between successive events (each >= 1)
    n        = number of gaps = events - 1
    m        = mean(gaps), s = population sd (ddof=0) of gaps
    BURST    = (s - m) / (s + m)
    NaN if n < 5, if sigma == 0, or if s + m == 0; NaN until W + 1 = 251 closes exist

Source: Goh, K.-I. & Barabasi, A.-L., "Burstiness and memory in complex systems", EPL
(Europhysics Letters) 81(4): 48002 (2008), DOI 10.1209/0295-5075/81/48002 (metadata confirmed in
Crossref). The paper defines the statistic on the gaps between successive EVENTS. Found in the
description of hctsa's `DN_Burstiness` (GPL-3.0; Fulcher, Little & Jones 2013, J. R. Soc.
Interface 10(83): 20130048), **read for its description only, no code used**. hctsa applies the
statistic to the raw VALUES, ignoring order; this module follows the paper's own definition on the
gaps between events instead, per the issue. The Kim & Jo (2016) finite-size correction hctsa cites
is **not applied**: its formula and the meaning of its sample size could not be confirmed from the
paper, so the issue does not propose it and neither does this module.

Departures from the issue's wording, all the issue-writer's choice: input is log returns over a
fixed 250-return window; an event is a return at least 1.5 window sd from the window mean (about
13% of bars under a normal law); at least 5 gaps; population sd of the gaps.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library call this worktree can read.

| check | result |
|---|---|
| vs an independent, module-free Python loop (window mean/sd, the threshold, the gap mean/population-sd, the ratio — straight from the formula), two 400-bar walks, length=60 | max\|diff\| 2.220e-16, 2.220e-16; NaN masks equal |
| hand-built window, 40 returns with exactly 6 events at return indices 3, 8, 14, 21, 29, 36 (window positions 2, 7, 13, 20, 28, 35) — expected value computed with plain `numpy` calls on that known event list, independent of the module's sort/diff vectorisation | exact to 1e-12 |
| hand-built window, 30 returns with exactly 4 events (3 gaps, below `MIN_GAPS=5`) | NaN, as required |

`python docs/measure_burst_250.py` reproduces the loop-oracle numbers; the two hand-built windows
live only in `tests/test_burst_250.py` (they pin a specific event layout, not a single printed
number).

## Gate B — causality

Future-splice sweep over 9 offsets (`tests/test_burst_250.py::test_real_module_never_reads_the_future`,
offsets 130–290 step 20, length=60): the real module leaks at **0 of 9** offsets.

A mutant moves the window-to-bar write index one bar earlier (`out[length - 1:length - 1 +
n_windows] = burst` → `out[length - 2:length - 2 + n_windows] = burst`, source read and `exec`'d
in memory, never a hand copy) and is proved live (differs from the real module on the same input).
Under the same splice sweep it leaks at **3 of 9** offsets — strictly positive and never all 9.
This is expected, not a weak test: a one-bar-early write can only ever move exactly ONE row (`J -
1`) per swept offset (every earlier row's window ends before the perturbation and the function
carries no state across bars), so detection at any one offset is coincidence-prone — both sides
can tie at NaN (too few events) or at the same discrete, gap-count-derived ratio. `nm_mmi_250.py`
documents the identical pattern for its own mutants (24/31, 19/31, 20/31 — never all, never zero).
`python docs/measure_burst_250.py`'s Gate B block reproduces both counts.

## Gate C — reachability

Real data (Gate E run `is492-burst_250-5614269b`, `overlap_max.csv`): 376,599 non-NaN of 398,849
pooled bars across the 89 ALTPORT-1 frames, 376,588 of them non-zero; the 22,250 blanks are exactly
89 frames x the 250-bar warm-up. `degenerate.csv` carries no `BURST_250`-is-constant row — its one
row is the comparator `squeeze_SQZ_NO`, itself constant.

Synthetic: a 3,000-bar GBM walk (seed 11, σ=2%/bar), default `length=250`: 2,750 finite (250-bar
warm-up), 911 distinct values, range [-0.2527, 0.3280], 73.64% of bars below 0 (toward regular
spacing) and 26.36% above 0 (toward bursty) — on a pure random walk, most windows land closer to
the "no tendency either way" side than to either extreme, consistent with 1.5-sigma moves under a
normal-ish return distribution rarely clustering strongly within a single 250-bar window
(`python docs/measure_burst_250.py`).

## Gate D — scale-free

Every input is a log price RATIO: `LN((k*a)/(k*b)) = LN(a/b)` is the identical double whenever `k`
is an exactly representable power of two (no rounding at the multiply, so the ratio and its log
are bit-for-bit unchanged) — the same argument `nm_mmi_250.py` and `c22_high_fluctuation.py`
already rely on. Measured on a 3,000-bar walk (`python docs/measure_burst_250.py`):

* x8 / x64 (power-of-two): NaN masks equal, values bit-identical — provable, not just measured.
* x10 / x3.7 (arbitrary positive rescale): NaN masks equal, values **also bit-identical** on this
  walk — not guaranteed for an arbitrary multiplier, since the rescale and the division/log each
  round independently, which could in principle flip an event right at the `k*sigma` boundary and
  move that window's whole gap set; only measured here, not proven.
* `0 < fires < n` and more than one distinct value: 2,750 of 3,000 bars fire, 911 distinct (same
  run as Gate C).

## Rho against the issue's two named comparators (NOT Gate E)

The issue asks to "also report rho against `C22OUTLIERTIMINGPOS_100` and `TS_PEAKS_20_2`". Both
are in-repo PandasTa columns (not engine features), so this is measured directly here. Three
synthetic 3,000-bar GBM walks (`python docs/measure_burst_250.py`), n=2,750 per pair:

| comparator | seed 1 | seed 2 | seed 3 |
|---|---|---|---|
| `C22OUTLIERTIMINGPOS_100` | 0.0165 | -0.0159 | -0.0341 |
| `TS_PEAKS_20_2` | -0.0103 | 0.1468 | 0.0528 |

Max\|ρ\| observed here is 0.1468 (seed 2, `TS_PEAKS_20_2`) — well under CLAUDE.md's 0.76 ship
line. This is a sanity check on the issue's own request, not Gate E and not a ship/revert signal:
Gate E's real decision is the launcher's run against the full 687-comparator production set on the
89 frozen BIST frames.

## Cost

5,000-bar synthetic walk, default `length=250`, best of 5: 52.7 ms. The event mask over the whole
window chunk is one broadcasted comparison; each row's ordered event-position list comes from a
single `np.argsort` on a column-index-or-sentinel key (vectorised across every row at once, the
same device `atten_100.py` uses for its "next extremum" scan); the gap mean/population-sd are read
off that list with one `np.diff` and two masked sums per row — no per-bar or per-event Python loop.

## CPU variant (CI runner without AVX-512)

`python docs/measure_burst_250_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2
FMA3` before numpy is imported, asserts the four features are actually off, and runs
`tests/test_burst_250.py` in that process: 18 passed. Gate A's loop-oracle comparison already
tolerates a last-bit difference (`rtol=1e-12`, not bit equality); none of this module's assertions
pin a bit-equal count across CPU variants.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent Python loop 2.22e-16; hand-built 6-event window exact to 1e-12 (plain numpy, independent of the module's own sort/diff trick); hand-built 4-event window correctly NaN |
| B Causality | pass | real module 0/9 offsets leak; write-index mutant live and leaks 3/9 (strictly positive, expected pattern per Gate B above) |
| C Reachability | pass | 376,599/398,849 real bars fire (89 frames, 22,250 = 89 x 250 warm-up blanks); synthetic 2,750/3,000, 911 distinct, range [-0.2527, 0.3280] |
| D Scale-free | pass | x8/x64 bit-identical (provable); x10/x3.7 measured bit-identical on this walk, not guaranteed |
| E Attribution | **SHIP** | max\|ρ\| 0.1756 vs `ROLLING_LOW_250` (compute_all, n=376,599); per-frame max median \|ρ\| 0.1760 vs `Swing_Range_pct`, 0/89 frames ≥0.90 |
| F Suites | this repo's named modules only (below) | — |

## Gate E

Run `is492-burst_250-5614269b` (launcher, 2026-12-05), 89 BIST frames, 687 comparators
(329 `compute_all` + 358 `ml_features` manifest), 398,849 pooled bars, n=376,599 co-finite:

| column | max\|ρ\| | against | n | per-frame max median \|ρ\| | per-frame against | per-frame frames ≥0.90 | verdict |
|---|---|---|---|---|---|---|---|
| `BURST_250` | 0.1756 | `ROLLING_LOW_250` (compute_all) | 376,599 | 0.1760 | `Swing_Range_pct` | 0/89 (0.0%) | **SHIP** |

Against the compute_all-only and manifest-only splits separately: max\|ρ\| 0.1756 vs
`ROLLING_LOW_250` (compute_all), 0.1755 vs `Stop_2ATR_pct` (manifest). Both splits and the pooled
figure land in the same SHIP band (< 0.76). Recorded: `docs/gate_e_ledger.csv`.

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_burst_250.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result (receipt session, after the Gate E row was recorded): 1 failed, 2117 passed, 7 skipped. The
one failure is `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, now
naming only `['ovlp']` — `burst_250` has its row. `ovlp` is pre-existing and unrelated (named the
same way in `docs/AttenMeasured.md`'s own Gate F section, an earlier port on this same `dev`
history); it is not touched here and is out of this port's file scope.

`python docs/measure_burst_250_cpu.py` (the CPU-feature variant of the same module): 18 passed,
0 failed.

`docs/gen_indicator_dictionary.py` was re-run to add `burst_250`'s row (live-probed, not
hand-typed): it reports a 250-bar warm-up and `SF` (scale-free), matching Gate D above.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Gate E measured SHIP (above), ledger row recorded. Remaining, launcher-only:

1. Launcher runs both repos' whole suites in clean worktrees.
