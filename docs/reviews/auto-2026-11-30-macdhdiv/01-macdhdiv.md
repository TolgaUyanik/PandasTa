# MACDHDIV — port Elder's MACD-Histogram divergence (issue #443)

Task text (verbatim from the issue-solver's run prompt):

"MACDHDIV: port the indicator of issue #443 through Gates A-D, the wiring, the tests and
docs/<Name>Measured.md, per the issue and the rules in your system prompt (a causal flag
for Elder's MACD-Histogram bullish and bearish divergence, the depth of the second extreme
relative to the first, and a strict flag that adds the 20-40 bar spacing and half-depth
filters). Gate E and the whole suites are run by the launcher afterwards."

Clarifications: none needed (see 00-manifest.md).

## Execution log

- Scaffolded the five wiring touch points with `python docs/new_indicator.py momentum macdhdiv`.
- Wrote `pandas_ta/momentum/macdhdiv.py`: extracted the recursion into a private
  `_macdhdiv_core(h_v, low_v, high_v, min_gap, max_gap, max_depth)` operating on plain numpy
  arrays, so the test suite can drive it with hand-built `H` sequences (a real MACD-Histogram
  value cannot be derived by hand — this is a "math" source kind, the weakest of the four per
  `docs/ImplementingAnIndicator.md`). `macdhdiv()` itself validates params, calls the fork's
  own `macd()`, selects the histogram column by position (`iloc[:, 1]`, robust to the
  fast/slow swap `macd()` performs), and wraps the three output arrays into named Series.
- Rewrote the scaffolded `core.py` accessor (the scaffold assumed a `close, length` signature;
  the real one needs `high, low, close` plus six parameters) and `tests/test_macdhdiv.py`
  (the scaffold's generic templates don't fit a 3-column stateful recursion).
- ASSUMPTION: "bars between the two bottoms" (the strict column's gap filter) is read as a
  plain bar-index difference between the two extreme bars — matching the convention this
  package's own `rsi_divergence` already uses for its `min_lookback`/`max_lookback` window.
  Conservative reading: the issue does not specify "inclusive/exclusive of the endpoints"
  explicitly, and this is the established in-repo convention for an identical concept, so no
  user question was needed.
- Wrote 17 tests: 7 hand-built Gate A fixtures (exact boundary values, gap-too-small,
  depth-too-high, no-previous-run, equal-low, bearish mirror, tied-minimum), a dense
  hand-built fixture + mutant for Gate B (a plain random walk's events are too sparse for a
  future-perturbation sweep to reliably trip a one-bar shift — the same escape
  `tests/test_altport2_ports.py`'s `smc_sweep` test documents), Gate D scale tests, and
  accessor/wiring tests.
- Ran `python docs/measure_macdhdiv_proxy.py` and `python docs/measure_macdhdiv_cpu.py` to
  gather every number in the receipt.
- Regenerated `docs/IndicatorDictionary.md`.
- Wrote `docs/MacdhdivMeasured.md` with "Gate E: pending, run by issue-solver after this
  session" per the rules.
- Ran the required test subset: `python -m pytest -q tests/test_macdhdiv.py
  tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py
  tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
  tests/test_prose_counts_match_the_csvs.py` → 1 failed (the expected
  `test_every_indicator_that_needs_a_row_has_one`, Gate E owed), 1832 passed, 7 skipped.

## Review round 1

```
VERDICT: PASS
FINDINGS:
  - severity: NIT
    location: tests/test_macdhdiv.py:87-102
    problem:  `_mutant()` builds a module-level mutant (patches `macdhdiv()`'s source to shift all three named output Series by `shift(-1)` right before naming) and then nobody calls it. The only causality mutant actually exercised in this file is `_mutant_core()`, used in `test_the_shift_mutant_is_caught_on_a_dense_fixture`. You wrote a whole second weapon and left it in the rack.
    fix:      Either wire `_mutant()` into an assertion (e.g. a sanity check that the full `macdhdiv()` wrapper, not just `_macdhdiv_core`, is also caught by a shift mutant) or delete it. Dead test scaffolding is a liability the next person has to puzzle through for free.
SUMMARY: I hand-traced four of the seven Gate A fixtures bit by bit — the boundary-exact gap=20/depth=0.5 case, the gap-too-small case, the depth-too-high case, and the tied-minimum case — and every single number the implementer claims the code produces is the number the code actually produces. The run-latch timing for prev_neg/prev_pos only updates on same-sign run closure, never on the opposite run's bars, which is exactly what "the previous negative run" demands and is not the kind of thing most people get right on a first pass. The P2-up-to-bar-t computation correctly folds in low_v[t]/high_v[t] on top of the run's running extreme, the equal-low guard is strict, the histogram column is pulled by position (not name) to survive macd()'s fast/slow swap, and the causality mutant on the dense fixture is honestly built and actually proves what it claims. Wiring hits all five touch points under the right names, scope is exactly the allowed file list — nothing stray touched — and the measured doc's 1-failed/1832-passed/7-skipped claim reproduced byte for byte when I ran it myself. That was acceptable. Barely — don't let a second dead mutant rot in a test file I have to read line by line to find out it does nothing.
```

### Fixes applied

- NIT (dead `_mutant()`): deleted it. `_mutant_core()` (which the dense fixture exercises)
  already proves the module's causality end to end — `macdhdiv()` itself is a thin wrapper
  (param validation, a call into this fork's own already-tested `macd()`, numpy conversion,
  a call into `_macdhdiv_core`, Series wrapping and the standard `offset`/`fillna` handling
  every indicator in this fork shares) around that core, so a second shift-mutant on the full
  wrapper would not exercise any code path the core-level mutant doesn't already cover.
  Re-ran `python -m pytest -q tests/test_macdhdiv.py`: still 17 passed.

## Outcome
PASS (round 1, one NIT fixed before commit)
