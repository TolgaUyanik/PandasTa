# Percentile ratio of log returns, mid-20 — measured (`fpr_mid20_100`)

How peaked the last 100 daily log returns are: the width of the middle 20% of returns (Q60 - Q40)
over the width of the 5%-95% span (Q95 - Q05). Volatility cancels in the ratio, so this is a pure
SHAPE column. From a screen of astronomy light-curve feature libraries (2026-11-30). PandasTa
issue #496.

**Status: Gates A–F cleared. `FPR_MID20_100` SHIP (Gate E max |ρ| 0.2515 vs `ZIGZAG`, well under the 0.76 ship line).**

Shipped: `pandas_ta/statistics/fpr_mid20_100.py`, one column `FPR_MID20_{length}` (default
`FPR_MID20_100`), dimensionless and scale-free, bounded in `[0, 1]` whenever it fires (a direct
consequence of quantile monotonicity, not merely measured). Tests: `tests/test_fpr_mid20_100.py`
(31). Numbers: `python docs/measure_fpr_mid20_100.py` and `python docs/measure_fpr_mid20_100_cpu.py`.
Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-06.

## Formula

    r_t      = LN(close_t / close_(t-1)), t = 1 .. length                 (log return)
    s        = the window's `length` returns, SORTED
    i(p)     = p * (length - 1),  k = floor(i(p)),  f = i(p) - k
    Q(p)     = s[k] + (s[k + 1] - s[k]) * f                   (linear interpolation)
    FPR_MID20 = (Q(0.60) - Q(0.40)) / (Q(0.95) - Q(0.05))

Source: D'Isanto, A. et al., "An analysis of feature relevance in the classification of
astronomical transients with machine learning methods", Monthly Notices of the Royal Astronomical
Society 457(3): 3119-3132 (2016) (metadata confirmed in Crossref). Read via feets' (MIT)
`PercentageRatio` (`ext_percentage_ratio.py`, defaults 0.40 over 0.05) and cesium's (BSD-3-Clause)
`flux_percentile_ratio_mid20`. The FATS paper (Nun et al. 2015, "FATS: Feature Analysis for Time
Series", arXiv:1506.00010) lists the FluxPercentileRatioMid family and credits Richards et al.
(2011). **Neither feets nor cesium is installed in this worktree** (`setup.py` names neither
package, not even as a dev extra) and web access is unavailable, so this module is built from the
formula in the issue body directly, per Gate A's own instruction, and is not a read of either
library's source.

Departures from the issue's wording, all the issue-writer's choice: input is log returns over a
fixed 100-return window; only the mid-20% member is filed (not the 35, 50, 65 or 80 variants);
linear-interpolation quantiles (numpy's and pandas' shared default); NaN for a zero denominator.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library call this worktree can read.
Independent oracle, a module-free Python loop (`sorted()` plus the textbook linear-interpolation
blend — no `np.quantile`, no module code):

| check | result |
|---|---|
| vs an independent, module-free Python quantile loop, two 250-bar walks (seeds 1, 2) | max\|diff\| 2.776e-17 on each, NaN masks equal, 150 bars compared each |
| hand-built window: `length` consecutive ascending returns `eps * arange(length)` for `length` in {2, 5, 20, 100, 250} | exact closed form `Q(p) = p * (length - 1) * eps`, so the ratio is `(0.6 - 0.4) / (0.95 - 0.05) = 2/9 ≈ 0.2222` independent of `eps` and of `length` — the issue's own quoted value for a uniform distribution. Measured: `0.222222...` to `rel=1e-6` at all five lengths (`tests/test_fpr_mid20_100.py::test_consecutive_returns_give_the_analytic_uniform_ratio`) |
| hand-built NON-uniform window, sorted values `[0,1,2,4,100,101,102,103,104,1000] * 1e-4` | each quantile written out as a literal `Fraction` by hand (not a second implementation of the blend formula, which would share any floor/clamp bug with the module): `FPR = 796/11927 ≈ 0.066734`. Checked against `np.quantile(..., method=...)`: `lower` ≈ 0.9327, `higher` ≈ 0.0020, `midpoint` ≈ 0.0898, `nearest` = 0.0010 — all four measurably different, so this is the check that actually pins the INTERPOLATION rule (`tests/test_fpr_mid20_100.py::test_hand_built_non_uniform_window_pins_the_linear_interpolation_rule`) |

⚠ The equally-spaced ramp pins the P-VALUES and the module's own ratio at every tested length, but
it is NOT a reliable discriminator against the other conventions by itself: at `length` 20 and 100
`lower`/`higher`/`midpoint` happen to land on 2/9 too (their `floor`/`ceil` offsets cancel there),
while at `length` 2 every rank ties for those three (a zero denominator, not 2/9) and at `length` 5
`lower` gives 1/3 — a length-dependent coincidence, not a general agreement. The non-uniform window
is what actually, and reliably, checks the interpolation rule.

`python docs/measure_fpr_mid20_100.py` reproduces the loop-oracle numbers above; both hand-built
closed-form checks live only in `tests/test_fpr_mid20_100.py` (one needs the per-length
parametrize, the other the `Fraction` oracle, neither is a single printed number).

## Gate B — causality

Future-splice sweep over 7 offsets on two frames (walk, heavy-tailed; `tests/test_fpr_mid20_100.py::
test_real_module_leaks_nothing_under_the_splice_sweep`): replacing every close from bar J on changes
no bar before J — 0 of 7 offsets leak on either frame. Unlike `bubbleen_100`/`atten_100` (rank-only
readers where a random splice under-detects a one-bar look-ahead), this column reads actual return
MAGNITUDES through `np.quantile`, so an ordinary random continuation reliably moves the window's
order statistics and the plain splice sweep is sufficient — no deterministic-extreme trick needed.

A mutant that moves the window-to-bar write index one bar earlier (`values[length:length + rows] =
fpr` → `values[length - 1:length - 1 + rows] = fpr`, source read via `importlib`/disk and `exec`'d
in memory, never a hand copy, never the installed module reloaded) is proved live and caught at all
7 of 7 offsets.

## Gate C — reachability

89 frozen ALTPORT-1 BIST frames, from the launcher's Gate E run (`overlap_max.csv`,
`is496-fpr_mid20_100-2a131047`): 389,949 non-NaN `FPR_MID20_100` values pooled across the 89 frames,
of which 372,898 (95.63%) are non-zero; 1 degenerate comparator column excluded from the 687. As
distinct-value/range evidence (synthetic, not real-data counts):
1,500-bar synthetic GBM walk (seed 11, σ=2%/bar), default `length=100`
(`python docs/measure_fpr_mid20_100.py`):

    finite 1400, min 0.0691, max 0.2525, nunique 932

100-bar warm-up (`length` returns need `length + 1` closes, so the first value lands at close index
`length`) — 1500 - 100 = 1400 finite, matching. The range [0.0691, 0.2525] straddles the issue's own
reference points (≈0.154 normal, ≈0.222 uniform), consistent with a Gaussian random walk's return
distribution sitting between those two shapes bar to bar.

## Gate D — scale-free

A positive price rescale `close * k` cancels algebraically in every return's ratio before the log is
taken (`ln(c_t*k / c_(t-1)*k) = ln(c_t / c_(t-1))`). Measured on a 1,500-bar walk
(`python docs/measure_fpr_mid20_100.py`):

* x8 / x64 (power-of-two): NaN masks equal, values bit-identical — provable, not just measured,
  because a power-of-two multiply only shifts an exponent, so the division (and hence the log) sees
  bit-identical mantissas on both sides.
* x10 / x3.7 (arbitrary positive rescale): NaN masks equal, values NOT bit-identical — held to a
  tolerance instead: `rtol=1e-9` in
  `tests/test_fpr_mid20_100.py::test_arbitrary_price_scale_matches_within_tolerance`. By IEEE-754
  the two multiplications each round separately, so SOME last-bit difference is expected (a
  deduction, not measured here); whether that ever moves an order statistic's RANK is not measured
  either, only the final ratio's agreement to `rtol=1e-9` is.
* `0 < fires < n` and more than one distinct value: 1,400 of 1,500 bars fire (Gate D walk, seed 4),
  921 distinct values.
* Bound: non-decreasing `Q(p)` in `p` on a fixed sorted window puts the numerator span (0.40..0.60)
  inside the non-negative denominator span (0.05..0.95) whenever the column fires — checked directly
  in `tests/test_fpr_mid20_100.py::test_bounded_in_zero_one_on_ordinary_frames` over three walk seeds,
  and holding on the Gate C/D walks above (min 0.0691 ≥ 0, max 0.2525 ≤ 1).

## Rho against the issue's three named comparators (NOT Gate E)

The issue asks to "also report rho against `TFIQRRET_60`, `TS_KURT_60` and `TS_IMQ_20`". All three
are in-repo PandasTa columns (not engine features), so this is measured directly here rather than
deferred to the private Gate E harness. Three synthetic 1,500-bar GBM walks
(`python docs/measure_fpr_mid20_100.py`), n=1,400 per pair:

| comparator | seed 1 | seed 2 | seed 3 |
|---|---|---|---|
| `TFIQRRET_60` | 0.2315 | 0.2601 | 0.2694 |
| `TS_KURT_60` | -0.1593 | -0.1756 | -0.1984 |
| `TS_IMQ_20` | -0.0102 | 0.0315 | 0.0271 |

Max\|ρ\| observed here is 0.2694 (seed 3, `TFIQRRET_60`) — well under CLAUDE.md's 0.76 ship line.
This is a sanity check on the issue's own request, not Gate E and not a ship/revert signal: Gate E's
real decision is the launcher's run against the full 687-comparator production set on the 89 frozen
BIST frames.

## Cost

5,000-bar synthetic walk, default `length=100`, best of 5: 11.7 ms. One `np.quantile` call per
evaluation chunk over a `sliding_window_view` (shape `(chunk, length)`), reading all four needed
quantiles (0.05, 0.40, 0.60, 0.95) at once per the issue's own cost note, rather than four separate
rolling passes or a per-bar Python loop. The float64 window itself is a VIEW (no copy); the NaN scan
(`np.isnan(chunk).any(axis=1)`) and the `np.quantile` copy are BOTH done inside the per-chunk loop,
bounded at `CHUNK_CELLS` cells each, so neither grows with `n * length` — matching `atten_100.py`'s
device, which puts the same scan inside its own chunk loop for the same reason. (An earlier draft of
this module ran the NaN scan once over the full `(rows, length)` view before chunking, which
defeated the chunking for that one array; fixed before this receipt was written, not after.)
`tests/test_fpr_mid20_100.py::test_chunking_does_not_change_the_result` forces multiple chunks
(`CHUNK_CELLS` shrunk to 256 via `monkeypatch`, including one chunk that is entirely bad around a
planted NaN close) and checks the chunked and unchunked outputs are identical — no test at the real
`CHUNK_CELLS = 1 << 16` crosses a chunk boundary on its own.

## CPU variant (CI runner without AVX-512)

`python docs/measure_fpr_mid20_100_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2
FMA3` before numpy is imported, asserts the four features are actually off (prints the dispatchable
features still enabled: `SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX, AVX512_CNL,
AVX512_ICL` on this machine), and runs `tests/test_fpr_mid20_100.py` in that process: **31 passed**.
Gate A's loop-oracle comparison already tolerates a last-bit difference (`rtol=1e-9`, not bit
equality); the power-of-two Gate D rescale check and every NaN-mask assertion held under the
disabled-feature run exactly as under the default dispatch.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent quantile loop 2.776e-17; hand-built ramp 2/9 at 5 lengths (pins p-values); hand-built non-uniform window exact `796/11927` via `Fraction` (pins the interpolation rule) |
| B Causality | pass | 7/7 offsets clean on 2 frames under a plain future-splice sweep; write-index mutant caught 7/7 |
| C Reachability | pass | 389,949 non-NaN / 372,898 non-zero (95.63%) pooled over 89 BIST frames (Gate E run); 1,400/1,500 finite on a seed-11 synthetic walk, 932 distinct values |
| D Scale-free | pass | x8/x64 bit-identical (algebraic cancellation, provable); x10/x3.7 within rtol=1e-9; bound [0,1] holds on 3 walk seeds |
| E Attribution | **SHIP** | max \|ρ\| 0.2515 vs `ZIGZAG`, n=32790; per-frame max median \|ρ\| 0.2370 vs `ZIGZAG` |
| F Suites | this repo's named modules only (below) | — |

## Gate E — measured

Run `is496-fpr_mid20_100-2a131047`, recorded into `docs/gate_e_ledger.csv` (measured 2026-12-06).
89 frozen ALTPORT-1 BIST frames, 687 comparators (329 `compute_all` + 358 `ml_features` manifest),
pooled n=32790 non-degenerate pairs (390k pooled rows less 1 degenerate comparator).

| column | max \|ρ\| | against | n | per-frame max median \|ρ\| | per-frame comparator | verdict |
|---|---|---|---|---|---|---|
| `FPR_MID20_100` | 0.2515 | `ZIGZAG` | 32790 | 0.2370 | `ZIGZAG` | **SHIP** |

0 of 82 per-frame windows hit the ≥0.90 median band. Max |ρ| against `compute_all` alone: 0.2515
(`ZIGZAG`); against the `ml_features` manifest alone: 0.2219 (`Pct_Up_Days_63`). Both well under the
0.76 ship line (`r3-perframe-0.90`), so `FPR_MID20_100` ships unchanged.

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_fpr_mid20_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result after the Gate E run and ledger record (this session): 1 failed, 2268 passed, 7 skipped. The
one failure is `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`:

    Failed: no Gate E ledger row for ['ovlp'] (new to Category, or a grandfathered
    indicator whose default columns grew).

`fpr_mid20_100`'s own row is now recorded (`docs/gate_e_ledger.csv`, run `is496-fpr_mid20_100-2a131047`,
measured 2026-12-06) and no longer appears in the missing list. `ovlp` is pre-existing (owed from a
port merged into `dev` ahead of this branch, out of this port's file scope).

`python docs/measure_fpr_mid20_100_cpu.py` (the CPU-feature variant of the same module): 31 passed,
0 failed.

`docs/gen_indicator_dictionary.py` was re-run to add `fpr_mid20_100`'s row (live-probed, not
hand-typed): it reports a 100-bar warm-up and `SF` (scale-free), matching Gate D above.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

This port ships through Gates A–F with this receipt; the module, its tests, the wiring and the
Gate E ledger row are all committed. `FPR_MID20_100` SHIPs unchanged. Remaining, outside this
session's scope:

1. Both repos' whole suites in clean worktrees (the launcher).
2. Regenerate `docs/indicators/fpr_mid20_100.md` with `docs/gen_indicator_pages.py` (owner-only,
   reads the parent repo).
