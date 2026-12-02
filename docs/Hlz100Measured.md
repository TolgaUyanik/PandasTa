# `hlz_100` -- measured (issue #453, HLZ-100)

Chan's half-life mean-reversion z-score, re-fit every bar: the OLS half-life of mean reversion
fitted on the trailing 100 closes sets the lookback for the SMA/STD that the z-score reads.
Source: Ernest P. Chan, *Algorithmic Trading: Winning Strategies and Their Rationale* (Wiley,
2013), ch. 2, Examples 2.4-2.5. Module: `pandas_ta/statistics/hlz_100.py`. Column: `HLZ_100`.

All numbers below are from `python docs/measure_hlz_100.py` and `python -m pytest`, run in this
worktree on 2026-12-02. Nothing here is estimated.

## Review rounds 2 and 3 (this session)

Numbering note: "Round 2"/"Round 3" below count the port's own submission as round 1, so they match
`docs/reviews/auto-2026-12-02-hlz-100/01-review-round1.md` (review round 1, labeled "Round 2" here)
and `02-review-round2.md` (review round 2, labeled "Round 3" here) one-for-one, offset by one from
that directory's own file-numbering convention.

**Round 2** (Fletcher) found that `_lookback`'s rolling cov/var reused the exact unguarded pattern
this package's own `halflife` module (issue #4) was found to have a real, measured defect in (commit
`9ab5b45`): a rolling variance can leave a non-zero rounding residue in a flat window that follows a
move on some pandas versions (CRITICAL), and an unblocked online rolling sum carries the rounding of
every value that has left the window, drifting after a large mid-series price move (MAJOR). Both are
fixed the same way `halflife` fixed them, reimplemented independently (not imported, since
`hlz_100`'s NaN rule -- `lam >= 0` -- differs from `halflife`'s, `-1 < lam < 0`): `_lookback` now
tests flatness exactly (`rolling max == min` of `y_(s-1)`, not `var > 0`) and computes its rolling
sums in independent blocks of `4 * (Wh - 1)` bars. The same carried-rounding hazard turned out to
affect the SMA/STD half too (`_window_stats`, new), not just the regression; it is now similarly
blocked, in chunks of `4 * Lb` bars. A round-2-flagged MINOR (an unreproducible "~1e-5" number in
round 1's receipt) was resolved by measuring it -- with a fixture round 3 then found broken.

**Round 3** (Fletcher) found that the hostile-collapse fixture used to validate the round-2 fix
(`n1=n2=150`, 300 bars total) was shorter than the block sizes it was meant to exercise (`4 * (Wh -
1)` = 396, `4 * Wh` = 400 at `length = Wh`): `range(0, n, block)` degenerates to a single,
effectively unblocked pass whenever `n <= block`, so the measured "12% clear-of-collapse error" at
an x1e5 magnitude was an artifact of the blocking never actually running, not a property of the fix.
Re-measured below with `n1=n2=1200` (several block-widths on each side): the error several
block-widths past the collapse falls to **1.97e-13**, matching `halflife`'s own disclosed figure
(7.8e-14) for the identical hazard and magnitude; a bar clear of the collapse but close enough that
its own block may still span it is bounded to **0.67%**, the same shape as `halflife`'s own "2.1e-5
inside its block, 3.0e-14 after" for a single bad tick. The fix is genuine; round 2's fixture was not
long enough to show it.

## Gate A -- correctness

**Weakest of the four Gate A kinds** (`docs/ImplementingAnIndicator.md` step 4): a book formula has
no software oracle, so this is checked two ways, each against a different half of the formula:

1. **Rounding and clipping** (`test_hand_built_geometric_path_matches_the_rounding_and_clipping`,
   `tests/test_hlz_100.py`): an exact-fit geometric AR(1) fixture, `y_s = level + deviation0 * (1 +
   lam) ** s`, whose one-bar change satisfies `dy_s = alpha + lam * y_(s-1)` with zero residual at
   every step, so the regression's slope is `lam` exactly, independent of `_lookback`'s rolling
   cov/var implementation. Three cases: `lam=-0.1 -> Lb=7` (interior, no clipping), `lam=-0.001 ->
   Lb=100` (clipped to `Wh`), `lam=-0.99 -> Lb=5` (clipped to `Lmin`). All three pass.
2. **The whole formula, oracle vs. module**
   (`test_oracle_matches_the_module_over_several_bars`): a brute-force re-derivation in plain numpy
   (`np.cov`, `np.var`, array slicing -- no `pandas.rolling`, no module code), checked bar by bar on
   a 300-bar synthetic frame (seed 7), every 23rd eligible bar (9 bars; 22 bars on the 600-bar probe
   in `docs/measure_hlz_100.py`). Measured max absolute difference: **1.421e-14** (22 bars checked,
   22 compared, 600-bar probe, seed 0).

The geometric fixture of (1) is deliberately not used to check the SMA/STD half of the formula
end to end: its exact zero-residual construction forces the window's late closes toward a spread
many orders of magnitude below pandas' incremental rolling mean/std precision at that specific,
adversarial construction. The oracle check in (2), run on a realistic (non-exact-fit) price path,
carries the SMA/STD half and agrees to 1.4e-14.

### Hostile input: a mid-series price collapse

`test_large_collapse_matches_oracle`, `test_extreme_collapse_bounded_near_recovers_far`, and
`report_hostile_collapse` (`docs/measure_hlz_100.py`): price drops abruptly mid-series by a factor
`drop`, checked bar by bar against the plain-numpy oracle. **`n1 = n2 = 1200` bars on each side of
the collapse** -- several multiples of the largest block size (`4 * (Wh - 1)` = 396 for `_lookback`,
`4 * Wh` = 400 for `_window_stats` at `length = Wh`). Round 2's first version of this fixture used
`n1 = n2 = 150` (300 bars total, shorter than those block sizes), which a round-3 review caught: with
`n <= block`, `range(0, n, block)` runs exactly once, so the blocking fix was never exercised and the
measured numbers at that fixture size described the pre-fix, fully-unblocked behavior instead.
Bucketed by where a bar sits relative to the collapse:

| drop | straddling the jump | clear, but inside the block spanning it | clear, several block-widths past it |
|---|---|---|---|
| x10 | 3.172e-16 | 5.107e-12 | 7.780e-14 |
| x100 | 2.461e-16 | 6.479e-09 | 7.644e-13 |
| x1000 | 3.551e-16 | 5.289e-07 | 2.518e-13 |
| x100000 | 1.243e-15 | **6.670e-03** | **1.970e-13** |

Once genuinely blocked, the far column recovers to near machine epsilon at every magnitude, including
the most extreme (`x1e5`: 1.97e-13), matching `halflife`'s own disclosed figure (7.8e-14) for the
identical hazard at the identical magnitude. The middle column -- clear of the jump but close enough
that its own block may still span it -- is bounded, not unbounded, but can still be sizable at an
extreme magnitude: 0.67% at `x1e5`, the same shape as `halflife`'s own disclosed "2.1e-5 inside its
block, 3.0e-14 after" for a single bad tick (a milder hostile input than a sustained 5-order-of-
magnitude regime change). `tests/test_hlz_100.py` pins the `x1000` case (a redenomination-scale move)
at `rel=1e-6` across all three buckets -- the measured worst case, 5.289e-07, has about 2x headroom --
and separately pins the `x1e5` case's far bucket at `rel=1e-9` (measured 1.97e-13, ~5000x headroom)
and near-but-possibly-spanning bucket at `< 5%` (measured 0.67%, ~7.5x headroom), rather than a
tight tolerance: real OHLCV data does not present a 5-order-of-magnitude mid-series jump (splits and
redenominations are adjusted upstream of this library, and even an unadjusted split rarely exceeds
2-3 orders of magnitude), so the bounded-but-nontrivial figure is disclosed rather than chased to
machine precision.

## Gate B -- causality

`test_real_module_never_reads_the_future` / `test_mutant_is_caught` (`tests/test_hlz_100.py`):
future-perturbation over 29 offsets (range 150-580 step 15) on a 600-bar frame. The real module: 0
leaks. A source-exec mutant (the module's final write shifted one bar forward via `importlib` +
`exec`, never a hand-written copy) is proved live (differs from the real output) and caught at every
one of the 29 offsets.

## Gate C -- reachability

Measured on 600-bar synthetic frames (`python docs/measure_hlz_100.py`):

| frame | eligible bars (>= 100 closes) | NaN share | Lb range | distinct Lb values |
|---|---|---|---|---|
| random-walk-like, seed 0, no drift | 501 | **0.60%** | 5-100 | 60 |
| trending, seed 1, drift 0.003/bar | 501 | **14.37%** | 5-100 | 74 |
| trending, seed 1, drift 0.01/bar | 501 | **83.23%** | 43-100 | 27 |
| trending, seed 1, drift 0.02/bar | 501 | **100.00%** | -- | 0 |

The issue anticipates a large NaN share on trending names (`lam >= 0`, not mean-reverting); measured
here it ranges from under 1% on a driftless random walk to 100% on a strongly trending synthetic
series. `tests/test_hlz_100.py::test_column_is_not_constant` confirms more than one distinct value on
the 600-bar driftless probe; `test_nan_until_100_closes` confirms NaN for every one of the first 99
bars regardless of input; `test_flat_after_history_is_nan` confirms NaN when the trailing 100-close
regression window is exactly flat even after earlier, now-departed history moved.

## Gate D -- scale-free

`tests/test_hlz_100.py` (`test_power_of_two_scale_is_bit_identical`,
`test_other_scales_within_tolerance`) and `docs/measure_hlz_100.py`, 600-bar driftless frame:

| scale | NaN masks match | result |
|---|---|---|
| x8 | yes | bit-identical |
| x64 | yes | bit-identical |
| x10 | yes | max abs diff **2.029e-13** |
| x3.7 | yes | max abs diff **3.975e-13** |

Both the regression slope (a ratio of a covariance and a variance, each scaling by `k^2` under
`close * k`) and the z-score (a ratio of a difference and a standard deviation, each scaling by `k`)
are invariant under rescaling in exact arithmetic, and the measured bit-identical/near-zero-diff
results above confirm it in floating point.

## Gate E -- attribution

Run by issue-solver, recorded 2026-12-02 (`docs/gate_e_ledger.py record`, run dir
`is453-hlz_100-7608dd56`). 89 frames, 687 comparators, 359,467 pooled bars (meta.json: `n_frames=89`,
`n_compute_all=329`, `n_manifest=358`).

| column | max \|rho\| | against | n | per-frame max median \|rho\| | verdict |
|---|---|---|---|---|---|
| `HLZ_100` | **0.8540** | `cmo` | 359,467 | **0.8577** (vs `cmo`) | **DISCLOSE_GAP** |

Pooled max \|rho\| 0.8540 and the top comparator's per-frame median 0.8577 both sit in
`0.80 <= rho < 0.90` (`r3-perframe-0.90`, CLAUDE.md Gate E row): below the STRUCK line
(pooled >= 0.90 or a top-5 comparator's per-frame median >= 0.90), so `HLZ_100` ships, with the gap
disclosed here rather than silently shipped: it correlates with `cmo` (Chande Momentum Oscillator)
more than the SHIP band (< 0.76) allows for an unremarked column, because both are bounded
oscillators reading mean-reversion/momentum off a short trailing window of the same price series.

## Gate F -- suites

Commands run in this worktree (2026-12-02), each green except the expected Gate E row:

    python -m pytest -q tests/test_hlz_100.py
    python -m pytest -q tests/test_hlz_100.py tests/test_readme_counts.py tests/test_altport2_ports.py \
        tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result: `tests/test_hlz_100.py` alone: 21 passed. Full required set: 1938 passed, 7 skipped, 1 failed
(`test_every_indicator_that_needs_a_row_has_one`, the expected Gate E row, see above).

**CPU-variant check** (CLAUDE.md, "Tests must pass on CI's CPUs too"): this worktree's CPU reports
`AVX512F`, `AVX512_SKX`, `AVX2`, `FMA3` present (`numpy.core._multiarray_umath.__cpu_features__`).
`python docs/measure_hlz_100_cpu.py` re-runs `tests/test_hlz_100.py` in a subprocess with
`NPY_DISABLE_CPU_FEATURES` set to all four before numpy is imported (matching a GitHub Actions
runner without AVX-512): **21 passed**, same as without the flag.

**Whole suites: run by issue-solver in clean worktrees (see the PR body).**

## Departures from Chan's book example, all the issue's own choices

- Half-life fitted on a trailing 100-bar window, not the whole sample (Chan's own flagged
  look-ahead).
- Price level, not log price.
- Sample standard deviation, `ddof=1`.
- Column is `(y - mean) / std`, not its negative (Chan trades the negative of the z-score; this
  column ships the z-score itself).
- `Wh=100`, `Lmin=5` are fixed, not tunable keyword arguments -- the issue gives no window or
  bounds other than these, so they are baked into the module (and the column name) rather than
  exposed, matching `corrdim_100`'s precedent for a fixed-window indicator.

This indicator tests only that the column exists and is computed as defined; nothing here tests
predictive value (the issue's own framing: "existence, not evidence").
