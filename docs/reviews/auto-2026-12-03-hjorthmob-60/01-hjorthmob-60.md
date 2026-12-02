# Task log — HJORTHMOB-60 (issue #459)

## Implementation summary

- `pandas_ta/statistics/hjorthmob_60.py`: `hjorthmob_60(close, length=None, offset=None, **kwargs)`.
  `v = ln(close / anchor)`, anchor = the series' first finite, positive,
  normal close (NOT a per-window anchor, and NOT plain `log(close)` —
  design checks showed plain `log(close)` is not bit-identical under a x8
  price rescale, 0/1,440 windows bit-equal, while anchoring to one of the
  series' own closes is, 1,440/1,440, and agrees with a per-window anchor
  to 1.3e-16 at a fraction of the cost). `var_v`/`var_dv` the population
  variances (`ddof=0`) of the trailing `length+1`/`length` values of `v`,
  `diff(v)`, both ending at the same bar; `HJORTHMOB = sqrt(var_dv/var_v)`,
  floored at this fork's `4096 eps` variance floor on `var_v` (the
  denominator). `MIN_LENGTH=2` (a single return leaves `var_dv` identically
  0). Wired into `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py`
  (`Category`), `pandas_ta/core.py` (accessor) via `docs/new_indicator.py`.
- `docs/measure_hjorthmob_60.py`: a "design" section (why the module
  anchors, run BEFORE the module was written, to decide the spelling) plus
  Gate A (per-window-anchored `sliding_window_view` oracle, `math.fsum`
  scalar loop, the issue's own trending-window identity), Gate B (4-mutant
  future-perturbation sweep), Gate C/D (reachability, x8/x64 bit-identical,
  x10/x3.7 tolerance), the issue's `LEAN_HURST_100_20` disclosure, guards,
  cost.
- `docs/measure_hjorthmob_60_cpu.py`: reruns `tests/test_hjorthmob_60.py`
  with `NPY_DISABLE_CPU_FEATURES` set to this CPU's AVX512F/AVX512_SKX/
  AVX2/FMA3 (all four present here). First run caught a real finding (an
  exact-count assertion that moved by 1 under the disabled kernel set);
  fixed before any review round — see `docs/HjorthMob60Measured.md`'s
  "CPU check" section.
- `tests/test_hjorthmob_60.py`: 63 tests, Gates A-D plus wiring and edge
  cases including the anchor-position bad-close edge case, docstring
  carries the measured numbers.
- `docs/HjorthMob60Measured.md`: the receipt. Gate E section says "OWED
  (the launcher's run, after this session)" per the issue-solver system
  prompt; no `docs/gate_e_ledger.csv` row added yet.
- `docs/IndicatorDictionary.md`: regenerated, +2 lines (the new row and
  shortlist entry), nothing else moved.

Not a duplicate of the sibling port `hjorthcx_60` (issue #454, already
shipped): that module varies log RETURNS (`v = log(close/close.shift(1))`);
this one varies the log close LEVEL (`v = ln(close)`). Checked against
`docs/IndicatorDictionary.md` before scaffolding.

## Review round 1

VERDICT: REVISE

FINDINGS:
  - severity: MAJOR
    location: docs/HjorthMob60Measured.md, Gate table "D Scale-free" row
    problem: Claimed "×10/×3.7 within 1.0e-13 to 1.7e-13" but four of the
      six measured max|diff| values (walk and tick-rounded frames at both
      scale factors) sit below that 1.0e-13 floor; the transcribed range
      only covered the ar1 frame.
    fix: Correct the range to bound all six measured values.
  - severity: MINOR
    location: tests/test_hjorthmob_60.py docstring and docs/HjorthMob60Measured.md
      Gate table "A Correctness" row
    problem: Both said "two independent checks" while enumerating three
      (the module docstring already correctly said three).
    fix: Change "two" to "three" in both places.
  - severity: NIT
    location: docs/HjorthMob60Measured.md, design-decision section
    problem: Stated the sliding_window_view benchmark "costs 406 ms / 803
      MB" as a bare point value despite run-to-run timing noise (289-406 ms
      observed).
    fix: Hedge the timing figure, matching the Cost section's existing
      range style.
SUMMARY: The math, wiring, mutant Gate B, scale-free Gate D tests, CPU-check
  story and scope discipline all held up against a real run. The receipt's
  Gate-D tolerance range excluded four of its own six measured data points —
  fixed, along with a "two vs three checks" miscount and one unhedged
  timing figure.

## Fixes applied

- `docs/HjorthMob60Measured.md`'s Gate table D row: range corrected to
  "3.4e-14 to 1.7e-13" (the actual min/max across all 3 frames × 2 scale
  factors).
- `docs/HjorthMob60Measured.md`'s Gate table A row and
  `tests/test_hjorthmob_60.py`'s docstring point 1: "two independent
  checks" → "three independent checks".
- `docs/HjorthMob60Measured.md`'s design-decision section: "406 ms / 803
  MB" → "~300-400 ms / 803 MB".
- Re-ran the full required test command: `1 failed, 2018 passed, 7 skipped`
  (same as before the fixes — docstring/doc-only changes).

## Review round 2

VERDICT: PASS

FINDINGS:
  - severity: MINOR
    location: docs/HjorthMob60Measured.md, design-decision section
    problem: The round-1 hedge "~300-400 ms / 803 MB" still didn't bound a
      fresh 6-run sample (286-424 ms, two samples outside the band) — the
      same failure mode reproduced against the fixed text.
    fix: Widen to the actually-observed range or drop to qualitative
      language.
  - severity: MINOR
    location: pandas_ta/statistics/hjorthmob_60.py module docstring
    problem: The module docstring's own copy of the same timing comparison
      ("68 ms / 22 MB" vs "360 ms / 803 MB") disagreed with the just-fixed
      .md file's numbers and repeated the unhedged-bare-timing pattern in a
      file round 1 never touched.
    fix: Hedge or point to docs/HjorthMob60Measured.md's Cost section
      instead of re-transcribing a copy that can drift out of sync.
SUMMARY: Both round-1-adjacent findings are documentation-only timing-number
  inconsistencies; indicator correctness, wiring, and test outcomes are all
  unaffected. PASS, with two MINORs noted.

## Fixes applied (post-PASS polish, not re-reviewed — both MINOR, doc-only)

- `docs/HjorthMob60Measured.md`'s design-decision section: hedged to
  "several hundred ms (run-to-run noisy: six repeats measured 286-424 ms) /
  803 MB (stable)" for the sliding_window_view side, and "tens of ms
  (repeats measured 67-78 ms) / 22 MB (stable)" for the single-anchor side.
- `pandas_ta/statistics/hjorthmob_60.py` module docstring: replaced the
  bare point values with qualitative language ("order of magnitude tens of
  ms ... several hundred ms ...") and a pointer to
  `docs/HjorthMob60Measured.md`'s Cost / Design-decision sections as the
  single source of the exact figures.
- Re-ran `python -m pytest -q tests/test_hjorthmob_60.py`: 63 passed
  (docstring-only changes, no behaviour touched).
