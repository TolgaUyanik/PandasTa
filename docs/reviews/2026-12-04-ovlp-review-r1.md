# Brutally Honest Review — ovlp port #514 (round 1)

**Date:** 2026-12-04
**Target:** commit 6dc14c4 — NOTICE, docs/IndicatorDictionary.md, docs/OvlpMeasured.md, docs/measure_ovlp.py, pandas_ta/__init__.py, pandas_ta/candles/__init__.py, pandas_ta/candles/ovlp.py, pandas_ta/core.py, tests/test_ovlp.py
**Type:** code (with receipt doc held to the measured-claims rule)
**Context read:** CLAUDE.md (git 9754465); docs/ImplementingAnIndicator.md (git 9754465); gh issue 514 + its one comment; tests/test_rd_outside_bar.py:125-140; tests/test_tvstop.py (git 9754465); docs/new_indicator.py:150; NOTICE; commit 6dc14c4
**Verdict:** REVISE
**Coverage:** checked 41 numbers/claims/requirements; not_checked: Gate A line-by-line vs BH_Lib Pine source (not on disk); Linux x86_64 numbers (no run/output); Gate C real data and Gate E (owner-only)
**Open list:** docs/OvlpMeasured.md:96-97,101-104 — r1; docs/OvlpMeasured.md:13,136 — r1

## Findings

### MAJOR
- **docs/OvlpMeasured.md:96-97, 101-104** (class: quantified cross-platform claims with no run behind them; instances: only these two, `grep -n "Linux\|3.13\|5.29"`). The doc claims a Linux x86_64 / Py 3.13.18 run with "identical Gate A, B and tie numbers" and walk ×10 = 3.286e-12, but there is no output for that run. The "worst 5.29e-12, measured on Linux x86_64" figure is actually the arm64 walk-2 ×10 value (5.288e-12) from this machine.
  - Fix: delete lines 101-104. On line 97, replace the parenthetical with "(worst 5.288e-12, `walk-2` ×10, this machine; `python docs/measure_ovlp.py` section "Gate D")".
- **docs/OvlpMeasured.md:13, 136** (class: gate reported done, and a result pointed at an artifact that does not exist; instances: only these two, `grep -n "half of F\|PR body"`). The doc says "this repo's half of F done", but the full suite on 6dc14c4 gives **33 failed, 18057 passed, 128 skipped**. 32 of the failures are the pre-existing baseline from the #514 comment, and the 33rd is the owed Gate E row for `ovlp`. Line 136 points to "the PR body", but no PR exists for this branch.
  - Fix: line 13 → "Gates A, B and D done by the contributor on synthetic frames; Gate F not green locally (see Gate F)". On lines 135-137, put the observed `33 failed, 18057 passed, 128 skipped` line, attribute 32 failures to the #514 comment baseline and 1 to the owed Gate E row (CLAUDE.md:195-201), and say that CI on `dev` decides F.

### MINOR / NIT
- **MINOR pandas_ta/core.py `def ovlp(self, length=None, ...)`**: the accessor accepts `length` and drops it, so `df.ta.ovlp(length=5)` silently returns the default. Fix: `def ovlp(self, offset=None, **kwargs):`, as at core.py:934.
- **MINOR docs/OvlpMeasured.md:127-132**: no nearest-neighbour measurement. On synthetic frames, OVLP_1==1 matches CDL_INSIDE≠0 exactly on untied prices. Fix: add a measure_ovlp.py section with Spearman ρ vs `cdl_inside` and `rd_outside_bar`, plus the OVLP==1 & CDL_INSIDE==0 count, and paste its output labelled "synthetic, not Gate E".
- **MINOR tests/test_ovlp.py:144-159**: the mutant only shifts the whole result. Fix: add a mutant that turns `high.shift(1)`/`low.shift(1)` (ovlp.py:55-56) into `shift(-1)` with a `src.count(...)==1` guard, and assert `_reach == 1` for both mutants.
- **NIT pandas_ta/candles/ovlp.py:70-71**: `fillna(method=...)` is deprecated, but it was copied from the siblings. Leave it unless the siblings change too.

## Blocked
- contributor/owner | put `docs/pine/WmzTjacw-BH-Lib.pine` on disk so the Gate A citations (L13, L25–26, L203–204, L210–212) and the header-line claims can be checked | `ls docs/pine` shows only RA2vGpkA-ta.pine
- owner | run Gate E (687 comparators + RD_OUTSIDE_BAR, GAPM_40_20 per #514) and record the ledger row | ledger test: 1 failed (missing `ovlp` row); with GATE_E_PENDING_OK=1: 1 skipped "Gate E owed"
- owner | Gate C on real data; the private repo's half of Gate F | owner-only

## Ledger
- OvlpMeasured.md:20, 22, 57-65, 67-70, 79-83, 91-95, 97 (3.664e-14), 114-119, 124-125 → observed: pytest / measure_ovlp.py
- OvlpMeasured.md:96-97 "measured on Linux x86_64" → UNBACKED
- OvlpMeasured.md:101-104 Linux run → UNBACKED
- OvlpMeasured.md:13 "half of F done" → UNBACKED (33 failed)
- OvlpMeasured.md:136 "PR body" → UNBACKED (no PR)
- OvlpMeasured.md:44-48, ovlp.py:10-21 Pine citations → UNBACKED here (source not on disk)
- test_ovlp.py:12-13, 18, 185-187 → observed / docs/new_indicator.py:150
- IndicatorDictionary.md → observed: regenerated into the scratchpad, byte-identical

## Summary

The math and wiring are correct: the formula matches the issue, NaN edges and offset/fillna behave correctly, all five touch points are present, NOTICE is correct, and the dictionary regenerates byte-identical. Every arm64 number reproduces. The receipt still breaks the repo's central rule twice: it cites a Linux run with no output anywhere (and one of its "Linux" figures is the arm64 number), and it says Gate F is done when the only full-suite run gives 33 failures and points to a PR that does not exist. Gate A against the source stays unchecked until the Pine file is on disk.
