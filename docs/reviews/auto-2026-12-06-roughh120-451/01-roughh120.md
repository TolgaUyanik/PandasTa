# Task log — ROUGHH-120 (issue #451)

## Implementation (main thread)

Ported `rough_vol_120` (`ROUGH_H_120`, `ROUGH_VV_60`) per issue #451: log-variogram OLS slope of
`p_t = ln(|r_t| + 1e-8)` over a 120-bar window (10 lags), clamped to `[0.01, 0.49]`; population
stdev of `p` over a trailing 60-bar window, sharing `ROUGH_H_120`'s 120-bar warm-up. Five wiring
touch points, 24 initial tests (Gate A hand-derived + scalar-loop, Gate B two mutants, Gate C/D),
`docs/RoughVol120Measured.md` receipt, `docs/measure_rough_vol_120.py` /
`docs/measure_rough_vol_120_cpu.py`.

## Round 1 — Fletcher review

VERDICT: REVISE

FINDINGS:
- severity: MAJOR
  location: tests/test_rough_vol_120.py (docstring item 1); docs/measure_rough_vol_120.py
    (`gate_a()`); docs/RoughVol120Measured.md ("A1")
  problem: claimed the OLS slope is bit-exact 0.0 on the degenerate fixture "independent of
    what the floor's value even is" — the row mean averages `max_lag=10` (non-power-of-two)
    copies of the same float, which is not generally guaranteed to round-trip exactly, and
    nothing in the shipped artifacts isolated and checked the raw pre-clamp slope value.
  fix: expose the raw slope for testing (factor out an `_ols_slope` helper) and assert it
    directly on the degenerate fixture, or soften the claim to what is actually demonstrated.
- severity: MAJOR
  location: pandas_ta/statistics/rough_vol_120.py (variogram loop, lines ~70-72/88);
    tests/test_rough_vol_120.py (`_mutant_backdated`, `_mutant_center`)
  problem: only two Gate B mutants shipped, both around the simpler `vv` rolling call; the
    variogram loop that builds `ROUGH_H_120` (the indicator's actual math, and the shape of bug
    this fork shipped before — `bos`/`choch`) had no mutant at all.
  fix: add mutants targeting the variogram loop (rolling `center=True`, shift-sign flip) and run
    them through the existing reach/leak sweeps.
- severity: MINOR
  location: pandas_ta/statistics/rough_vol_120.py:88 (warm-up mask rolling call)
  problem: a third un-mutant-tested rolling site; a `center=True` regression there would widen
    the warm-up incorrectly, which the value-equality sweep would not obviously surface.
  fix: add a mutant for it, checked via valid-index shift rather than the value sweep.

SUMMARY: wiring, the shared-warmup mask, the subnormal-close fix, the x8/x64 scale-free
reasoning, and the receipt's numeric traceability all checked out — but a specific, repeated
"bit-exact" claim wasn't actually verified, and the Gate B mutant suite protected the simpler
rolling call while leaving the indicator's core computation with no mutant at all.

## Fixes applied (main thread)

1. Factored `_ols_slope(log_v, log_lag_c, denominator)` out of `rough_vol_120` as a testable
   helper. Added `tests/test_rough_vol_120.py::test_the_raw_slope_is_bit_exact_zero_on_this_
   degenerate_row`, calling it directly on ten copies of `log(VARIOGRAM_FLOOR)`: **measured**
   `0.0` bit-exact for this module's actual constant (not a general guarantee). Softened the
   "independent of the floor's value" language in the test docstring, the measure script's
   printed text, and the receipt to state what was actually measured, and added an `A1b` section
   to `docs/measure_rough_vol_120.py` that checks the raw slope directly.
2. Added two new Gate B mutants on the variogram loop: `_mutant_variogram_center` (`center=True`
   on the per-lag rolling mean) and `_mutant_variogram_sign` (`shift(lag)` → `shift(-lag)`). Ran
   both through the reach-based sweep (`_reach`, both ≥ 1) and the 33-J future-perturbation sweep
   — measured leak counts 33/33 and **19/33** respectively (the sign-flip mutant genuinely leaks
   less often on this seed; hardcoded the measured number rather than rounding it up).
3. Added `_mutant_warmup_mask_center` for the shared warm-up mask's rolling `.count()` call.
   Measured its actual effect (NOT a `first_valid_index` shift, as initially assumed — it leaves
   the start alone and instead truncates the TAIL, `last_valid_index` 399 → 340 on a 400-bar
   frame) and wrote the test and the mutant's description to match the measured behaviour rather
   than the first guess.
4. Updated `docs/RoughVol120Measured.md` and the test module's own docstring to match: four Gate
   B mutants (not two) plus the fifth warm-up-mask mutant, corrected slope-claim language,
   updated pass counts (24 → 26 tests; Gate F subset 2192 → 2194 passed).
5. Re-ran `tests/test_rough_vol_120.py` (26 passed), the CPU-feature variant
   (`docs/measure_rough_vol_120_cpu.py`, 26 passed) and the full required subset (1 expected
   failure — the owed ledger row — 2194 passed, 7 skipped).

## Round 2 — Fletcher review

VERDICT: PASS

FINDINGS:
- severity: MINOR
  location: tests/test_rough_vol_120.py (`test_future_perturbation_sweep_0_of_33_vs_33_of_33`)
  problem: stale test name — the body also pins a 19/33 figure (the sign-flip mutant) that the
    two-numbers-only name doesn't mention.
  fix: rename to not imply only two outcomes exist.

SUMMARY (verbatim): "All three round-1 findings are genuinely fixed, not just claimed.
`_ols_slope` is a real, exported-nowhere helper called directly (not reimplemented) by
`test_the_raw_slope_is_bit_exact_zero_on_this_degenerate_row` with the module's own
`MAX_LAG`/`VARIOGRAM_FLOOR`, and `python -m pytest tests/test_rough_vol_120.py -q` plus a hand
re-run of `docs/measure_rough_vol_120.py` both reproduce `slope = 0.0` bit-exact for real; the
module's softened docstring ... no longer overclaims ... `_mutant_variogram_center`/
`_mutant_variogram_sign` are live ... I independently reran `docs/measure_rough_vol_120.py` and
got the identical 0/33, 33/33, 33/33, 33/33, 19/33 figures reported in the receipt ...
`_mutant_warmup_mask_center`'s 'truncates the tail, not the head' claim reproduced identically
too ... The refactor is behavior-preserving ... the full Gate F subset (1 failed, 2194 passed, 7
skipped, failure naming exactly ['ovlp', 'rough_vol_120']) and the CPU-feature variant (26
passed) all reproduce the receipt's numbers exactly on rerun. One cosmetic nit (a stale test
name) is the only thing left to pick at."

## Fix applied (round 2's one MINOR, fixed anyway)

Renamed `test_future_perturbation_sweep_0_of_33_vs_33_of_33` to
`test_future_perturbation_sweep_real_0_mutants_33_or_19`. Re-ran `tests/test_rough_vol_120.py`:
26 passed, unchanged.

## Outcome

PASS at round 2. Task complete; no further rounds needed.
