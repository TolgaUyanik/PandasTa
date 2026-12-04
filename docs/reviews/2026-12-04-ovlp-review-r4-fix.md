# Fix log — ovlp review round 4 (round-4 PASS; three MINORs applied at the user's request)

Snapshot before fixes: commit e423d6a (round-4 PASS; b9b2e84 added only the r4 report). These edits are new, so that PASS no longer counts until round 5 passes. Round cap: 5 (repo rule, per the user).

## Applied
- MINOR ovlp.py:32-34 and OvlpMeasured.md:34-35 (unscoped -0.0): both now read "the source gives -0.0 there when the prior bar has a value". Cites: pine:204 (min/max with an na prior give na) and pine:212. This now agrees with the first-bar sentence at ovlp.py:22-24.
- MINOR tests/test_ovlp.py (decision 3 untested): added `test_gate_a_malformed_bar_is_nan`, prior (10, 8), current (5, 6) → NaN, and listed it in the module docstring's GATE A bullet. OvlpMeasured.md decision 3 now names the test, and the test count is updated "20 tests" → "21 tests" (observed: `pytest tests/test_ovlp.py --co -q` gives "21 tests collected").
  It catches the reviewer's mutant. Probe this session: exec of the module source with `bar_range.where(bar_range != 0)` gives `[nan, -0.0]` on these two bars, and the real module gives `[nan, nan]`. The probe is not committed as a test.
- MINOR r3-fix.md:12 (false grep claim): now "grep `negative range` over the target found OvlpMeasured.md:34; ovlp.py:32-33 (at ba61cdf) has the same phrase across a line break".

## Adjusted
- none

## Declined
- none

## Deferred
- NIT ovlp.py:70-71 `fillna(method=...)` (from round 1): still consistent with the siblings.
- BLOCKED (owner, optional): narrow CLAUDE.md:200 "on every local run".
- BLOCKED (process, from r4): reviewer `fix:` text that states a source behaviour must name its population. This is outside the repo.

## Verification (this session, after the edits)
- `python -m pytest tests/test_ovlp.py -q`: 21 passed.
- `GATE_E_PENDING_OK=1 python -m pytest tests/test_gate_e_ledger.py tests/test_wiring_accessors.py -q`: 1948 passed, 1 skipped.
- `python docs/measure_ovlp.py`: exit 0.
- `python docs/gen_indicator_dictionary.py <scratchpad>`: byte-identical to docs/IndicatorDictionary.md.
- `git grep -n "20 tests\|gives -0.0"` over the target: no "20 tests" is left, and both -0.0 sentences carry "when the prior bar has a value". The new test's docstring says "when the prior bar has a value" too.
