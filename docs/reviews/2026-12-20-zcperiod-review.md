# Brutally Honest Review — zcperiod (issue #672)

**Date:** 2026-12-20
**Target:** docs/IndicatorDictionary.md, pandas_ta/__init__.py, pandas_ta/core.py, pandas_ta/cycles/__init__.py, docs/ZcperiodMeasured.md, docs/measure_zcperiod.py, pandas_ta/cycles/zcperiod.py, tests/test_zcperiod.py
**Type:** code (plus the text receipt)
**Verdict:** REVISE

## Findings

### MAJOR
- **docs/ZcperiodMeasured.md:16, 42-44, 54-55, 70-71; docs/measure_zcperiod.py:2; tests/test_zcperiod.py:7** — The script claims to "Print every number" the receipt and tests quote, and the test docstring says "Every number quoted here is printed by" it. Both statements are false. I ran it plain and with `--sweep`, and three sets of numbers never appear:
  - HALF vs QTR rho 0.70 (0.67-0.75). The receipt itself sources this to "an earlier run".
  - The median periods "about 4" and "6".
  - The mutant catch counts 177 / 169 / 167 and the real module's 0 of 208.

  The values are right: I recomputed rho 0.7005 (0.6723-0.7531) and pooled medians 3.979 / 6.188, and the passing tests assert the leak counts. The provenance claim is still untrue, and it fails the criterion that every receipt number be reproducible by that script.
  - Fix: In `main()`, print the per-frame HALF/QTR Spearman (median, min, max, first 100 bars dropped) and the pooled medians. Also print the 208-offset leak counts for the real module and the three mutants, or state in all three files that those counts come from `tests/test_zcperiod.py`. Replace "an earlier run" with the printed result.
- **docs/ZcperiodMeasured.md:34-36; tests/test_zcperiod.py:33-35 and 129** — The QTR sine anchor is misreported and its cause is misattributed.
  - QTR does not "read" 8 / 17.994 / 38 on a sine. It alternates between two values, and the quoted figure is only the median, which lands on the lower one. Over bars 500..999 I measured: p=10, 8.0 on 300 bars and 12.0 on 200; p=20, 17.9942 on 300 and 22.0058 on 200; p=40, 38.0 on 275 and 42.0 on 225.
  - The test comment "QTR reads a little under p" is therefore false on 40-45% of bars.
  - The receipt blames the highpass ("not exactly 90° apart for a highpass"). With no highpass at all, a raw sine and its one-bar difference give the same 8/12, 18/22 and 38/42. The cause is the one-bar difference, whose phase lead is 90° - 180°/p.
  - Fix: State that QTR alternates between about p-2 and p+2 because a one-bar difference leads by 90° - 180°/p, whatever the highpass does. Print both levels and their bar counts in the script. Make the test assert both levels, not just the median, and correct the line 129 comment.

### MINOR / NIT
- **(MINOR) docs/ZcperiodMeasured.md:65-66; docs/measure_zcperiod.py:93, 184-188** — "Against every column of every `Category` accessor" is not what ran. The accessors returned 843 distinct columns, and 806 were compared. The other 37 were dropped by the 300-row, constant-column and 8-frame filters. Four indicators (`td_seq`, `tod_profile`, `xsignals`, `zigzag`) contributed nothing, yet they are counted in "all 474 indicators ran". The script prints neither the dropped columns nor these four names.
  - Fix: Print the returned, compared and dropped column counts, plus the indicators with no compared column. Change the receipt to "806 of 843 returned columns; 37 too sparse or constant, including all of td_seq, tod_profile, xsignals, zigzag".
- **(MINOR) tests/test_zcperiod.py:266-273** — The accessor test passes only `alpha`. `warmup`, `period_min` and `period_max` are never sent through `df.ta.zcperiod`, so swapping or dropping one in core.py would pass this module. The non-default forwarding test in tests/test_wiring_accessors.py covers only its fixed `ELEVEN` list. The current core.py code forwards all of them correctly, so this is a test gap and not a live bug.
  - Fix: Add `kw = dict(alpha=0.1, warmup=30, period_min=3, period_max=40, offset=2)` and assert `df.ta.zcperiod(append=False, **kw)` equals `zcperiod(close, **kw)`, as `test_the_accessor_forwards_every_parameter` does in tests/test_tdi.py.
- **(MINOR) pandas_ta/cycles/zcperiod.py:52, 54; tests/test_zcperiod.py:115-122** — The issue's rule that a sign of 0 at bar 49 never counts as a crossing has no test that reaches it. I removed the `sgn_i != 0` guard, then separately the `sgn_q != 0` guard. Output was unchanged on all 14 frames, which include the six closes the reference test uses. On a close held flat for its first 50 bars, each removal changes the output. The shipped code is correct there (max|diff| 0 against the reference).
  - Fix: Add a reference-comparison case with `close = _frame(3); close.iloc[:50] = close.iloc[0]`, and a mutant for each guard that must differ on that frame.
- **(MINOR) docs/ZcperiodMeasured.md:7-8, 10, 74-77** — The issue's "Gates owed" line asks for Gate A "line-by-line against the source script". The receipt admits the source was not read, then declares "Gates A–D cleared" and omits the source comparison from "Left owed". What was cleared is agreement with the issue's restatement.
  - Fix: Change the status to "Gate A cleared against the issue's restatement only; comparison with the Dekalog source is owed", and add that item to "Left owed".
- **(MINOR) tests/test_zcperiod.py:23-28** — Under "What these tests pin", the docstring claims max|diff| 0 on 14 frames. The test runs 6 seeds with a `< 1e-9` tolerance. The 14-frame exact result comes only from the measurement script, so the docstring overstates what the suite protects.
  - Fix: Either parametrize over `range(14)` and assert a difference of exactly 0, or write "6 frames within 1e-9 here; 14 frames at exactly 0 in the measurement script".
- **(NIT) pandas_ta/cycles/zcperiod.py:82** — `period_min=200` with no `period_max` sets both bounds to 200 and returns a constant column (`ZCPERIOD_HALF_A7_50_200_200`, 1 distinct value). `period_min=100` does the same at 100. The docstring does not mention it.
  - Fix: When the resolved bounds are not strictly increasing, fall back to the default pair (2, 100), and add that case to `test_short_series_and_bad_arguments`.
- **(NIT) docs/ZcperiodMeasured.md:54-56** — "It is a short-cycle measure on noisy prices, as the source's author warns" credits the author with a conclusion he is not quoted making. The quote says only "a bit more erratic". The short-cycle and floor behaviour is this port's own measurement on synthetic frames.
  - Fix: Split the sentence: give the floor share and medians as this port's measurement, then quote the author separately on erratic behaviour.

## Summary

The arithmetic survives; the write-up does not. The recursion, signs, event order, interpolation, both trackers, hold and clip match the issue line by line, and the module agrees with the event-list reference at max|diff| 0 on 28 columns. But the receipt and test docstring swear that one script prints numbers it never prints, and the QTR sine explanation reports one level of a two-level output and blames the wrong component. In a repository whose own CLAUDE.md names unmeasured claims as its dominant defect, that is a REVISE.

**Criteria checked:** all five wiring points are present, and the accessor forwards every parameter. Gate B's mutants are real and caught at the asserted counts. Gate C's counts and Gate D's scale results reproduce, as do the printed sweep figures, including HT_DCPERIOD at 0.0224 / 0.0357. Column names encode the parameters, and the helper imports follow the `msw_sine` template. A freshly rendered dictionary matches the one in the tree.

**Conflict with the current repository:** the criterion to bump README counts and `CATEGORY_TOTAL` is stale. CLAUDE.md (#331) forbids retyped counts and `CATEGORY_TOTAL` was replaced, so leaving both untouched is correct. Gate E is owed and is not a finding.

**Commands run:** `python docs/measure_zcperiod.py` plain and with `--sweep`; the six targeted test modules with test_wiring_accessors.py last (2364 passed, 8 skipped); the dictionary generator (one scratch copy left at /tmp/zc_review_dictionary.md); and read-only one-liners for QTR levels, medians, HALF/QTR rho, guard removal, edge arguments and sweep coverage.

**Not checked:** the original Dekalog source, real market data, the full suite, and the private repo's suite.
