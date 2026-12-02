# Run manifest -- HLZ-100 (issue #453)

## Task

HLZ-100: port the indicator of issue #453 through Gates A-D, the wiring, the tests and
`docs/<Name>Measured.md`, per the issue and the rules in the session's system prompt (the z-score of
price against its moving average, where the averaging length is set every bar to the rolling
half-life of mean reversion, window 100). Gate E and the whole suites are run by the launcher
afterwards.

Source: a single free-form task description (Mode C routing), not a TODO tag or `top-N`.

## Phase 2 -- clarify

No gaps: the issue text (reproduced in the session's system prompt) gives the full formula,
parameters (`Wh=100`, `Lmin=5`), sign convention, rounding rule, and NaN conditions explicitly.
No AskUserQuestion round needed; no assumptions logged beyond the naming convention below, which
follows existing repo precedent rather than guessing.

## Phase 3 -- execution map

Single task, non-parallel, main thread (no other task in this batch to split work with).

## Implementation summary

- `pandas_ta/statistics/hlz_100.py` -- new module. Named `hlz_100` (not a generic `hlz(length=...)`)
  because `Wh=100`/`Lmin=5` are fixed, issue-writer choices, not tunable keyword arguments --
  matching the existing fixed-window precedent in this category (`corrdim_100`, `lean_hurst_100`,
  `mfhurst_dh_100`, `nm_mmi_250`). Column: `HLZ_100`.
- Wiring: `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py` (`Category["statistics"]`),
  `pandas_ta/core.py` (`df.ta.hlz_100()`), all sorted-insert after `halflife`.
- `tests/test_hlz_100.py` -- Gate A (two independent checks: a hand-built exact-fit fixture for the
  rounding/clipping half of the formula, and a brute-force plain-numpy oracle for the whole formula
  including SMA/STD), Gate B (causality mutant, 29 offsets), Gate D (scale, x8/x64 bit-identical,
  x10/x3.7 tolerance), plus NaN/reachability/wiring tests. 18 tests, all passing.
- `docs/measure_hlz_100.py` -- measurement script producing the Gate A/C/D numbers below.
- `docs/measure_hlz_100_cpu.py` -- re-runs the test module with this CPU's AVX-512/AVX2/FMA3
  disabled via `NPY_DISABLE_CPU_FEATURES` (subprocess re-exec, set before numpy import), per
  CLAUDE.md's CI-CPU-variant rule. 18 passed.
- `docs/IndicatorDictionary.md` -- regenerated (`python docs/gen_indicator_dictionary.py`); adds the
  `hlz_100` row and its SF-shortlist line, nothing else moved.
- `docs/Hlz100Measured.md` -- the receipt: Gates A-D measured, Gate E marked pending (per this
  session's rules -- the launcher runs it), Gate F records the subset of tests run here.

## Verification run (round 1)

    python -m pytest -q tests/test_hlz_100.py tests/test_readme_counts.py tests/test_altport2_ports.py \
        tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result: 1935 passed, 7 skipped, 1 failed. The one failure is
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected per this issue's
rules (no Gate E ledger row for `hlz_100` yet -- the launcher runs Gate E after this session).

## Round 1 review and fixes (see `01-review.md`)

Fletcher (Explore subagent): VERDICT REVISE -- CRITICAL (`_lookback`'s `sxx > 0` flatness check is
not exact, the same defect class `halflife` (issue #4, commit `9ab5b45`) measured and fixed on a
pandas-version-dependent rolling-variance residue) and MAJOR (`_lookback`'s rolling cov/var sums are
unblocked, inheriting the same carried-rounding-of-departed-values hazard `halflife` also measured
and fixed), plus a MINOR (an unreproducible "~1e-5" number in the receipt) and a NIT (performance,
no action needed).

Fixes applied:
- `_lookback`: added an exact-flatness guard (`rolling max == min`, not `var > 0`) and blocked the
  regression's rolling cov/var sums (`4 * (Wh - 1)`-bar blocks, each re-centered on its own first
  close) -- reimplemented independently of `halflife.py`, not imported, since the two modules' NaN
  rules differ.
- Discovered while testing the fix: the identical carried-rounding hazard also affects the SMA/STD
  half (not flagged by round 1's review, since round 1 only measured it informally on an unrelated
  adversarial fixture). Added `_window_stats`, blocking the SMA/STD computation the same way, and
  measured the improvement (Gate A oracle max abs diff 2.591e-12 -> 1.421e-14; Gate D x10 tolerance
  3.114e-11 -> 2.029e-13).
- Added `test_flat_after_history_is_nan` and `test_large_collapse_matches_oracle` (the latter at a
  measured, realistic x1000 magnitude; the receipt discloses, rather than hides, that an unrealistic
  x1e5 collapse still degrades to ~12% relative error for bars clear of the jump).
- Replaced the MINOR's unreproducible number with an actual measurement
  (`report_hostile_collapse`, `docs/measure_hlz_100.py`), reported in the receipt's new "Hostile
  input" subsection.
- Test count: 18 -> 20. Full required-gate run after fixes: 1937 passed, 7 skipped, 1 failed (the
  same expected Gate E row).

## Round 2 review and fixes (see `02-review-round2.md`)

Fletcher: VERDICT REVISE -- CRITICAL. The round-1-fix hostile-collapse fixture (`n1=n2=150`, 300
bars) was shorter than the block sizes it needed to exercise (396 for `_lookback`, up to 400 for
`_window_stats`), so `range(0, n, block)` degenerated to a single unblocked pass and the measured
"12% clear-of-collapse error at x1e5" described the pre-fix behavior, not the fix. Confirmed: the
flatness-guard and `_lookback`-blocking fixes themselves (round 1's CRITICAL/MAJOR) landed correctly
and were not in question.

Fix applied: rebuilt `report_hostile_collapse` (`docs/measure_hlz_100.py`) and
`test_large_collapse_matches_oracle` (`tests/test_hlz_100.py`) with `n1=n2=1200` (several
block-widths each side), bucketing bars as straddling / clear-but-inside-the-spanning-block / clear-
and-several-block-widths-past. Re-measured: far-field error at x1e5 falls to 1.97e-13 (matching
`halflife`'s own disclosed 7.8e-14 for the identical hazard), confirming the fix is genuine; the
near-field (inside the one block spanning the jump) is bounded at 0.67%, not unbounded, the same
shape as `halflife`'s own disclosed "2.1e-5 inside its block" figure. Added
`test_extreme_collapse_bounded_near_recovers_far` to pin both numbers (with headroom, not exact
floats) rather than only disclosing them in prose. Updated the module docstring's claim to state the
bound precisely (one block, not literally zero residue) and the receipt's "Hostile input" section
with the corrected fixture, numbers, and an honest account of round 2's own mistake. Test count:
20 -> 21. Full required-gate run after this fix: 1938 passed, 7 skipped, 1 failed (the same expected
Gate E row).

## Round 3 review (see `03-review-round3.md`)

Fletcher: VERDICT PASS. Confirmed by hand that `n1=n2=1200` genuinely exceeds every block size that
can occur (`_lookback`'s fixed 396, `_window_stats`'s variable up to 400), that the far bucket's
1.97e-13 and near bucket's 0.67% both reproduce exactly, and that no `Lb` in `[5, 100]` can smuggle a
spanning block past the "far" classification. Two MINOR findings (a wrong "10x headroom" claim for
one bucket; an overclaimed "the one block whose slice spans it" when the near/far split is actually
a distance heuristic) and two NIT (a receipt round-numbering offset; the module being uncommitted so
far, so changes can't be diffed). No CRITICAL or MAJOR -- PASS does not require another review round,
but all four findings were cheap and fixed anyway (see the end of `03-review-round3.md`), re-running
`tests/test_hlz_100.py` after (21 passed, unchanged).

## Outcome: PASS, task done

Final state: `pandas_ta/statistics/hlz_100.py` (module), wiring in `pandas_ta/statistics/__init__.py`
/ `pandas_ta/__init__.py` / `pandas_ta/core.py`, `tests/test_hlz_100.py` (21 tests), `docs/IndicatorDictionary.md`
(regenerated), `docs/measure_hlz_100.py`, `docs/measure_hlz_100_cpu.py`, `docs/Hlz100Measured.md`.
Gates A-D measured and passing; Gate E correctly left pending for the launcher; Gate F records the
subset run here (1938 passed, 7 skipped, 1 expected failure) plus the CI-CPU-variant check (21
passed under `NPY_DISABLE_CPU_FEATURES`).
