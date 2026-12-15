# Task log — `ddays` (issue #466, DDAYS-25)

## Implementation

Scaffolded with `python docs/new_indicator.py volume ddays`, then wrote the real indicator:

- `pandas_ta/volume/ddays.py`: `dday_t = 1 if (close_t/close_(t-1) - 1) < -loss and volume_t >
  volume_(t-1) else 0`, `DDAYS_t = dday.rolling(length, min_periods=length).mean()`. Default
  `length=25`, `loss=0.002`, matching the issue.
- Caught during implementation (before any number was measured): the first draft used bare
  `close.pct_change()`, which pandas forward-fills by default (`fill_method="pad"`) — this
  silently manufactures a defined return out of a NaN close, violating the issue's own NaN rule.
  Fixed to `close.pct_change(fill_method=None)`; the planted-NaN test caught this before the fix
  landed (`newly_nan == []` instead of the expected 26-bar span).
- Wiring: `pandas_ta/volume/__init__.py` (import line), `pandas_ta/__init__.py` (`Category["volume"]`
  entry, alphabetically placed), `pandas_ta/core.py` (accessor, forwarding `close`, `volume`,
  `length`, `loss`, `offset`).
- `tests/test_ddays.py`: 26 tests at first green (Gate A hand-fixture + independent-loop
  correctness, Gate B causality via a deterministic single-bar-flip future-perturbation sweep plus
  a `.shift(-1)` mutant, Gate C/D reachability and scale-free, NaN-rule tests, wiring tests).
- `docs/measure_ddays.py`, `docs/measure_ddays_cpu.py`: reproduce every number in the receipt;
  the CPU-variant script sets `NPY_DISABLE_CPU_FEATURES` before numpy is imported.
- `docs/DdaysMeasured.md`: the receipt, Gates A-D measured, Gate E marked "pending, run by
  issue-solver after this session" per the environment's rules.
- `python docs/gen_indicator_dictionary.py`: added one `ddays` row and one shortlist line; nothing
  else moved.

Verification command run (per the task's own instruction, never the whole suite):
```
python -m pytest -q tests/test_ddays.py tests/test_readme_counts.py tests/test_altport2_ports.py \
  tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
First green run: 2,021 passed, 7 skipped, 1 failed (`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
— expected, the owed ledger row, per the task's own instruction that this is "expected, not a
finding").

## Round 1 — Fletcher review (`Explore` subagent, read-only)

**VERDICT: REVISE**

```
FINDINGS:
  - severity: MAJOR
    location: pandas_ta/volume/ddays.py:58
    problem: The module docstring cites `tests/test_ddays.py::test_a_single_nan_blanks_the_whole_window`
             as the test that "pins" the NaN-window rule. No such test exists anywhere in the test
             file. The actual tests covering this are named
             `test_a_nan_close_poisons_exactly_the_bars_that_read_it` and
             `test_a_nan_volume_poisons_exactly_the_bars_that_read_it`.
    fix: Edit the docstring to cite the real test names.

  - severity: MAJOR
    location: tests/test_ddays.py:310-316
    problem: `test_fires_and_is_not_constant_and_both_extremes_reached` claims in its own name that
             both extremes (0.0 and 1.0) are reached, but the body never checks that, and
             `docs/DdaysMeasured.md` Gate C directly contradicts the name (0 occurrences of either
             extreme on the measured 900-bar frame).
    fix: Rename to drop the false claim, and/or add a case that actually drives the output to
         0.0/1.0.

  - severity: MAJOR
    location: pandas_ta/volume/ddays.py:84
    problem: `loss = float(loss) if loss is not None and loss > 0 else 0.002` silently discards a
             user-supplied `loss=0.0` and substitutes the default. `fve.py:55` handles the
             analogous `cutoff` parameter correctly with `>= 0`.
    fix: Change the guard to `loss is not None and loss >= 0`; add a test.

  - severity: MAJOR
    location: docs/DdaysMeasured.md:27-35 (decision 1), pandas_ta/volume/ddays.py:117
    problem: Naming only `length` collides silently across different `loss` values, against
             CLAUDE.md's "Naming is API" rule and `fve.py`'s own precedent for an identical
             situation.
    fix: Follow `fve.py`'s pattern: append the non-default `loss` to the name.

SUMMARY: The arithmetic is right, the causality and NaN-rolling mechanics hold up, and the measured
Gate A/B/D/F numbers reproduce exactly when rerun — but the port ships two self-contradicting
citations plus a parameter that silently can't take a valid value and a naming decision that
ignores the project's own explicit rule and a directly conflicting in-repo precedent.
```

## Fixes applied (main thread)

1. `pandas_ta/volume/ddays.py`: docstring now cites the two real test names.
2. `tests/test_ddays.py`: renamed to `test_fires_and_is_not_constant` (matches its actual body);
   added `test_both_extremes_are_reachable` (a `length=1` fixture pinning `DDAYS_1 == 1.0`).
3. `pandas_ta/volume/ddays.py`: guard changed to `loss is not None and loss >= 0`; added
   `test_loss_zero_is_honored_not_silently_replaced_by_the_default`.
4. `pandas_ta/volume/ddays.py`: `result.name = f"DDAYS_{length}" if loss == 0.002 else
   f"DDAYS_{length}_{loss}"` (the `fve.py` pattern); replaced the old collision-risking test with
   `test_default_loss_keeps_the_issues_literal_output_name` and
   `test_non_default_loss_is_appended_so_two_thresholds_never_collide`.

`docs/DdaysMeasured.md` updated: decisions 1, 7, 8 rewritten to describe the fixed behavior; a
"Review round 1" section added recording the findings and fixes; Gate C note added confirming both
extremes are reachable (at `length=1`); Gate F counts updated to the re-measured 2,024 passed / 29
tests in `tests/test_ddays.py`.

Re-verified: `python -m pytest -q tests/test_ddays.py` → 29 passed. Full named command → 2,024
passed, 7 skipped, 1 failed (same expected Gate-E-owed failure).

## Round 2 — Fletcher re-review (`Explore` subagent, read-only)

**VERDICT: PASS**

```
FINDINGS:
  - severity: MINOR
    location: pandas_ta/volume/ddays.py:149-150 (Args docstring for `loss`)
    problem: The docstring doesn't document that a negative `loss` falls back to the default,
             unlike `fve.py`'s analogous `cutoff` docstring which spells this out.
    fix: Add a clause mirroring fve.py's.

SUMMARY: All four claimed fixes hold up under hand-verification. [...] The only thing worth
docking points for is a documentation omission, not a functional defect [...] This round's fixes
are real, not cosmetic.
```

Applied the MINOR fix anyway (cheap, same session): `loss`'s Args entry in
`pandas_ta/volume/ddays.py` now states "0.0 is honored as a valid threshold [...]; a negative value
falls back to the default." Re-verified: full named command → 2,024 passed, 7 skipped, 1 failed
(unchanged, docstring-only edit).

## Outcome

**PASS**, round 2. No third round needed.
