# Task: DEMPIVOT (issue #461)

## Implementation summary

(Files below are since removed — Gate E STRUCK all three columns on 2026-12-03 and the
port was reverted; see `docs/DempivotMeasured.md` for the receipt.)

- `pandas_ta/overlap/dempivot.py` — new indicator. `X = H + 2L + C` (C<O) / `2H + L + C`
  (C>O) / `H + L + 2C` (C==O, exact float equality, as ta4j codes it) from the prior bar;
  `P = X/4`, `R1 = X/2 - L`, `S1 = X/2 - H`; output `DMP_P`, `DMP_R1`, `DMP_S1` as
  `(close - level) / close`. NaN on the first bar, on any prior O/H/L/C NaN, and on a
  current close that is 0 or NaN.
- Wired into all five touch points: `pandas_ta/overlap/__init__.py`,
  `pandas_ta/__init__.py` (`Category["overlap"]`), `pandas_ta/core.py`
  (`df.ta.dempivot()`), `tests/test_dempivot.py`.
- `docs/IndicatorDictionary.md` regenerated (`python docs/gen_indicator_dictionary.py`) —
  adds exactly one `dempivot` row, classifying all three columns `SF`.
- `docs/DempivotMeasured.md` — the receipt, with Gate E marked "pending, run by
  issue-solver after this session" per the session's rules.
- `docs/measure_dempivot_proxy.py`, `docs/measure_dempivot_cpu.py` — measurement scripts;
  the latter runs the test subset with `NPY_DISABLE_CPU_FEATURES` set to this CPU's
  `AVX512F AVX512_SKX AVX2 FMA3`.

## Test run (before the fix round)

    python -m pytest -q tests/test_dempivot.py tests/test_readme_counts.py \
      tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py \
      tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
    -> 1 failed, 1983 passed, 7 skipped

The 1 failure is `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
— expected (no ledger row yet; the launcher's Gate E run produces it later), not a finding.

## Review round 1

VERDICT: PASS

FINDINGS:
  - severity: MINOR
    location: tests/test_dempivot.py:125 (MUTANTS dict)
    problem: Only `prior_close` and `prior_high` get a live back-dating mutant. `prior_open`
      (drives the C<O / C>O / C==O branch selector) and `prior_low` (feeds R1 directly) have
      zero causality coverage — a `.shift(1)` -> `.shift(-1)` regression on either would sail
      through this suite untouched.
    fix: Add two more entries to MUTANTS for `prior_open` and `prior_low`. Confirm each is
      live and caught at all 22 offsets before calling Gate B closed.
  - severity: MINOR
    location: tests/test_dempivot.py:202-208 (test_columns_are_not_constant_and_warm_up_is_the_only_nan)
    problem: Gate D's "0 < fires < n" check is reimplemented via separate `notna().all().all()`
      and `nunique() > 100` asserts instead of the repo's own idiom
      (`fires = out[col].notna().sum(); assert 0 < fires < len(out)`).
    fix: Add the literal `fires` line inside the per-column loop so the module is
      grep-discoverable alongside the fork's other `0 < fires` audits.

SUMMARY: This is a clean, honestly-measured port — every number in docs/DempivotMeasured.md
re-derived bit-for-bit from a live pytest/measure_dempivot_proxy.py/measure_dempivot_cpu.py
run, the formula and its NaN-propagation rules are implemented exactly as specified
including the exact-equality tie branch and the NaN-through-boolean-mask trap, all five
wiring touch points are correctly placed, the dictionary diff is exactly the one `dempivot`
row classifying DMP_P/DMP_R1/DMP_S1 as SF, and no file outside the permitted scope was
touched. The only real gaps are both coverage/consistency nits in the test file; neither
blocks shipping.

## Fixes applied

Both MINOR findings were fixed (verdict was already PASS; fixed anyway since they were
cheap and strictly improved Gate B/D evidence):

1. Added `prior_low` and `prior_open` mutants. Measured: `prior_close`, `prior_high` and
   `prior_low` are each live and caught at **22 of 22** offsets. `prior_open` is live but
   caught at only **11 of 22** — it feeds only the C-vs-O branch *selector*, never a
   magnitude term, so a back-dated open is only visible at the offsets where the
   perturbation actually flips which branch fires. Documented in the test module as a
   `PARTIAL_MUTANTS` case (same shape as CLAUDE.md's `smc_sweep` 87/775 finding), not
   silently weakened to `caught > 0`.
2. Added the literal `fires = out[col].notna().sum(); assert 0 < fires < len(out)` line.

Re-ran after the fix:

    python -m pytest -q tests/test_dempivot.py tests/test_readme_counts.py \
      tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py \
      tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
    -> 1 failed (same expected ledger-owed failure), 1985 passed, 7 skipped

    python docs/measure_dempivot_cpu.py   # AVX512F AVX512_SKX AVX2 FMA3 disabled
    -> 1 failed (same), 1906 passed

`docs/DempivotMeasured.md` updated with the new mutant/suite counts. No re-dispatch of the
reviewer: both findings were MINOR, the verdict was already PASS, and the fix is a pure
superset (more coverage, same idiom) with the full subset re-run green apart from the
expected ledger failure.

## Assumptions

- ASSUMPTION: the `--auto` argument was a free-form single-task description, not a plan
  file path or TODO tags, so this ran as Mode C with one task and no parallel lane (the
  task needed the full porting context already built up in the main conversation, so it
  ran on the main thread rather than a subagent lane — the conservative reading for a
  task this central to the session).
