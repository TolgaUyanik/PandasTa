# BUBBLEEN-100 -- task log and review

## Implementation

Ported `bubbleen_100` (Manis, Aktaruzzaman & Sassi 2017, Bubble Entropy, via NeuroKit2's
`entropy_bubble`) through Gates A-D, the five wiring touch points, `tests/test_bubbleen_100.py`
(18 tests) and `docs/BubbleenMeasured.md`, per issue #491's own formula. Scaffolded with
`python docs/new_indicator.py statistics bubbleen_100`; the real computation, docstrings and tests
replace the scaffold's placeholders. Gate E and the whole suites are explicitly deferred to the
launcher, per the task's own instructions -- `docs/BubbleenMeasured.md` stated Gate E as "pending,
run by issue-solver after this session" at the time of this review; the launcher's measured SHIP
was folded in afterwards (commit f14d09c).

Verified before and after the review:

    python -m pytest -q tests/test_bubbleen_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result: 1 failed (`test_every_indicator_that_needs_a_row_has_one`, naming `['bubbleen_100', 'ovlp']`
as owed -- expected per the task instructions, not a finding), 2110 passed, 7 skipped.

`python docs/measure_bubbleen_100_cpu.py` (AVX512F/AVX512_SKX/AVX2/FMA3 disabled): 18 passed.

## Review round 1

Dispatched one Fletcher reviewer subagent (Explore, read-only) against the full file set, the
issue text, CLAUDE.md and the house-style comparator ports (`atten_100`, `adnorm_100`).

```
VERDICT: PASS
FINDINGS:
  - severity: NIT
    location: tests/test_bubbleen_100.py:150
    problem:  test_hand_built_eight_return_window's docstring claims the swap counts were worked
      out "independently of both the module and `_loop` above (by `_bubble_swaps` on the raw
      lists, not the module's broadcasted comparisons)". That's only half true: `_bubble_swaps`
      is the identical helper `_loop` calls internally -- independent of the module's vectorized
      code, yes, but not of `_loop`'s own machinery. The arithmetic itself is correct
      (independently hand-recomputed in this review: d=6 vectors give 7/4/6 swaps, d=7 vectors
      give 8/6, H2(6)=ln3, H2(7)=ln2 -- all check out), so this is a wording overclaim, not a
      correctness defect.
    fix:      Reword the comment to say the fixture is independent of the module's broadcasted
      comparisons only (not of `_loop`), or give the hand-built test its own separately-written
      swap-counting snippet instead of reusing `_bubble_swaps`.
SUMMARY: This port earns its stripes. Every formula constant (LN_RATIO = ln(7/5), NBINS 16/22,
the Renyi-2 definition, the two derived bounds -8.2402/9.1866) checks out arithmetically, the
hand-built 8-return fixture's swap counts (7,4,6 and 8,6) are correct by independent hand
recount, the causality mutant and future-perturbation sweep are logically sound and actually
catch the planted bug, the scale-free claim about power-of-two cancellation is correctly
reasoned (and the x10/x3.7 "measured bit-identical, not proven" framing is exactly the right
level of honesty), the chunking loop is the same legitimate row-chunk device used in
atten_100.py/adnorm_100.py and not a disguised per-bar loop, all five wiring touch points are
correctly placed in alphabetical order, and every number in docs/BubbleenMeasured.md reproduced
bit-for-bit when I re-ran docs/measure_bubbleen_100.py and docs/measure_bubbleen_100_cpu.py live.
The full named Gate F test command passes at 2110 passed / 1 expected ledger failure. The only
blemish is a one-line docstring overclaim in the test file about the hand-built fixture's
independence from `_loop` -- real, worth fixing, utterly cosmetic. Ship it.
```

## Fix applied (round 1 finding, no re-review needed per PASS)

Reworded `test_hand_built_eight_return_window`'s docstring (and the matching Gate A table row in
`docs/BubbleenMeasured.md`) to state the fixture's independence is from the module's broadcasted
comparisons, not from the `_loop` oracle's shared `_bubble_swaps` helper. No code or test
assertion changed; re-ran `tests/test_bubbleen_100.py` after the edit: 18 passed.

## Outcome: PASS, one NIT fixed.
