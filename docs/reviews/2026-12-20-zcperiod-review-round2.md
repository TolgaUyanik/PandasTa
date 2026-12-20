# Brutally Honest Review — zcperiod (issue #672), round 2

**Date:** 2026-12-20
**Target:** docs/ZcperiodMeasured.md, docs/measure_zcperiod.py, pandas_ta/cycles/zcperiod.py, tests/test_zcperiod.py, docs/reviews/2026-12-20-zcperiod-review.md (round 1 report, for reference)
**Type:** code (plus the text receipt)
**Verdict:** PASS

## Findings

### MINOR / NIT
- **(MINOR) tests/test_zcperiod.py:33-35 (module docstring)** — The new QTR explanation has the two gaps backwards. It says "the I-to-Q and Q-to-I gaps are p/4 - 1/2 and p/4 + 1/2 bars". I listed the crossings on the module's own highpassed sines from bar 500 on, and I-to-Q is the LONG gap:
  - p=10: I→Q 3.0, Q→I 2.0
  - p=20: I→Q 5.5014, Q→I 4.4986
  - p=40: I→Q 10.5, Q→I 9.5

  The algebra agrees: q is proportional to cos(w(t - 1/2)), so after I crosses at 0, Q crosses at p/4 + 1/2. The cause, the levels and the test assertions are correct; only the assignment is swapped. The receipt (lines 43-45) does not say which gap is which, so it is not wrong.
  - Fix: Change the text to "the I-to-Q and Q-to-I gaps are p/4 + 1/2 and p/4 - 1/2 bars".
- **(MINOR) tests/test_zcperiod.py:28-31 and 215; docs/ZcperiodMeasured.md:49-50** — All three places attribute four correctness mutants to the issue. The issue names three: drop `* 2`, drop `* 4`, and "one that uses the previous bar's time without interpolation". The current-bar mutant (`no_interpolation`, `ts = float(t)`) is this port's own addition. All four do differ from the reference, so only the attribution is false.
  - Fix: Write "Three correctness mutants named by the issue (`* 2` dropped, `* 4` dropped, previous bar's time) and one added here (current bar's time)" in the docstring and receipt. Change the line 215 comment to "Correctness mutants (Gate A), three named by the issue".
- **(MINOR) docs/ZcperiodMeasured.md:56-57; tests/test_zcperiod.py:18-22** — The explanation for catch counts below 208 is incomplete. Both files credit only the hold between crossings. A crossing occurs at bar j, in the base or the perturbed series, at 177 of the 208 offsets, yet `write_half` is caught at 169 and `write_qtr` at 167. With the clip effectively off (period_min=1e-9, period_max=1e9), both rise to 177. So the [2, 100] clip hides 8 and 10 offsets, and the hold explains the other 31. As written, a reader cannot tell why the two write mutants score below `input_lookahead`.
  - Fix: Add one sentence to both files: "The hold accounts for 31 misses; the clip hides 8 more for `write_half` and 10 for `write_qtr` (177 each with the clip off)". Print the clip-off counts in the script's Gate B block so the numbers stay reproducible.
- **(NIT) docs/ZcperiodMeasured.md:70-73; tests/test_zcperiod.py:40-43** — The Gate D figures come from frame 3 alone, but neither text says so. The script header does ("Gate D: scale (frame 3)"). The claim holds more widely: over all 14 frames I got x8/x64 max|diff| 0, x10 8.19e-12 and x3.7 6.37e-12, with every NaN mask equal.
  - Fix: Loop the script's Gate D block over `range(NFRAMES)` and state "14 frames", or add "(frame 3)" to both texts.
- **(NIT) docs/measure_zcperiod.py:50-93 and 133; tests/test_zcperiod.py:76-113** — The script already imports the test module as `tz`, yet carries a second copy of the roughly 40-line event-list reference. The two copies return identical output on all 14 frames today, but a later fix to one can miss the other. Separately, `tot = dict(rows=0, nan=0, ties=0)` has two keys, `rows` and `nan`, that nothing updates or prints.
  - Fix: Keep one reference in tests/test_zcperiod.py, with the `highpass` switch and the event count, and call it from the script. Replace `tot` with a plain `ties = 0` counter.

## Summary

The two blockers are fixed, and the receipt's measured figures now match a run. What remains is careless prose: the rewrite that corrected the sine explanation swapped its two gaps, one mutant is credited to an issue that never named it, and the catch-count explanation leaves out the clip. None of this touches shipped output, a wiring point or a gate result, so it does not block. Fix the swapped gaps before committing anyway, because this repository names unmeasured claims as its dominant defect.

### Round 1 resolution

- **MAJOR 1 (numbers the script never printed): RESOLVED.** The script now prints leak counts 0 / 177 / 169 / 167 of 208, pooled medians 3.979 / 6.188, and HALF vs QTR 0.7005 (0.6723 to 0.7531). "An earlier run" is gone.
- **MAJOR 2 (QTR sine anchor and its cause): RESOLVED.** Both levels and their bar counts are printed, match the receipt table, and are asserted by the test. The no-highpass control is printed, and the cause is now the one-bar difference. The swapped gap labels above are a new, smaller error in the rewritten text.
- **MINOR, sweep coverage: RESOLVED.** The sweep prints 843 returned, 806 compared, 37 dropped, and names `td_seq`, `tod_profile`, `xsignals` and `zigzag`.
- **MINOR, accessor forwarding: RESOLVED.** `test_the_accessor_forwards_every_parameter` sends all four parameters plus `offset`.
- **MINOR, zero-sign rule: RESOLVED.** A flat-start frame is compared with the reference, and a mutant for each guard must differ there. I confirmed that neither guard changes output on the 14 ordinary frames.
- **MINOR, Gate A wording: RESOLVED.** The status and "Left owed" both say the comparison with the Dekalog source is owed.
- **MINOR, 6 seeds versus 14: RESOLVED.** The test runs `range(14)` and asserts a difference of exactly 0.
- **NIT, empty clip range: RESOLVED.** `period_min=200`, `period_max=1`, NaN, infinite and negative bounds all fall back to (2, 100). The docstring says so, and the test covers three bad `period_min`/`period_max` combinations.
- **NIT, quote attribution: RESOLVED.** The port's measurement and the author's quote are now separate sentences.

### Acceptance criteria checked

- **Wiring:** all five touch points are present, and the accessor forwards every parameter under the right keyword.
- **Gate A:** the module matches the issue's restatement line by line.
- **Gates B, C and D:** the mutants are real, and the reachability counts and scale results reproduce.
- **Names and imports:** column names encode the parameters. The module imports only `get_offset` and `verify_series` from `pandas_ta.utils`, which round 1 accepted as following the `msw_sine` template.
- **Receipt:** its measured figures match the script output, and its test count of 37 matches pytest collection.
- **Conflict with the repository:** the criterion to bump README counts and `CATEGORY_TOTAL` is stale. CLAUDE.md (#331) forbids retyped counts, so leaving them untouched is correct.
- **Gate E:** owed, and not a finding.

**Commands run:** the six targeted test modules with test_wiring_accessors.py last (2375 passed, 8 skipped); test collection for tests/test_zcperiod.py; `python docs/measure_zcperiod.py --sweep` (exit 0); `git diff -- pandas_ta`; and one read-only Python probe for gap order, 14-frame scaling, clip-off mutant counts, guard removal, edge arguments and equality of the two reference copies.

**Not checked:** the Dekalog source, real market data, the full suite (so Gate F is unconfirmed), the private repo's suite, and whether docs/IndicatorDictionary.md still regenerates identically after the argument-validation change.
