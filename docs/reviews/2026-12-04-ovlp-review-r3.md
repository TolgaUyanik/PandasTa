# Brutally Honest Review — ovlp port #514 (round 3)

**Date:** 2026-12-04
**Target:** HEAD ba61cdf — NOTICE, docs/IndicatorDictionary.md, docs/OvlpMeasured.md, docs/measure_ovlp.py, pandas_ta/__init__.py, pandas_ta/candles/__init__.py, pandas_ta/candles/ovlp.py, pandas_ta/core.py, tests/test_ovlp.py (review logs in docs/reviews/ as context)
**Type:** code (with receipt doc held to the measured-claims rule)
**Context read:** CLAUDE.md (sha1 d470d962); docs/ImplementingAnIndicator.md (ff29dec7); r1.md, r1-fix.md, r2.md (cd5e3ba5), r2-fix.md (a57a5b7f); docs/pine/WmzTjacw-BH-Lib.pine (sha1 21168b56, unchanged); issue #514 + 1 comment
**Verdict:** PASS (reply on-contract; no CRITICAL/MAJOR; open list empty)
**Coverage:** checked 41; not_checked: full suite at HEAD (the reviewer's run hit its own 590 s timeout; the Gate F text is scoped to 6dc14c4, and every suite the later non-doc changes touch was re-run); Gate C real data and Gate E (owner-only)
**Open list:** none

## Prior findings
- none (round 2 raised no CRITICAL/MAJOR)

## Findings

### MINOR / NIT (deferred)
- **MINOR pandas_ta/candles/ovlp.py:28-33** (missed-r1): "TWO DELIBERATE DEVIATIONS … (issue #514's choices)" also covers the high < low NaN. The issue names only the flat bar, and the receipt calls high < low the contributor's choice, open to the owner (OvlpMeasured.md:33-36).
  - Fix: after "covers both." add "The high < low case is the contributor's choice, not the issue's (docs/OvlpMeasured.md:33-36)". Optionally, replace "(the source would divide by a negative range)" with "(the source gives -0.0 there: the overlap clips to 0, pine:204, 212)".
- **NIT docs/OvlpMeasured.md:138, 160-164** (fix-text): an unwrapped 136-character line and a ragged wrap. Fix: rewrap 134-139 and 155-164 at about 90 columns, text unchanged.
- **NIT docs/reviews/2026-12-04-ovlp-review-r2-fix.md:23** (fix-text): the cite "OvlpMeasured.md:128-130" leaves out the walk and walk-2 rows. Fix: change it to "130-132".

## Blocked
- owner | Gate E run + ledger row for `ovlp` (ρ vs RD_OUTSIDE_BAR, GAPM_40_20 per #514) | ledger test: 1 failed without the variable; "Gate E owed … ['ovlp']" skip with it
- owner | Gate C on real BIST data + private repo Gate F | owner-only
- owner | optional: narrow CLAUDE.md:200 "on every local run" | a local run with GATE_E_PENDING_OK=1 skips

## Ledger
- OvlpMeasured.md:22 "20 tests" → observed: pytest --co
- OvlpMeasured.md:50 Pine cell → pine:211-212
- OvlpMeasured.md:52-54, ovlp.py:22-24 flat first bar → pine:212 (read from the source, stated so)
- ovlp.py:95 "NaN when high <= low" → ovlp.py:62
- OvlpMeasured.md:96-103, 115-117, 130-132, 136-137 → observed: measure_ovlp.py
- OvlpMeasured.md:137-138 isIB → pine:167-171
- OvlpMeasured.md:160-163 local failure / owed skip → observed: ledger test, both ways; CLAUDE.md:195-199
- OvlpMeasured.md:155-157 suite counts at 6dc14c4 → r1 report
- ovlp.py:20 NaN instead of 0.0 when range not positive → pine:204, 212 (source gives -0.0 for high<low)
- ovlp.py:28 "issue #514's choices" for high<low → OVER-SCOPED (MINOR above)
- r2-fix.md:23-26 Verification → observed; cite range too narrow (NIT above)

## Summary

All four r2 items landed and every number they touch reproduces. The new 249 count backs the claim that replaced the hedge, the "every local run" universal is gone, and the first-bar sentence matches pine:212. 84 tests pass and the dictionary regenerates byte-identical. What remains is a one-line misattribution of the high < low choice to the issue, plus two cosmetic NITs.
