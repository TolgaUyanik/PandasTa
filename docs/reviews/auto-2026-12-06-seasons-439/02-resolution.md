# Resolution pointer — items closed after this run

This folder's own `99-summary.md` (follow-ups column) and `01-seasons.md:37` (SUMMARY
text) still read "Gate C real-data counts" owed and "six fixtures" — both are stale.
This repo's rule is new-files-only under `docs/reviews/**`, so those two files are not
edited; this pointer records what actually happened instead.

- "Gate C real-data counts" follow-up: closed. `docs/SeasonsMeasured.md`'s Gate C row
  now carries the real-data figures (395,823 of 398,849 pooled bars non-NaN, all
  non-zero, from the Gate E ledger run).
- "six fixtures" / "six hand-computed cases": was a miscount. `tests/test_seasons.py`
  has seven `test_hand_computed_*` functions; `docs/SeasonsMeasured.md` and the test
  module's own docstring now both say "seven".

Both were fixed in the pre-push review-gate round-1 fix pass (`docs/reviews/auto-2026-12-06-seasons-439-gate1/`),
not in this run.
