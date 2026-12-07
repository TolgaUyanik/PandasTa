# Wessel POLVAR: share of runs of calm or large moves in 100 bars — measured (`polvar_100`)

The share of the last 99 steps that start a non-overlapping run of 4 calm steps (`POLVAR_100_LO`)
or of 4 large steps (`POLVAR_100_HI`). From a screen of the hctsa time-series feature library
(2026-11-30). PandasTa issue #503, POLVAR-100.

**Status: Gates A-D measured below, both columns pending Gate E. Gate E: pending, run by
issue-solver after this session. Gate F: this repo's named test modules only (below); both
repos' whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/polvar_100.py`, two columns `POLVAR_100_LO`, `POLVAR_100_HI`, both
dimensionless proportions in `[0, 0.25]`, scale-free. Tests: `tests/test_polvar_100.py` (15).
Numbers: `python docs/measure_polvar_100.py` and `python docs/measure_polvar_100_cpu.py`.
Environment: Python 3.11, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-07.

## Formula

    x_i    = ln(close_i), the last W = 100 closes
    r_t    = x_t - x_(t-1), t = 1 .. N = 99, oldest to newest
    sigma  = sample sd (ddof=1) of the 99 steps r_t
    c_t    = 1 if |r_t| >= d * sigma else 0, d = 1.0
    scan, anchored at the oldest step, greedy and non-overlapping, for symbol s in {0, 1}:
        i = 1; while i <= N-D+1: if c_i .. c_(i+D-1) all equal s, count a match and set
        i = i + D; else i = i + 1.
    POLVAR_100_LO = (matches, s=0) / N
    POLVAR_100_HI = (matches, s=1) / N
    D = 4, N = 99

Source: Wessel, Ziehmann, Kurths, Meyerfeldt, Schirdewan and Voss (2000), "Short-term forecasting
of life-threatening cardiac arrhythmias based on symbolic dynamics and finite-time growth rates",
Physical Review E 61(1): 733-739 (metadata confirmed in Crossref, DOI 10.1103/PhysRevE.61.733).
The measure is cited to this paper by the description of hctsa's `MD_PolVar` (GPL-3.0; Fulcher,
Little and Jones 2013, J. R. Soc. Interface 10(83): 20130048), which hedges that this "may be" the
first mention; read for its description only, no hctsa code used. The full text of the Wessel et
al. paper was not read (web access is unavailable in this worktree); the formula above is the
issue's own restatement, taken as given rather than re-derived from the primary source (per the
issue body's own instruction, Gate A starts from the formula in the issue, not from a prototype).

Departures from hctsa's description, each the issue-writer's choice: steps are absolute LOG
returns on close, not raw millisecond RR-interval differences; the threshold is `d = 1.0` times
the window's own step sd (the source paper/hctsa use a fixed millisecond threshold); run length
`D = 4`, not the classical 6 ("the classical 6 gives few matches in 99 steps"); the greedy
non-overlapping scan anchored at the oldest step, as hctsa's description states; hctsa counts both
symbols in one scan, here each is its own column. The scan can change by one match when the window
slides one bar (each window's scan is anchored at its own oldest step, not globally) — accepted
per the issue; an overlapping count is not proposed.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library installed in this worktree.
`tests/test_polvar_100.py::test_matches_an_independent_loop_oracle` checks the module against an
independent, module-free Python loop (`_oracle`: no `sliding_window_view`, no `_greedy_counts`)
over a 300-bar walk. `python docs/measure_polvar_100.py` section C:

| 300-bar walk | nan masks match | n compared | max\|diff\| |
|---|---|---|---|
| `POLVAR_100_LO` | yes | 201 | 0.0 |
| `POLVAR_100_HI` | yes | 201 | 0.0 |

**Hand-built boundary fixture**
(`tests/test_polvar_100.py::test_hand_built_run_boundary_fixture`): 99 steps, the first 8 of
magnitude 5.0 and the remaining 91 of magnitude 0.0. `sigma` (ddof=1) of this array is
`1.369635672688864`, strictly between 0.0 and 5.0, so every step codes unambiguously: the first 8
code 1 ("large"), the rest code 0 ("calm") — `python docs/measure_polvar_100.py` section C:
`code[:12]=[1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0]`, `code[-4:]=[0, 0, 0, 0]`. The scan for symbol 1
finds exactly two back-to-back runs at the start (positions 0-3, 4-7), then nothing else
(`POLVAR_100_HI = 2/99`); the scan for symbol 0 cannot start until position 8 (positions 0-7 code
1, not 0) and then packs 22 consecutive non-overlapping runs into the remaining 91-zero tail
(positions 8, 12, ..., 92 — the last start still satisfying `i <= N-D=95`), `POLVAR_100_LO =
22/99`. Module output: `POLVAR_100_LO=0.2222222222222222`, `POLVAR_100_HI=0.020202020202020204` —
matches both the hand count (`22/99`, `2/99`) and the independent oracle exactly. This fixture
specifically exercises the greedy jump crossing a symbol boundary, which a random walk explores
only by chance.

## Gate B — causality

Future-perturbation sweep (`_reach`, splice `close.iloc[cut:] *= 1.37` at `cut` = 150, 175, ... and
look for any moved bar before `cut`, across both columns): **0 of 3 frames leak** (a 600-bar walk,
a tick-rounded walk, an AR(1) path at phi=0.5 — `python docs/measure_polvar_100.py` section D).

Mutant: the module's source is read with `inspect.getsource`, its final `df.name = "POLVAR_100"`
write is preceded by `df = df.shift(-1)`, and the edited source is `exec`'d in memory (never a
hand copy) — a real one-bar-ahead implementation. Measured, it disagrees with the real module on
**115 of 600 bars** (`POLVAR_100_LO`) and **23 of 600 bars** (`POLVAR_100_HI`) on the same 600-bar
walk (not pinned exactly in the test itself — this fork's CPU-variant rule says not to pin a moved
bar count — `tests/test_polvar_100.py` asserts only `>= 1`).

## Gate C — reachability (synthetic; real data is owner-only)

No real-data frame is available in this worktree (the BIST cache lives in the private repo), so
this section is the floor test plus four synthetic 1,500-bar frames, `python
docs/measure_polvar_100.py` section F:

| frame | `POLVAR_100_LO` fires | distinct | min | median | max |
|---|---|---|---|---|---|
| GBM walk (sigma=2%/bar) | 1,401 / 1,500 | 14 | 0.010101 | 0.080808 | 0.141414 |
| tick-rounded walk | 1,401 / 1,500 | 14 | 0.010101 | 0.080808 | 0.141414 |
| AR(1), phi=+0.8 (persistent) | 1,401 / 1,500 | 11 | 0.050505 | 0.111111 | 0.151515 |
| AR(1), phi=-0.8 (anti-persistent) | 1,401 / 1,500 | 12 | 0.060606 | 0.111111 | 0.171717 |

| frame | `POLVAR_100_HI` fires | distinct | min | median | max |
|---|---|---|---|---|---|
| GBM walk (sigma=2%/bar) | 1,401 / 1,500 | 5 | 0.000000 | 0.010101 | 0.040404 |
| tick-rounded walk | 1,401 / 1,500 | 5 | 0.000000 | 0.010101 | 0.040404 |
| AR(1), phi=+0.8 (persistent) | 1,401 / 1,500 | 9 | 0.010101 | 0.030303 | 0.090909 |
| AR(1), phi=-0.8 (anti-persistent) | 1,401 / 1,500 | 8 | 0.000000 | 0.040404 | 0.070707 |

All four fire on every bar once the 100-close window is full (1,500 - 99 = 1,401); both columns
take more than one distinct value on every frame (not a constant), confirmed by
`tests/test_polvar_100.py::test_proportions_are_bounded_by_one_over_d` and the hand fixture above
together with the oracle test.

NaN rules, each exact and pinned by `tests/test_polvar_100.py`:
* first fired bar is `W - 1` = 99 (`python docs/measure_polvar_100.py` section F: "first fired
  bar: 99"; `test_nan_until_window_closes`).
* a perfectly flat 150-bar window: 0 of 150 bars fire (`test_flat_window_is_nan`) — the issue's
  own "sd = 0" rule, no epsilon floor.
* one bad close (NaN, 0, or a negative value) at bar 150 of a 300-bar frame empties exactly the
  100 windows that cover it (`test_a_bad_close_poisons_exactly_w_windows`); measured directly in
  `python docs/measure_polvar_100.py` section F: a clean 300-bar walk fires 201 of 201 possible
  bars, planting one negative close at bar 150 drops that to 101 — a loss of exactly **100**
  (`W`).

## Gate D — scale-free, bit-identical at x8/x64, measured at x10/x3.7

Every step is `r_t = ln(close_t / anchor) - ln(close_(t-1) / anchor)`, `anchor` the window's own
first close — the `mpdisc_250` / `otsu_60` device. Diffing cancels any additive shift of the logs
exactly in real arithmetic; the ratio-before-log form additionally makes each log itself
bit-identical under a power-of-two price rescale (`(f*c)/(f*anchor)` cancels the rescale exactly
before `log` runs). Measured on a 1,500-bar walk and a tick-rounded frame
(`python docs/measure_polvar_100.py` section E):

| frame | factor | `POLVAR_100_LO` | `POLVAR_100_HI` |
|---|---|---|---|
| walk | x8 | bit-identical | bit-identical |
| walk | x64 | bit-identical | bit-identical |
| walk | x10 | max\|diff\| 0.0 | max\|diff\| 0.0 |
| walk | x3.7 | max\|diff\| 0.0 | max\|diff\| 0.0 |
| tick-rounded | x8 | bit-identical | bit-identical |
| tick-rounded | x64 | bit-identical | bit-identical |
| tick-rounded | x10 | max\|diff\| 0.0 | max\|diff\| 0.0 |
| tick-rounded | x3.7 | max\|diff\| 0.0 | max\|diff\| 0.0 |

All NaN masks match at every factor. Both columns are ratios of small integer match counts over
99, so a non-power-of-two rescale's ~1e-14 floating noise in the underlying log/sd computation
would only move a result if it flipped a `|r_t| >= d*sigma` comparison that was already within
~1e-14 of the boundary — not observed on this walk or this tick-rounded frame, so the measured
x10/x3.7 diffs happen to be exactly 0.0 here, not merely "within tolerance".
`tests/test_polvar_100.py::test_scale_free_within_tolerance_otherwise` still checks with
`rtol=1e-9` rather than exact equality, since a near-boundary flip on some other frame remains
possible in principle.

## Gate E — attribution (owed)

Gate E: pending, run by issue-solver after this session. The launcher's run will attribute both
columns against the 89 frozen BIST frames and 687 comparators per CLAUDE.md's Gate E harness; this
session cannot run it (private engine, no `../Backtesting` access per the rules governing this
session).

## Rho against the issue's named comparator (NOT Gate E)

The issue asks to "also report rho against `C22STRETCHDEC_100`." That is an in-repo PandasTa
column (`pandas_ta/statistics/c22_stretch_decreasing.py`, catch22/hctsa longest run of falling
returns), measured directly here rather than deferred to the private Gate E harness. One 3,000-bar
synthetic GBM walk (seed 0, sigma=2%/bar), `python docs/measure_polvar_100.py` section H:

| comparator | rho vs `POLVAR_100_LO` | rho vs `POLVAR_100_HI` | n |
|---|---|---|---|
| `C22STRETCHDEC_100` | 0.0643 | -0.0827 | 2,900 |

Both far under CLAUDE.md's 0.76 ship line on this one synthetic walk — the two measures read
different things (longest run of strictly falling returns vs. a share of runs of calm/large
*absolute* steps), so near-zero correlation is unsurprising. This is a sanity check on the issue's
own request, measured on ONE synthetic frame, not Gate E and not a ship/revert signal: Gate E's
real decision is the launcher's run against the full 687-comparator production set on the 89
frozen BIST frames, which may read differently on real price data.

## Cost

400,000-bar synthetic walk: 10,310.9 ms, peak 21.3 MB (tracemalloc), 399,901 of 400,000 bars fire
(`python docs/measure_polvar_100.py` section I; 400,000 - 99 = 399,901, every bar with a full
window fires on this walk). The per-window step array and threshold comparison are built with
`numpy.lib.stride_tricks.sliding_window_view` in chunks of `CHUNK_CELLS = 1 << 18` window cells
(the device `otsu_60` / `level_shift_size` already use); the greedy non-overlapping scan itself is
resolved by a Python-level loop per window over that window's own run-start candidates
(`_greedy_counts`), which is the slower part of this module compared to `otsu_60`'s pure-numpy
sort-and-cumsum (616 ms on the same 400,000-bar size) — the sequential "jump by D on a match"
dependency is not vectorisable across a single window's own position axis, only across windows,
which this module already does via chunking.

## CPU variant (CI runner without AVX-512)

`python docs/measure_polvar_100_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2
FMA3` before numpy is imported (confirmed this machine has all four: `this CPU has: ['AVX2',
'AVX512F', 'AVX512_SKX', 'FMA3']`), then runs the full named test subset in that process: **1
failed (`test_every_indicator_that_needs_a_row_has_one`, naming `['ovlp', 'polvar_100']` — `ovlp`
an unrelated already-merged indicator owed its own row, `polvar_100` owed per this port's own Gate
E, both expected), 2339 passed, 7 skipped** — the identical result as the unrestricted run below.
`test_scale_free_bit_identical_at_powers_of_two` passes bit-exact under the restricted CPU too,
because the anchor device cancels the rescale before any SIMD-width-dependent `log`/`diff` call
runs.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent loop oracle matches exactly on a 300-bar walk; hand boundary fixture matches both the hand count and the oracle exactly |
| B Causality | pass | 0/3 frames leak; write-index mutant caught (115/23 of 600 bars) |
| C Reachability | pass (synthetic only; real data is owner-only) | 1,401/1,500 fires on four synthetic frames; both columns take >1 distinct value; NaN rules exact |
| D Scale-free | pass, bit-identical at x8/x64, measured at x10/x3.7 | 0 bars differ at any factor on this walk/tick-rounded frame |
| E Attribution | pending | run by issue-solver after this session |
| F Suites | this repo's named modules only (below) | — |

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_polvar_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result: 1 failed, 2339 passed, 7 skipped. The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, naming
`['ovlp', 'polvar_100']` — `ovlp` is a different, already-merged indicator (#514) owed its own
Gate E row, unrelated to this port; `polvar_100` is owed exactly as the rules governing this
session say to expect (Gate E runs by the launcher after this session).

`python docs/measure_polvar_100_cpu.py` (the same subset, with `NPY_DISABLE_CPU_FEATURES=AVX512F
AVX512_SKX AVX2 FMA3`): identical result, 1 failed, 2339 passed, 7 skipped (same `['ovlp',
'polvar_100']` failure).

`docs/gen_indicator_dictionary.py` was re-run to add `polvar_100`'s row (live-probed, not
hand-typed); see the next section for its own confirmation.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Gates A-D are measured above; Gate E is owed (recorded by a later receipt session once the
launcher's run lands); Gate F is the named subset above (whole suites: the launcher). Per the
issue's own "Done when": shipped through Gates A-F with the numbers here, or measured and reverted
with this file kept as the receipt. This port ships pending Gate E's verdict — if the launcher's
Gate E run strikes either column, it is reverted or waived before a release, per CLAUDE.md's "Owed,
not failed, on the way to `dev`" rule.
