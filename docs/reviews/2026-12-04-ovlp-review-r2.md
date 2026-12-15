# Brutally Honest Review — ovlp port #514 (round 2)

**Date:** 2026-12-04
**Target:** HEAD a92d760 — NOTICE, docs/IndicatorDictionary.md, docs/OvlpMeasured.md, docs/measure_ovlp.py, pandas_ta/__init__.py, pandas_ta/candles/__init__.py, pandas_ta/candles/ovlp.py, pandas_ta/core.py, tests/test_ovlp.py
**Type:** code (with receipt doc held to the measured-claims rule)
**Context read:** CLAUDE.md (sha1 d470d962); docs/pine/WmzTjacw-BH-Lib.pine (sha1 21168b56, NEW: context change, written 2026-12-04 from the user's paste, untracked); docs/OvlpMeasured.md; r1 report + r1-fix log; issue #514 + its comment; NOTICE:29; docs/IndicatorDictionary.md:54; pandas_ta/candles/cdl_inside.py; `git diff 6dc14c4 a92d760`
**Verdict:** PASS (reply on-contract; no CRITICAL/MAJOR; open list empty)
**Coverage:** checked 64; not_checked: full suite at a92d760 (the 9 failing files re-run at HEAD give exactly 33); Gate C real data and Gate E (owner-only)
**Open list:** none

## Prior findings
- docs/OvlpMeasured.md:96-97, 101-104 (unbacked Linux claims) — CLOSED (fix log: Applied)
- docs/OvlpMeasured.md:13, 136 (Gate F done / PR body) — CLOSED (fix log: Applied)

## Findings

### MINOR / NIT (deferred: not applied inside the loop)
- **MINOR docs/OvlpMeasured.md:157-158** (fix-text): "a failure on every local run" turns a conditional into a universal. With `GATE_E_PENDING_OK=1` it is a skip.
  - Fix: "a failure on a local run without `GATE_E_PENDING_OK=1` (observed: tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one), and a 'Gate E owed' skip when it is set, as CI does on the way to `dev` (CLAUDE.md:195-199)".
- **NIT pandas_ta/candles/ovlp.py:22-23, 94; docs/OvlpMeasured.md:52-53** (context-change): Pine gives 0.0, not na, on a flat first bar (L212). The docstring at :94 omits that high < low also gives NaN.
  - Fix: ovlp.py:23 → "the source's result is na there unless the first bar is flat (then 0.0, L212; deviation 2)", and the same at OvlpMeasured.md:53. ovlp.py:94 → "NaN when high <= low".
- **NIT docs/OvlpMeasured.md:133-136** (fix-text): the 249-bar hedge could be a measurement. A probe gives 249/249 with an equal high or low (47 both, 106 high only, 96 low only).
  - Fix: add the count to measure_ovlp.py "Nearest neighbours" and cite it.
- **NIT docs/OvlpMeasured.md:50; docs/measure_ovlp.py:81-83; docs/OvlpMeasured.md:101** (fix-text): the Pine cell drops `fr = fullRange()`, there is an extra blank line (E303), and one line is unwrapped.
  - Fix: write the full Pine cell, delete one blank line, rewrap.

## Blocked
- owner | run Gate E (687 comparators + ρ vs RD_OUTSIDE_BAR, GAPM_40_20 per #514) and record the ledger row | test_gate_e_ledger: "no Gate E ledger row for ['ovlp']"
- owner | Gate C on real BIST data; the private repo's half of Gate F | owner-only
- owner | optional: narrow CLAUDE.md:200 "on every local run" | same over-wide quantifier, upstream of the MINOR

## Ledger
- ovlp.py:2-3, OvlpMeasured.md:10 header/author → WmzTjacw-BH-Lib.pine:1-2
- ovlp.py:10 v6 → pine:13
- ovlp.py:12-13, OvlpMeasured.md:48 → pine:25-26
- ovlp.py:14-16, OvlpMeasured.md:49 → pine:203-204
- ovlp.py:17-21, OvlpMeasured.md:30, 50 → pine:210-212 (×100 and `: 0.0` deviations stated)
- OvlpMeasured.md:135 isIB L167–171 → pine:167-171
- OvlpMeasured.md:133-135 249 bars → observed: probe
- OvlpMeasured.md:22, 59-67, 69-72, 83-87, 93-101, 111-119, 126-130, 141-142 → observed: measure_ovlp.py / pytest
- OvlpMeasured.md:12 gitignore → observed: .gitignore:171
- OvlpMeasured.md:155-157 32 baseline, branch touches none → observed: pytest on 8 files = 32; git diff --name-only
- OvlpMeasured.md:157-158 33rd = ovlp row → observed: ledger test message
- OvlpMeasured.md:158 "every local run" → OVER-SCOPED (MINOR above)
- test_ovlp.py:15-17 two mutants reach 1 → observed
- ovlp.py:22-23 first-bar na → OVER-SCOPED (NIT above)

## Summary

Both round-1 MAJORs are closed. Gate A, checked against the source for the first time, holds: every line citation is correct, the operands match L203-204, and the two deviations from L210-212 (the ×100 scale and the flat-bar value) are stated and fit the ML feature contract. All numbers reproduce digit for digit, 84 tests pass, and both mutants reach exactly 1. What is left is polish: one over-wide "every local run" (copied from CLAUDE.md), one first-bar edge case, and small doc tidying.
