# Fix log — ovlp review round 3 (round-3 PASS; MINOR and NITs applied at the user's request)

Snapshot before fixes: commit ba61cdf (round-3 PASS). These edits are new, so that PASS no longer counts until round 4 passes.

## Applied
- MINOR pandas_ta/candles/ovlp.py:28-33 (high < low NaN credited to issue #514): added "The high < low case is the contributor's choice, not the issue's (docs/OvlpMeasured.md, decision 3)". The receipt is cited by decision name, not by line number, so it does not go stale when lines shift. Also applied the optional wording: "(the source would divide by a negative range)" → "the source gives -0.0 there: the overlap clips to 0 at L204 and L212 divides it by the negative range; read from the source, not run in Pine".
  Checked against the source: pine:204 `math.max(0, math.min(high[1], high) - math.max(low[1], low))`. For high < low, min(high[1], high) ≤ high and max(low[1], low) ≥ low, so the difference is ≤ high - low < 0 and clips to 0. pine:212 `fr != 0 ? overlapRange() / fr * 100 : 0.0` with fr = high - low < 0 takes the division branch, and 0 / negative = -0.0 in IEEE. A Python check this session gives `max(0.0, min(9.0,5.0)-max(8.0,6.0))/(5.0-6.0)*100` → `-0.0`. Not run in Pine, and the text says so.
- NIT docs/OvlpMeasured.md:138, 160-164: rewrapped (text unchanged). The prose lines that are still over 90 columns, 12, 14 and 151, were long before this round and are outside the NIT's ranges. Tables 50-51 and 129 are left as they are.
- NIT docs/reviews/2026-12-04-ovlp-review-r2-fix.md:23: "128-130" → "130-132".

## Adjusted
- docs/OvlpMeasured.md decision 3 (lines 33-36): the same "would divide by a negative range" wording, rewritten to match the -0.0 statement (grep `negative range` over the target found OvlpMeasured.md:34; ovlp.py:32-33 (at ba61cdf) has the same phrase across a line break).
- r2-fix.md:23 cite: "130-132" is the table's data-row range at ba61cdf, the commit that log describes. The decision-3 edit above adds one line, so at this round's HEAD the rows are at 131-133. The log is historical and keeps the range for its own commit.

## Declined
- none

## Deferred
- NIT ovlp.py:70-71 `fillna(method=...)` (from round 1): still consistent with the siblings.
- BLOCKED (owner, optional): narrow CLAUDE.md:200 "on every local run".

## Verification (this session, after the edits)
- `python -m pytest tests/test_ovlp.py tests/test_wiring_accessors.py -q`: 84 passed.
- `python docs/measure_ovlp.py`: exit 0.
- `python docs/gen_indicator_dictionary.py <scratchpad>`: byte-identical to docs/IndicatorDictionary.md.
