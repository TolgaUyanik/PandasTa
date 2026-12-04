# Brutally Honest Review — ovlp port #514 (round 5, final)

**Date:** 2026-12-04
**Target:** HEAD 3ac98bb — NOTICE, docs/IndicatorDictionary.md, docs/OvlpMeasured.md, docs/measure_ovlp.py, pandas_ta/__init__.py, pandas_ta/candles/__init__.py, pandas_ta/candles/ovlp.py, pandas_ta/core.py, tests/test_ovlp.py (review logs as context)
**Type:** code (with receipt doc held to the measured-claims rule)
**Context read:** CLAUDE.md (sha1 d470d962); docs/pine/WmzTjacw-BH-Lib.pine (sha1 21168b56, L198-216); r4.md (08082448); r4-fix.md (68872e79); r3-fix.md (16be9366); issue #514 metadata (updatedAt 2026-12-04T08:19:38Z, 1 comment); `git show ba61cdf:pandas_ta/candles/ovlp.py`
**Verdict:** PASS (reply on-contract; no CRITICAL/MAJOR; open list empty). Round 5 of 5 (repo cap).
**Coverage:** checked 27; not_checked: full suite at 3ac98bb (Gate F text scoped to 6dc14c4; the only runtime change since is core.py:912 dropping `length`, with no other caller; affected suites re-run); Gate C real data and Gate E (owner-only)
**Open list:** none

## Prior findings
- none

## Findings

### MINOR / NIT (deferred: not applied, per the user's instruction)
- **NIT pandas_ta/candles/ovlp.py:65** (missed-r1): the comment credits the guard with the flat-bar NaN, but a flat bar is already 0/0 = NaN without it. The guard only decides the high < low case. A no-guard mutant passes every test except `test_gate_a_malformed_bar_is_nan` (observed by exec probe).
  - Fix: "# range <= 0 -> NaN (deviations 2-3); the guard decides only high < low, since a flat bar is 0/0 = NaN anyway".
- **NIT pandas_ta/candles/ovlp.py:20-21, :28** (missed-r1): line 20-21 ("0.0 when the range is not positive", all under deviation 2) and the header "(issue #514's choices)" are wider than the body at :32-37, which gives the high < low part to the contributor.
  - Fix: :20-21 → "NaN instead of 0.0 when the range is 0 (deviation 2; high < low: decision 3, below)"; :28 → "(issue #514's choices; the high < low part of 2 is the contributor's)". Or delete "(issue #514's choices)".
- **NIT pandas_ta/candles/ovlp.py:35-36; tests/test_ovlp.py:13** (fix-text): a stub line left after the reflow; the test docstring line is 82 columns.
  - Fix: rewrap to 79 columns, no claim change.

## Blocked
- owner | Gate E run + ledger row for `ovlp` (ρ vs RD_OUTSIDE_BAR, GAPM_40_20 per #514) | "Gate E owed" skip with GATE_E_PENDING_OK=1 (1948 passed, 1 skipped)
- owner | Gate C on real BIST data + private repo Gate F | owner-only
- owner | optional: narrow CLAUDE.md:200 "on every local run" | carried from r2-r4
- process | reviewer `fix:` text stating a source behaviour must name its population | carried from r4; outside the repo

## Ledger
- ovlp.py:32-35, OvlpMeasured.md:34-36, test_ovlp.py:107-108 scoped -0.0 → pine:204, 212 + mutant probe [nan, -0.0]
- test_ovlp.py:108 no frame has high<low → observed 0/0/0
- test_ovlp.py:108-109 only this case pins the guard → observed: `!= 0` and no-guard mutants fail only this test
- OvlpMeasured.md:22 "21 tests" → observed: pytest --co
- OvlpMeasured.md:36-37 pinned by the new test → observed
- OvlpMeasured.md:96-105, 115-121, 130-141, 145-146 → observed: measure_ovlp.py
- IndicatorDictionary.md → observed: byte-identical regeneration
- r3-fix.md:12 corrected grep → observed
- r4-fix.md:6-8, 23-27 → observed (all reproduce)

## Summary

PASS. All three r4 MINORs landed and each is backed by a run. The -0.0 sentence is scoped in all three places. The new decision-3 test is meaningful: both mutants fail it and nothing else does. The probe also found that, before this test, deleting the guard failed no test at all. Every receipt number reproduces, and the dictionary is byte-identical. What remains is three NITs: a guard comment, a header that says more than its body, and a wrap.
