# Codex review — ovlp port #514

**Date:** 2026-12-04
**Tool:** codex-cli 0.174.0, `codex exec -s read-only`
**Target:** `git diff 78de823 3ac98bb`, limited to NOTICE, docs/IndicatorDictionary.md, docs/OvlpMeasured.md, docs/measure_ovlp.py, pandas_ta/__init__.py, pandas_ta/candles/__init__.py, pandas_ta/candles/ovlp.py, pandas_ta/core.py, tests/test_ovlp.py (docs/reviews/* excluded). At the time of the run, HEAD was d1d8f5f; the reviewed files did not differ from 3ac98bb.
**Prompt asked for:** correctness against docs/pine/WmzTjacw-BH-Lib.pine and issue #514 (first bar, flat bar, high<low, NaN input, offset/fillna), causality, scale-freeness, whether the tests are meaningful, wiring, licence/NOTICE, and the backing for every quantified claim, with each finding saying how it is known.
**Fixes applied:** none. The BHR round cap (5) is reached, so findings go to the PR body for the owner.

## Codex output (final message, verbatim)

VERDICT: REVISE

- **MINOR — `tests/test_ovlp.py:89`** — The tests pin first-bar, flat-bar, and malformed-bar behavior, but don't exercise NaN inputs, `offset`, or `fillna`/`fill_method`, despite those being part of the indicator's public API. Add hand-built cases that pin their output and NaN-mask behavior. **Known by reading the tests and docstring.**

Summary: The Pine formula is implemented as a causal, scale-free overlap fraction; the changed wiring and MPL-2.0 notice are present. `python docs/measure_ovlp.py` reproduced the reported measurements, and the targeted tests passed: **85 passed** (using `--capture=sys -p no:cacheprovider` because the default pytest capture could not create a temporary file). I could not verify the issue's stated choices: `gh issue view 514 --repo TolgaUyanik/PandasTa --comments` failed to connect to GitHub.

## Notes (main thread)

- REVISE with only one MINOR and no CRITICAL/MAJOR. Under the global pre-push rule ("push-ready only when at least one returns an actual PASS"), the PASS comes from BHR round 5 on 3ac98bb, and no reviewed file has changed since.
- Codex did not check the issue #514 requirements, because the read-only sandbox had no network access. BHR rounds 1-5 read the issue: body and 1 comment, updatedAt 2026-12-04T08:19:38Z per r5.
- Codex's finding checked on the main thread by reading the code, not running it: `grep -n "offset\|fillna\|fill_method\|np.nan" tests/test_ovlp.py` finds no use of `offset`, `fillna` or `fill_method` and no NaN-input case (its only "nan" hits are the result values in `_loop` and the malformed-bar test name). The finding holds. Round 1 BHR said "offset and fillna behave like the siblings", but that came from its own probes, not from a committed test.
- Full transcript (12,378 lines, mostly pytest warnings): /private/tmp/claude-501/s/628332429178/scratchpad/codex_full.log (scratchpad, not durable).
