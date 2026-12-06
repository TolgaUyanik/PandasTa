# DISTEN-100 — distribution entropy of pairwise 2-bar log-return distances, 100 bars

Task text (verbatim, source: issue #494 / session system prompt): port `DISTEN_100_2` —
`DISTEN = -sum_b p_b ln p_b / ln(B)`, p_b = share of pairwise Chebyshev distances between the
window's 99 length-2 embedding vectors in bin b, B = 14 (Sturges count for N = 4,851 pairs) —
through Gates A-D, the five wiring touch points, tests, and `docs/Disten1002Measured.md`. Gate E
(the private engine) and the whole test suites are the launcher's job, run after this session.

No clarifications needed (see `00-manifest.md`) — the issue's own text fixes every parameter.

## Execution log

- Read the two closest sibling ports for pattern: `pandas_ta/statistics/dispen_100_2_6.py`
  (same "fixed 100-return window, entropy of pairs, no keyword" shape) and
  `pandas_ta/statistics/sampen_60.py` (the chunked `np.triu_indices` pairwise-distance
  vectorisation this port's O(L^2) cost directive needs).
- Wrote `pandas_ta/statistics/disten_100_2.py`: embeds 99 length-2 vectors via
  `sliding_window_view`, all 4,851 unordered-pair Chebyshev distances via `np.triu_indices`
  broadcasting (chunked 200 bars at a time, same pattern as `sampen_60.py`), 14 equal-width bins
  over `[min(d), max(d)]` with the max clipped into the last bin, Shannon entropy over the bins
  normalised by `ln(14)`. NaN until 101 closes exist; NaN when `max(d) == min(d)` (flat/holiday
  window, the issue's own example).
- Wired all five touch points: `pandas_ta/statistics/__init__.py`,
  `pandas_ta/__init__.py` (`Category["statistics"]`), `pandas_ta/core.py` (accessor), all placed
  alphabetically between `dispen_100_2_6` and `entlz`; `tests/test_disten_100_2.py` (15 tests:
  Gate A hand-built two-value closed-form fixture + independent brute-force oracle over several
  bars, causality future-perturbation sweep + two-bars-ahead `exec`'d mutant, bit-identical x8/x64
  and 1e-9-tolerance x10/x3.7 scale checks, the [0,1] bound, a flat-window NaN edge case,
  reachability/non-constant check, wiring).
- Wrote `docs/measure_disten_100_2.py` and `docs/measure_disten_100_2_cpu.py` (CPU-feature-variant
  wrapper), ran both: Gate C/D numbers, mutant-depth probe (1/2/3-bar shifts all caught at 29/29
  offsets — unlike `dispen_100_2_6`'s 27/29 at one bar), the three issue-requested correlations
  (`TS_KURT_60` −0.4395, `TFIQRRET_60` 0.2733, `TS_BINENT_20_5` 0.1609 on a 1,500-bar GBM walk).
- Ran `python docs/gen_indicator_dictionary.py` to regenerate `docs/IndicatorDictionary.md` (one
  new row + one shortlist line, no hand edits).
- Wrote `docs/Disten1002Measured.md`: Gates A-D cleared with the measured numbers above; Gate E
  marked "pending, run by issue-solver after this session" per the outer rules; Gate F records
  only the named subset's measured result, explicitly stating whole suites are the launcher's.
- Ran the named Gate F subset: 2229 passed, 1 failed (expected —
  `test_every_indicator_that_needs_a_row_has_one` lists `['disten_100_2', 'ovlp']`, the former
  owed pending Gate E, the latter a pre-existing unrelated gap), 7 skipped.

## Review round 1

```
VERDICT: PASS
FINDINGS:
  - severity: MINOR
    location: docs/Disten1002Measured.md, Gate F section ("Result (measured 2026-12-06): 2229 passed, 1 failed, 7 skipped")
    problem:  The total is one item higher than what back-deriving from the immediately-prior commit's own measured number for the identical named-subset command supports. 18b9029 (DISPEN's ledger-record commit, the exact commit this branch sits on) measured the same Gate F subset at 2228 passed / 1 failed / 7 skipped (2236 total), with `tests/test_dispen_100_2_6.py` (15 items: 13 functions, 2 parametrized x2) inside that count. Swapping `test_dispen_100_2_6.py` out for `test_disten_100_2.py` (also 15 items, by the identical 13-functions/2-parametrized shape) should hold the subset's common-file total fixed at 2221, giving 2228 passed / 1 failed / 7 skipped (2236 total) again -- not the 2229/1/7 (2237 total) the receipt states. None of the shared subset files (`test_wiring_accessors.py`, `test_ml_companions.py`, `test_altport2_ports.py`, etc.) parametrize per-indicator over `Category["statistics"]`, so nothing visible in the diff explains the extra passing item.
    fix:      Re-run `python -m pytest -q tests/test_disten_100_2.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py` fresh and paste the actual output into the receipt, or if 2229/1/7 is correct, add a one-line note in the receipt identifying which specific test item accounts for the +1 versus the 18b9029 baseline so the number is traceable rather than asserted.
SUMMARY: The formula, the Chebyshev/triu-indices vectorisation, the bin-overflow clip, the NaN rules, the causality mutant (genuinely exec'd from source, genuinely two bars ahead), the scale-free argument, the five wiring touch points and their alphabetical placement, and the Gate E/F honesty (pending/named-subset-only, no oversell) all check out against the issue, CLAUDE.md, and the sampen_60/dispen_100_2_6 sibling pattern -- this is a careful, structurally faithful port. The one soft spot is a Gate F total that doesn't reconcile against the prior commit's own measured baseline for the identical command; not enough on its own to block, but exactly the species of unverified count this fork's own CLAUDE.md flags as its dominant defect, so it doesn't walk away clean either.
```

### Fixes applied

MINOR finding did not gate the verdict (PASS already), but was addressed anyway for
traceability: confirmed the +1 is `test_gate_e_ledger.py::test_every_new_indicator_has_gate_b_and_d_tests`,
parametrized over every non-grandfathered `Category` member — `disten_100_2` joining
`dispen_100_2_6` in that "new" set adds one more parametrized item (`test_disten_100_2.py` itself
nets zero against the swapped-out `test_dispen_100_2_6.py`, both 15 items). Added this
explanation as a parenthetical in `docs/Disten1002Measured.md`'s Gate F section so the count is
traceable rather than asserted.

## Outcome

PASS (round 1).
