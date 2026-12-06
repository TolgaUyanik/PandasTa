# TSMOMV-3 (issue #475) — auto run manifest

## Task

TSMOMV-3: port the indicator of issue #475 through Gates A-D, the wiring, the tests and
`docs/TsmomvMeasured.md`, per the issue and the issue-solver rules (average sign of the
63/126/252-bar returns; +1 all three up, -1 all three down). Gate E and the whole suites
are run by the launcher afterwards. Verification command (this session and every
subagent): `python -m pytest -q tests/test_tsmomv.py tests/test_readme_counts.py
tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py
tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
tests/test_prose_counts_match_the_csvs.py`, plus any PandasTa test module a finding
names, never the whole suite. `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
failing (naming `tsmomv`) is expected until the launcher's Gate E run and a receipt
session record the ledger row — not a finding.

## Clarifications (Phase 2)

None asked (AskUserQuestion unavailable in this headless session). One ambiguity resolved
by the most conservative reading, logged as an ASSUMPTION:

- **ASSUMPTION:** the issue fixes horizons at 63/126/252 but does not say whether the port
  should also accept overridden lengths. Followed this repo's own convention (every
  neighbouring math-sourced port — `osap_intmom`, `osap_lrrev`, `osap_mrrev` — ships
  overridable length parameters with the issue's values as defaults), the smaller-scope
  reading since it changes nothing about the shipped default behaviour and only adds
  flexibility already standard in this codebase.

## Execution map (Phase 3)

Single task, main thread (no parallel lane: one module, one test file, four wiring
touch points, all in one dependency chain). No worktree isolation needed.

## Log

1. Implemented `pandas_ta/momentum/tsmomv.py`, wired the four touch points
   (`pandas_ta/momentum/__init__.py`, `pandas_ta/__init__.py` → `Category["momentum"]`,
   `pandas_ta/core.py` accessor), wrote `tests/test_tsmomv.py` (15 tests: hand-derived
   10-bar fixture, independent per-bar loop, causality mutant + future-perturbation sweep,
   exact-equality scale-free at 4 scales, reachability/non-constant, the issue's own
   "seven possible values" bound, an exact-flat-horizon `sign(0)=0` case, wiring).
   Regenerated `docs/IndicatorDictionary.md`. Wrote `docs/measure_tsmomv.py` and
   `docs/measure_tsmomv_cpu.py` (CPU-feature variant per issue-solver rules) and ran both.
   Wrote `docs/TsmomvMeasured.md` with Gates A-D measured, Gate E marked pending.
2. Verification command run: `1 failed, 2213 passed, 7 skipped` — the failure is the
   expected Gate E "owed" row (names `ovlp` and `tsmomv`; `ovlp` pre-existing, unrelated).
   `docs/measure_tsmomv_cpu.py` (AVX512F/AVX512_SKX/AVX2/FMA3 disabled): 15 passed.
3. Gate round 1: Fletcher reviewer dispatched against the full change set. REVISE: two
   MAJOR findings. (a) Gate D's "exact, no tolerance" claim for the non-power-of-two
   scales (×10/×3.7) overclaimed what IEEE-754 actually guarantees (no sign reversal, not
   an unconditional bit-identical result) and silently deviated from CLAUDE.md's own Gate D
   convention (bit-identical ×8/×64, tolerance ×10/×3.7). (b) The Gate E row's claim that
   "the issue additionally asks for ρ against INTMOM_126_252/YTD_RET/MTD_RET" could not be
   verified against the issue excerpt this reviewer was given — which, on inspection, had
   dropped the issue's own preamble sentence making that exact request ("Also report rho
   against INTMOM_126_252, YTD_RET and MTD_RET."); an excerpting mistake in the review
   prompt, not a fabrication in the receipt, but the prompt is re-run with the full text to
   confirm. One MINOR (the overridable-length ASSUMPTION lived only in this manifest, not
   in a shipped artifact) also fixed.
4. Fixes applied: split `test_scale_is_exactly_invariant` into
   `test_power_of_two_price_scale_is_bit_identical` (×8/×64, bit-identical) and
   `test_other_scales_within_tolerance` (×10/×3.7, 1e-9 tolerance), matching CLAUDE.md's
   convention; reworded the module docstring/inline comment and `docs/TsmomvMeasured.md`'s
   Gate D row to state the real IEEE-754 property (no sign reversal) instead of the
   stronger false claim; fixed the Gate E row to quote the issue's actual sentence
   verbatim and fixed "both are shipped" → "all three are shipped"; added an explicit
   "ASSUMPTION:" paragraph to both the module docstring and `docs/TsmomvMeasured.md`.
   Re-ran the verification command (unchanged: 1 failed [expected, owed], 2213 passed, 7
   skipped) and `docs/measure_tsmomv_cpu.py` (15 passed, test count unchanged at 15).
5. Gate round 2: Fletcher reviewer re-dispatched against the fixed files, this time with
   the issue's full preamble included. REVISE: one MAJOR. All round-1 fixes confirmed
   sound (test split, Gate D/E prose, ASSUMPTION paragraph, wiring, Gates A-C unaffected).
   But `docs/measure_tsmomv_cpu.py`'s docstring still carried the identical round-1
   overclaim verbatim ("asserts *exact* equality... for every scale tested, including the
   non-power-of-two ones") — a fourth copy of the same sentence, missed because the
   round-1 fix list (step 4) only touched three files plus the receipt.
6. Fix applied: reworded `docs/measure_tsmomv_cpu.py`'s "Why it matters here" paragraph to
   state the real bit-identical/tolerance split and name the two actual test functions.
   Re-ran `python docs/measure_tsmomv_cpu.py` (15 passed, unchanged) and grepped the whole
   tree for the overclaim phrasing ("exactly invariant", "without a tolerance", "every
   scale tested") across every `*tsmomv*` file — no remaining hits.
7. Gate round 3: Fletcher reviewer re-dispatched against the fixed file. See `01-tsmomv.md`.
