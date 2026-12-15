# PIMPACT-21 — pre-push review gate (post Gate E ledger)

Follow-on to `01-pimpact-21.md`: the launcher ran Gate E, the receipt's Gate E section and the
ledger rows were filled in (commit `f02c449`), and the launcher's own pre-push review gate then
ran round 1 of up to 3 against that state. This file logs that gate round, separate from the
pre-Gate-E auto run already recorded in `01-pimpact-21.md`.

## Review round 1 (launcher's pre-push gate, HEAD f02c449d1f3b)

```
Reviewed the diff, the module math, the tests, the receipt, the ledger rows, and cross-checked every Gate E figure against `gatee/is438-pimpact_21-4fbb865c/{overlap_max,perframe,top25,degenerate}.csv` and `meta.json`, plus `tests.md`.

What holds:
- **Math** matches the issue body exactly: `lambda_hat = Σxy/Σx²`, `se² = (rss/(length-1))/Σx²`, `t = lambda_hat/se`; Kyle `y=dp, x=b·volume`, Hasbrouck `y=r, x=b·sqrt(close·volume)`. The shipped `rss = Σy² − lambda_hat·Σxy` is algebraically identical to `Σ(y−λx)²` at the OLS solution. Tick sign carries forward through a zero change and is 0 before the first change; bar sign has no carry-forward. Warm-up is `length+1` closes (first value at index 21). Scale-freedom is exact algebra on both axes, and the Kyle-exact / Hasbrouck-only-at-perfect-squares distinction in the docstring, test and receipt is correct, not hand-waved.
- **No look-ahead**: only `diff`, `shift(1)`, `ffill`, trailing `rolling`. The 0/12-cut claim matches the test's own cut grid (`range(100, 380, 25)`), and the shift(−1) mutant is both live and caught.
- **Gate E bookkeeping**: all four `docs/gate_e_ledger.csv` rows match `overlap_max.csv` field-for-field (verdict, max_abs_rho, against, set, n, perframe max median + against, non_nan, non_zero, 89/398849/687, module_sha1 `5626fcf2` = `candidate_source_sha1`, `pandas_ta_src_sha1 6d4ddbe8`, run id, date). The receipt's Gate E table, the 349,612/347,856 = 99.50% figure, the 85-of-89 ZIGZAG frame count, the 0.0% ≥0.90 claim, and "no top-25 match names `AMIHUD_21`" (grep: zero hits) all check out.
- Test count 26 is real (parametrization included); `tests.md` shows 0 regressions in either repo.

One number in the receipt does not match the measured output it summarizes.

VERDICT: REVISE
FINDINGS:
  - severity: MAJOR
    location: docs/Pimpact21Measured.md:179 (Gates table, row "E Attribution")
    problem:  The evidence cell reads "max \|rho\| 0.2497-0.3902". The four measured pooled max|rho| values in `gatee/.../overlap_max.csv` are 0.2113 (`HASBT_TICK_21`), 0.2497 (`KYLET_TICK_21`), 0.3888 (`HASBT_BAR_21`), 0.3902 (`KYLET_BAR_21`) — the low end of the range is 0.2113, not 0.2497. The receipt's own Gate E table 13 lines below (line 192) states 0.2113 correctly, and the commit message says "max |rho| 0.21-0.39", so the summary row contradicts both its own detail table and the ledger. It is not a rounding artifact: 0.2497 is the second-lowest of the four, and 0.2497 is not the minimum of any other quadruple in the run either (per-frame max medians are 0.2069/0.2530/0.4266/0.4296).
    fix:      Change the cell to "max \|rho\| 0.2113-0.3902, all < 0.76; see table below", matching line 192 and `overlap_max.csv`. The SHIP verdicts and every other Gate E figure are unaffected.
  - severity: MINOR
    location: docs/Pimpact21Measured.md:114 (Gate C, last sentence)
    problem:  "1 degenerate frame for each of the four columns (too short for the 21-bar warm-up, or similar)" mislabels the measured artifact. `overlap_max.csv`'s `n_degenerate=1` counts a degenerate *comparator*, and `degenerate.csv` names it: `squeeze_SQZ_NO`, reason `constant`, for all four columns — a constant comparator column, nothing to do with frames or the warm-up. The parenthetical guess is wrong about data the gate inputs answer outright.
    fix:      Replace with "1 degenerate comparator for each of the four columns: `squeeze_SQZ_NO` (constant on the pooled bars), per `degenerate.csv`."
  - severity: MINOR
    location: tests/test_pimpact_21.py:982-989 (`test_matches_the_source_formula`)
    problem:  Gate A's oracle comparison is 3 bars × 4 columns. The shipped `_rolling_t_stat` reaches `rss` through the cancellation-prone shortcut `sum_y2 - lambda_hat*sum_xy`, while the oracle computes `Σ(y-λx)²` directly; in a near-perfect-fit window the two can straddle zero, so the shipped `valid = (sum_x2 > 0) & (rss > 0)` mask can emit a finite value where the literal formula gives NaN (or the reverse). Three sampled bars cannot see that, and it is the one place the shortcut is not provably identical to the issue's formula.
    fix:      Add a test that runs the oracle over every bar with a full window on the 500-bar frame (or a few hundred bars) and asserts both the values (`atol=1e-8`) and the NaN masks agree, so the shortcut's degenerate-window behaviour is pinned rather than sampled.
  - severity: NIT
    location: tests/test_pimpact_21.py:882-885 (module docstring)
    problem:  "Measured max abs diff 3.55e-15 over 3 bars x 4 columns (see `test_matches_the_source_formula`...)" points at a test that runs t=50/150/400 on a 500-bar frame; the 3.55e-15 figure was produced by `docs/measure_pimpact_21_scratch.py` at t=50/150/1100 on a 1,200-bar frame, as the receipt's Gate A table correctly records.
    fix:      Cite the scratch script as the source of 3.55e-15 and keep the "see `test_matches_the_source_formula`" pointer as the test that re-checks the same property on its own frame.
  - severity: NIT
    location: docs/Pimpact21Measured.md:226-229
    problem:  The receipt explains that real-data rho against `AMIHUD_21` is unmeasurable from a top-25 output, which is accurate and honestly hedged, but never says whether `AMIHUD_21` is among the 687 comparators at all — leaving the issue's explicit "also report rho against `AMIHUD_21`" ask in an unresolvable state for a reader.
    fix:      One clause stating whether `AMIHUD_21` is in the compute_all/manifest comparator sets, and that the full pairwise cell would have to come from the launcher's harness, not this session.
SUMMARY: The mathematics is right and the causality is right, and I checked both rather than took your word for it: the OLS-through-origin closed form, the `length-1` degrees of freedom, the residual-sum shortcut's algebraic identity, the two sign proxies, the `length+1` warm-up, the mechanical non-negativity proof for both tick columns, and the IEEE754 argument for why Kyle is bit-exact at every power of two while Hasbrouck is only exact at perfect squares — all of it survives. The hand-derived 3-bar example reproduces to 5.5 by arithmetic alone. All four ledger rows match the launcher's `overlap_max.csv` field-for-field, the 99.50% non-zero figure divides out, the 85-of-89 ZIGZAG frames are in `perframe.csv`, and no top-25 row names `AMIHUD_21` as claimed. Then you wrote your own Gate E summary row and got the range wrong — "0.2497-0.3902" when `HASBT_TICK_21` sits at 0.2113, a number your own table prints thirteen lines later and your own commit message prints correctly. Round 1 of your auto-review caught you recycling a "7.1e-15" boilerplate figure; you fixed that one and then left a different unmeasured number in the summary of the very gate the launcher handed you on a plate. The verdict does not change, the conclusion is still SHIP on all four columns, and the fix is nine characters — which is exactly why it is unacceptable that it is still there. Correct line 179, and while you are in the file, stop guessing at `n_degenerate` when `degenerate.csv` tells you the answer.
```

### Fixes applied
- `docs/Pimpact21Measured.md` Gates table row "E Attribution": `0.2497-0.3902` -> `0.2113-0.3902`
  (now matches the detail table and the ledger).
- `docs/Pimpact21Measured.md` Gate C last sentence: "1 degenerate frame ... (too short for the
  21-bar warm-up, or similar)" -> "1 degenerate comparator for each of the four columns:
  `squeeze_SQZ_NO` (constant on the pooled bars), per `degenerate.csv`."
- `tests/test_pimpact_21.py`: added `test_matches_the_source_formula_over_every_bar`, running the
  naive oracle (`_naive_pimpact`) over every bar of a full window (229 bars x 4 columns, 250-bar
  synthetic frame) and asserting both values (`atol=1e-8`) and NaN masks match the shipped
  module's output bar-for-bar.
- `tests/test_pimpact_21.py` module docstring: re-attributed the 3.55e-15 figure to
  `docs/measure_pimpact_21_scratch.py` (t=50/150/1100 on a 1,200-bar frame), kept
  `test_matches_the_source_formula` as the pointer to the sampled re-check, and added a pointer to
  the new full-window test.
- `docs/Pimpact21Measured.md`: added a clause after the AMIHUD_21 top-25 discussion stating that
  whether `AMIHUD_21` is in the 687-wide compute_all/manifest comparator set is unknown from this
  session (manifest lives in the private Backtesting repo), and that the full pairwise cell would
  have to come from the launcher's harness.
- Test count 26 -> 27 everywhere it's cited in `docs/Pimpact21Measured.md` (header line, CPU-variant
  sentence, Gate F re-run sentence), after re-running:
  - `python -m pytest -q tests/test_pimpact_21.py` -> 27 passed.
  - `python docs/measure_pimpact_21_cpu.py` -> 27 passed, 0 failed.
  - The full named Gate F command (`tests/test_pimpact_21.py tests/test_readme_counts.py
    tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py
    tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
    tests/test_prose_counts_match_the_csvs.py`) -> 1 failed (`ovlp`, pre-existing, unrelated,
    owed its own Gate E row), 2,186 passed, 7 skipped. Updated the Gate F sentence to match.

## Review round 2

```
VERDICT: PASS
FINDINGS:
  (none — every claimed fix checked out against the files and the suite)
SUMMARY: Five findings and a test count, zero excuses, and for once every one of them actually landed where it was supposed to. Line ~180's evidence cell now reads 0.2113-0.3902 and matches the detail table thirteen lines down instead of contradicting it. The degenerate-comparator sentence stopped guessing about warm-up and says what `degenerate.csv` actually names: `squeeze_SQZ_NO`, constant, all four columns. The new `test_matches_the_source_formula_over_every_bar` exists, runs 229 bars times 4 columns through the naive oracle, checks both values (`atol=1e-8`) and NaN masks, and passes — collected as the 27th test, confirmed by running the suite directly. The module docstring now correctly separates the scratch script's 3.55e-15 at t=50/150/1100 on 1,200 bars from the sampled test's own t=50/150/400 on 500 bars, rather than crediting the test with a number it never produced. The AMIHUD_21 clause is where it belongs, right after the top-25 discussion, and says the honest thing — unknown from this session, manifest lives in the private repo, full pairwise cell is the launcher's problem. The 26→27 test-count updates are consistent everywhere (header, CPU variant, Gate F re-run), and the Gate F numbers check out bit-for-bit: re-running the exact named command gave 1 failed (`ovlp`, out of scope), 2,186 passed, 7 skipped, exactly as claimed. Nothing new got broken. That was acceptable. Barely.
```

## Outcome
PASS (round 2)
