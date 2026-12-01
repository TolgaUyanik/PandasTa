# SHOCKSTATE auto run — manifest

**Invocation:** `/brutally-honest-review --auto "SHOCKSTATE: port the indicator of issue #445 through Gates A-D, the wiring, the tests and docs/<Name>Measured.md, per the issue and the rules in your system prompt..."` (Mode C — free-form single-task list).

## Task

One task: port `shockstate` (Kaufman price-shock direction with close-location state,
issue #445) through Gates A–D, wiring, tests, and `docs/ShockstateMeasured.md`. Gate E
and the whole repo suites are explicitly out of scope — owned by the launcher after
this session.

## Clarification (Phase 2)

None needed. The issue text (quoted in full in the launcher's system prompt) fully
specifies the formula, parameters (`k=1.5`, `zone=0.2`, `atr_length=60`, `atr_lag=30`),
output column names, and every edge case (NaN warm-up at 91 bars, the zero-ATR
no-special-case rule, the `high==low` all-flags-0 rule, strict vs. inclusive
comparisons, at-most-one-flag-per-bar). No ambiguity surfaced during implementation.

## Execution map

Single task, no parallel scope conflicts to manage: implemented on the main thread
(scaffold via `docs/new_indicator.py candles shockstate`, then the module, tests,
wiring, and receipt), gated by a fresh `Explore`-subagent Fletcher reviewer per round.

## Rounds

1. **Round 1** (commit `ba6c002`): implementation + receipt. Reviewer verdict:
   **REVISE** — 1 CRITICAL (the receipt's Gate D "none is a constant column" claim
   contradicted `docs/IndicatorDictionary.md`'s own canonical 600-bar probe, which
   tags 3 of 4 columns `CONST` on that exact frame — an unreconciled contradiction in
   the same commit), 1 NIT (Gate B's "3 of 21" mutant-sweep figure needed the
   CANDLE-1/`smc_sweep`-escape precedent to explain the low hit rate).
2. **Round 2** (commit `3334947`): added `measure_shockstate.py`'s `dictionary_probe()`
   to reproduce the dictionary's exact frame and report its fire counts (`UP_HI`
   1/600, others 0/600) directly in the receipt; reconciled against the larger
   synthetic frames (3,000-bar + 10×1,000-bar) where all four columns do fire;
   downgraded the Gate D claim from "none constant" to "fires on at least one frame
   tried, not every frame"; named the per-column check the launcher's Gate E run must
   make. Cited the CANDLE-1/`smc_sweep` precedent (0/775 real leaks, 87/775 mutant
   caught, 11.2%) in Gate B. Reviewer verdict: **PASS**, 1 residual NIT (a vague "a
   handful" threshold in the Gate E follow-up instruction).
3. **Post-PASS cleanup** (this commit): tightened "a handful" to a concrete "fewer
   than 3 of the 89 frames (<5%)" per the round-2 NIT. Not re-reviewed — Mode C does
   not require a third round for a NIT-only residual after a PASS.

Full reviewer reports: `01-shockstate.md` (both rounds, verbatim).
