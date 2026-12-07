# Recurrence quantification -- determinism of 100 log closes — measured (`rqa_100_3`)

Webber, C.L. and Zbilut, J.P., "Dynamical assessment of physiological systems and states using
recurrence plot strategies", Journal of Applied Physiology 76(2): 965-973 (1994); measure
definitions as in Marwan, N., Romano, M.C., Thiel, M. and Kurths, J., "Recurrence plots for the
analysis of complex systems", Physics Reports 438(5-6): 237-329 (2007). Read in `complexity_rqa` of
the NeuroKit2 library (MIT) and `NL_RQA` of the hctsa library (GPL-3.0; header only, no code
copied); both citations confirmed against Crossref. Issue #505: delay embedding (m = 3, delay 1) of
100 log closes, a recurrence matrix from a 10%-rank distance threshold with a Theiler window of 3,
DET and LAM as shares of recurrent points on diagonal and vertical lines of length >= 2.

**Status: Gates A-D cleared. Gate E: pending, run by issue-solver after this session -- this
round's fixes (BHR review round 1, below) edited `pandas_ta/statistics/rqa_100_3.py` (the hand
fixture's companion wording fixes), so the module's sha1 no longer matches the ledger row recorded
on 2026-12-07 (`is505-rqa_100_3-6738af72`); that row's own numbers (max \|rho\| 0.4273, SHIP) are
kept below as the historical measurement, not re-asserted as current. Gate F: run by issue-solver
in clean worktrees (see the PR body).**

## Decision: DET ships, LAM does not

The issue's own rule: "ship both only if their mutual |rho| is below the gate, else keep DET."
Spearman rho(RQADET_100_3, RQALAM_100_3), measured by `python docs/measure_rqa_100_3.py` on 11
independent synthetic 1,500-bar frames via the module's private `_rqa_columns` (the same code path
that produces the shipped column, not a second reimplementation):

| frame | rho(DET, LAM) |
|---|---|
| GBM walk, seed 1 | 0.8967 |
| GBM walk, seed 2 | 0.9067 |
| GBM walk, seed 3 | 0.8945 |
| GBM walk, seed 4 | 0.9115 |
| GBM walk, seed 5 | 0.8943 |
| GBM walk, seed 6 | 0.9236 |
| GBM walk, seed 7 | 0.9206 |
| GBM walk, seed 8 | 0.9308 |
| GBM walk, seed 9 | 0.9078 |
| GBM walk, seed 10 | 0.8837 |
| clean sine + small noise (structured), seed 1 | 0.5014 |

Across the 10 independent GBM-noise seeds: min 0.8837, max 0.9308, mean 0.9070, median 0.9072 --
these four come directly off `docs/measure_rqa_100_3.py`'s own stdout (`seed_rhos` now runs seeds
1 to 10 and prints min/max/mean/median itself; no hand arithmetic). Right at this repo's established
0.90 redundancy line (`CLAUDE.md`'s Gate E STRUCK band uses
pooled rho or per-frame median rho; the median across these 10 seeds, 0.9072, is the closer analogue
of that convention than a per-seed pass/fail count). Counted individually, 6 of the 10 seeds clear
0.90 and 4 do not (seeds 1, 3, 5, 10: 0.8967, 0.8945, 0.8943, 0.8837) -- a prior version of this
receipt and the module docstring misreported this as "9 of 10", which was wrong; corrected here
after review. Only the one structured (clean-sine) frame reads materially lower (0.5014); real
closes behave far closer to the GBM-noise frames than to a clean sine wave. With the mean and
median both landing almost exactly on the 0.90 line, and no synthetic frame reading materially
LOWER than ~0.88 on GBM-type behaviour, DET and LAM come close enough to the same signal twice on
the behaviour real closes most resemble that shipping both would double-weight it, so **only
`RQADET_100_3` ships**; `RQALAM_100_3` is computed internally (`_rqa_columns`, unregistered) only
so this measurement and Gate A run against the exact code that produced the shipped column. This
mirrors this repo's established pattern of building, measuring, and dropping an over-correlated
column (`tvstop`'s `TVS_DIST`, `flag_breakout`'s `FLAG_POLE_ATR`, `range_profile`'s `RPO_OSC`,
`CLAUDE.md`) -- except here the measured comparator is the module's own second column, not an
external one, and the decision was made before Gate E rather than after it, per the issue's own
explicit instruction.

This is NOT Gate E: no real BIST data, no 687-comparator sweep, 11 synthetic frames only. The
decision could in principle be revisited if a future real-data run disagrees, but nothing here
contradicts shipping DET alone.

Shipped: `pandas_ta/statistics/rqa_100_3.py`, one column `RQADET_100_3`, dimensionless, in [0, 1].
Takes `close`, `offset` (int, default 0) and the `fillna` kwarg, same as the rest of the category;
no indicator-specific keyword (every parameter is fixed by the issue). Tests:
`tests/test_rqa_100_3.py` (15). Numbers: `python docs/measure_rqa_100_3.py`. CPU-variant check:
`python docs/measure_rqa_100_3_cpu.py`. Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2
(measured via `python docs/measure_rqa_100_3.py`). Measured 2026-12-07.

## Departures from the two libraries (the issue's own choices)

| | NeuroKit2 / hctsa | `rqa_100_3` |
|---|---|---|
| recurrence rate | hctsa: fixed 10% (NeuroKit2 default: 0.2 sd) | 10% by rank, hctsa's convention |
| Theiler window | configurable | 3, fixed |
| input | hctsa: standardised returns | log closes (returns make the 3-vectors a noise cloud, per the issue; not measured here) |
| m, delay | configurable | 3, 1, fixed |
| lmin | configurable | 2, fixed |
| output | both DET and LAM | DET only (measured decision above) |

## Line-counting shortcut (why no run-length scan)

Since lmin = 2, a recurrent point lies on a diagonal (or vertical) line of length >= 2 iff at
least one of its two same-line neighbours is also recurrent: a run of length exactly 1 is, by
definition, a recurrent point with NEITHER same-line neighbour set, so "has >= 1 same-line
neighbour" and "lies on a run of length >= 2" are the same predicate at lmin = 2. The module
(`_rqa_det_lam`) uses one diagonal-shift and one vertical-shift neighbour test instead of an
explicit run-length scan -- no per-bar Python loop for this step. This equivalence does NOT hold
for lmin > 2 (a run of length 2 has a neighbour but is still too short at, say, lmin = 3), so this
is a lmin = 2-specific device, not a general run-length replacement. Verified independently:
`tests/test_rqa_100_3.py::test_oracle_matches_the_module_over_several_bars`'s oracle uses an
explicit run-length scan (not the neighbour-shift trick) and matches the module exactly over 23
bars, for both DET and LAM.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass -- TWO independent artifacts, per `docs/ImplementingAnIndicator.md` step 4 (a *Paper or book* source owes both an oracle AND a hand fixture, since the sibling ports in this category, `corrdim_100` and `quantlg_250`, ship both) | (1) `tests/test_rqa_100_3.py::test_oracle_matches_the_module_over_several_bars`: an independent brute-force double loop over the 98 embedded vectors, an explicit sorted-radius pick, and an explicit RUN-LENGTH SCAN (not the module's neighbour-shift shortcut) for both DET and LAM, matched to the module at `abs=1e-12` over 23 bars of a 350-bar frame -- this also exercises the issue's own "full symmetric matrix gives the same ratio as the upper triangle" claim, since the oracle builds and counts the full matrix. (2) `test_hand_built_periodic_window_matches_closed_form`: a closed-form answer derived BY HAND from the definition on a period-4 close window (`[100.0, 101.0, 102.5, 99.0]` tiled 25x) -- DET = 1.0 and LAM = 0.0 exactly, pinning the rank-456 radius, the Theiler band, the full-symmetric denominator, the lmin = 2 cut and the diagonal/vertical axis orientation independently of artifact (1) |
| B Causality | pass | `tests/test_rqa_100_3.py::test_real_module_never_reads_the_future` (29-offset future-perturbation sweep, 0 leaks) and `test_mutant_is_caught` (an `exec`'d one-bar-ahead mutant of the real module source, caught at >= 14 of 29 offsets -- see "Mutant-catch rate" below for why not 29/29) |
| C Reachability | pass (synthetic only; real-data reachability is owner-only, from the Gate E run) | 1,500-bar GBM walk (seed 1): 1,401 / 1,500 non-NaN (first 99 bars are the warm-up), 98 distinct values, range [0.7588, 0.9781], median 0.8706 |
| D Scale-free | pass -- stronger than this fork's usual bar | bit-identical at x8, x64, x10 AND x3.7 (`tests/test_rqa_100_3.py::test_scale_is_bit_identical`, parametrized over all four factors); `test_column_is_not_constant` pins >1 distinct value. Stronger than the usual "x8/x64 exact, x10/x3.7 tolerance" split because RQADET_100_3 depends only on the RANK ORDER of pairwise distances, not their absolute scale (module docstring) |
| E Attribution | PENDING -- re-run owed. The ledger row below is the HISTORICAL run against the module as it stood before this review round's wording fixes (SHIP, max \|rho\| 0.4273); this round edited the module's comments/docstrings (not its arithmetic), so `module_sha1` no longer matches and `tests/test_gate_e_ledger.py::test_row_still_describes_its_module` now also fails locally, expected per the "owed" mechanism (`GATE_E_PENDING_OK=1` skips it toward `dev`) | ledger row `rqa_100_3:RQADET_100_3` (stale), run `is505-rqa_100_3-6738af72`, recorded 2026-12-07, max \|rho\| 0.4273 vs `Cloud_Thickness_pct`, per-frame max median \|rho\| 0.4197 (89 frames, 0% >= 0.90) |
| F Suites | this repo only, this worktree -- see below | -- |

### Mutant-catch rate (Gate B)

`test_mutant_is_caught` asserts `>= 14` of 29 offsets caught (`len(OFFSETS) // 2`), not all 29,
measured 24/29 here. A one-bar-ahead shift changes only a SINGLE compared bar per offset
(`t = j - 1`; every earlier bar is identical between the base and perturbed runs in both the real
and mutant module, since neither run's window at that bar touches the perturbation).
`RQADET_100_3` is coarsely quantized (98 distinct values over 1,401 bars above), so a single-bar
equality check occasionally ties by coincidence even on a genuinely different window. The real
module's own invariant -- exactly 0 leaks, a structural property, not a numeric coincidence -- is
unaffected and holds at all 29 offsets. CLAUDE.md's CPU-variant rule ("do not pin exact counts of
... moved bars") is why the test asserts a loose bound (`>= 14`) rather than the measured 24.

### Gate F

```
python -m pytest -q tests/test_rqa_100_3.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result (before the Gate E record): 1 failed, 2372 passed, 7 skipped. The one failure was
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected per this task's
rules (Gate E owed) -- and it named TWO indicators: `rqa_100_3` (this port) and `ovlp`, a
pre-existing gap in `pandas_ta/__init__.py`'s `candles` category untouched by this session (verified
via `git diff pandas_ta/__init__.py`, which shows only the one `"rqa_100_3",` line added to
`statistics`). After `python docs/gate_e_ledger.py record ... --measured 2026-12-07` (receipt
session, this run), re-running the same subset leaves only the pre-existing `ovlp` failure --
`rqa_100_3` now has its row. `ovlp` is out of this port's scope and left alone.

**After this BHR review round's fixes** (hand fixture, wording corrections in the module's
docstrings/comments): re-running the same command gives 2 failed, 2379 passed, 7 skipped
(15 of the 15 tests in `tests/test_rqa_100_3.py` pass, one more than before -- the new hand-fixture
test). The two failures: the pre-existing `ovlp` gap in `test_every_indicator_that_needs_a_row_has_one`
(unchanged, out of scope), and a NEW one,
`test_gate_e_ledger.py::test_row_still_describes_its_module[rqa_100_3:RQADET_100_3]` -- expected
collateral of editing `pandas_ta/statistics/rqa_100_3.py`'s comments/docstrings per this review's
findings: the module's `module_sha1` no longer matches the row recorded before this round, so the
row is "owed" again under CLAUDE.md's own rule ("a row whose module ... moved since its run"), the
same failure category as the first one, not a new kind of problem. Toward `dev`,
`GATE_E_PENDING_OK=1` skips both; the launcher's Gate E run and a later receipt session will
re-record this row against the module as it now stands.

```
python docs/measure_rqa_100_3_cpu.py
```
Sets `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (this machine has all four) before
numpy's first import, then runs `tests/test_rqa_100_3.py`: 15 passed, matching the default-CPU run.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Correlation against `TFDFA_100`, `C22ENTROPYPAIRS_100` and `TS_PERMENT_20_3` (the issue's own ask)

Not Gate E -- a direct report the issue text requests ("report rho against `TFDFA_100`,
`C22ENTROPYPAIRS_100` and `TS_PERMENT_20_3`"). Spearman rho on one 1,500-bar synthetic GBM walk
(seed 1), pooled over the 1,401 non-NaN bars, for BOTH columns `_rqa_columns` produces (the issue
asks for the report on "RQA", not only on the shipped column; `RQALAM_100_3` does not ship, see
above, but its comparator rhos are reported here rather than left unmeasured):

| comparator | rho vs `RQADET_100_3` | rho vs `RQALAM_100_3` |
|---|---|---|
| `TFDFA_100` | 0.1755 | 0.2903 |
| `C22ENTROPYPAIRS_100` | -0.1469 | -0.0781 |
| `TS_PERMENT_20_3` | -0.1171 | -0.1235 |

None close to redundant on this one synthetic frame, for either column. Nothing here is Gate E and nothing here is
evidence of predictive value -- existence, not evidence, per the issue.

## Qualitative check

| frame | non-NaN | distinct | min | max | mean | median |
|---|---|---|---|---|---|---|
| GBM walk (noise), seed 1 | 1,401 / 1,500 | 98 | 0.7588 | 0.9781 | 0.8667 | 0.8706 |
| clean sine + small noise (structured), seed 1 | 1,401 / 1,500 | 18 | 0.9627 | 1.0000 | 0.9930 | 0.9978 |
| tick-rounded GBM walk, seed 1 | 1,401 / 1,500 | 102 | 0.7588 | 0.9759 | 0.8666 | 0.8706 |

The structured (clean periodic) frame reads consistently HIGHER DET than the GBM-noise frame
(median 0.9978 vs 0.8706): a path that keeps retracing the same limit cycle has almost all of its
recurrent points sitting on long diagonals, exactly the qualitative behaviour the formula is built
to detect. Both frames are synthetic; this is a sanity check on the formula's direction, not a
general proof that the column tracks "structure" in real price series.

## Cost

Per bar: an O(n^2 * m) pairwise-distance pass over `n = 98` delay-embedded vectors (`m = 3`) via one
batched sum-of-squares matmul -- same work as a direct difference, but peak memory O(n^2) instead of
an O(n^2 * m) difference tensor -- one sort for the 456th-rank radius, and TWO O(n^2) neighbour-shift
passes (one for DET, one for the unshipped LAM column computed alongside it in `_rqa_det_lam`; no
run-length scan). The module batches bars in chunks of 200 for the distance step, bounding memory to
O(chunk * n^2) rather than O(all_bars * n^2). Not
independently profiled against a target budget here; `python docs/measure_rqa_100_3.py` runs 3 x
1,500-bar frames, 4 scale checks, 11 mutual-rho frames and 3 proxy-overlap comparisons in about
6.5s on this machine, which is the only timing measured.

## To close

Gates A-D cleared, each with two independent Gate A artifacts (oracle + hand fixture).
`RQALAM_100_3` was measured and not shipped (rho(DET, LAM) in [0.8837, 0.9308] on the 10 GBM-noise
frames, mean 0.9070, median 0.9072 -- off the measure script's own stdout; individually 6 of 10
clear the 0.90 line, 4 do not; the one structured frame reads clearly lower at 0.5014) -- a
measured decision, not a ship-then-revert. Gate E: the historical run against the pre-this-round
module was SHIP (max |rho| 0.4273, `RQADET_100_3` vs `Cloud_Thickness_pct`, manifest; per-frame max
median |rho| 0.4197, 0% of frames >= 0.90, well under the 0.76 line; ledger row
`rqa_100_3:RQADET_100_3`, run `is505-rqa_100_3-6738af72`, recorded 2026-12-07) -- but this review
round edited the module's comments/docstrings, so that row is now stale (`module_sha1` mismatch)
and Gate E is PENDING again: owed, to be re-run by the launcher and re-recorded by a later receipt
session. `RQADET_100_3`'s arithmetic is unchanged by this round; nothing in the historical SHIP
verdict is expected to move, but it is not re-asserted as current until re-measured.
