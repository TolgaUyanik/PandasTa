# Brutally Honest Review — ovlp port #514 (round 4)

**Date:** 2026-12-04
**Target:** HEAD e423d6a — NOTICE, docs/IndicatorDictionary.md, docs/OvlpMeasured.md, docs/measure_ovlp.py, pandas_ta/__init__.py, pandas_ta/candles/__init__.py, pandas_ta/candles/ovlp.py, pandas_ta/core.py, tests/test_ovlp.py (review logs as context)
**Type:** code (with receipt doc held to the measured-claims rule)
**Context read:** CLAUDE.md (sha1 d470d962); docs/pine/WmzTjacw-BH-Lib.pine (sha1 21168b56, unchanged; L160-175, L198-216); r3.md (569db5a2); r3-fix.md (fea3a265); issue #514 + 1 comment
**Verdict:** PASS (reply on-contract; no CRITICAL/MAJOR; open list empty). Round 4 of 4.
**Coverage:** checked 24; not_checked: full suite at e423d6a (only docstrings, docs and logs changed since ba61cdf; docstring-reading tests re-run; Gate F text scoped to 6dc14c4); Gate C real data and Gate E (owner-only)
**Open list:** none

## Prior findings
- none

## Findings

### MINOR / NIT (deferred: not applied, per the user's instruction)
- **MINOR pandas_ta/candles/ovlp.py:32-34; docs/OvlpMeasured.md:34-35** (fix-text): "the source gives -0.0 there" is stated for every high < low bar. On the first bar, or any bar whose prior bar is NaN, Pine gives na, which conflicts with the module's own first-bar sentence (ovlp.py:22-24). This is the third over-wide quantifier. It traces back to the round-3 reviewer's suggested wording, which named no population.
  - Fix: "the source gives -0.0 there when the prior bar has a value (…)", in both places.
- **MINOR tests/test_ovlp.py:95-102** (missed-r1): decision 3 (high < low → NaN) is untested. No hand-built case and none of the three frames has a high < low bar (0/0/0). A `where(bar_range != 0)` mutant would go uncaught, and `_loop` shares the guard.
  - Fix: assert `pd.isna(ovlp(*_hl([(10.0, 8.0), (5.0, 6.0)])).iloc[1])`.
- **MINOR docs/reviews/2026-12-04-ovlp-review-r3-fix.md:12** (fix-text): the grep claim is false. At ba61cdf, "negative range" in ovlp.py is split across lines 32-33, so the grep finds only OvlpMeasured.md:34.
  - Fix: "grep `negative range` over the target found OvlpMeasured.md:34; ovlp.py:32-33 (at ba61cdf) has the same phrase across a line break".

## Blocked
- owner | Gate E run + ledger row for `ovlp` (ρ vs RD_OUTSIDE_BAR, GAPM_40_20 per #514) | "Gate E owed" skip with GATE_E_PENDING_OK=1 (1884 passed, 1 skipped)
- owner | Gate C on real BIST data + private repo Gate F | owner-only
- owner | optional: narrow CLAUDE.md:200 "on every local run" | carried from r2/r3
- process (upstream of the recurring MINOR) | reviewer `fix:` text that states a source behaviour must name the population it holds for | r3.md:20 wording copied unscoped

## Ledger
- ovlp.py:32-34 -0.0 → pine:204, 212 + probe; holds when the prior bar has a value; OVER-SCOPED on the first bar/NaN prior
- ovlp.py:33-34, OvlpMeasured.md:35 hedge → present
- ovlp.py:35-36 contributor's choice → issue #514 body (flat bar only)
- ovlp.py:31-32 high<low NaN → ovlp.py:65 + probe `[nan, 0.0, nan]`; untested
- ovlp.py:22-24, OvlpMeasured.md:53-55 first bar → pine:204, 212
- OvlpMeasured.md:96-99, 115-118, 130-133, 136-138 → observed: measure_ovlp.py at e423d6a
- OvlpMeasured.md:139 isIB → pine:167-171
- OvlpMeasured.md:156-165 Gate F → r1 report; ledger test observed
- IndicatorDictionary.md → observed: byte-identical regeneration
- r3-fix.md:7, :13, :23-25 → observed
- r3-fix.md:12 grep claim → UNBACKED

## Summary

PASS, with three MINOR findings. All r3 items landed, and the -0.0 derivation is correct wherever the prior bar has a value. But the wording was copied without a population, so it conflicts with the first-bar sentence, the third over-wide quantifier in four rounds. A decision-3 test has been missing since round 1, and one grep claim in r3-fix.md is false. Every receipt number reproduces, 84 tests pass, and the dictionary is byte-identical.
