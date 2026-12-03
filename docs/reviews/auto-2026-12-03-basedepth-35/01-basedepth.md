# Task log — basedepth (BASEDEPTH-35, issue #464)

## Implementation summary

Scaffolded with `python docs/new_indicator.py performance basedepth`, then:

- `pandas_ta/performance/basedepth.py`: `basedepth(high, low, length=None, offset=None,
  **kwargs)`. Computes the issue's own equivalent form — a per-window running maximum of
  `high` from the window's own start (`np.maximum.accumulate` over the window axis of a
  `sliding_window_view`), then the max over the window of `1 - low_j / peak_j`. NaN on
  warm-up (< 35 bars), a non-finite high/low anywhere in the window, a non-positive high
  anywhere in the window, or (added in review round 1) a negative low anywhere in the window.
  Bit-identical under x8/x64 price rescale; tight-tolerance under x10/x3.7. Column name
  `BASEDEPTH_{length}`, category `performance`.
- `tests/test_basedepth.py` (22 tests): a literal double-loop Gate A oracle (independent of
  the module's running-max shortcut), two hand-derived fixtures (one pinning peak==low on the
  same bar), the review-round-1 negative-low regression, a future-splice causality sweep plus
  a second NaN-based splice probe (review round 1), a mutant test (`.shift(-1)`, built via
  `importlib`/`exec` on the module source), Gate D scale tests (x8/x64 bit-identical, x10/x3.7
  tolerance), NaN-propagation fixtures, Gate C reachability, and wiring tests (name, warm-up,
  offset, fillna, fill_method, `Category`/accessor).
- `docs/measure_basedepth.py` / `docs/measure_basedepth_cpu.py`: receipt-generating scripts;
  the `_cpu` variant sets `NPY_DISABLE_CPU_FEATURES` before numpy is imported and can re-run
  the test module under it.
- `docs/BasedepthMeasured.md`: the receipt, Gates A-D measured, Gate E marked pending (owed to
  the launcher), with an explicit hedge that `RD_DIP_DEPTH_10_25_10_25`'s presence in the
  Gate E comparator set is unverified from this worktree.
- Wiring fix: the scaffolded `pandas_ta/core.py` accessor defaulted to a `close` parameter
  (the scaffold's generic template); corrected to `high=`/`low=`, matching the indicator's
  actual signature.
- `docs/IndicatorDictionary.md` regenerated (`python docs/gen_indicator_dictionary.py`): one
  new row (H/L inputs, `BASEDEPTH_35` tagged `SF`, warm-up 34) and one `SF`-list line; nothing
  else moved.

## Review round 1 — REVISE

Dispatched a Fletcher reviewer (`Explore` subagent, read-only) against
`pandas_ta/performance/basedepth.py`, `tests/test_basedepth.py`, the two measure scripts,
`docs/BasedepthMeasured.md`, and the wiring diff, instructed to re-run the measure scripts and
the required test command itself rather than trust any written claim.

```
VERDICT: REVISE
FINDINGS:
  - severity: CRITICAL
    location: pandas_ta/performance/basedepth.py (equivalent-form shortcut + validity mask)
    problem:  The running-max shortcut silently returns a WRONG number instead of NaN when
              any low in the window is negative. Counterexample: high=[100,10,10],
              low=[-5,-5,-5], length=3 (low<=high at every bar). Issue's literal formula
              (max over every i<=j): 1.5 (at the SMALLEST high in range). Shortcut (always
              picks the largest high): 1.05. Also breaks the module's own stated [0,1) range.
    fix:      Add low_win >= 0 to the per-window validity mask; restate the docstring's
              precondition as 0 <= low <= high per bar; add a negative-low regression test.
  - severity: MINOR
    location: tests/test_basedepth.py (_leaks)
    problem:  The causality probe only perturbs magnitude, never finiteness, so it can't see
              a bug confined to the validity-mask computation itself.
    fix:      Add a second splice probe that forces high.iloc[j] = NaN and checks the NaN
              never reaches an output position < j.
  - severity: NIT
    location: pandas_ta/performance/basedepth.py (Returns: docstring)
    problem:  "(low <= high per bar)" is an incomplete precondition — false on the
              counterexample above, which does satisfy low <= high.
    fix:      Restate as "(0 <= low <= high per bar)" once the validity mask is fixed.
SUMMARY: [verbatim, see docs/reviews/auto-2026-12-03-basedepth-35/ — the wiring and every
  number in the receipt reproduced cleanly, but Gate A is not actually satisfied: the
  vectorized shortcut is provably not equivalent to the issue's own formula for negative low,
  a silent wrong answer the synthetic test fixture structurally could never generate.]
```

## Fixes applied (main thread)

1. `pandas_ta/performance/basedepth.py`: added `(l_win >= 0)` to the `np.all(...)` validity
   mask; rewrote the NaN-rules docstring paragraph with the counterexample and the correctness
   argument for why the shortcut needs `low >= 0`; restated `Returns:` as
   `0 <= low <= high per bar`.
2. `tests/test_basedepth.py`: added `test_negative_low_is_nan_not_the_wrong_number` (the exact
   counterexample, cross-checked against the literal oracle returning 1.5, asserting the
   module returns NaN) and `_leaks_validity` / `test_real_module_never_reads_a_future_nan_either`
   (a second, NaN-based splice probe). Updated the module docstring's "what these pin" list.
3. Re-ran `python docs/measure_basedepth.py` and `python docs/measure_basedepth_cpu.py
   native`/`disable pytest` — all synthetic-frame Gate A/B/C/D numbers unchanged (the random
   walk fixtures never produce a negative low), only the module sha1 changed
   (`a0653e569afc342e8213940aceae71a7b9d2c70e`).
4. `docs/BasedepthMeasured.md`: added "A bug caught in review round 1" section with the
   counterexample numbers; updated Gate B section with the new causality probe; updated the
   sha1, the test count (20 -> 22 everywhere cited), and the Gate F pass counts (2,001 passed
   on the required subset, 22 on `tests/test_basedepth.py` alone).

No ASSUMPTIONs were needed beyond the ones already resolved by the system prompt.

## Review round 2 — PASS

Dispatched a fresh Fletcher reviewer against the same scope plus the diff since round 1,
instructed to hand-verify the counterexample against the actual shipped code and to re-run
every measure script and the required test command itself.

```
VERDICT: PASS
FINDINGS: (none)
SUMMARY: Both round-1 findings genuinely fixed, not cosmetic. l_win >= 0 is in the actual
  np.all(...) expression gating decline.max(axis=1); hand-verified the counterexample against
  the real code: valid becomes False for that window, out[2] is NaN, not 1.05. Docstring
  restates the real precondition everywhere, no stale claim left. The regression test is
  non-vacuous (independently re-derives 1.5 via the oracle, then asserts NaN -- would fail if
  the fix were reverted). _leaks_validity is a real second probe (finiteness, not magnitude),
  wired into its own test, not a duplicate. Every number in the receipt reproduced exactly on
  a fresh run (sha1, Gate A/B/C/D figures, the 2001/7/1 split, the 22-test count consistently
  cited). Diff since round 1 is clean -- no unrelated changes. low == 0 is correctly still
  permitted (not wrongly rejected by the >= 0 guard). No new findings.
```

## Status

PASS on round 2. 1 REVISE round total (within the 3-round cap). Ready to commit.
