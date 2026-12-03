# Manifest — basedepth (BASEDEPTH-35, issue #464)

## Task

Port issue #464 (BASEDEPTH-35): "the largest decline from a high to a later low (as a fraction
of that high) inside the last 35 bars", `BASEDEPTH_t = max over i<=j in t-34..t of (1 - low_j /
high_i)`, O'Neil (2009) *How to Make Money in Stocks*, ch. 2. Through Gates A-D, the wiring, the
tests, and `docs/BasedepthMeasured.md`. Gate E and the whole suites are the launcher's.

Single free-form task, resolved as one unit (Mode C, batch-of-one) — no task tags, no plan
file.

## Clarifications

None needed. The issue body and the issue-solver's own system-prompt rules (file allowlist,
Gate E deferral, CPU-variant requirement, forbidden shell commands) fully specified scope and
"done" criteria; no ambiguity required a conservative-reading judgment call beyond what the
system prompt already resolved (e.g. Gate E wording verbatim).

## Execution map

One task, main thread, sequential (implement -> gate -> fix -> re-gate). No parallel lane: a
single port touching five wiring files plus its own module/tests/docs has no independent
sub-scopes to split across agents.

## Rounds

1. Implement (main thread): scaffold via `docs/new_indicator.py performance basedepth`, write
   `pandas_ta/performance/basedepth.py`, `tests/test_basedepth.py`,
   `docs/measure_basedepth.py`, `docs/measure_basedepth_cpu.py`, `docs/BasedepthMeasured.md`,
   fix the accessor in `pandas_ta/core.py` (scaffold defaults to `close`; this indicator needs
   `high`/`low`), regenerate `docs/IndicatorDictionary.md`.
2. Gate round 1: Fletcher review (`Explore` subagent) — REVISE. One CRITICAL (the running-max
   shortcut silently returns a wrong number, not NaN, when a window contains a negative
   `low` — a hand-built counterexample, `high=[100,10,10]`, `low=[-5,-5,-5]`, gives 1.5 under
   the issue's literal formula vs. 1.05 from the unguarded shortcut), one MINOR (the causality
   probe only perturbs magnitude, never finiteness, so it can't see a bug confined to the
   validity-mask computation specifically).
3. Fix (main thread): added `low_win >= 0` to the per-window validity mask; updated the
   module's NaN-rules/`Returns:` docstring to the real precondition (`0 <= low <= high per
   bar`); added a regression test (`test_negative_low_is_nan_not_the_wrong_number`) and a
   second, NaN-based causality probe (`test_real_module_never_reads_a_future_nan_either`);
   re-ran `docs/measure_basedepth.py`/`_cpu.py` (module sha1 changed; all synthetic-frame
   numbers unchanged, since the fixtures never produce a negative low) and updated
   `docs/BasedepthMeasured.md` with an honest account of the bug, the new sha1, and the new
   22-test count everywhere it is cited.
4. Gate round 2: Fletcher review (`Explore` subagent) — PASS. Both round-1 findings confirmed
   genuinely fixed (not cosmetic), hand-verified against the actual code and a live pytest run;
   no new findings.

Round cap: 3 REVISE rounds per item (none hit; resolved in 1 REVISE + 1 PASS).

## Final state

`git status --short` before this commit:

```
 M docs/IndicatorDictionary.md
 M pandas_ta/__init__.py
 M pandas_ta/core.py
 M pandas_ta/performance/__init__.py
?? docs/BasedepthMeasured.md
?? docs/measure_basedepth.py
?? docs/measure_basedepth_cpu.py
?? pandas_ta/performance/basedepth.py
?? tests/test_basedepth.py
?? docs/reviews/auto-2026-12-03-basedepth-35/
```

Required test command (`tests/test_basedepth.py` + the six always-run modules +
`tests/test_impl_doc.py`): 2,005 passed, 7 skipped, 1 failed
(`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` — expected, Gate E is
owed to the launcher). `tests/test_basedepth.py` alone: 22 passed.
