# Fix log — ovlp review round 1 (applied in commit a92d760, by the contributor)

Snapshot before fixes: commit 6dc14c4. After fixes: a92d760.

## Applied
- MAJOR docs/OvlpMeasured.md:96-97, 101-104 (unbacked cross-platform claims): the "Cross-platform note" paragraph is deleted. The 1e-12 sentence is rewritten to "a bound of `1e-12` would fail on `walk-2`, whose ×10 difference is 5.288e-12 (this machine; `python docs/measure_ovlp.py`, section "Gate D")".
- MAJOR docs/OvlpMeasured.md:13, 136 (Gate F reported done / PR body does not exist): the Status line now says Gate F is not green locally. The Gate F section now gives the round-1 run (33 failed, 18057 passed, 128 skipped), says 32 failures are the arm64 baseline posted on #514 and 1 is the owed Gate E row, and says CI on `dev` decides.
- MINOR core.py `ovlp(self, length=None, ...)`: `length` removed → `def ovlp(self, offset=None, **kwargs)`.
- MINOR OvlpMeasured.md:127-132 nearest neighbour: new measure_ovlp.py section "Nearest neighbours (synthetic frames, NOT Gate E)" and a new doc table (ρ vs CDL_INSIDE / RD_OUTSIDE_BAR, OVLP==1 vs strict-inside counts).
- MINOR tests/test_ovlp.py:144-159 mutant: added `_prior_mutant` (`high.shift(1)`/`low.shift(1)` → `shift(-1)`, count==1 guards). Both mutants are asserted `== 1`. The test is renamed `test_no_look_ahead_and_the_mutants_are_caught`.

## Adjusted
- none

## Declined
- none

## Deferred
- NIT ovlp.py:70-71 `fillna(method=...)`: kept consistent with the sibling modules, as the finding allows.

## Edits beyond the findings (to be reviewed as changed lines)
- OvlpMeasured.md:11-12: note that the local Pine copy goes to `docs/pine/WmzTjacw-BH-Lib.pine`, gitignored by `docs/pine/*`.
- OvlpMeasured.md nearest-neighbours prose: explains the 249 tick-rounded bars as equal-high/equal-low bars, citing "Pine's `isIB()`, L167–171", hedged "read from the definitions, not measured bar by bar".
- OvlpMeasured.md Gate F: "this branch touches none of those files" (claim about the 32 baseline failures).
- docs/reviews/2026-12-04-ovlp-review-r1.md committed.

## Context change
- The Pine source docs/pine/WmzTjacw-BH-Lib.pine (round 1: absent, BLOCKED) was written on 2026-12-04 from the user's paste. It is untracked (gitignored).
