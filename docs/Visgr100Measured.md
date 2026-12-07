# Visibility graphs: newest-bar degree and horizontal degree entropy over 100 bars — measured (`visgr_100`)

How many of the earlier 99 bars the newest close "sees" over a 100-bar window (natural visibility
graph degree, `VISGR_100_NVG`), and how structured the window of returns is (scaled Shannon
entropy of its horizontal-visibility-graph degree histogram, `VISGR_100_HVG`). From a screen of
the hctsa time-series feature library (2026-11-30). PandasTa issue #507, VISGR-100.

**Status: SHIP both columns. Gates A-E measured below: `VISGR_100_NVG` DISCLOSE_GAP (ρ 0.8267 vs
`log_return`, below the 0.90 STRUCK line), `VISGR_100_HVG` SHIP (ρ 0.3971). Gate F: this repo's
named test modules only (below); both repos' whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/visgr_100.py`, two columns `VISGR_100_NVG` (in `(0, 1]`) and
`VISGR_100_HVG` (a scaled entropy, not bounded to `[0, 1]`), both dimensionless and scale-free.
Tests: `tests/test_visgr_100.py` (16). Numbers: `python docs/measure_visgr_100.py` and `python
docs/measure_visgr_100_cpu.py`. Environment: Python 3.11, pandas 2.3.3, numpy 1.26.4. Measured
2026-12-07.

## Formula

    x_i = ln(close_i), i = 1 .. 100 (window, time order), node j = 100 the newest

    NATURAL: i < j linked iff every k with i < k < j has y_k < y_j + (y_i - y_j)(j-k)/(j-i)
        equivalent O(W) scan: s_i = (x_i - x_j)/(j-i); i sees j iff s_i > max{s_k : i < k < j}
        (node j-1 always linked)
        VISGR_100_NVG = (count of linked i) / 99

    r_t = x_t - x_(t-1), t = 2 .. 100 (99 returns)
    HORIZONTAL: i < j linked iff every k with i < k < j has r_k < min(r_i, r_j)
        (adjacent nodes always linked); degree counts links both sides; p(k) the histogram of
        the 99 nodes' degrees; H = -sum p ln p (0 ln 0 = 0, nats)
        VISGR_100_HVG = H / 1.9095...  (1.9095 = ln(3) + 2 ln(1.5))

Source: Lacasa, Luque, Ballesteros, Luque and Nuno, "From time series to complex networks: The
visibility graph", Proceedings of the National Academy of Sciences 105(13): 4972-4975 (2008), DOI
10.1073/pnas.0709247105 (natural visibility graph, NVG); Luque, Lacasa, Ballesteros and Luque,
"Horizontal visibility graphs: Exact results for random time series", Physical Review E 80(4):
046103 (2009), DOI 10.1103/PhysRevE.80.046103 (horizontal visibility graph, HVG, and its exact iid
degree law); both metadata confirmed against Crossref. Found in the description of the MATLAB
operation `NW_VisibilityGraph` of the hctsa library (GPL-3.0; Fulcher, Little and Jones 2013, J. R.
Soc. Interface 10(83): 20130048), read for its description only, no hctsa code used. Neither paper's
full text was read (web access is unavailable in this worktree); the formulas above are the
issue's own restatement, taken as given rather than re-derived from the primary sources (per the
issue body's own instruction, Gate A starts from the formula in the issue, not from a prototype).

Departures from hctsa's description, each the issue-writer's choice: fixed 100-bar window; the
natural graph on log closes, the horizontal graph on log returns; only two summary numbers (hctsa
returns many degree statistics and curve fits, none proposed here); only the newest node's degree
for the natural graph.

## Confirming the restated degree law (the issue's own "must confirm it")

The issue restates the exact iid HVG degree law from memory: `P(k) = (1/3)(2/3)^(k-2), k >= 2`,
and asks the implementer to confirm it. `python docs/measure_visgr_100.py` section A:

    ln(3) + 2*ln(1.5) = 1.9095425048844383
    sum_{k=2}^401 P(k) = 0.9999999999999999  (expect ~1.0)
    entropy of that truncated law = 1.9095425048844379  (expect ~1.9095425048844383)

This is an ALGEBRAIC confirmation, not a literature re-check: `P(k)` sums to 1 (a shifted
geometric series, ratio 2/3, confirmed numerically to 399 terms above), and its Shannon entropy
derived by hand (module docstring, `pandas_ta/statistics/visgr_100.py`) is
`ln(3) - 2 ln(2/3) = ln(3) + 2 ln(1.5)` — the issue's own divisor, to the stated four-digit
precision. The restated law and the restated divisor are mutually consistent; this does not by
itself confirm the law is the correct result of Luque et al. (2009), which was not independently
re-derived from that paper's full text here.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library installed in this worktree.
TWO independent artifacts per `docs/ImplementingAnIndicator.md` step 4:

**(1) Independent double-loop oracles**, sharing no code with the module:
`_oracle_nvg_newest_degree` implements the issue's LITERAL line inequality
(`y_k < y_j + (y_i-y_j)(j-k)/(j-i)`), not the module's equivalent slope-record scan;
`_oracle_hvg_entropy_scaled` implements `r_k < min(r_i, r_j)` with a plain double loop over node
pairs, not the module's masked-cummax matrix. `python docs/measure_visgr_100.py` section B, 5 bars
of a 250-bar walk:

| bar | module NVG | oracle NVG | module HVG | oracle HVG |
|---|---|---|---|---|
| 99 | 0.030303030303030304 | 0.030303030303030304 | 0.9573247083187412 | 0.9573247083187413 |
| 136 | 0.2727272727272727 | 0.2727272727272727 | 0.9660740005557539 | 0.9660740005557539 |
| 173 | 0.1111111111111111 | 0.1111111111111111 | 0.9463297383640658 | 0.9463297383640659 |
| 210 | 0.08080808080808081 | 0.08080808080808081 | 0.9336105649329991 | 0.9336105649329993 |
| 247 | 0.030303030303030304 | 0.030303030303030304 | 0.9371612801552364 | 0.9371612801552365 |

Exact for NVG; HVG agrees to 1e-12 or better (the oracle sums a Python `Counter` in a different
order than the module's vectorised histogram, so the match is to float summation order, not
bit-identical).

**(2) Two closed-form fixtures derived BY HAND from the definition**, not from a second
transcription of the formula into code:

* `test_hand_built_flat_jump_gives_full_nvg_degree`: 99 identical closes then one jump six orders
  of magnitude larger. Walking closest-first, `s_i = -L/(j-i)` strictly increases (toward 0) as
  `i` moves farther from `j`, so every one of the 99 earlier bars is a new record — module output
  `VISGR_100_NVG = 1.0` exactly (`python docs/measure_visgr_100.py` section B), the formula's own
  upper bound.
* `test_hand_built_strictly_decreasing_returns_give_a_chain_graph`: a strictly decreasing sequence
  of 99 returns. For any `i < j`, `min(r_i, r_j) = r_j`, and every interior `r_k` sits at an
  earlier index than `j`, hence `r_k > r_j` — the strict inequality fails for every interior
  point, so only adjacent bars link: a chain graph, the two endpoints at degree 1, the other 97 at
  degree 2. Hand-derived `H / divisor = 0.05175286836501781`; module output
  `VISGR_100_HVG = 0.05175286836501781` (`python docs/measure_visgr_100.py` section B) — exact
  match. Built from a strictly decreasing sequence (margin 1e-4 between consecutive returns)
  rather than a literally constant return: a constant return was measured to NOT survive the
  `exp`/`log` round trip bit-for-bit, landing on a different, non-chain graph once floating noise
  broke the exact ties the chain-graph argument depends on — the margin here (~1e11 times the
  ~1e-15 round-trip noise) makes the ORDER relations the proof needs robust to that noise, without
  needing bit-exact equality anywhere.

## Gate B — causality

Future-perturbation sweep (splice `close.iloc[cut:] *= 1.37` at `cut` = 150, 175, ... and look for
any moved bar before `cut`, both columns): **0 of 3 frames leak** (a 600-bar walk, a
tick-rounded walk, an AR(1) path at phi=0.5 — `python docs/measure_visgr_100.py` section C).

Mutant: the module's source is read with `inspect.getsource`, its final `df.name = "VISGR_100"`
write is preceded by `df = df.shift(-1)`, and the edited source is `exec`'d in memory (never a
hand copy) — a real one-bar-ahead implementation. Measured, it disagrees with the real module on
**437 of 600 bars** (`VISGR_100_NVG`) and **477 of 600 bars** (`VISGR_100_HVG`) on the same
600-bar walk (not pinned exactly in the test itself — this fork's CPU-variant rule says not to pin
a moved-bar count — `tests/test_visgr_100.py` asserts only `>= 1`).

## Gate C — reachability (synthetic; real data is owner-only)

No real-data frame is available in this worktree (the BIST cache lives in the private repo), so
this section is the floor test plus four synthetic 1,500-bar frames, `python
docs/measure_visgr_100.py` section E:

| frame | `VISGR_100_NVG` fires | distinct | min | median | max |
|---|---|---|---|---|---|
| GBM walk (sigma=2%/bar) | 1,401 / 1,500 | 34 | 0.010101 | 0.030303 | 0.353535 |
| tick-rounded walk | 1,401 / 1,500 | 35 | 0.010101 | 0.030303 | 0.353535 |
| AR(1), phi=+0.8 (persistent) | 1,401 / 1,500 | 64 | 0.010101 | 0.060606 | 0.686869 |
| AR(1), phi=-0.8 (anti-persistent) | 1,401 / 1,500 | 24 | 0.010101 | 0.020202 | 0.262626 |

| frame | `VISGR_100_HVG` fires | distinct | min | median | max |
|---|---|---|---|---|---|
| GBM walk (sigma=2%/bar) | 1,401 / 1,500 | 1,289 | 0.890457 | 0.950977 | 1.001523 |
| tick-rounded walk | 1,401 / 1,500 | 1,281 | 0.890457 | 0.950880 | 1.001523 |
| AR(1), phi=+0.8 (persistent) | 1,401 / 1,500 | 1,222 | 0.853790 | 0.923027 | 0.984102 |
| AR(1), phi=-0.8 (anti-persistent) | 1,401 / 1,500 | 1,246 | 0.828076 | 0.925808 | 0.989591 |

All four fire on every bar once the 100-close window is full (1,500 - 99 = 1,401); both columns
take more than one distinct value on every frame (not a constant). Note `VISGR_100_HVG` exceeds
1.0 on the GBM walk (max 1.001523): the issue's own docstring warns this column is "a scaled
entropy, not a probability" and its biased-BELOW-the-asymptote remark is about the IID case in
expectation, not a hard ceiling — a 99-node sample histogram can read a higher entropy than the
infinite-sample asymptote on a given finite window, which this measurement confirms rather than
contradicts.

NaN rules, each exact and pinned by `tests/test_visgr_100.py`:
* first fired bar is `W - 1` = 99 (`python docs/measure_visgr_100.py` section E: "first fired bar:
  99"; `test_nan_until_window_closes`).
* one bad close (NaN, 0, or a negative value) at bar 150 of a 300-bar frame empties exactly the
  100 windows that cover it (`test_a_bad_close_poisons_exactly_w_windows`); measured directly in
  `python docs/measure_visgr_100.py` section E: a clean 300-bar walk fires 201 of 201 possible
  bars, planting one negative close at bar 150 drops that to 101 — a loss of exactly **100**
  (`WINDOW_LEN`).
* a FLAT window is deliberately NOT NaN: equal-height obstacles block visibility (a well-defined
  structural fact, pinned by the chain-graph fixture above for the horizontal graph, and by the
  module's docstring reasoning for the natural graph's minimum-degree case), they do not make the
  formula undefined.

## Gate D — scale-free, bit-identical at x8/x64, measured at x10/x3.7

Both columns depend on the window's closes only through order relations on differences of
`ln(close)`. Computed via `ln(close / anchor)` with `anchor` the window's own first close (the
`otsu_60` / `polvar_100` device): the anchor cancels exactly out of every difference either column
reads, in real arithmetic, and the ratio-before-log form additionally makes this bit-identical
under a power-of-two price rescale. Measured on a 1,500-bar walk and a tick-rounded frame
(`python docs/measure_visgr_100.py` section D):

| frame | factor | `VISGR_100_NVG` | `VISGR_100_HVG` |
|---|---|---|---|
| walk | x8 | bit-identical | bit-identical |
| walk | x64 | bit-identical | bit-identical |
| walk | x10 | max\|diff\| 0.0 | max\|diff\| 0.0 |
| walk | x3.7 | max\|diff\| 0.0 | max\|diff\| 0.0 |
| tick-rounded | x8 | bit-identical | bit-identical |
| tick-rounded | x64 | bit-identical | bit-identical |
| tick-rounded | x10 | max\|diff\| 0.0 | max\|diff\| 0.0 |
| tick-rounded | x3.7 | max\|diff\| 0.0 | max\|diff\| 0.0 |

All NaN masks match at every factor. The measured x10/x3.7 diffs happen to be exactly 0.0 on this
walk and this tick-rounded frame, not merely "within tolerance" — `tests/test_visgr_100.py`'s
`test_scale_free_within_tolerance_otherwise` still checks with `rtol=1e-9` rather than exact
equality, since a near-boundary tie flip on some other frame remains possible in principle (both
columns are built from strict-inequality comparisons that CAN flip on a sufficiently close tie).

## Gate E — attribution

Run by the launcher 2026-12-07, 89 BIST frames, 687 comparators (329 `compute_all` + 358
`ml_features` manifest), pooled n 398,849 bars, `pandas_ta_src_sha1 b9127c9b`, canary bit-equal on
4 frames. Recorded in `docs/gate_e_ledger.csv`.

| column | max \|rho\| | against | n | per-frame max median \|rho\| | against (per-frame) | verdict |
|---|---|---|---|---|---|---|
| `VISGR_100_NVG` | 0.8267 | `log_return` (compute_all) | 390,038 | 0.8291 | `percent_return` | DISCLOSE_GAP |
| `VISGR_100_HVG` | 0.3971 | `LINREG_DEV` (compute_all) | 390,038 | 0.3334 | `R3` | SHIP |

Bands (`r3-perframe-0.90`): STRUCK if pooled ≥0.90 or a top-5 comparator's per-frame median ≥0.90;
neither column reaches that. `VISGR_100_NVG` lands DISCLOSE_GAP (0.80 ≤ ρ < 0.90, both pooled and
per-frame): correlated enough with `log_return`/`percent_return` to disclose, not enough to strike.
`VISGR_100_HVG` is SHIP (< 0.76 ceiling with headroom). Both columns ship; no revert.

## Rho against the issue's named comparators (NOT Gate E)

The issue asks to "also report rho against `TS_PERMENT_20_3` and `RD_QUADFIT_RESID_20`." Both are
in-repo PandasTa columns (`pandas_ta/statistics/ts_perment_20.py`, permutation entropy of close;
`pandas_ta/statistics/rd_quadfit_resid_20.py`, last-bar residual of a 20-bar quadratic fit),
measured directly here rather than deferred to the private Gate E harness. One 3,000-bar synthetic
GBM walk (seed 0, sigma=2%/bar), `python docs/measure_visgr_100.py` section F:

| comparator | rho vs `VISGR_100_NVG` | rho vs `VISGR_100_HVG` | n |
|---|---|---|---|
| `TS_PERMENT_20_3` | -0.0846 | 0.0338 | 2,901 |
| `RD_QUADFIT_RESID_20` | 0.5830 | 0.0163 | 2,901 |

`VISGR_100_NVG` against `RD_QUADFIT_RESID_20` reads 0.583 on this one synthetic walk — notable,
but under CLAUDE.md's 0.76 ship line (next band up, DISCLOSE, starts at 0.76) and well under the
0.90 STRUCK line. This is a sanity check on the issue's own request, measured on ONE synthetic
frame, not Gate E and not a ship/revert signal: Gate E's real decision is the launcher's run
against the full 687-comparator production set on the 89 frozen BIST frames, which may read
differently on real price data — this number is a flag to watch at that point, not a verdict.

## Cost

`python docs/measure_visgr_100.py` section G, synthetic walks:

| n | time | peak memory | fires |
|---|---|---|---|
| 5,000 | 919.3 ms | 33.7 MB | 4,901 |
| 50,000 | 9,467.9 ms | 35.2 MB | 49,901 |

Roughly linear in bar count (10x bars, 10.3x time), dominated by `VISGR_100_HVG`'s O(window^2)
masked-cummax matrices (chunks of `CHUNK = 100` windows of shape `(100, 99, 99)`), not by
`VISGR_100_NVG`'s O(window) scan. Not measured at hundreds-of-thousands-of-bars scale here; at
this rate, a 400,000-bar real-data frame (roughly this fork's BIST frame size) would cost on the
order of a minute, which was not run in this worktree.

## CPU variant (CI runner without AVX-512)

`python docs/measure_visgr_100_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2
FMA3` before numpy is imported (confirmed this machine has all four: `this CPU has: ['AVX2',
'AVX512F', 'AVX512_SKX', 'FMA3']`), then runs the full named test subset in that process: **1
failed (`test_every_indicator_that_needs_a_row_has_one`, naming `['ovlp']`, a different
already-merged indicator owed its own row, unrelated to this port), 2403 passed, 7 skipped** —
the identical result as the unrestricted run below (re-measured 2026-12-07, receipt session,
after recording the Gate E ledger row).
`test_scale_free_bit_identical_at_powers_of_two` passes bit-exact under the restricted CPU too,
because the anchor device cancels the rescale before any SIMD-width-dependent `log`/`diff` call
runs.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | two independent double-loop oracles match (exact for NVG, 1e-12 for HVG); two hand-derived closed-form fixtures match exactly |
| B Causality | pass | 0/3 frames leak; write-index mutant caught (437/477 of 600 bars) |
| C Reachability | pass (synthetic only; real data is owner-only) | 1,401/1,500 fires on four synthetic frames; both columns take >1 distinct value; NaN rules exact |
| D Scale-free | pass, bit-identical at x8/x64, measured at x10/x3.7 | 0 bars differ at any factor on this walk/tick-rounded frame |
| E Attribution | pass | `VISGR_100_NVG` DISCLOSE_GAP (ρ 0.8267 vs `log_return`, n 390,038); `VISGR_100_HVG` SHIP (ρ 0.3971 vs `LINREG_DEV`); neither STRUCK (< 0.90) |
| F Suites | this repo's named modules only (below) | — |

## Gate F

Command run:

    python -m pytest -q tests/test_visgr_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result (2026-12-07, receipt session, after recording the Gate E ledger row): 1 failed, 2403
passed, 7 skipped. The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, naming `['ovlp']` —
a different, already-merged indicator owed its own Gate E row, unrelated to this port.
`visgr_100` no longer appears: both its ledger rows are recorded.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Gates A-E are measured above; neither column is STRUCK, so both ship as-is, no revert. Gate E
ledger row recorded 2026-12-07. Closed by shipping through Gates A-F, per the issue's own "Done
when".
