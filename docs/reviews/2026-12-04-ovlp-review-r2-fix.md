# Fix log — ovlp review round 2 (deferred MINOR/NITs applied at the user's request)

Snapshot before fixes: commit a92d760 (round-2 PASS). These edits are new, so that PASS no longer counts until round 3 passes.

## Applied
- MINOR docs/OvlpMeasured.md:157-158 "a failure on every local run": replaced with the finding's fix text ("a failure on a local run without `GATE_E_PENDING_OK=1` (observed: `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`), and a "Gate E owed" skip when it is set, as CI does on the way to `dev` (CLAUDE.md, "Owed, not failed")"). Cites checked: with the variable set, the ledger test gives `1884 passed, 1 skipped` (this session).
- NIT pandas_ta/candles/ovlp.py:22-23: "the source's result is na there unless the first bar is flat (then 0.0, L212; deviation 2)". Mirrored at docs/OvlpMeasured.md:52-54 ("decision 2", the receipt's own term). Cite checked: WmzTjacw-BH-Lib.pine:212 `fr != 0 ? overlapRange() / fr * 100 : 0.0`.
- NIT pandas_ta/candles/ovlp.py:94 (public docstring): "NaN when high == low" → "NaN when high <= low" (ovlp.py:61 `bar_range.where(bar_range > 0)`).
- NIT docs/OvlpMeasured.md:133-136 hedge → measurement: measure_ovlp.py "Nearest neighbours" now prints "OVLP==1 and not strict inside with equal high or low" (equal high or equal low with the prior bar). Output this session: tick-rounded 249, walk 0, walk-2 0. The doc now says "all 249 have an equal high or an equal low with the prior bar" and cites that line; the "read from the definitions, not measured" hedge is removed.
- NIT docs/OvlpMeasured.md:50 Pine cell now `fr = fullRange(); fr != 0 ? overlapRange() / fr * 100 : 0.0` (pine:211-212). measure_ovlp.py: extra blank line in main() deleted. OvlpMeasured.md:101 rewrapped.

## Adjusted
- OvlpMeasured.md mirror of the first-bar NIT says "decision 2", not "deviation 2": the receipt's Gate A table calls them "decisions 1–3" (OvlpMeasured.md:50).

## Declined
- none

## Deferred
- NIT ovlp.py:70-71 `fillna(method=...)` (from round 1): still consistent with the siblings.
- BLOCKED (owner, optional): narrow CLAUDE.md:200 "on every local run". Not touched; CLAUDE.md is outside the target.

## Verification (this session, after the edits)
- `python docs/measure_ovlp.py`: exit 0. The neighbours section is as above, and the ρ and counts match the table at OvlpMeasured.md:130-132.
- `python -m pytest tests/test_ovlp.py tests/test_wiring_accessors.py -q`: 84 passed.
- `GATE_E_PENDING_OK=1 python -m pytest tests/test_gate_e_ledger.py -q`: 1884 passed, 1 skipped.
- `python docs/gen_indicator_dictionary.py <scratchpad>`: byte-identical to docs/IndicatorDictionary.md.
