# Task log — HJORTHCX-60 (issue #454)

## Implementation summary

- `pandas_ta/statistics/hjorthcx_60.py`: `hjorthcx_60(close, length=None, offset=None, **kwargs)`.
  `r = log(close/close.shift(1))`; `v0/v1/v2` the population variances
  (`ddof=0`) of the trailing `length`/`length-1`/`length-2` values of `r`,
  `diff(r)`, `diff(diff(r))`, all ending at the same bar by construction;
  `HJORTHCX = sqrt(v2*v0)/v1`, floored at this fork's `4096 eps` variance
  floor on `v0` and `v1` (the same floor `ts_ac1_60`/`ts_cid_ce_20`/
  `ts_aggac_60` use). `MIN_LENGTH=4` (a shorter window leaves `ddw` with
  under 2 values, whose variance is identically 0). Wired into
  `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py` (`Category`),
  `pandas_ta/core.py` (accessor) via `docs/new_indicator.py`.
- `docs/measure_hjorthcx_60.py`: Gate A (worked examples, window-by-window
  oracle, `math.fsum` scalar loop, exact-rational algebra check, the two-
  nested-square-root derivation check), Gate B (5-mutant future-perturbation
  sweep), Gate C/D (reachability, x8/x64 bit-identical, x10/x3.7 tolerance),
  the issue's TS_AC1_60/TS_AGGAC_60_10 disclosure, guards, cost.
- `docs/measure_hjorthcx_60_cpu.py`: reruns `tests/test_hjorthcx_60.py` with
  `NPY_DISABLE_CPU_FEATURES` set to this CPU's AVX512F/AVX512_SKX/AVX2/FMA3
  (all four present here) — 71/71 pass.
- `tests/test_hjorthcx_60.py`: 71 tests, Gates A-D plus wiring and edge
  cases, docstring carries the measured numbers.
- `docs/HjorthComplexity60Measured.md`: the receipt. Gate E section says
  "pending, run by issue-solver after this session" per the issue-solver
  system prompt; no `docs/gate_e_ledger.csv` row added yet.
- `docs/IndicatorDictionary.md`: regenerated, +2 lines (the new row and
  shortlist entry), nothing else moved.

## Review round 1

VERDICT: REVISE

FINDINGS:
  - severity: MAJOR
    location: docs/HjorthComplexity60Measured.md, Gate A section
    problem: The receipt claimed Gate A's "math" source kind was "the
      second-weakest of the four kinds... stronger than 'paper or book'" —
      a ranking `docs/ImplementingAnIndicator.md` does not define (it lists
      four kinds, "paper or book" explicitly the weakest, no fifth "math"
      tier), that contradicts sibling receipts
      (`docs/Lyapr100Measured.md`, `docs/MfhurstDh100Measured.md`,
      `docs/Vcnt20Measured.md`, which all call "math" the SAME as "paper or
      book" and the weakest), and that contradicted this port's own module
      docstring ("Gate A is a derivation, the weakest of the four source
      kinds").
    fix: Replace the sentence with wording matching the module docstring
      and the fork's convention: "math" is the weakest source kind, the
      issue's formula playing the role of the hand-worked "paper or book"
      fixture.
SUMMARY: Everything else — the derivation, the rolling-window alignment,
  the log-return convention, the variance floor, the five Gate-B mutants,
  every printed number, the x8/x64 and x10/x3.7 scale-free claims, the
  TS_AC1_60/TS_AGGAC_60_10 disclosure, the wiring, the IndicatorDictionary
  diff and the named-suite run — verified clean. Fix the one sentence and
  it ships.

## Fix applied

Edited `docs/HjorthComplexity60Measured.md`'s Gate A source-kind sentence
to call "math" the weakest of the four kinds (matching the module docstring
and `docs/Lyapr100Measured.md`/`docs/MfhurstDh100Measured.md`/
`docs/Vcnt20Measured.md`), dropping the invented "second-weakest" ranking.

## Review round 2

VERDICT: PASS

FINDINGS: none (one procedural NIT noting the port is untracked so `git
diff` on the Measured.md file alone showed no output; verified by direct
content comparison instead, which confirmed the fix was the single sentence
round 1 asked for and nothing else moved).

SUMMARY: The Gate A sentence now reads as prescribed, the three cited
receipts independently confirmed to call "math" the weakest kind, the rest
of the file unchanged, `git status`/`git diff --stat` show only the
expected wiring lines plus the untracked new-port files, and
`tests/test_hjorthcx_60.py` passes 71/71. Clean, surgical fix: PASS.
